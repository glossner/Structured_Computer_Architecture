#!/usr/bin/env python3
"""Synthetic checks for the finite-window model in ilp.cpp.

Runs the built $W/bin/ilp on tiny retirement traces and compares selected
schedule fields and block counts against cycle-level expectations.
"""

import sys
import pathlib
import random
import struct
import subprocess
import tempfile

ILP = pathlib.Path(sys.argv[1]).resolve()
BASE = 0x80000000


def addi(rd, rs1=0, imm=0):
    return ((imm & 0xFFF) << 20) | (rs1 << 15) | (rd << 7) | 0x13


def load(rd, rs1=1, imm=0, width=2):
    return ((imm & 0xFFF) << 20) | (rs1 << 15) | (width << 12) | (rd << 7) | 3


def store(rs2, rs1=1, imm=0, width=2):
    imm &= 0xFFF
    return (
        ((imm >> 5) << 25)
        | (rs2 << 20)
        | (rs1 << 15)
        | (width << 12)
        | ((imm & 31) << 7)
        | 0x23
    )


def run(name, words, addrs=None, leader=None, data_values=None):
    addrs = addrs or [None] * len(words)
    data_values = data_values or [i + 10 for i in range(len(words))]
    leader = leader or [True] + [False] * (len(words) - 1)
    with tempfile.TemporaryDirectory(prefix="ilp-scoreboard-", dir=None) as td:
        image = pathlib.Path(td) / "image"
        trace = pathlib.Path(td) / "trace"
        with image.open("wb") as f:
            for i, w in enumerate(words):
                f.write(struct.pack("<III", BASE + 4 * i, w, int(leader[i])))
        with trace.open("wb") as f:
            for i, (w, addr) in enumerate(zip(words, addrs)):
                op = w & 127
                rd = 0 if op in (35, 99) else (w >> 7) & 31
                data = data_values[i]
                mask = (
                    ((1 << (1 << ((w >> 12) & 3))) - 1)
                    if addr is not None and op == 35
                    else 0
                )
                f.write(
                    struct.pack("<7I", BASE + 4 * i, w, rd, data, addr or 0, mask, data)
                )
        p = subprocess.run(
            [str(ILP), str(image), str(trace)], text=True, capture_output=True
        )
    if p.returncode:
        raise AssertionError(f"{name}: ilp failed\n{p.stdout}\n{p.stderr}")
    out = {}
    for line in p.stdout.splitlines():
        if "=" in line:
            k, v = line.split("=", 1)
            out[k] = int(v)
    return out


def check(label, got, key, want):
    actual = got[key]
    assert actual == want, f"{label}: {key}={actual}, expected {want}"


def main():
    # Four independent ALU ops: issue width 2 takes two issue cycles; with
    # latency 1, final completion boundary is 2.
    g = run("independent4", [addi(2), addi(3), addi(4), addi(5)])
    check("independent", g, "w2n16", 2)
    check("independent", g, "w4n16", 1)

    # RAW chain is serial even with four issue slots and one-cycle results.
    g = run(
        "chain8",
        [
            addi(2, 1),
            addi(3, 2),
            addi(4, 3),
            addi(5, 4),
            addi(6, 5),
            addi(7, 6),
            addi(8, 7),
            addi(9, 8),
        ],
    )
    check("chain", g, "w4n16", 8)

    # Known byte alias: the store overlaps the earlier word load at byte +1.
    # The dependency must hold across distinct addresses and two issue cycles.
    g = run(
        "alias",
        [addi(1), load(2), store(3, imm=1, width=0), addi(4)],
        [None, BASE + 0x100, BASE + 0x101, None],
        data_values=[BASE + 0x100, 11, 12, 13],
    )
    check("alias", g, "w4n16", 3)
    check("alias", g, "serialMem", 3)
    nonalias = run(
        "nonalias",
        [addi(1), load(2), store(3, imm=4, width=0), addi(4)],
        [None, BASE + 0x100, BASE + 0x104, None],
        data_values=[BASE + 0x100, 11, 12, 13],
    )
    check("nonalias", nonalias, "w4n16", 2)

    # Same-cycle memory exclusion in the one-port model, while separate ports
    # may issue two independent loads in the same cycle.
    g = run(
        "port",
        [addi(1), load(2), load(3, imm=0x100)],
        [None, BASE + 0x100, BASE + 0x200],
        data_values=[BASE + 0x100, 11, 12],
    )
    check("port", g, "onePort", 3)
    check("port", g, "w4n32", 2)

    # Dynamic leaders split before the marked word; control flow closes after
    # itself. Expect lengths 3, 1 => bins 1,0,1.
    branch = (
        (0 << 31)
        | (0 << 25)
        | (0 << 20)
        | (0 << 15)
        | (0 << 12)
        | (0 << 8)
        | (0 << 7)
        | 0x63
    )
    g = run(
        "blocks", [addi(2), addi(3), branch, addi(4)], leader=[True, False, False, True]
    )
    check("blocks", g, "sblocks", 2)
    check("blocks", g, "sbb0", 1)
    check("blocks", g, "sbb1", 0)
    check("blocks", g, "sbb2", 1)

    # Random independent stream scoreboard: batches of <=4 ALU ops must finish
    # after ceil(n/4) one-cycle issue waves in the 4-wide, latency-1 model.
    rng = random.Random(0x51A7)
    for n in range(1, 33):
        regs = rng.sample(range(1, 32), n) if n <= 31 else list(range(1, 32)) + [1]
        words = [addi(rd) for rd in regs]
        g = run(f"rand_{n}", words)
        want = (n + 3) // 4
        check(f"random n={n}", g, "w4n16", want)

    # Cycle-by-cycle oracle for short dependency-rich streams. Dependencies
    # are captured from the latest earlier writer; all instructions are in the
    # 16-entry window, and each result becomes usable at the next boundary.
    for trial in range(100):
        n = rng.randint(1, 16)
        pairs = [(rng.randint(1, 8), rng.randint(1, 8)) for _ in range(n)]
        words = [addi(rd, rs1) for rd, rs1 in pairs]
        producer = {}
        deps = []
        for i, (rd, rs1) in enumerate(pairs):
            deps.append(producer.get(rs1))
            producer[rd] = i
        left = set(range(n))
        done = {}
        cycle = 0
        while left:
            # Four-wide dispatch makes only the first 4*(cycle+1) entries
            # eligible by this cycle, even when earlier operations stall.
            ready = [
                i
                for i in range(min(n, 4 * (cycle + 1)))
                if i in left and (deps[i] is None or done.get(deps[i], n + 1) <= cycle)
            ]
            issued = ready[:4]
            assert issued, f"oracle deadlock trial={trial} cycle={cycle}"
            for i in issued:
                done[i] = cycle + 1
                left.remove(i)
            cycle += 1
        # Retirement is in order and four-wide: each lane can retire one
        # instruction per cycle, while completion can delay the whole suffix.
        retired = []
        lanes = [0] * 4
        for i in range(n):
            r = max(done[i], retired[-1] if retired else 0, lanes[i % 4] + (i >= 4))
            retired.append(r)
            lanes[i % 4] = r
        expected = retired[-1]
        g = run(f"dep_{trial}", words)
        check(f"dependency trial={trial} pairs={pairs}", g, "w4n16", expected)
    # Streams longer than the window. Explicitly scan the live entries
    # every cycle. Retire a completed prefix, admit up to width, then issue.
    for trial in range(50):
        pairs = [(rng.randrange(1, 12), rng.randrange(0, 12)) for _ in range(160)]
        g = run("wrap", [addi(rd, rs1) for rd, rs1 in pairs])
        prod = {}
        deps = []
        for i, (rd, a) in enumerate(pairs):
            deps.append(prod.get(a))
            prod[rd] = i
        for width in (2, 4):
            for size in (16, 32, 64):
                front = tail = t = 0
                done = {}
                while True:
                    for _ in range(width):
                        if front not in done or done[front] > t:
                            break
                        front += 1
                    if front == len(deps):
                        break
                    tail = min(tail + width, len(deps), front + size)
                    grant = 0
                    for i in range(front, tail):
                        if i in done or (
                            deps[i] != None and done.get(deps[i], t + 1) > t
                        ):
                            continue
                        done[i] = t + 1
                        grant += 1
                        if grant == width:
                            break
                    t += 1
                    assert t <= len(deps)
                check("wrap", g, f"w{width}n{size}", t)
    print("PASS: 300 further comparisons across multiple window refills")
    print(
        "PASS: 5 directed groups, 32 independent and 100 dependency cycle scoreboards"
    )


if __name__ == "__main__":
    main()
