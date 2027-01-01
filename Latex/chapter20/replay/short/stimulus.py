"""Deterministic short-pipe ports. Vectors in clock-major order within each stream."""

from pathlib import Path
import random, sys

R = random.Random(0x1E7)


def pack(w):
    def arg(bits):
        if R.randrange(10):
            return R.getrandbits(bits)
        return R.choice((0, 1, 1 << (bits - 1), (1 << bits) - 1, (1 << (bits - 1)) - 1))

    return sum(arg(w) << i for i in range(0, 128, w))


seq = [(w, k) for w in (16, 32, 64) for k in range(16)]


def sample(t, s, prev):
    w, k = seq[(s * 7 + t * 11) % len(seq)]
    tag = (s * 13 + t * 71) & 511
    frm = R.randrange(5)
    iv = k >= 7
    vl = R.randint(0, 128 // w)
    start = R.randint(0, vl)
    if iv:
        fn = (0, 2, 36, 44, 0, 2, 9, 10, 11)[k - 7]
        subtype = int(k < 11)
        op = (
            (fn << 26)
            | (1 << 25)
            | (3 << 20)
            | (2 << 15)
            | (subtype << 12)
            | (1 << 7)
            | 87
        )
        lane = 1 if k == 9 else 2 if k == 10 else 0
    else:
        sel = {32: 0, 64: 1, 16: 2}[w]
        op = (
            (3 << 20)
            | (2 << 15)
            | (1 << 7)
            | (sel << 25)
            | ((frm if s & 1 else 7) << 12)
        )
        op |= (k << 27) | 83 if k < 3 else ((4 << 27) | (67 + (k - 3) * 4))
        lane = 0 if k < 2 else 1 if k == 2 else 2
    a, b, c = [pack(w) for _ in range(3)]
    if not iv and w != 64:
        a, b, c = [x | (((1 << 64) - (1 << w)) if s % 11 else 0) for x in (a, b, c)]
    active = t >= 3 and t < 28 and t != 15 and R.randrange(9) > 0
    reset = t in (0, 1, 15)
    add = prev[t - 2] if t >= 2 else 0
    prev.append(c)
    words = [int(reset), int(active)]
    for x in (a, b, c):
        words.extend((x >> (32 * i)) & 0xFFFFFFFF for i in range(4))
    words.extend([op, tag, int(w == 64), int(w == 16), vl, start, frm])
    words.extend((add >> (32 * i)) & 0xFFFFFFFF for i in range(4))
    return " ".join(format(v, "x") for v in words), lane, tag, active, reset


def main(root):
    with (root / "ports.txt").open("x") as f, (root / "valid.txt").open("x") as exp:
        for s in range(512):
            prev = []
            q = {}
            for t in range(32):
                line, lane, tag, active, reset = sample(t, s, prev)
                print(line, file=f)
                if reset:
                    q.clear()
                if active:
                    q[t + lane + 1, lane] = tag
                print(*(q.get((t, k), -1) for k in range(3)), file=exp)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
