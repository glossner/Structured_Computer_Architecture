"""Check the separate dense-call and indexed-load controls from both links."""
from decimal import Decimal as D
from hashlib import sha256
import json
import re


def require(expr, message):
    if not expr:
        raise ValueError(message)


def check(records, controls, summary):
    terms = {"ipc", "macro_ipc", "slot_fraction", "fetch_fraction", "r2r_us", "all_us"}
    text = {"sha256", "core", "image", "signature"}
    observed, signatures = {}, {}
    for r in records:
        key = (r["project"], r["image"], r["wait"], r["core"])
        require(key not in observed, "duplicate directed test")
        observed[key] = r
        for field in ("trace", "sig", "exec", "log"):
            require(re.fullmatch("[a-f0-9]{64}", r[field]), "missing directed digest")
        require(signatures.setdefault(r["binary"], r["sig"]) == r["sig"], "signature differs")
    require(len(signatures) == 6, "directed ELF coverage")
    times = []
    for project, expected in (("calls", 18), ("indexed", 12)):
        require(len(controls[project]) == expected, "missing controls")
        for row in controls[project]:
            key = (project, row["image"], row["wait"], row["core"])
            require(key in observed, "missing directed test")
            test = observed.pop(key)
            require(row["sha256"] == test["binary"], "wrong directed binary")
            fields = sorted(set(row) - terms)
            require(test["fields"] == ",".join(fields), "different observation fields")
            raw = {f: row[f] if f in text else int(row[f]) for f in fields}
            payload = json.dumps(raw, sort_keys=True, separators=(",", ":")).encode()
            require(test["observed"] == sha256(payload).hexdigest(), "directed data")
            s = summary[row["core"]]
            require(raw["cycles"] > 0 and s["images"] == 22, "control boundary")
            times.append(dict(project=project, image=row["image"], wait=row["wait"],
                              core=row["core"], retired=raw["retired"], cycles=raw["cycles"],
                              first_us=raw["cycles"] * s["prior_ps"] / 10**6,
                              repeat_us=raw["cycles"] * s["replay_ps"] / 10**6,
                              all_us=raw["cycles"] * D(s["all_ps"]) / 10**6))
    require(not observed, "extra directed result")
    return times


def render(base, rows, csv_text, summary):
    controls = {k: rows(base / k / "controls.csv") for k in ("calls", "indexed")}
    pairs = rows(base / "replay" / "pairs.csv")
    return {"pair_times.csv": csv_text(check(pairs, controls, summary))}
