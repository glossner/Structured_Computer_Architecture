"""One-iteration CoreMark replay. Use an external W and prepared SIM directory."""

import csv
import os
from pathlib import Path
import re
import struct
import subprocess
from elftools.elf.elffile import ELFFile

import replay

HERE = Path(__file__).resolve().parent
BASE = 0x80000000
HOST = 0x80040000
CRC = dict(seedcrc=0xE9F5, crclist=0xE714, crcmatrix=0x1FD7,
           crcstate=0x8E3A, crcfinal=0xE714)
# The older D7-only simulator in inputs.csv predates both of these modes.
SIM_SOURCE = {
    "issue_sim.cpp": "4886573b2456f42886499faa05f482c1f4b8d1def37f177d85a99095a8c00014",
    "build_issue_sim.sh": "9815d95fa0f769d196388f5333e0eaaeb95c1a7270442839343c25f82bfd82e6",
    "check_window.sh": "ca2ca12d97049be58f6b40a08d6aa612675ab4529f04bc538cd68211430fc76c",
}
EVENTS = ("branches", "jumps", "loads", "stores", "redirects", "robFull")
RECORD = struct.Struct("<7I")
COMMIT = re.compile(
    r"core\s+0: 3 (0x\w+) \((0x\w+)\)(?: x\s*(\d+)\s+(0x\w+))?"
    r"(?: mem (0x\w+)(?: (0x\w+))?)?"
)


def check(ok, message):
    if not ok:
        raise ValueError(message)


def check_commits(raw, spike, skip, printer, image):
    """Match Spike commits and observe a0/a1/a2 on entry to the silent port."""
    regs = [0] * 32
    seen = {}
    with spike.open() as ref:
        for _ in range(skip):
            next(ref)
        for i, rec in enumerate(RECORD.iter_unpack(raw.read_bytes())):
            pc, word, rd, value, addr, mask, store = rec
            line = next(ref).strip()
            m = COMMIT.fullmatch(line)
            check(m, line)
            rp, rw, dest, data, ea, written = m.groups(default="0")
            expected = (int(rp, 16), int(rw, 16), int(dest), int(data, 16), int(ea, 16))
            size = (1 << ((word >> 12) & 3)) if word & 127 == 35 else 0
            bits = (1 << (8 * size)) - 1
            check(rec[:5] == expected and mask == (1 << size) - 1
                  and (store & bits) == int(written, 16), (i, rec, line))
            if pc == printer:
                offset = regs[10] - BASE
                check(0 <= offset < len(image), regs[10])
                fmt = image[offset:].split(b"\0", 1)[0].decode("ascii")
                key = fmt.split(":", 1)[0].strip()
                arg = regs[11]
                if key.startswith("[%d]"):
                    check(arg == 0, "unexpected context")
                    key, arg = key[4:], regs[12]
                if key in CRC or key in ("CoreMark Size", "Iterations"):
                    check(key not in seen, key)
                    seen[key] = arg
            if rd:
                regs[rd] = value
        check(next(ref, None) is None, "short RTL stream")
    check(seen == {**CRC, "CoreMark Size": 666, "Iterations": 1}, seen)
    check((addr, mask, store) == (HOST, 15, 1), "missing completion store")
    return {k: f"{seen[k]:04x}" for k in CRC}


def measure(opt, z):
    core, isa = ("mulflow", "rv32i_zmmul") if z else ("tag", "rv32i")
    out = replay.W / f"{core}-{opt}"
    out.mkdir(parents=True, exist_ok=True)
    elf, binary = replay.build("coremark", opt, out, zmmul=z)
    with elf.open("rb") as f:
        e = ELFFile(f)
        check(e.elfclass == 32 and e.little_endian and e.header.e_entry == BASE
              and e.header.e_machine == "EM_RISCV" and e.header.e_flags == 0, elf)
        printer, = e.get_section_by_name(".symtab").get_symbol_by_name("ee_printf")
        pc = printer["st_value"]
        code = sum(s.data_size for s in e.iter_sections() if s["sh_flags"] & 4)
    attrs = replay.run("readelf", "-A", elf)
    check('"rv32i2p1' + ('_zmmul1p0' if z else '') + '"' in attrs, attrs)
    cmd = out / "debug.cmd"
    cmd.write_text(f"until pc 0 {BASE:x}\nreg 0 minstret\nwhile mem {HOST:x} 0\n"
                   f"mem {HOST:x}\nreg 0 minstret\nquit\n")
    ref = out / "reference.log"
    log = replay.run("timeout", "90", "spike", f"--isa={isa}_zicclsm",
                     "--log-commits", f"--log={ref}", "-m0x80000000:0x400000",
                     "-d", f"--debug-cmd={cmd}", elf)
    (out / "spike.log").write_text(log + "\n")
    before, result, after = [int(x, 16) for x in re.findall(r"^0x\w+$", log, re.M)]
    check(result == 1 and after > before, log)
    raw, stats = out / "rtl.raw", out / "rtl.log"
    with raw.open("wb") as stream:
        subprocess.run([replay.sim / "build" / f"{core}_sim", "--bin", binary,
                        "--tohost", str(HOST), "--max-cycles", "2000000", "--log", stats],
                       env=dict(os.environ, D7_CALL_COUNTS="1"), stdout=stream,
                       check=True, timeout=180)
    hw = replay.kv(stats.read_text())
    check(hw["result"] == 1 and hw["retired"] == after - before
          and raw.stat().st_size == RECORD.size * hw["retired"], stats)
    crcs = check_commits(raw, ref, before, pc, binary.read_bytes())
    row = dict(core=core, build=opt, text=code, retired=hw["retired"],
               cycles=hw["cycles"], image=replay.sha(binary), trace=replay.sha(raw),
               **crcs, **{k: hw[k] for k in EVENTS})
    print("PASS", row, flush=True)
    return row


def main():
    for name, digest in SIM_SOURCE.items():
        check(replay.sha(replay.sim / name) == digest, name)
    for core in ("tag", "mulflow"):
        for artifact in (replay.sim / "build" / f"{core}_sim",
                         replay.sim.parents[1] / "rtl/DeepNyte/rv32i/generated" / core
                         / "RiscvSpeculative.sv"):
            print(replay.sha(artifact), artifact, flush=True)
    for tool in ("clang", "ld.lld", "llvm-objcopy-21"):
        check("21.1.8" in replay.run(tool, "--version"), tool)
    with (HERE / "inputs.csv").open() as f:
        for item in csv.DictReader(f):
            key = item["input"]
            if key == "ORIGINAL/bench.ld" or key.startswith("ORIGINAL/coremark/"):
                check(replay.sha(Path(os.environ["ORIGINAL"]) / key.split("/", 1)[1])
                      == item["sha256"], key)
    replay.W.mkdir(parents=True, exist_ok=True)
    rows = [measure(opt, z) for z in (False, True) for opt in ("o1", "o3", "runtime")]
    with (replay.W / "coremark.csv").open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


if __name__ == "__main__":
    main()
