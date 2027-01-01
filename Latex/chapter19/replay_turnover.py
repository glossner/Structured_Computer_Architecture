"""Reprice the retired groups without mixing 22 O1 runs with 21 O3 builds."""
from decimal import Decimal as D
from hashlib import sha256
import json

from replay_multiply import require

NAMES = {"drain": "D7", "stream": "Stream", "sustained": "Sustained"}


def account(suite, points):
    control = {(r["build"], r["name"]): r for r in suite if r["core"] == "drain"}
    names = {n for b, n in control if b == "o1"}
    require(len(names) == 22 and names - {"rv32i_bench"} == {n for b, n in control if b == "o3"},
            "The extra DSP image has no matching O3 compilation")
    require(len(suite) == 129, "Incomplete retirement experiment")
    runs = []
    for key in NAMES:
        point = points[key]
        period = D(point["r2r_ps"])
        require(period == D(point["all_ps"]), f"Check {key} interface")
        records = sorted((r for r in suite if r["core"] == key), key=lambda r: (r["build"], r["name"]))
        require(len(records) == 43 and {(r["build"], r["name"]) for r in records} == control.keys(),
                f"{key} execution set")
        for r in records:
            name, build = r["name"], r["build"]
            reference = control[build, name]
            require(all(r[k] == reference[k] for k in ("result", "retired", "image_sha256", "trace")),
                    f"{name} retirement stream")
            buckets = [int(r[f"group{i}"]) for i in range(5)]
            cycles = int(r["cycles"])
            require(sum(buckets) == cycles and sum(i * n for i, n in enumerate(buckets)) == int(r["retired"]),
                    f"{key} groups")
            us = cycles * period / 10**6
            ref_us = int(reference["cycles"]) * D(points["drain"]["r2r_ps"]) / 10**6
            runs.append(dict(core=key, build=build, program=name, retired=r["retired"], cycles=cycles,
                             replay_ps=period, replay_us=us, drain_us=ref_us, saving_us=ref_us - us))
        if key != "drain":
            body = json.dumps(records, sort_keys=True, separators=(",", ":")).encode()
            require(sha256(body).hexdigest() == point["measurements_sha256"], f"{key} counters")
    return runs


def render(base, rows, csv_text, points, summary):
    logs = base / "retirement"
    pins = json.loads((base / "replay/turnover.json").read_bytes())
    for name in ("controls", "timeline", "memory", "suite"):
        require(sha256((logs / (name + ".csv")).read_bytes()).hexdigest() == pins[name], name)
    first = {r["core"]: D(r["r2r"]) for r in rows(logs / "timing.csv")}
    require(first.keys() == NAMES.keys() and all(first[k] == summary[k]["prior_ps"] for k in NAMES),
            "Original register periods")
    runs = account(rows(logs / "suite.csv"), points)
    out = [r"\newcommand{\ReplayTurnRows}{%"]
    for k, name in NAMES.items():
        g = summary[k]
        programs = [r for r in runs if r["core"] == k]
        o1 = [r for r in programs if r["build"] == "o1"]
        require(sum(r["replay_us"] for r in o1) == 1000*g["replay_ms"], "Whole O1 suite")
        shared = [sum(r["replay_us"] for r in programs if r["build"] == b
                      and r["program"] != "rv32i_bench") / 1000 for b in ("o1", "o3")]
        wins = sum(r["saving_us"] > 0 for r in o1)
        out.append(f"{name} & {g['replay_ps']:.4f} & {g['prior_ms']:.3f} & "
                   f"{g['replay_ms']:.3f} & {shared[0]:.3f} & {shared[1]:.3f} & "
                   + ("--" if k == "drain" else str(wins)) + r"\\")
    return {"turnover_times.csv": csv_text(runs), "turnover_rows.tex": "\n".join(out + ["}", ""])}
