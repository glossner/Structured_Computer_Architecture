"""Extract executable words and basic-block leaders from an RV32I (optionally Zmmul) ELF or a code-only image."""

import struct, sys
from elftools.elf.elffile import ELFFile


def sx(x, n):
    return x - (1 << n) if x >> (n - 1) else x


def extract(path, out, *, zmmul=False):
    leaders = {0x80000000}
    code = {}
    with open(path, "rb") as f:
        if path.endswith(".elf"):
            e = ELFFile(f)
            for sec in e.iter_sections():
                if sec["sh_flags"] & 4:
                    base = sec["sh_addr"]
                    leaders.add(base)
                    for i, (word,) in enumerate(struct.iter_unpack("<I", sec.data())):
                        code[base + 4 * i] = word
                if sec.name == ".symtab":
                    leaders.update(
                        s["st_value"]
                        for s in sec.iter_symbols()
                        if s["st_info"]["type"] == "STT_FUNC"
                    )
        else:
            code = {
                0x80000000 + 4 * i: w
                for i, (w,) in enumerate(struct.iter_unpack("<I", f.read()))
            }
    for pc, w in code.items():
        op = w & 127
        f3 = w >> 12 & 7
        f7 = w >> 25
        valid = (
            op in (55, 23, 111)
            or op == 103
            and f3 == 0
            or op == 99
            and f3 not in (2, 3)
            or op == 3
            and f3 in (0, 1, 2, 4, 5)
            or op == 35
            and f3 <= 2
            or op == 19
            and (f3 not in (1, 5) or not f7 or f3 == 5 and f7 == 32)
            or op == 51
            and (not f7 or f3 in (0, 5) and f7 == 32 or zmmul and f7 == 1 and f3 < 4)
        )
        if not valid:
            raise ValueError((path, hex(pc), hex(w)))
        if op in (99, 103, 111):
            leaders.add(pc + 4)
        if op == 99:
            leaders.add(
                pc
                + sx(
                    (w >> 31 << 12)
                    | ((w >> 7 & 1) << 11)
                    | ((w >> 25 & 63) << 5)
                    | ((w >> 8 & 15) << 1),
                    13,
                )
            )
        if op == 111:
            leaders.add(
                pc
                + sx(
                    (w >> 31 << 20)
                    | ((w >> 12 & 255) << 12)
                    | ((w >> 20 & 1) << 11)
                    | ((w >> 21 & 1023) << 1),
                    21,
                )
            )
    with open(out, "wb") as f:
        for pc, w in sorted(code.items()):
            f.write(struct.pack("<III", pc, w, int(pc in leaders)))


if __name__ == "__main__":
    extract(*sys.argv[1:])
