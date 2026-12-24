"""Recompute the compiler study from integer counts. No simulator required."""

import csv
import io
from pathlib import Path
import statistics
import sys

HERE = Path(__file__).resolve().parent
PERIOD_PS = 656.5394
GM = statistics.geometric_mean
DSP = "rv32i_bench"
BUILDS = ("o1", "o3", "runtime")

MODELS = (
    "trueCP",
    "orderedCP",
    "w2n16",
    "w2n32",
    "w2n64",
    "w4n16",
    "w4n32",
    "w4n64",
    "onePort",
    "serialMem",
    "latFour",
    "headModel",
)


def write(name, text):
    path = HERE / name
    if "--check" in sys.argv:
        if path.read_text() != text:
            raise ValueError(f"regenerate {name}")
    else:
        path.write_text(text)


def save(name, rows):
    out = io.StringIO()
    writer = csv.DictWriter(out, rows[0].keys(), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    write(name, out.getvalue())


def load(name):
    with (HERE / name).open() as f:
        return [
            {
                k: (
                    int(v)
                    if k not in ("program", "build", "image_sha256", "trace_sha256")
                    else v
                )
                for k, v in r.items()
            }
            for r in csv.DictReader(f)
        ]


def check(r):
    def bins(key, n, weighted=False):
        return sum((i if weighted else 1) * r[key + str(i)] for i in range(n))

    n, c = r["retired"], r["cycles"]
    assert c == bins("group", 5) == bins("issue", 5) == bins("front", 5)
    assert c == bins("ready", 5) + r["redirects"]
    assert (
        r["issued"]
        == bins("issue", 5, True)
        == bins("ready", 5, True) - r["blockedBank"]
    )
    assert r["group0"] == bins("idle", 6)
    assert r["idle0"] == r["recoveryBubbles"] == 13 * r["redirects"]
    assert r["br0"] + r["br1"] == r["redirects"]
    assert bins("headWait", 4) == sum(r["idle" + str(i)] for i in (3, 4, 5))
    assert n == bins("group", 5, True) == bins("types", 4) == r["dwords"]
    assert r["code_B"] == 4 * r["swords"]
    assert r["trueCP"] <= r["orderedCP"] <= r["w4n64"]
    for tag in ("s", "d"):
        words = r[tag + "words"]
        assert words == sum(
            r[tag + k] for k in ("alu", "upper", "br", "jal", "jalr", "loads", "stores")
        )
        assert r[tag + "blocks"] == bins(tag + "bb", 6)
        for policy in ("strict", "ren"):
            for width in (2, 4):
                assert words == sum(
                    i * r[f"{tag}{policy}{width}g{i}"] for i in range(1, width + 1)
                )
    for width in (2, 4):
        for entries in (16, 32, 64):
            assert n <= width * r[f"w{width}n{entries}"]


def totals(rows):
    return {k: sum(x[k] for x in rows) for k in rows[0] if isinstance(rows[0][k], int)}


def metrics(r):
    n, c = r["retired"], r["cycles"]
    out = dict(
        code_B=r["code_B"],
        bin_B=r["bin_B"],
        retired=n,
        cycles=c,
        ipc=n / c,
        time_ms=c * PERIOD_PS / 1e9,
        grants_per_cycle=r["issued"] / c,
        retire_given_active=n / (c - r["group0"]),
        slot_utilization=n / (4 * c),
        dispatch_per_cycle=r["dispatch"] / c,
        dispatch_per_row=r["dispatch"] / r["rows"],
        redirects_per_ki=1000 * r["redirects"] / n,
        grants_minus_retired=r["issued"] - n,
        issue_empty=r["issue0"] / c,
        no_pending=r["pending0"] / c,
        pending_none_ready=(r["ready0"] - r["pending0"]) / c,
        ready4_or_more=r["ready4"] / c,
        lost_bank_slots_per_cycle=r["blockedBank"] / c,
        mean_pending=r["pending"] / c,
        mean_rob_rows=r["occupiedRows"] / c,
        no_retire=r["group0"] / c,
        recovery=r["idle0"] / c,
        discard=r["idle1"] / c,
        empty_head=r["idle2"] / c,
        pending_head=r["idle3"] / c,
        incomplete_head=r["idle4"] / c,
        complete_head=r["idle5"] / c,
        rob_block=r["robFull"] / c,
        prf_block=r["prfFull"] / c,
        memory_conflict=r["memConflict"] / c,
        stalls_after_memory=r["postMem"] / c,
        branch_redirects=r["br0"],
        jalr_redirects=r["br1"],
        ipc_drop_recovery_cycles=n / (c - r["idle0"]),
        ideal_w1=1.0,
    )
    for tag in ("s", "d"):
        size = r[tag + "words"]
        out[tag + "_mean_block"] = size / r[tag + "blocks"]
        out[tag + "_instruction_weighted_block"] = r[tag + "sq"] / size
        for key in (
            "alu",
            "upper",
            "br",
            "jal",
            "jalr",
            "loads",
            "stores",
            "raw",
            "war",
            "waw",
        ):
            out[tag + "_" + key] = r[tag + key] / size
        for mode in ("strict", "ren"):
            for width in (2, 4):
                key = tag + mode + str(width)
                out[key] = size / sum(
                    r[key + "g" + str(j)] for j in range(1, width + 1)
                )
    for key in MODELS:
        out[key + "_ipc"] = n / r[key]
    for i, kind in enumerate(("int", "load", "store", "control")):
        for mark, interval in (("ageI", "dispatch_grant"), ("ageC", "grant_commit")):
            count = r[f"types{i}"]
            out[f"{kind}_{interval}"] = r[f"{mark}{i}"] / count if count else ""
    return out


def pretty(r):
    return {k: f"{v:.9f}" if isinstance(v, float) else v for k, v in r.items()}


def compute(rows):
    base = {r["program"]: r for r in rows if r["build"] == "o1"}
    individual, summary = [], []
    for r in rows:
        check(r)
        b = base[r["program"]]
        individual.append(
            pretty(
                dict(
                    program=r["program"],
                    build=r["build"],
                    speedup=b["cycles"] / r["cycles"],
                    **metrics(r),
                )
            )
        )
    for order, build in enumerate(("all", *BUILDS)):
        group = [
            r
            for r in rows
            if (build == "all" and r["build"] == "o1")
            or (r["build"] == build and r["program"] != DSP)
        ]
        ref = [base[r["program"]] for r in group]
        count = totals(group)
        b = totals(ref)
        ratios = [x["cycles"] / r["cycles"] for x, r in zip(ref, group)]
        summary.append(
            pretty(
                dict(
                    cohort=("baseline22" if not order else "matched21"),
                    build=build if order else "o1",
                    programs=len(group),
                    speedup=b["cycles"] / count["cycles"],
                    gm_speedup=GM(ratios),
                    gm_ipc=GM(r["retired"] / r["cycles"] for r in group),
                    gm_time_ms=GM(r["cycles"] * PERIOD_PS / 1e9 for r in group),
                    gm_retired=GM(r["retired"] for r in group),
                    gm_cycles=GM(r["cycles"] for r in group),
                    faster=sum(x > 1 for x in ratios),
                    slower=sum(x < 1 for x in ratios),
                    equal=sum(x == 1 for x in ratios),
                    **metrics(count),
                    **{
                        "gm_" + k: GM(r["retired"] / r[k] for r in group)
                        for k in MODELS
                    },
                )
            )
        )
    return individual, summary


def render(rows, summary):
    # Times are microseconds here so that even Dhrystone has two useful decimals.
    tex = []

    def row(*fields):
        tex.append(" & ".join(map(str, fields)) + r" \\")

    def table(name):
        cmd = "Ilp" + Path(name).stem.title() + "Rows"
        write(name, "\\newcommand{\\" + cmd + "}{%\n" + "\n".join(tex) + "\n}\n")
        tex.clear()

    sets = {o: {r["program"]: r for r in rows if r["build"] == o} for o in BUILDS}
    for p in sets["o3"]:
        a, b, u = [sets[o][p] for o in BUILDS]
        label = {"coremark": "CoreMark", "dhrystone": "Dhrystone"}.get(p, p)

        def pair(r):
            return [
                r["retired"],
                r["cycles"],
                f'{r["retired"]/r["cycles"]:.3f}',
                f'{r["cycles"]*PERIOD_PS/1e6:.2f}',
            ]

        row(label, *pair(a), *pair(b))
    table("pairs.tex")
    for key, r in zip(("22 original", "21 O1", "21 O3", "21 U"), summary):
        row(
            key,
            r["code_B"],
            r["retired"],
            r["cycles"],
            f'{float(r["ipc"]):.4f}',
            f'{float(r["gm_ipc"]):.4f}',
            f'{float(r["time_ms"]):.3f}',
            f'{float(r["speedup"]):.3f}',
            f'{float(r["gm_speedup"]):.3f}',
        )
    table("suite.tex")
    for key, r in zip(("O1", "O3", "U"), summary[1:]):
        row(
            key,
            *(f"{float(r[k]):.3f}" for k in ("s_mean_block", "d_mean_block")),
            *(f"{100*float(r[k]):.2f}" for k in ("d_br", "d_loads", "d_stores")),
            *(f"{float(r[k]):.3f}" for k in ("w4n32_ipc", "headModel_ipc")),
            f'{100*float(r["recovery"]):.2f}',
        )
    table("mix.tex")
    for p, u in sets["runtime"].items():
        a, b = sets["o1"][p], sets["o3"][p]
        label = {"coremark": "CoreMark", "dhrystone": "Dhrystone"}.get(p, p)
        row(
            label,
            a["code_B"],
            b["code_B"],
            u["code_B"],
            u["retired"],
            u["cycles"],
            f'{u["retired"]/u["cycles"]:.3f}',
            f'{u["cycles"]*PERIOD_PS/1e6:.2f}',
            f'{b["cycles"]/u["cycles"]:.3f}',
        )
    table("unroll.tex")


def main():
    data = load("observations.csv")
    assert len(data) == len({(x["program"], x["build"]) for x in data}) == 64
    assert [sum(x["build"] == o for x in data) for o in BUILDS] == [22, 21, 21]
    assert [x["build"] for x in data if x["program"] == DSP] == ["o1"]
    results, summary = compute(data)
    assert summary[0]["retired"] == 236802283 and summary[0]["cycles"] == 495877773
    byname = {r["program"]: r for r in data if r["build"] == "o1"}
    for row in load("scalar.csv"):
        assert row["w1_cycles"] == byname[row["program"]]["issue1_cycles"]
    save("programs.csv", results)
    save("totals.csv", summary)
    render(data, summary)


if __name__ == "__main__":
    main()
