"""Join CoreMark observations to design controls. Run from Latex with --check."""
import argparse
import csv
import io
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent


def read(path):
    with path.open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def source(ch, name):
    return read(ROOT / f"chapter{ch}" / (name + ".csv"))


def require(condition, message):
    if not condition:
        raise ValueError(message)


# A control is a design predecessor. A comparison also needs a matching
# interval. Keep the two separate when a policy or launcher changes.
WORK = {
    "RV32 short": (19, "2a55c5", 874891),
    "RV32 GU": (19, "9f5efc76", 27853338),
    "RV64 short": (20, "f5c06e", 405020),
    "RV64 GU": (20, "ab029e36", 34359338),
    "RV64 shared": (20, "3a1a389a", 34359338),
}


def observations():
    result = {}
    lineage = {n: {r["key"]: r for r in read(HERE / f"chapter{n}.csv")} for n in (19, 20)}
    specs = {r["processor"]: r for r in source(19, "summary")}
    maps = {r["key"]: (r["repeat_r2r_ps"], r["repeat_all_ps"])
            for r in source(19, "replay/clock_pairs")}
    checks = {r["preset"]: (r["r2r_ps"], r["all_ps"]) for r in source(20, "replay/checks")}

    def add(mode, key, file, row, elf="image", count="timed", clocks="clocks",
            *, policy="", compare=None):
        chapter, prefix, expected = WORK[mode]
        variant = key + ("/" + policy if policy else "")
        ident = mode, variant
        require(ident not in result, f"duplicate {ident}")
        image = row[elf]
        n, c = int(row[count]), int(row[clocks])
        require(len(image) == 64 and image.startswith(prefix) and n == expected and c > 0,
                f"{ident} image {image[:9]}, work {n}, clocks {c}")
        record = lineage[chapter][key]
        control = record["control"] if compare is None else compare
        # The RV64 GU binaries have no matched whole-core STA here.
        clock = maps if chapter == 19 else checks if mode == "RV64 short" else {}
        ps, all_ps = clock.get(key, ("", ""))
        cfg = specs.get(key, {}) if chapter == 19 else {}
        result[ident] = dict(
            chapter=chapter, mode=mode, variant=variant, name=record["name"], key=key,
            policy=policy, parent=record["control"], combines=record["combines"],
            change=record["change"], section="sec:" + record["section"],
            evidence=f"chapter{chapter}/{file}.csv", elf_sha256=image,
            retired=n, clocks=c, ipc=f"{n/c:.9f}", cpi=f"{c/n:.9f}",
            comparison=control, delta_clocks="", delta_percent="",
            repeat_r2r_ps=ps, repeat_all_ps=all_ps,
            repeat_r2r_mhz=f"{1e6/float(ps):.6f}" if ps else "",
            repeat_r2r_ms=f"{c*float(ps)/1e9:.9f}" if ps else "",
            repeat_all_ms=f"{c*float(all_ps)/1e9:.9f}" if all_ps else "",
            **{k: cfg.get(k, "") for k in
               ("issue_width", "stages", "rob_slots", "physical_registers")})

    for r in source(19, "execution"):
        if r["workload"] == "coremark" and r["suite"] == "rv32i":
            add("RV32 short", r["processor"], "execution", r, "image_sha256", "retired", "cycles")
    for f, seed in [("coremark/observed", "key"), ("replay/gu_intervals", "seed")]:
        for r in source(19, f):
            if r[seed] == "gzu" and (seed == "seed" or r["core"] == "mulflow"):
                add("RV32 GU", r["core"], f, r, "image", "retired", "cycles")

    by_name = {r["name"]: k for k, r in lineage[20].items()}
    for r in source(20, "runs"):
        if r["program"] == "coremark":
            add("RV64 short", by_name[r["name"]], "runs", r, "elf_sha256", "retired", "cycles")
    for r in source(20, "crest/direct"):
        if r["key"] == "gzu":
            add("RV64 GU", r["core"], "crest/direct", r)
    for r in source(20, "terrace/bare"):
        if r["case"] == "gzu" and r["policy"] == "cold":
            add("RV64 GU", "terrace" + r["width"], "terrace/bare", r, "elf")

    mode = "RV64 shared"
    for f in ("confluence", "relay", "fold", "grove"):
        file = f + "/groups"
        for r in source(20, file):
            if r["case"] != "gzu" or r["harts"] != "1":
                continue
            policy, compare = "", None
            if f == "confluence":
                key = "crest-twin-meter" if r["mode"] == "static" else f
                if r["mode"] == "direct":
                    policy, compare = "ram", ""
                elif r["mode"] == "cached":
                    compare = "confluence/ram"
            elif f == "relay":
                key = f + r["policy"]
            elif f == "fold":
                key = f + r["mask"] if r["policy"] == "0" else "foldname"
            else:
                key = f + r["grove"] if r["policy"] == "0" else "groveplus"
            add(mode, key, file, r, clocks="makespan", policy=policy, compare=compare)

    for file in ("reach/groups", "weave/timed", "tide/timed"):
        for r in source(20, file):
            if r["case"] == "gzu":
                add(mode, file.split("/")[0] + r["width"], file, r)
    for file in ("suite/products", "intervals/solo"):
        for r in source(20, file):
            if r["image"] != "gzu" or r.get("active", "1") != "1":
                continue
            key = r["preset"]
            policy = {"-1": "", "0": "first", "1": "miss"}[r.get("prefer", "-1")]
            add(mode, key, file, r, "linked", policy=policy,
                compare="cairn10/first" if policy == "miss" else None)
    for (mode, variant), row in result.items():
        control = result.get((mode, row["comparison"]))
        if control:
            compare_row(row, control)
    return result


def compare_row(row, base):
    for k in ("mode", "elf_sha256", "retired"):
        require(row[k] == base[k], f"unmatched {k} for {row['variant']}")
    change = row["clocks"] - base["clocks"]
    row["delta_clocks"] = change
    row["delta_percent"] = f"{100*change/base['clocks']:.7f}"


def spreadsheet(data):
    out = io.StringIO()
    writer = csv.DictWriter(out, fieldnames=next(iter(data.values())), lineterminator="\n")
    writer.writeheader()
    writer.writerows(data.values())
    return out.getvalue()

# The printed overview follows architectural forks. All eligible controls,
# including rows omitted for space, remain in milestones.csv.
STEPS = {
    "RV32 short": [
        ("fe", "One long cycle per instruction."),
        ("nofwd", "Split into four stages. Wait for the register file."),
        ("pipe", "Bypass results to waiting operands."),
        ("btfn", "Predict backward branches taken."),
        ("issue1", "Four stages, one start, fall-through fetch."),
        ("issue2", "Two starts in order. Keep one memory port."),
        ("issue4", "Four starts. A second access still waits."),
        ("reorder", "Select ready work in four slots. Only the head accesses memory."),
        ("specu", "Two banks, eight stages, 16/48. Predict past a branch."),
        ("pair32", "Hold width at two and grow to 32/64."),
        ("quad32", "Widen to four banks at 32/64."),
        ("deep", "Register allocation choices. Ten stages through completion."),
        ("drain", "Classify at head read. Twelve stages, 32/64."),
        ("simul1", "Separate context state from the four shared lanes. One hart here."),
        ("stream", "Overlap a pop and the next retirement snapshot."),
        ("sustained", "Register row exchange. Raise names to 80."),
        ("stack", "Add an eight-entry return stack."),
        ("ahead", "Park a correction at writeback for earlier fetch."),
        ("relay", "Wake at grant. Bypass two producer ages."),
        ("tag", "Match producer tags early. Forward confirmed data."),
    ],
    "RV32 GU": [
        ("mulflow", "Four product pipes, row exchange, 14 stages, 32/80. Head memory."),
        ("paceds", "Repair the arbitrated load path. One read, 32/80."),
        ("pstack", "Restore speculative and committed return stacks."),
        ("pahead", "Steer fetch from the parked correction."),
        ("ptag", "Bypass by producer tag. Dependent adds start two clocks apart."),
        ("pqueue", "Separate address and data readiness in eight store entries."),
        ("ptwin", "Add a second load port and a return lane."),
        ("pfinish", "Check permission in EX2. Retain one-clock add forwarding."),
        ("pulse64", "Capture a grant on insertion. Keep 64/112, two reads and eight stores."),
        ("spark64", "Register the direction preview and retain trained state."),
        ("rejoin64", "Restore a checkpoint on correction instead of draining."),
        ("weave64", "Join recovery with retirement across rows."),
        ("pivot64", "Prepare the next memory service turn in advance."),
        ("ribbon64", "Allocate individual slots and queue predicted blocks."),
        ("pool64", "Pick the oldest four ready across all slots."),
        ("pool128", "Double the window to test capacity separately."),
        ("harp64", "Fold speculative local history into direction prediction."),
        ("turn64", "Bypass the fetch queue and accept work on repair."),
        ("span64", "Feed a Boolean or shift companion early. Keep four retires."),
        ("quay64", "Segment selection ranks and check tentative grants."),
        ("braid64", "Verify the successor before taking a second packet."),
        ("knot64", "Feed either input of upper lanes from lower lanes."),
    ],
    "RV64 short": [
        ("hart", "Serial retirement. Check traps and Sv39."),
        ("piped", "Pipeline FP arithmetic. The controller still waits."),
        ("flight-hart", "Register operands on the FP assist path."),
        ("small", "Eight slots per row, 20 rows. Issue from queue heads."),
        ("wide", "40 rows, same 128 issue and 96 memory credits."),
        ("large", "80 rows behind the same heads."),
        ("six", "Overlap arithmetic on six floating-point paths."),
        ("flight", "Stage assist inputs and select the retiring prefix in parallel."),
        ("paired", "Follow a second target inside the same response."),
        ("split", "Predict the next fetch before scanning. Check later."),
        ("guarded", "Certify speculative work under translation."),
        ("hierarchy", "Interpose banked caches and replay on conflicts."),
        ("read-pair", "Allow a second hit in the same bank."),
    ],
    "RV64 GU": [
        ("paired", "Eight heads, 320 row slots, direct RAM."),
        ("crest4", "Select across 64 slots. Four starts, 128 names, 32/16 loads/stores."),
        ("crest8", "Eight starts, 128 slots, 192 names, 64/32 loads/stores."),
        ("terrace4", "Replace direct RAM with a cold write-back hierarchy."),
        ("terrace8", "Keep all eight starts and measure cold caches."),
    ],
    "RV64 shared": [
        ("crest-twin-meter", "Static 4+4, 64 slots per hart. Count write-through traffic."),
        ("confluence/ram", "Pool eight starts. One hart can use all eight. Direct RAM."),
        ("confluence", "Use cold write-back caches on the same pooled engine."),
        ("relay1", "Predict stable load values. Verify with a real read."),
        ("relay2", "Predict the store name. Verify producer identity."),
        ("relay3", "Enable both guesses and keep rollback."),
        ("fold3", "Complete copies and literals at rename. Keep both retirements."),
        ("grove1", "Use four histories. Train one retiring branch per clock."),
        ("grove2", "Correct with signed tables. Count mistakes as well as fixes."),
        ("reach8", "Scan 128 bytes, up to 16 starts, into a 48-entry queue."),
        ("reach10", "Decode through retire at ten. Retain eight basic integer starts."),
        ("weave10", "Use one grant for a shift pair. Retire both results."),
        ("tide10", "Pass an unknown store address. Recheck the load before commit."),
        ("rapids10", "Bypass low products on edge two. Share two starts with divide."),
        ("harbor10", "Cap complex starts at two and meter both contexts."),
        ("cairn10/first", "Train the first retiring branch. Hold this policy as the control."),
        ("cairn10/miss", "Prefer a wrong direction when several branches can train."),
    ],
}

LABELS = {
    "fe": "Fetch/execute", "nofwd": "No bypass", "drain": "DeepNyte D7",
    "quad32": "Quad 32", "pair32": "Two-wide 32", "stream": "Stream A",
    "sustained": "Sustained B", "pstack": "Pstack", "pahead": "Pahead",
    "crest-twin-meter": "Crest Twin", "confluence/ram": "Confluence RAM",
    "cairn10/first": "Cairn10 First", "cairn10/miss": "Cairn10 Miss",
}


def percent(value):
    if value == "":
        return "---"
    v = float(value)
    if v == 0:
        return "0"
    if abs(v) < .00005:
        mantissa, exponent = f"{v:+.1e}".split("e")
        return r"{\scriptsize $" + mantissa + r"\cdot 10^{" + str(int(exponent)) + "}$}"
    if abs(v) < .01:
        return f"${v:+.4f}$"
    return f"${v:+.2f}$"


def panel(data, mode):
    sta = mode.startswith("RV32") or mode.endswith("short")
    end = r"rr" if sta else "r"
    column = r"ps & ms" if sta else "Clocks"
    head = r"Design / key & Predecessor and change & IPC & CPI & $\Delta\%$ & " + column + r"\\"
    lines = [
        "% Generated by lineage/milestones.py.",
        r"\begingroup\makeatletter",
        r"\patchcmd{\LT@output}{\unvbox\@cclv\copy\LT@foot\vss}",
        r"                     {\unvbox\@cclv\copy\LT@foot\vfil}{}{}",
        r"\makeatother\footnotesize",
        r"\setlength{\tabcolsep}{2.4pt}\setlength{\LTpre}{.4\baselineskip}",
        r"\setlength{\LTpost}{.4\baselineskip}\renewcommand{\arraystretch}{1.1}",
        r"\begin{longtable}{@{\extracolsep{\fill}}>{\raggedright\arraybackslash}p{.20\linewidth}"
        r">{\raggedright\arraybackslash}p{.385\linewidth}rrr" + end + r"@{}}",
        r"\toprule", head, r"\midrule\endhead", r"\bottomrule\endfoot",
    ]
    for k, lesson in STEPS[mode]:
        r = data[mode, k]
        parent = r["parent"]
        if k == "cairn10/miss":
            parent = "cairn10/first"
        if k == "confluence":
            parent = "confluence/ram"
        if parent:
            lesson = r"\texttt{" + parent + r"}~$\to$ " + lesson
        name = LABELS.get(k, r["name"])
        n, c, ps = r["retired"], r["clocks"], r["repeat_r2r_ps"]
        metrics = [f"{n/c:.4f}", f"{c/n:.4f}", percent(r["delta_percent"])]
        if sta:
            metrics += [f"{float(ps):.0f}", f"{float(r['repeat_r2r_ms']):.3f}"] if ps else ["---", "---"]
        else:
            metrics.append(f"{c:,}")
        lines.append(" & ".join([
            name + r"\newline{\scriptsize\texttt{" + k + "}}",
            lesson + r" \S\ref{" + r["section"] + "}", *metrics]) + r"\\")
        lines.append(r"\addlinespace[2pt]")
    lines.extend([r"\end{longtable}", r"\endgroup"])
    return "\n".join(lines) + "\n"


def render():
    data = observations()
    files = {"milestones.csv": spreadsheet(data)}
    for mode in STEPS:
        files[mode.lower().replace(" ", "-") + ".tex"] = panel(data, mode)
    return files


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    for name, text in render().items():
        path = HERE / name
        if args.check:
            require(path.read_text(encoding="utf-8") == text, f"stale {name}")
        else:
            path.write_text(text, encoding="utf-8")
