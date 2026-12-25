"""Calibrate grant, retire and consumer distances using straight-line dependent chains."""
import argparse
from pathlib import Path
import os
import re
import struct
import subprocess

SIM, W = (Path(os.environ[k]) for k in ("SIM", "W"))
BASE = 0x80000000
N = 128
CHAINS = {"alu": "addi a0,a0,1", "load": "lw a0,0(a0)", "product": "mul a0,a0,a1"}


def check(core, kind):
    arch = "rv32i" if core == "tag" else "rv32i_zmmul"
    d = W / "probes" / (core+"-"+kind)
    d.mkdir(parents=True, exist_ok=True)
    source = d/"chain.S"
    source.write_text(f"""
.globl _start
_start:
  lui a0,0x80001
  addi a1,zero,1
  .rept {N}
  {CHAINS[kind]}
  .endr
  lui a2,0x80040
  sw a1,0(a2)
1: j 1b
  .org 4096
  .word 0x80001000
""")
    elf, binary, log = d/"code.elf", d/"code.bin", d/"execution"
    subprocess.run(["clang","--target=riscv32","-march="+arch,"-mabi=ilp32","-nostdlib",
                    "-fuse-ld=lld","-T",Path(os.environ["ORIGINAL"])/"bench.ld",source,"-o",elf],check=True)
    subprocess.run(["llvm-objcopy-21","-O","binary",elf,binary],check=True)
    stream = subprocess.check_output([SIM/"build"/(core+"_sim"),"--bin",binary,
              "--tohost","0x80040000","--execution",log,"--log",d/"rtl.log"],timeout=20)
    cmd=d/"ref.cmd"
    cmd.write_text("until pc 0 80000000\nreg 0 minstret\nwhile mem 80040000 0\n"
                   "mem 80040000\nreg 0 minstret\nquit\n")
    ref = subprocess.check_output(["spike","--isa="+arch,"-m0x80000000:0x400000",
                                  "-d",f"--debug-cmd={cmd}",elf],
                                  text=True,stderr=subprocess.STDOUT,timeout=20)
    before,result,after=[int(v,16) for v in re.findall(r"^0x\w+$",ref,re.M)]
    words=list(struct.iter_unpack("<7I",stream))
    assert after-before == len(words) == N+4 and result == 1
    assert words[-1][4:] == (0x80040000,15,1)
    assert [r[3] for r in words[2:2+N]] == [BASE+4096+(i+1 if kind=="alu" else 0) for i in range(N)]
    issue, retire = {}, {}
    for line in log.read_text().splitlines()[1:]:
        fields=line.split()
        for column, table in [(4,issue),(11,retire)]:
            for addr in fields[column].strip(",").split(","):
                if addr not in ("", "-"):
                    table[int(addr,16)] = int(fields[0])
    pcs = [BASE+8+4*i for i in range(N)]
    interval = min(issue[b]-issue[a] for a,b in zip(pcs,pcs[1:]))
    delay = min(retire[a]-issue[a] for a in pcs)
    print(core,kind,"min grant gap",interval,"min grant to retirement",delay,flush=True)
    expected = {"tag": (2, 8, None), "mulflow": (4, 8, 5), "tagz": (2, 8, 2)}
    assert interval == dict(zip(("alu", "load", "product"), expected[core]))[kind]
    assert delay == (8 if core == "mulflow" and kind == "product" else 6)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tag-zmmul", action="store_true", help="only the scalar extension replay")
    args = parser.parse_args()
    for core in (("tagz",) if args.tag_zmmul else ("tag", "mulflow")):
        for kind in CHAINS:
            if core != "tag" or kind != "product":
                check(core, kind)
