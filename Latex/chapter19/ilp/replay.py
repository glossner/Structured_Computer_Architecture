"""Replay measurements with a separate scratch directory and prepared simulators."""

import csv
import hashlib
import os
import re
import shlex
import shutil
import struct
import subprocess as sp
import sys
from pathlib import Path
import image
import tables

W, sim = [Path(os.environ[x]).resolve() for x in ("W", "SIM")]
boot = sim / "issue_study" / "start.S"
isa = ["-march=rv32i", "-mabi=ilp32"]
extra = [
    "-O3",
    "-funroll-loops",
    "-mllvm",
    "-unroll-threshold=1000",
    "-mllvm",
    "-unroll-partial-threshold=300",
    "-mllvm",
    "-unroll-allow-partial",
    "-mllvm",
    "-unroll-runtime",
]
flags = {
    "o1": ["-O1"],
    "o3": ["-O3"],
    "runtime": extra,
    "threshold": ["-O3", "-funroll-loops", "-mllvm", "-unroll-threshold=300"],
}


def run(*cmd):
    print(shlex.join(map(str, cmd)), flush=True)
    return sp.check_output(cmd, text=True, stderr=sp.STDOUT).strip()


def sha(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def check_inputs(programs):
    """Check the external artifacts needed by this subset before compilation."""
    embench = bool(programs - {"dhrystone", "coremark", tables.DSP})
    with (tables.HERE / "inputs.csv").open() as f:
        for row in csv.DictReader(f):
            key = row["input"]
            root, _, rel = key.partition("/")
            if root == "ORIGINAL":
                if not (programs - {tables.DSP}):
                    continue
                if rel != "bench.ld" and rel.split("/")[0] not in programs:
                    continue
            elif key != "SIM/issue_sim.cpp" and not embench:
                continue
            if key == "RV32I_LIBGCC":
                path = Path(
                    run("riscv64-unknown-elf-gcc", *isa, "-print-libgcc-file-name")
                )
            else:
                path = Path(os.environ[root]) / rel
            if sha(path) != row["sha256"]:
                raise ValueError(f"Input hash mismatch for {key}")


def build(n, opt, folder, *, zmmul=False):
    if zmmul and n != "coremark":
        raise ValueError("Zmmul here is only for the paired CoreMark experiment")
    elf = folder / "code.elf"
    img = folder / "code.bin"
    if n == tables.DSP:
        shutil.copyfile(
            Path(os.environ["BOOK"]) / "src/test/resources/benchmark/rv32i_bench.bin",
            img,
        )
        return img, img
    orig = Path(os.environ["ORIGINAL"])
    core = orig / "coremark"
    if n == "dhrystone":
        args = [orig / "dhrystone/dhrystone_baremetal.c"]
    elif n == "coremark":
        args = [
            "-I",
            core / "riscv_baremetal",
            "-I",
            core,
            core / "riscv_baremetal/core_portme.c",
            *[
                core / f"core_{v}.c"
                for v in ("list_join", "main", "matrix", "state", "util")
            ],
        ]
    else:
        suite = Path(os.environ["EMBENCH"])
        pico = Path(os.environ["PICOLIBC"])
        assert (
            run("git", "-C", suite, "rev-parse", "HEAD")
            == "0466a18e4f6b47e19598d7c6ba72916d54b68f65"
        )
        assert not run(
            "git",
            "-C",
            suite,
            "status",
            "--porcelain",
            "--",
            "src",
            "support",
            "config",
        )
        support = suite / "support"
        lib = pico / "lib/rv32i/ilp32"
        gcc = run("riscv64-unknown-elf-gcc", *isa, "-print-libgcc-file-name")
        args = [
            "-isystem",
            pico / "include",
            "-I",
            support,
            "-I",
            suite / "config/riscv32/boards/ri5cyverilator",
            "-Wno-unknown-attributes",
            "-DCPU_MHZ=1",
            "-DWARMUP_HEAT=1",
            boot,
            support / "main.c",
            support / "beebsc.c",
            support / "board.c",
            *sorted((suite / "src" / n).glob("*.c")),
            "-Wl,--start-group",
            lib / "libm.a",
            lib / "libc.a",
            gcc,
            "-Wl,--end-group",
        ]
    run(
        "clang",
        "--target=riscv32",
        *(["-march=rv32i_zmmul", "-mabi=ilp32"] if zmmul else isa),
        "-ffreestanding",
        "-fno-builtin",
        "-nostdlib",
        "-fuse-ld=lld",
        "-Wno-macro-redefined",
        "-T",
        orig / "bench.ld",
        *flags[opt],
        *args,
        "-o",
        elf,
    )
    run("llvm-objcopy-21", "-O", "binary", elf, img)
    return elf, img


def spike(folder, img, row):
    obj = folder / "data.o"
    env = folder / "spike.elf"
    cmd = folder / "debug.cmd"
    run(
        "riscv64-unknown-elf-objcopy",
        "-I",
        "binary",
        "-O",
        "elf32-littleriscv",
        "-B",
        "riscv",
        img,
        obj,
    )
    run(
        "riscv64-unknown-elf-ld",
        "-N",
        "-m",
        "elf32lriscv",
        "-Tdata=0x80000000",
        "-e",
        "0x80000000",
        "-s",
        obj,
        "-o",
        env,
    )
    addr = row["tohost"]
    cmd.write_text(
        f"until pc 0 80000000\nreg 0 minstret\nwhile mem {addr:x} 0\nmem {addr:x}\nreg 0 minstret\nquit\n"
    )
    log = run(
        "timeout",
        "210",
        "spike",
        "--isa=rv32i_zicclsm",
        "-m0x80000000:0x400000",
        "-d",
        f"--debug-cmd={cmd}",
        env,
    )
    before, result, after = [
        int(v, 16) for v in re.findall("^0x[0-9a-fA-F]+$", log, re.M)
    ]
    assert (after - before, result) == (row["retired"], row["expected"])


def kv(s):
    return {k: int(v) for k, v in (p.split("=") for p in s.split())}


def simulate(row, folder, img):
    trace = folder / "retire.raw"
    for mode in ("issue1", "probe"):
        log = folder / (mode + ".log")
        exe = (
            Path(os.environ.get("ISSUE1", sim / "build/issue1_sim"))
            if mode == "issue1"
            else W / "bin/probe"
        )
        args = [
            exe,
            "--bin",
            img,
            "--tohost",
            str(row["tohost"]),
            "--max-cycles",
            str(row["limit"]),
            "--log",
            log,
        ]
        print(shlex.join(map(str, args)), flush=True)
        with trace.open("wb") as f:
            sp.run(
                args,
                env=dict(
                    os.environ, PROBE=str(folder / "probe.txt"), D7_CALL_COUNTS="1"
                ),
                stdout=f,
                check=True,
            )
        assert sha(trace) == row["trace_sha256"]
        counters = kv(log.read_text())
        assert (
            counters["result"] == row["expected"]
            and counters["retired"] == row["retired"]
        )
        assert (
            counters["cycles"] == row["issue1_cycles" if mode == "issue1" else "cycles"]
        )
    return trace, counters


def one(row):
    n = row["program"]
    opt = row["build"]
    folder = W / opt / n
    folder.mkdir(parents=True, exist_ok=True)
    if opt == "o3":
        other = folder / "threshold"
        other.mkdir(exist_ok=True)
        _, u = build(n, "threshold", other)
        assert sha(u) == row["image_sha256"]
    code, img = build(n, opt, folder)
    assert sha(img) == row["image_sha256"] and img.stat().st_size == row["bin_B"]
    spike(folder, img, row)
    trace, counters = simulate(row, folder, img)
    assert (
        int(run(W / "bin/check", img, trace, str(row["tohost"]), str(row["expected"])))
        == row["retired"]
    )
    words = folder / "code.words"
    image.extract(str(code), str(words))
    stats = kv(run(W / "bin/ilp", words, trace))
    stats.update(kv((folder / "probe.txt").read_text()))
    stats.update(counters)
    stats["code_B"] = stats["swords"] * 4
    for key in list(row)[list(row).index("retired") :] + ["code_B"]:
        if row[key] != stats[key]:
            raise ValueError((n, opt, key, row[key], stats[key]))
    print("PASS", opt, n, row["retired"], row["cycles"])


def sanity():
    for row in tables.load("sanity.csv"):
        k = row["addi"]
        words = [
            ((i % 2047 + 1) << 20) | ((i % 31 + 1) << 7) | 19 for i in range(k)
        ] + [0x80040FB7, 0x00100093, 0x001FA023]
        folder = W / f"addi{k}"
        folder.mkdir(exist_ok=True)
        img = folder / "code.bin"
        img.write_bytes(struct.pack(f"<{len(words)}I", *words))
        assert sha(img) == row["image_sha256"]
        _, c = simulate(
            dict(row, tohost=0x80040000, expected=1, limit=200000, issue1_cycles=k + 6),
            folder,
            img,
        )
        assert (
            c["group4"] == row["group4"]
            and c["group0"] == row["group0"]
            and c["issued"] == row["issued"]
        )
        assert kv((folder / "probe.txt").read_text())["idle1"] == row["discard"]
        print("PASS ADDI", k)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("run without Python -O")
    if sys.argv[1:] == ["--sanity"]:
        sanity()
    else:
        for exe in ("clang", "ld.lld", "llvm-objcopy-21"):
            assert "21.1.8" in run(exe, "--version")
        selected = [
            r
            for r in tables.load("observations.csv")
            if not sys.argv[1:] or r["program"] in sys.argv[1:]
        ]
        assert selected and set(sys.argv[1:]).issubset({r["program"] for r in selected})
        check_inputs({r["program"] for r in selected})
        for row in selected:
            one(row)
