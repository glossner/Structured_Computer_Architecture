"""Build unmodified EEMBC sources. The chapter port provides startup and software arithmetic."""
import csv
import hashlib
import json
import os
from pathlib import Path
import shlex
import subprocess
import sys
from elftools.elf.elffile import ELFFile

HERE = Path(__file__).resolve().parent
W = Path(os.environ["W"])
ORIGINAL = Path(os.environ["ORIGINAL"])
SRC = Path(os.environ["COREMARK"])
PORT = ORIGINAL / "coremark/riscv_baremetal"
REV = "96a71e474305e2ba177bcc5427a46f5429582bc8"
BUILDS = {
    "ci1": ("clang", "rv32i", "-O1"),
    "ci3": ("clang", "rv32i", "-O3"),
    "cz1": ("clang", "rv32i_zmmul", "-O1"),
    "cz3": ("clang", "rv32i_zmmul", "-O3"),
    "czu": ("clang", "rv32i_zmmul",
            "-O3 -funroll-loops -mllvm -unroll-threshold=1000 -mllvm -unroll-partial-threshold=300"
            " -mllvm -unroll-allow-partial -mllvm -unroll-runtime"),
    "gz2": ("riscv64-unknown-elf-gcc", "rv32i_zmmul", "-O2"),
    "gzu": ("riscv64-unknown-elf-gcc", "rv32i_zmmul", "-O3 -funroll-loops"),
}


def run(*cmd, cwd=None):
    print(shlex.join(map(str, cmd)), flush=True)
    return subprocess.check_output(cmd, cwd=cwd, text=True).strip()


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def verify():
    assert run("git", "rev-parse", "HEAD", cwd=SRC) == REV
    assert not run("git", "status", "--porcelain", cwd=SRC)
    print(run("md5sum", "-c", "coremark.md5", cwd=SRC))
    with (HERE.parent / "ilp/inputs.csv").open() as f:
        for item in csv.DictReader(f):
            name = item["input"]
            if name == "ORIGINAL/bench.ld" or name.startswith("ORIGINAL/coremark/riscv_baremetal/"):
                assert sha(ORIGINAL / name.split("/", 1)[1]) == item["sha256"], name


def make(name):
    key, _, validation = name.partition("-")
    assert validation in ("", "validation")
    cc, arch, flags = BUILDS[key]
    output = W / name
    output.mkdir(parents=True, exist_ok=True)
    # External port only. Force the chosen seeds and correct the port's stale
    # compiler label. The silent print stub never supplies measurement data.
    header = (PORT / "core_portme.h").read_text()
    if validation:
        header = header.replace("#define PERFORMANCE_RUN 1", "#define VALIDATION_RUN 1")
    version = run(cc, "--version").splitlines()[0]
    header = header.replace("LLVM/Clang 21", version).replace("-O1 -march=rv32i -mabi=ilp32",
                                                             f"{flags} -march={arch} -mabi=ilp32")
    (output / "core_portme.h").write_text(header)
    (output / "core_portme.c").write_bytes((PORT / "core_portme.c").read_bytes())
    opts = ["--target=riscv32", "-Wno-macro-redefined"] if cc == "clang" else []
    opts += [f"-march={arch}", "-mabi=ilp32", "-ffreestanding", "-fno-builtin", "-nostdlib",
             "-DITERATIONS=100", "-DTOTAL_DATA_SIZE=2000", *flags.split(), "-I", output, "-I", SRC]
    objects = []
    for unit in ("portme", "list_join", "main", "matrix", "state", "util"):
        src = (output if unit == "portme" else SRC) / f"core_{unit}.c"
        obj = output / f"{unit}.o"
        run(cc, *opts, "-c", src, "-o", obj)
        objects.append(obj)
    elf, binary = output / "code.elf", output / "code.bin"
    run("ld.lld", "-m", "elf32lriscv", "-T", ORIGINAL / "bench.ld", *objects, "-o", elf)
    run("llvm-objcopy-21", "-O", "binary", elf, binary)
    attrs = run("readelf", "-A", elf)
    assert '"rv32i2p1' + ('_zmmul1p0' if arch != 'rv32i' else '') + '"' in attrs, attrs
    with elf.open("rb") as f:
        e = ELFFile(f)
        assert e.header.e_entry == 0x80000000 and e.elfclass == 32 and e.header.e_flags == 0
        tab = e.get_section_by_name(".symtab")
        fields = {n: tab.get_symbol_by_name(n)[0]["st_value"] for n in
                  ("start_time", "stop_time", "ee_printf", "seed1_volatile", "seed2_volatile")}
        text = sum(s.data_size for s in e.iter_sections() if s["sh_flags"] & 4)
    info = dict(name=name, core="tag" if arch == "rv32i" else "mulflow", version=version,
                flags=flags, arch=arch, image=sha(binary), text=text, **fields)
    (output / "build.json").write_text(json.dumps(info, indent=2) + "\n")
    print("BUILT", info, flush=True)


if __name__ == "__main__":
    verify()
    for name in sys.argv[1:] or BUILDS:
        make(name)
