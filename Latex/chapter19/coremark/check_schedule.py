"""Directed tests for the timer-relative bounds. Run with the compiled schedule."""
from pathlib import Path
import struct
import subprocess
import sys
import tempfile

RAM = 0x80000000
NOP = (0x13, 0, 0, 0)
BASE = (0x800000b7, 1, RAM, 0)
LOAD = (0x0000a083, 1, RAM, RAM)  # lw x1,0(x1) in a self-linked word
READ = (0x0000a103, 2, RAM, RAM)  # independent reads through x1
ADD = (0x00110113, 2, 1, 0)
MUL = (0x02210133, 2, 1, 0)


def measure(ops, gap=4):
    # Register x1 is ready before the interval. Exactly 32 free instructions
    # place the first measured dependency at model time zero in both bounds.
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp)/"sample"
        records = [BASE] + [NOP]*32 + ops
        with path.open("wb") as f:
            for i, (code, reg, value, addr) in enumerate(records):
                f.write(struct.pack("<7I", RAM+4*i, code, reg, value, addr, 0, 0))
        text = subprocess.check_output([sys.argv[1], path, "1", str(len(records)), str(gap)], text=True)
    return {k: int(v) for k, v in (field.split("=") for field in text.split())}


if __name__ == "__main__":
    assert measure([NOP])["floor"] == 7
    assert measure([NOP]*40)["floor"] == 16
    assert measure([ADD]*3, 2)["floor"] == 11
    assert measure([ADD]*3)["floor"] == 15
    assert measure([MUL]*3)["floor"] == 17
    assert measure([LOAD]*3)["chain"] == measure([LOAD]*3)["floor"] == 23
    assert measure([READ]*3)["chain"] == 7
    assert measure([READ]*3)["floor"] == 9
    print("Passed admission, arithmetic, load-chain and memory-port checks")
