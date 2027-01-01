"""Reconcile each timed CoreMark interval with its complete-program reference."""
from decimal import Decimal as D
from hashlib import sha256
import json
import re

from replay_multiply import check_map, require

LABELS = {"ci1": "Tag C1", "ci3": "Tag C3", "cz1": "Flow C1", "cz3": "Flow C3",
          "czu": "Flow CU", "gz2": "Flow G2", "gzu": "Flow GU", "scout": "Scout C3"}
VALID = {"czu-validation", "gzu-validation"}


def checked(receipt, observed, references, designs):
    require(receipt["original"] == "7ba05d870f50da8f67d5b51426970c86813d23da",
            "CoreMark observer revision")
    points = receipt["points"]
    require(points.keys() == {"scout", "tag", "mulflow"}, "CoreMark clock coverage")
    for name, point in points.items():
        check_map(point)
        require(re.fullmatch("[0-9a-f]{40}", point["revision"]) and
                designs[name]["rtl_sha256"] == point["normalized"], "CoreMark hardware")
    programs = {row["key"]: row for row in observed}
    require(len(observed) == 10 and programs.keys() == LABELS.keys() | VALID, "CoreMark inputs")
    ref = {row["key"]: row for row in references}
    images = LABELS.keys() - {"scout"}
    require(len(references) == 14 and ref.keys() == images | {k + "-validation" for k in images},
            "CoreMark references")
    result = []
    for k in [*LABELS, *sorted(VALID)]:
        row = programs[k]
        name = row["core"]
        r = ref["ci3" if k == "scout" else k]
        require(row["image"] == r["image"] and row["begin"] == r["begin"] and row["end"] == r["end"],
                f"{k} timer indices or image")
        retired, cycles = int(row["retired"]), int(row["cycles"])
        require(0 < retired == int(r["end"]) - int(r["begin"]) <= int(r["retired"]),
                f"{k} retirements")
        require(0 < cycles == int(row["last"]) - int(row["first"]) + 1 <= int(row["total"]),
                f"{k} clocks")
        for family in ("issue", "retire"):
            counts = [int(row[family + str(i)]) for i in range(5)]
            require(sum(counts) == cycles, f"{k} {family} distribution")
            expected = retired if family == "retire" else int(row["grants"])
            require(sum(i * n for i, n in enumerate(counts)) == expected, f"{k} {family} slots")
        payload = json.dumps(row, sort_keys=True, separators=(",", ":")).encode()
        require(len(row) == 53 and sha256(payload).hexdigest() == receipt["measure"][k],
                f"{k} measurement record")
        if k == "scout":
            require(row["trace"] == programs["ci3"]["trace"], "C3 retirement stream")
        d, point = designs[name], points[name]
        old = 1000 - D(str(d["r2r_slack_ps"]))
        now, ports = D(str(point["r2r_ps"])), D(str(point["all_ps"]))
        result.append(dict(key=k, core=name, text_B=r["text"], retired=retired, cycles=cycles,
                           ipc=f"{D(retired) / cycles:.9f}", total_cycles=row["total"],
                           total_retired=r["retired"], first_ps=old, repeat_ps=now, all_ps=ports,
                           first_ms=cycles*old/10**9, repeat_ms=cycles*now/10**9,
                           all_ms=cycles*ports/10**9, full_ms=int(row["total"])*now/10**9))
    return result


def render(base, rows, csv_text):
    data = base / "coremark"
    receipt = json.loads((base / "replay/first100.json").read_bytes())
    for f, digest in receipt["locked"].items():
        require(sha256((data / f).read_bytes()).hexdigest() == digest, f"CoreMark input {f}")
    designs = json.loads((base / "records.json").read_bytes())["designs"]
    times = checked(receipt, rows(data / "observed.csv"), rows(data / "references.csv"), designs)
    body = [r"\newcommand{\HundredRepeat}{%"]
    for t in times:
        k = t["key"]
        if k in VALID:
            continue
        prefix = (f"{LABELS[k]} & {int(t['text_B']):,} & {t['retired']:,} & {t['cycles']:,} & "
                  f"{D(t['ipc']):.4f} & {t['first_ms']:.3f}")
        require(prefix + r" \\" in (data / "panels.tex").read_text().splitlines(),
                f"{k} original CoreMark row")
        body.append(prefix + f" & {t['repeat_ms']:.3f} " + r"\\")
    return {"first100_times.csv": csv_text(times), "first100_rows.tex": "\n".join(body + ["}", ""])}
