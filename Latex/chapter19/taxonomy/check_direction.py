"""Small execution traces for the direction replay. Run with the compiled d7 path."""
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

BASE = 0x80000000
NOP = 0x13


def branch(displacement, ne=False, rs1=0):
    b = displacement & 0x1fff
    return (0x63 | (int(ne) << 12) | (rs1 << 15) | ((b >> 12) << 31) |
            (((b >> 11) & 1) << 7) | (((b >> 5) & 63) << 25) | (((b >> 1) & 15) << 8))


def simulate(sim, words, path):
    with tempfile.TemporaryDirectory() as temp:
        binary, trace = (Path(temp) / name for name in ("code.bin", "retire.raw"))
        binary.write_bytes(b"".join(struct.pack("<I", words.get(i, NOP))
                                    for i in range(0, max(words)+4, 4)))
        trace.write_bytes(b"".join(struct.pack("<7I", BASE+pc, words.get(pc, NOP),
                                                rd, val, 0, 0, 0) for pc, rd, val in path))
        modes = ["stock", "bim256", "xor64", "backward", "perfectB"]
        rows = subprocess.check_output([sim, binary, trace, *modes], text=True)
        results = {}
        for mode, line in zip(modes, rows.splitlines(), strict=True):
            name, *counters = line.split()
            stats = dict(field.split("=") for field in counters)
            if name != mode or int(stats["retired"]) != len(path):
                raise AssertionError(line)
            results[mode] = int(stats["misses0"])
        return results


def main(sim):
    # Forward jump, forward fall-through and backward counted loop.
    words = {0: 0x00600093, 4: 0xfff08093, 8: branch(-4, True, 1),
             12: branch(8, True), 16: branch(8), 24: NOP}
    path = [(0, 1, 6)] + [r for i in reversed(range(6)) for r in ((4, 1, i), (8, 0, 0))]
    a = simulate(sim, words, path + [(pc, 0, 0) for pc in (12, 16, 24)])
    if a["backward"] != 2 or a["perfectB"]:
        raise AssertionError(a)
    # Offsets 0 and 256 alias in 64 counters. After the first repair,
    # offsets 256, 260 sample the same history (1) and use indices 1, 0.
    # At 260 update the saved index, even though 256 has now retired.
    # Otherwise the next N at 544 inherits a wrongly trained counter 3.
    words = {0: branch(256), 256: branch(8, True), 260: branch(8),
             268: branch(276), 544: branch(8, True), 548: NOP}
    b = simulate(sim, words, [(pc, 0, 0) for pc in words])
    print("loop", a, "alias", b)
    if b != dict(stock=4, bim256=3, xor64=2, backward=3, perfectB=0):
        raise AssertionError(b)


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve())
