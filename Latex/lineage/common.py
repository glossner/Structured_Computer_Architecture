"""Build the cross-chapter CoreMark index and the ten-wide closing rows."""
import argparse
from collections import defaultdict

from milestones import ROOT, observations, require, source


# Each row refers to an observation, never to a subtraction across panels.
# Letters designate launcher/interval cohorts, not a sequence of improvements.
PANELS = (
    ("RV32 short", "RV32I, software multiply, whole run",
     "fe nofwd pipe issue4 drain stream tag"),
    ("RV32 GU", "RV32I + Zmmul, GU100 P",
     "mulflow pivot64 span64 braid64 knot64"),
    ("RV64 short", "RV64GC, whole run", "hart wide paired"),
    ("RV64 GU", "RV64GC, GU100 P, standalone",
     "paired crest4 crest8 terrace8"),
    ("RV64 shared", "RV64GC, GU100 P, shared launcher",
     "crest-twin-meter confluence grove1 reach10 weave10 tide10 cairn10/first cairn10/miss"),
)
LABELS = {
    "fe": "Fetch/execute (FE)", "pipe": "Forwarding (Pipe)",
    "drain": "DeepNyte D7", "crest-twin-meter": "Twin, static",
    "confluence": "Confluence, cached", "tide10": "Tide10, early read",
    "cairn10/first": "Cairn10 First", "cairn10/miss": "Cairn10 Miss",
}
SEEDS = {"gzu": ("P", 34359338, "e9f5/e714/1fd7/8e3a/988c"),
         "gzu-validation": ("V", 34352963, "18f2/e3c1/0747/8d84/844d")}
MODES = (("harbor10", "-1"), ("cairn10", "0"), ("cairn10", "1"))


def elapsed(harts, pair):
    """Count the union span, including both endpoint clocks and any gap."""
    require(len(harts) == 2 and {r["hart"] for r in harts} == {"0", "1"}, "hart pair")
    for r in harts:
        for key in ("source", "image", "preset", "prefer", "linked", "gu", "crc"):
            require(r[key] == pair[key], "pair identity " + key)
        require(int(r["last"]) - int(r["first"]) + 1 == int(r["clocks"]), "hart span")
        require(int(r["timed"]) == SEEDS[pair["image"]][1], "hart retirements")
    span = max(int(r["last"]) for r in harts) - min(int(r["first"]) for r in harts) + 1
    require(span == int(pair["makespan"]), "pair span")
    return span


def closing():
    """Match the two final seed sets, across three policies at each hart count."""
    solo, pairs, harts = (source(20, f) for f in ("intervals/solo", "pooled/pairs", "pooled/harts"))
    require((len(solo), len(pairs), len(harts)) == (6, 6, 12), "incomplete final matrix")
    result = {}
    for n, records in ((1, solo), (2, pairs)):
        for seed, (letter, count, crc) in SEEDS.items():
            group = [r for r in records if r["image"] == seed]
            ordered = {(r["preset"], r["prefer"]): r for r in group}
            require(set(ordered) == set(MODES) and len(group) == 3, "training policies")
            require(len({(r["linked"], r["gu"]) for r in group}) == 1, "different binaries")
            times = []
            for key in MODES:
                r = ordered[key]
                require(r["crc"] == crc, "unexpected checksum set")
                if n == 1:
                    require(int(r["timed"]) == count, "solo retirements")
                    clocks = int(r["last"]) - int(r["first"]) + 1
                    require(clocks == int(r["clocks"]), "solo span")
                else:
                    require(int(r["work"]) == 2 * count, "pair retirements")
                    require(r["gu"] == result[1, letter]["gu"], "changed guest")
                    require(r["linked"] != result[1, letter]["linked"], "same launcher")
                    clocks = elapsed([h for h in harts if h["image"] == seed
                                      and (h["preset"], h["prefer"]) == key], r)
                times.append(clocks)
            require(times[0] == times[1], "Harbor and First differ")
            result[n, letter] = dict(work=n * count, linked=r["linked"], gu=r["gu"],
                                     first=times[1], miss=times[2])
    return result


def panels(last):
    data = observations()
    groups = defaultdict(list)
    for letter, (mode, title, keys) in zip("ABCDE", PANELS):
        for key in keys.split():
            r = data[mode, key]
            groups[letter, title].append((LABELS.get(key, r["name"]), r["elf_sha256"],
                                          r["retired"], r["clocks"], r["repeat_r2r_ps"],
                                          r["repeat_all_ps"]))
        if letter == "C":
            # The short whole-program image also occurs in the later guest comparison.
            guests = [r for r in source(20, "guests/whole") if r["program"] == "coremark"]
            require(sorted(r["prefer"] for r in guests) == ["0", "1"], "guest controls")
            require(len({r["reference"] for r in guests}) == 1, "guest reference")
            for r in sorted(guests, key=lambda g: g["prefer"]):
                label = "Cairn10 " + ("First" if r["prefer"] == "0" else "Miss")
                groups[letter, title].append((label, r["image"], int(r["retired"]),
                                              int(r["cycles"]), "", ""))
    pair = last[2, "P"]
    require(last[1, "P"]["linked"] == data["RV64 shared", "cairn10/miss"]["elf_sha256"]
            and pair["gu"] == data["RV64 GU", "paired"]["elf_sha256"], "P image")
    shared = groups["F", "RV64GC, GU100 P twice, paired span"]
    earlier = source(20, "confluence/groups")
    for mode, label in (("static", "Twin, static"), ("cached", "Confluence, cached")):
        matches = [r for r in earlier if (r["mode"], r["case"], r["harts"]) == (mode, "gzu", "2")]
        require(len(matches) == 1, "paired control")
        r = matches[0]
        shared.append((label, r["image"], int(r["timed"]), int(r["makespan"]), "", ""))
    for policy in ("first", "miss"):
        shared.append(("Cairn10 " + policy.title(), pair["linked"], pair["work"],
                       pair[policy], "", ""))
    return groups


def summary(groups):
    lines = []
    seen = set()
    for (letter, title), rows in groups.items():
        ids = {(h, n) for _, h, n, *_ in rows}
        require(len(ids) == 1, "mixed image or interval in " + letter)
        image, retired = ids.pop()
        require(image not in seen, "repeated launcher")
        seen.add(image)
        lines += [r"\midrule", r"\multicolumn{6}{@{}l}{\textbf{" + letter + ". " + title +
                  r"}\quad " + f"{retired:,}" + r" retired\quad\texttt{" + image[:8] + r"}} \\"]
        for name, _, n, cycles, ps, all_ps in rows:
            require(bool(ps) == bool(all_ps), "partial timing")
            periods = (f"{float(ps):,.1f} & {float(all_ps):,.1f} & {cycles*float(ps)/1e9:.3f}"
                       if ps else "--- & --- & ---")
            lines.append(f"{name} & {cycles:,} & {n/cycles:.4f} & {periods} " + r"\\")
    return "\n".join(lines) + "\n"


def render():
    last = closing()
    rows = []
    for (harts, letter), r in last.items():
        n, a, b = r["work"], r["first"], r["miss"]
        rows.append(f"{harts} & {letter} & {a:,} & {n/a:.4f} & {b:,} & {n/b:.4f} " + r"\\")
    return {"chapter20/final/rows.tex": "\n".join(rows) + "\n",
            "chapter21/coremark.tex": summary(panels(last))}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    check = parser.parse_args().check
    for filename, contents in render().items():
        path = ROOT / filename
        if check:
            require(path.read_text(encoding="utf-8") == contents, "stale " + filename)
        else:
            path.write_text(contents, encoding="utf-8")
