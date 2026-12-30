"""Check the original and repeated capture groups without assuming the names are invariant."""
from collections import defaultdict
from decimal import Decimal as D
from hashlib import sha256

import replay_clocks as clocks


TABLES = ("blocks", "calls", "indexed", "names", "products", "products/flow",
          "repair", "retirement", "targets", "throughput")
LOCAL = {"1": "mul4a", "2": "mul4b", "3": "mul4"}
SELECT = set(LOCAL.values()) | {"mulflow", "flow64", "muladd", "pair64"}


def require(ok, label):
    if not ok:
        raise ValueError(label)


def budget(row):
    period = D(row["period_ps"])
    total = sum(D(row[k]) for k in ("cq_ps", "comb_ps", "setup_ps"))
    require(period > 0 and abs(period - total) < D(".01"), "Register path accounting")
    require(D(row["buffer_ps"]) <= D(row["comb_ps"]) and
            int(row["buffers"]) <= int(row["levels"]), "Buffer accounting")
    return period


def group_by_core(tables, original):
    groups = defaultdict(dict)
    overlaps = 0
    for table in tables:
        for record in table:
            row = record.copy()
            key = row.pop(next(iter(row)))
            core = LOCAL.get(key, key)
            group = groups[core]
            name = row["group"]
            if name in group:
                require(original and group[name] == row, f"{core} repeated group {name}")
                overlaps += 1
            require(int(row["registers"]) > 0, f"{core} register count")
            budget(row)
            group[name] = row
    require((len(groups), sum(map(len, groups.values())), overlaps) ==
            ((35, 1509, 214) if original else (35, 1505, 0)), "Capture group coverage")
    return groups


def verify(groups, pairs, run):
    for name, group in groups.items():
        measurements = pairs[name]
        require(sum(int(row["registers"]) for row in group.values()) ==
                int(measurements[run + "_flops"]), f"{name} state coverage")
        require(max(map(budget, group.values())) == measurements[run + "_r2r_ps"],
                f"{name} maximum")


def collect(base, read):
    path = base / "replay"
    for filename, digest in [
        ("new_stages.csv", "c1998d9eebd8fabaa311fc4141434be68eb67f28709b73f81b98218948e7314f"),
        ("new_select.csv", "afe5f3256f6769aa8efddb33bde72b7a0b8f9e737f8e616139262ba96fce4352"),
    ]:
        require(sha256((path / filename).read_bytes()).hexdigest() == digest, filename)
    pairs = clocks.assemble(base, read)
    first = group_by_core([read(base / t / "stages.csv") for t in TABLES], True)
    repeat = group_by_core([read(path / "cadence/stages.csv"), read(path / "new_stages.csv")], False)
    require(first.keys() == repeat.keys(), "Changed core cohort")
    verify(first, pairs, "first")
    verify(repeat, pairs, "repeat")
    records = read(path / "new_select.csv")
    select = {v["design"]: v for v in records}
    require(len(records) == len(select) and select.keys() == SELECT, "Selection coverage")
    for k, v in select.items():
        require(budget(v) <= budget(repeat[k]["results"]), f"{k} result group")
        unit = "lowOrHigh_unit" if k in ("muladd", "pair64") else "value_data_unit"
        require(v["launch"].startswith(unit) and v["capture"].startswith("results"),
                f"{k} product path")
    return first, repeat, select, pairs


def peak(rows):
    return max(rows, key=lambda k: budget(rows[k]))


def render(base, read, csv_text):
    first, repeat, select, pairs = collect(base, read)
    all_rows = []
    for k in sorted(first):
        a, b = first[k], repeat[k]
        all_rows.append(dict(core=k, first_groups=len(a), repeat_groups=len(b),
                             first_worst=peak(a), repeat_worst=peak(b),
                             first_ps=budget(a[peak(a)]), repeat_ps=budget(b[peak(b)])))
    program = {x["trial"]: x for x in read(base / "products/pilots.csv")
               if x["opt"] == "o1" and x["name"] == "fir"}
    require(set(program) == set(LOCAL) and
            {(r["cycles"], r["retired"]) for r in program.values()} == {("63286", "32575")},
            "Matched FIR programs")
    lines = [r"\newcommand{\RepeatProductCuts}{%"]
    for letter, (trial, k) in zip("ABC", LOCAL.items(), strict=True):
        stages = repeat[k]
        m3 = ("chunks", "carry", "high") if k == "mul4" else ("last", "high")
        m1, m2 = [budget(stages["products-" + i]) for i in ("first", "middle")]
        periods = [m1, m2, max(budget(stages["products-" + i]) for i in m3),
                   budget(select[k]), pairs[k]["repeat_r2r_ps"], pairs[k]["repeat_all_ps"]]
        time = D(program[trial]["cycles"]) * periods[4] / 10**6
        lines.append(letter + " & " + " & ".join(f"{p:,.2f}" for p in periods)
                     + f" & {time:.3f}" + r"\\")
    lines.append("}")
    return {"capture_summary.csv": csv_text(all_rows),
            "product_cuts.tex": "\n".join(lines) + "\n"}
