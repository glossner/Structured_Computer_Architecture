"""Compare independent reset-separated sequences at the valid output of each pipe."""

from pathlib import Path
from collections import Counter
from hashlib import sha256
import sys
import json
import re

if not __debug__:
    raise RuntimeError("Assertions must be enabled")
R = Path(sys.argv[1])
N = 512
W = (1 << N) - 1
T = 32


def merge(p):
    return sum(v << (32 * i) for i, v in enumerate(p))


def input_row(x):
    assert len(x) == 25
    return dict(
        clock=0,
        reset=x[0],
        io_op_valid=x[1],
        io_op_bits_a=merge(x[2:6]),
        io_op_bits_b=merge(x[6:10]),
        io_op_bits_c=merge(x[10:14]),
        io_op_bits_inst=x[14],
        io_op_bits_tag=x[15],
        io_op_bits_shape_wide=x[16],
        io_op_bits_shape_half=x[17],
        io_op_bits_shape_vl=x[18],
        io_op_bits_shape_start=x[19],
        io_op_bits_frm=x[20],
        io_addend=merge(x[21:25]),
    )


def ref_row(x):
    r = {}
    assert len(x) == 21
    for k in range(3):
        s = k * 7
        for tag, v in [
            ("valid", x[s]),
            ("bits_tag", x[s + 1]),
            ("bits_flags", x[s + 2]),
            ("bits_data", merge(x[s + 3 : s + 7])),
        ]:
            r[f"io_out_{k}_" + tag] = v
    return r


def read(tag, fn):
    rows = [
        fn(list(map(lambda x: int(x, 16), line.split())))
        for line in (R / "rtl" / (tag + ".txt")).read_text().splitlines()
    ]
    assert len(rows) == N * T
    return [rows[t::T] for t in range(T)]


stim = read("ports", input_row)
ref = read("reference", ref_row)


def bitpack(cycle, name, ix):
    return sum(((v[name] >> ix) & 1) << i for i, v in enumerate(cycle))


def run(mode):
    d = R / mode
    with (d / "c.aag").open() as f:
        head = f.readline().split()
        assert head[0] == "aag"
        nvars, i, l, o, g = map(int, head[1:])
        assert (i, o, l) == (
            569,
            429,
            5775 if mode == "first" else 5587,
        ) and nvars == i + l + g
        inputs = [int(next(f)) for _ in range(i)]
        latches = [list(map(int, next(f).split())) for _ in range(l)]
        outputs = [int(next(f)) for _ in range(o)]
        cells = [tuple(map(int, next(f).split())) for _ in range(g)]
        sym = {}
        for line in f:
            if line.strip() == "c":
                break
            if not line.startswith(("i", "o")):
                continue
            m = re.fullmatch(r"([io])(\d+) (\w+)(?:\[(\d+)\])?", line.strip())
            assert m, line
            sym[(m[1], int(m[2]))] = (m[3], int(m[4] or 0))
    assert all(
        k == 2 * (i + l + z + 1) and a < k and b < k
        for z, (k, a, b) in enumerate(cells)
    )
    assert all(a == v for a, _, v in latches)

    def ports(kind):
        v = [
            (int(j), n, int(bit))
            for k, j, bit, n in (
                s.split(maxsplit=3) for s in (d / "ports.txt").read_text().splitlines()
            )
            if k == kind
        ]
        listed = v
        v = [(j, *sym[kind[0], j]) for j in range(i if kind == "input" else o)]
        if kind == "input":
            assert v == listed
        else:
            # write_aiger -map omits constants. The full symbol table still names them.
            assert set(listed) < set(v) and len(v) - len(listed) == 3
            assert {(n, b, outputs[j]) for j, n, b in set(v) - set(listed)} == {
                (f"io_out_{k}_bits_flags", 3, 0) for k in range(3)
            }
        assert len(set((n, b) for _, n, b in v)) == len(v)
        return v

    pins = ports("input")
    pouts = ports("output")
    assert {n for _, n, _ in pins} == set(stim[0][0])
    assert {n for _, n, _ in pouts} == set(ref[0][0])
    counter = Counter()
    v = [0] * ((nvars + 1) * 2)
    v[1] = W
    for j, _, _ in latches:
        v[j + 1] = W
    for t in range(T + 1):
        for pos, n, b in pins:
            value = bitpack(stim[t % T], n, b)
            u = inputs[pos]
            v[u] = value
            v[u ^ 1] = W ^ value
        for k, a, b in cells:
            value = v[a] & v[b]
            v[k] = value
            v[k + 1] = W ^ value
        if t:
            r = ref[t - 1]
            for pos, n, b in pouts:
                live = (
                    bitpack(r, n[:8] + "_valid", 0) if not n.endswith("_valid") else W
                )
                er = (v[outputs[pos]] ^ bitpack(r, n, b)) & live
                if er:
                    raise ValueError(
                        (mode, t - 1, n, b, er.bit_count(), (er & -er).bit_length() - 1)
                    )
                if n.endswith("_valid"):
                    counter[n] += v[outputs[pos]].bit_count()
        nxt = [v[a] for _, a, _ in latches]
        for (j, _, _), value in zip(latches, nxt, strict=True):
            v[j] = value
            v[j + 1] = W ^ value
    assert list(sorted(counter.values())) == [1254, 2983, 5885]
    print(mode, "PASS", counter, flush=True)
    return dict(
        steps=T,
        streams=N,
        latches=l,
        observed=counter,
        sha256=sha256((d / "c.aag").read_bytes()).hexdigest(),
    )


if __name__ == "__main__":
    witness = json.loads(Path(__file__).with_name("witness.json").read_bytes())
    for key, name in (
        ("stimulus", "ports"),
        ("responses", "reference"),
        ("valid", "valid"),
    ):
        assert (
            sha256((R / "rtl" / (name + ".txt")).read_bytes()).hexdigest()
            == witness[key]
        )
    with (R / "rtl/valid.txt").open() as f:
        for ix, (expected, r) in enumerate(
            zip(f, (R / "rtl/reference.txt").read_text().splitlines(), strict=True)
        ):
            w = [int(x, 16) for x in r.split()]
            for k, t in enumerate(map(int, expected.split())):
                assert bool(w[7 * k]) == (t >= 0) and (t < 0 or w[7 * k + 1] == t), (
                    ix,
                    k,
                    t,
                    w,
                )
        assert ix == 16383
    result = {s: run(s) for s in ["first", "fresh"]}
    assert result == witness["short"]
    with (R / "joined.json").open("x") as f:
        json.dump(result, f, indent=2)
