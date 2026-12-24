"""Run the fixed RV32I schedules on the Chapter 19 D7 probe and check every output."""

import csv, hashlib, struct, subprocess as sp, os, re, json
from pathlib import Path

P = lambda x: Path(os.environ[x])
I = P("WORK")
D = I / "dsp"
D.mkdir(exist_ok=False)
if not __debug__:
    raise RuntimeError("Assertions required")
BASE = 0x80000000


def run(name, image, expected, host):
    p = D / name
    src = str(image)
    cmd = [
        str(I / "bin/probe"),
        "--bin",
        src,
        "--tohost",
        str(host),
        "--max-cycles",
        "500000",
        "--log",
        str(p) + ".log",
        "--trace",
        str(p) + ".trace",
        "--execution",
        str(p) + ".exec",
    ]
    if not (D / (name + ".raw")).exists():
        with open(str(p) + ".raw", "wb") as f:
            sp.run(
                cmd,
                stdout=f,
                env={**os.environ, "D7_CALL_COUNTS": "1", "PROBE": str(p) + ".probe"},
                check=True,
            )
    records = int(
        sp.check_output(
            [str(I / "bin/check"), src, str(p) + ".raw", str(host), str(expected)]
        )
    )
    if name == "archive":
        assert (D / "archive.raw").read_bytes() == (
            I / "o1/rv32i_bench/retire.raw"
        ).read_bytes()
    data = [
        (int(c), int(pc, 16) - BASE, int(w, 16), int(rd, 16), int(v, 16))
        for c, slot, pc, w, rd, v in [
            l.split() for l in open(str(p) + ".trace").readlines()[1:]
        ]
    ]
    ex = [l.split() for l in open(str(p) + ".exec").readlines()[1:]]
    assert records == len(data) == (D / (name + ".raw")).stat().st_size // 28 and data[
        -1
    ][0] == len(ex)
    for d, raw in zip(
        data, struct.iter_unpack("<7I", (D / (name + ".raw")).read_bytes())
    ):
        assert d[1:] == (raw[0] - BASE, *raw[1:4])
    (D / (name + ".cmd")).write_text(json.dumps(cmd))
    return data, ex


def describe(key, data, ex, first=None, end=None):
    a = next(i for i, r in enumerate(data) if r[1] == first) if first != None else 0
    b = next(i for i, r in enumerate(data) if r[1] == end) if end != None else len(data)
    rows = data[a:b]
    # Attribute a cycle to all retirements in that cycle for whole-group splits; flag ties at edges
    lo = data[a - 1][0] if a else 0
    hi = rows[-1][0]
    tie = int(bool(a and rows[0][0] == lo)) + int(
        bool(b < len(data) and data[b][0] == hi)
    )
    if tie and rows[0][0] == lo:
        lo -= 1  # include the shared first edge
    stats = ex[lo:hi]
    width = [bin(int(r[3])).count("1") for r in stats]
    d = dict(
        case=key,
        start_exclusive=lo,
        last=hi,
        tied_edges=tie,
        retired=b - a,
        cycles=hi - lo,
        ipc=round((b - a) / (hi - lo), 6),
        issued=sum(width),
        issue4=width.count(4),
        issue0=width.count(0),
        retire0=sum(r[-1] == "-" for r in stats),
        ld=sum((r[2] & 127) == 3 for r in rows),
        st=sum((r[2] & 127) == 35 for r in rows),
        control=sum((r[2] & 127) in (99, 103, 111) for r in rows),
        redirects=sum(int(r[-2]) for r in stats),
        SWmult=sum(0x140 <= r[1] <= 0x160 for r in rows)
        if key.startswith("short")
        else 0,
    )
    print(key, *list(d.values())[3:])
    out.append(d)


out = []
data, ex = run("archive", I / "o1/rv32i_bench/code.bin", 1809, BASE + 4096)
describe("short-all", data, ex)
describe("short-fir", data, ex, 0x58, 0x90)
describe("short-dot", data, ex, 0xFC, 0x134)
assert [r[4] for r in data if r[1] == 0x80] == [
    sum(
        2 * (5 * i + 3)
        - (5 * (i - 1) + 3)
        + 3 * (5 * (i - 2) + 3)
        - 2 * (5 * (i - 3) + 3)
        for i in range(3, k + 1)
    )
    for k in range(3, 16)
]
assert [r[4] for r in data if r[1] == 0x124] == [
    1313 + sum((4 * j + i + 1) * (i + 2) for j in range(k + 1) for i in range(4))
    for k in range(4)
]


def gen(mode, N=1024):
    # Four taps 2,-1,3,-2. Eight output accumulators; keep 11 input values and 8 scratch regs.
    # Identical initial array; register form knows its period 11. Memory schedules read the actual addresses.
    pattern = [3, 8, 13, 18, 23, 28, 33, 38, 43, 48, 53]
    x = (pattern * ((N + 13) // 11))[: N + 3]
    y = [2 * x[i + 3] - x[i + 2] + 3 * x[i + 1] - 2 * x[i] for i in range(N)]
    words = []

    def R(d, a, b, sub=False):
        words.append(51 | (d << 7) | (a << 15) | (b << 20) | (int(sub) << 30))

    def A(d, a, k, op=19):
        words.append(op | (d << 7) | (a << 15) | ((k & 4095) << 20))

    def S(v, a, k):
        words.append(
            35 | (2 << 12) | ((k & 31) << 7) | (a << 15) | (v << 20) | ((k >> 5) << 25)
        )

    words.append(0x800200B7)
    words.append(0x80030137)  # x1 input, x2 output
    for i, v in enumerate(pattern):
        A(3 + i, 0, v)
    A(0, 0, 0)
    A(0, 0, 0)
    A(0, 0, 0)
    start = len(words) * 4
    results = {}
    for j in range(0, N, 8):

        def X(i):
            return 3 + ((j + i) % 11)

        if mode != "alu":
            for i in range(11):
                A(X(i), 1, i * 4, 3 | (2 << 12))
            A(1, 1, 32)
        for i in range(8):
            R(14 + i, X(i + 3), X(i + 3))
        for i in range(8):
            R(22 + i, X(i + 1), X(i + 1))
        for i in range(8):
            R(14 + i, 14 + i, X(i + 2), True)
        for i in range(8):
            R(22 + i, 22 + i, X(i + 1))
        for i in range(8):
            R(14 + i, 14 + i, 22 + i)
        for i in range(8):
            R(22 + i, X(i), X(i))
        for i in range(8):
            results[4 * len(words)] = y[j + i] & 0xFFFFFFFF
            R(14 + i, 14 + i, 22 + i, True)
        if mode == "store":
            for i in range(8):
                S(14 + i, 2, 4 * i)
            A(2, 2, 32)
    end = 4 * len(words)
    words.append(0x800400B7)
    S(21, 1, 0)
    words.append(0x6F)
    assert len(words) * 4 < 0x20000
    name = "fir-" + mode
    image = D / (name + ".bin")
    blob = struct.pack("<%dI" % len(words), *words).ljust(0x20000, b"\0") + struct.pack(
        "<%dI" % len(x), *x
    )
    if image.exists():
        assert image.read_bytes() == blob
    else:
        image.write_bytes(blob)
    data, ex = run(name, image, y[-1] & 0xFFFFFFFF, BASE + 0x40000)
    got = {pc: v for c, pc, w, rd, v in data if pc in results}
    assert got == results and len(got) == N
    if mode == "store":
        st = [
            (a, w)
            for _, _, _, _, a, m, w in struct.iter_unpack(
                "<7I", (D / (name + ".raw")).read_bytes()
            )
            if m == 15 and a != BASE + 0x40000
        ]
        assert st == [(BASE + 0x30000 + 4 * i, t & 0xFFFFFFFF) for i, t in enumerate(y)]
    describe(name, data, ex, start, end)
    (D / (name + ".json")).write_text(
        json.dumps(
            dict(
                start=start,
                end=end,
                outputs=N,
                input_period=11,
                sum=sum(y),
                tohost=y[-1],
                sha256=hashlib.sha256(blob).hexdigest(),
            )
        )
    )


for m in ["alu", "load", "store"]:
    gen(m)
with (D / "fir.csv").open("w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(out[0]), lineterminator="\n")
    w.writeheader()
    w.writerows(out)

assert (D / "fir.csv").read_text() == Path(__file__).with_name("fir.csv").read_text()
