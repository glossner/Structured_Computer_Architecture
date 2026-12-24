"""Cross-check the denominators and the runtime of each Chapter 19 D7 intervention."""
import csv
from decimal import Decimal as D
from io import StringIO
from pathlib import Path

HERE = Path(__file__).resolve().parent
MODES = dict(stock="Bimodal 64", backward="Backward", bim256="Bimodal 256",
             bim1024="Bimodal 1,024", xor64="Gshare 64", xor256="Gshare 256",
             xor1024="Gshare 1,024", perfectB="Oracle Bxx")
HARDWARE = dict(specu="Specu", early="Early", drain="D7", stream="Stream",
                sustained="Sustained", btb="BTB-D", btbif="BTB-F", ras="Both",
                stack="RAS", ahead="Ahead", checkpoint="Check", prefix="Prefix",
                relay="Relay", tag="Tag")
CONTROL = dict(early="specu", stream="drain", sustained="drain", btb="sustained",
               btbif="sustained", ras="sustained", stack="sustained", ahead="stack",
               checkpoint="ahead", prefix="ahead", relay="ahead", tag="ahead")


def read():
    data = {}
    for path in ("targets/slots", "targets/baseline", "ilp/observations",
                 "taxonomy/direction", "taxonomy/joint", "d7audit/model",
                 "retirement/suite", "targets/suite", "repair/suite", "throughput/suite"):
        with (HERE / (path + ".csv")).open() as f:
            data[path] = list(csv.DictReader(f))
    return data


def check(ok, detail):
    if not ok:
        raise ValueError(detail)


def index(rows, *fields):
    result = {}
    for r in rows:
        key = tuple(r[k] for k in fields)
        check(key not in result, ("duplicate", key))
        result[key] = r
    return result


def as_csv(rows):
    out = StringIO()
    f = csv.DictWriter(out, list(rows[0]), lineterminator="\n")
    f.writeheader()
    f.writerows(rows)
    return out.getvalue()


def tex(name, lines):
    return "\\newcommand{\\" + name + "}{%\n" + "".join(
        " & ".join(line) + r" \\" + "\n" for line in lines) + "}\n"


def sums(records):
    return {k: sum(int(r[k]) for r in records) for k in records[0]}


def budgets(data, runs, names):
    slots = index(data["targets/slots"], "core", "name")
    result = []
    for n in names:
        r = {k: int(v) for k, v in slots["sustained", n].items() if k not in ("core", "name")}
        h = runs["sustained", "o1", n]
        check(all(r[k] == int(h[k]) for k in r.keys() & h.keys()), (n, "probe"))
        c, used = r["cycles"], r["retired"]
        stop = [r[f"front{i}"] for i in range(5)]
        check(sum(stop) == c and stop[2] == stop[3] == 0 and
              stop[4] == r["redirects"] == r["br0"] + r["br1"] and
              r["idle0"] == 13 * stop[4] == r["recoveryBubbles"], (n, "control"))
        check(stop[1] <= int(h["robFull"]) <= stop[1] + stop[4], (n, "ROB overlap"))
        check(sum(r[f"ready{i}"] for i in range(5)) == c-stop[4] and
              r["issue0"] == r["ready0"]+stop[4] and
              sum(r[f"issue{i}"] for i in range(5)) == c, (n, "histograms"))
        check(sum(r[f"group{i}"] for i in range(5)) == c and
              sum(i*r[f"group{i}"] for i in range(5)) == used, (n, "commit"))
        # A full fetch mask has four positions. A narrower later mask may
        # reflect either truncation or a canceled packet. Keep those together.
        check(r["decode"] % 4 == 0 and r["rows"] <= r["dispatch"] <= 4*r["rows"],
              (n, "row occupancy"))
        supply = dict(cleanup=4*stop[4], rob_hold=4*stop[1], empty=4*stop[0]-r["decode"],
                      cut_or_lost=r["decode"]-r["rename"], reserve_drop=r["rename"]-r["stage"],
                      dispatch_drop=r["stage"]-r["dispatch"], excess=r["dispatch"]-used, used=used)
        issue = dict(cleanup=4*stop[4], empty=4*r["pending0"], waiting=4*(r["ready0"]-r["pending0"]),
                     short=sum((4-i)*r[f"ready{i}"] for i in (1, 2, 3)),
                     bank=sum(i*r[f"ready{i}"] for i in range(5))-r["issued"],
                     excess=r["issued"]-used, used=used)
        check(list(issue.values()) == [r[x] for x in ("cleanup_slots", "empty_slots",
              "unready_slots", "short_slots", "bank_slots", "excess_grants", "retired")] and
              issue["bank"] == r["blockedBank"], (n, "issue slots"))
        idle = dict(zip(("recovery", "discard", "absent", "pending", "flight", "snapshot"),
                        (r[f"idle{i}"] for i in range(6))))
        check(sum(idle.values()) == r["group0"], (n, "idle clocks"))
        commit = {k: 4*v for k, v in idle.items()}
        commit.update(partial=sum((4-i)*r[f"group{i}"] for i in (1, 2, 3)), used=used)
        row = dict(cycles=c, retired=used, advance=stop[0], empty_on_advance=supply["empty"]//4,
                   rob_raw=int(h["robFull"]), rob_only=stop[1], no_ready=r["ready0"],
                   no_issue=r["issue0"], four_ready=r["ready4"], four_grants=r["issue4"],
                   bxx=r["br0"], jalr=r["br1"], rows=r["rows"], holes=4*r["rows"]-r["dispatch"],
                   loads=r["types1"], stores=r["types2"], load_grant_to_retire_sum=r["ageC1"],
                   store_grant_to_retire_sum=r["ageC2"], forwarded=r["forwarded"],
                   retire_any=c-r["group0"], **{"idle_"+key: v for key, v in idle.items()})
        for ledger, terms in (("supply", supply), ("issue", issue), ("commit", commit)):
            check(min(terms.values()) >= 0 and sum(terms.values()) == 4*c, (n, ledger))
            row.update({ledger+"_"+k: v for k, v in terms.items()})
        result.append(dict(program=n, **row))
    total = sums([{k: v for k, v in r.items() if k != "program"} for r in result])
    return result + [dict(program="Original22", **total)]


def machines(records, data, refs):
    runs = {}
    for study in ("retirement", "targets", "repair", "throughput"):
        group = index(data[study + "/suite"], "core", "build", "name")
        for (k, b, n), r in group.items():
            if k not in HARDWARE:
                continue
            ref = refs[b, n]
            check((r["image_sha256"], r["trace"], r["result"], r["retired"]) ==
                  (ref["image_sha256"], ref["trace_sha256"], ref["expected"], ref["retired"]),
                  (k, b, n, "identity"))
            if (k, b, n) in runs:
                prior = runs[k, b, n]
                check(all(r[f] == prior[f] for f in ("cycles", "issued", "redirects", "retired")),
                      (k, b, n, "shared control"))
            runs[k, b, n] = r
    for k in HARDWARE:
        item = records["designs"][k]
        for (b, n), ref in refs.items():
            if k in ("specu", "early"):
                if b == "o3":
                    continue
                runs[k, b, n] = dict(cycles=item["cycles"][n], retired=ref["retired"])
            check(int(runs[k, b, n]["cycles"]) > 0, (k, b, n, "cycles"))
            if b == "o1":
                check(int(runs[k, b, n]["cycles"]) == item["cycles"][n], (k, n, "published cycles"))
    return runs


def compare(records, runs, groups):
    times = {}
    periods = {}
    for k in HARDWARE:
        hw = records["designs"][k]
        ps = D(1000) - D(str(hw["r2r_slack_ps"]))
        periods[k] = ps
        for b, n in groups["original"] + groups["o3"]:
            if (k, b, n) in runs:
                times[k, b, n] = D(runs[k, b, n]["cycles"])*ps
    details, totals = [], {}
    for k, label in HARDWARE.items():
        control = CONTROL.get(k, k)
        for group, keys in groups.items():
            if k in ("specu", "early") and group != "original":
                continue
            instr = sum(int(runs[k, b, n]["retired"]) for b, n in keys)
            cycles = sum(int(runs[k, b, n]["cycles"]) for b, n in keys)
            now, prior = [sum(times[c, b, n] for b, n in keys) for c in (k, control)]
            wins = sum(times[k, b, n] < times[control, b, n] for b, n in keys)
            totals[k, group] = dict(core=k, cohort=group, images=len(keys), retired=instr,
                                    cycles=cycles, ipc=f"{D(instr)/cycles:.6f}",
                                    ps=f"{periods[k]:.4f}", MHz=f"{D(10**6)/periods[k]:.4f}",
                                    ms=now/10**9, control=control, wins=wins,
                                    reduction_pct=f"{100*(1-now/prior):.6f}",
                                    break_even_ps=f"{prior/cycles:.4f}")
            if group == "paired":
                continue
            for b, n in keys:
                current = times[k, b, n]
                ref = times[control, b, n]
                details.append(dict(core=k, build=b, name=n, retired=runs[k,b,n]["retired"],
                                    cycles=runs[k,b,n]["cycles"], ps=periods[k],
                                    us=current/10**6, reference=control, reference_us=ref/10**6,
                                    saved_us=(ref-current)/10**6))
    for key, value in totals.items():
        if key[0] == "stream":
            check(value["wins"] == 0, "stream is a negative control")
        if key[0] == "sustained":
            check(value["wins"] == value["images"], "sustained vs D7")
    return details, totals


def directions(data, refs, groups):
    samples = index(data["taxonomy/direction"], "build", "program", "mode")
    base = index(data["targets/baseline"], "build", "program")
    check(set(samples) == {(b,n,m) for b,n in refs for m in MODES}, "direction cases")
    for (b, n, mode), r in samples.items():
        a = base[b, n]
        ref = refs[b, n]
        miss, other = int(r["bxx_misses"]), int(r["jalr_misses"])
        check(0 <= miss <= int(a["conditional"]) and other == int(a["jalr"])
              and miss+other == int(r["redirects"]) and r["retired"] == ref["retired"]
              and int(r["retired"]) <= int(r["grants"]) <= 4*int(r["cycles"]),
              (b, n, mode, "direction"))
        if mode == "stock":
            check(r["cycles"] == ref["cycles"] and r["grants"] == ref["issued"]
                  and r["bxx_misses"] == a["conditional_redirects"], (n, "stock"))
        if mode == "perfectB":
            check(miss == 0, (n, "perfect direction"))
    totals = {}
    for group, keys in groups.items():
        count = sum(int(base[q]["conditional"]) for q in keys)
        for m in MODES:
            values = [samples[b, n, m] for b, n in keys]
            t = sums([{k:r[k] for k in ("retired","bxx_misses","jalr_misses","cycles","grants")}
                      for r in values])
            stock = sum(int(refs[q]["cycles"]) for q in keys)
            totals[m, group] = dict(mode=m, cohort=group, images=len(keys), conditional=count, **t,
                                    accuracy_pct=f"{100*(1-D(t['bxx_misses'])/count):.6f}",
                                    ipc=f"{D(t['retired'])/t['cycles']:.6f}",
                                    saving_pct=f"{100*(1-D(t['cycles'])/stock):.6f}",
                                    fewer_cycles=sum(int(v["cycles"]) < int(refs[q]["cycles"])
                                                     for q,v in zip(keys, values)),
                                    parity_ps=f"{D('656.5394')*stock/t['cycles']:.4f}")
    return totals


def interactions(data, refs, groups, prior):
    """Preserve the earlier 64-entry result as a separate, last step."""
    new = index(data["taxonomy/joint"], "build", "program", "mode")
    changed = ("BS", "CBS", "CBSU", "PCBSU", "FCBSU")
    check(set(new) == {(b,n,m) for b,n in refs for m in changed}, "joint schedules")
    for (b, n, mode), r in new.items():
        redirects, misses = int(r["redirects"]), int(r["bxx_misses"])
        oracle = mode.startswith(("P", "F"))
        check(0 <= misses <= redirects == misses + int(r["jalr_misses"])
              and redirects-misses == (0 if oracle else int(refs[b,n]["djalr"]))
              and (not oracle or redirects == 0)
              and r["retired"] == refs[b,n]["retired"]
              and int(r["retired"]) <= int(r["grants"]) <= 4*int(r["cycles"]),
              (b, n, mode, "joint"))
    totals = {}
    steps = ("stock", "B", "S", *changed, "FCBSUW")
    for group, keys in groups.items():
        for mode in steps:
            source = new if mode in changed else prior
            rs = [source[b, n, mode] for b, n in keys]
            cycles = sum(int(r["cycles"]) for r in rs)
            count = sum(int(r["retired"]) for r in rs)
            totals[mode, group] = dict(mode=mode, cohort=group, images=len(rs),
                                      retired=count, cycles=cycles, ipc=f"{D(count)/cycles:.6f}",
                                      at_least_2=sum(int(r["retired"]) >= 2*int(r["cycles"]) for r in rs))
    lines = []
    for mode in steps:
        a, b = [totals[mode, group] for group in ("original", "o3")]
        lines.append(["D7" if mode == "stock" else mode, f"{a['cycles']/1e6:.3f}",
                      f"{D(a['ipc']):.3f}", str(a["at_least_2"]), f"{b['cycles']/1e6:.3f}",
                      f"{D(b['ipc']):.3f}", str(b["at_least_2"])])
    return list(totals.values()), tex("JointRows", lines)


def render(records, data):
    refs = index([r for r in data["ilp/observations"] if r["build"] in ("o1", "o3")],
                 "build", "program")
    orig, o3 = [sorted(key for key in refs if key[0] == build) for build in ("o1", "o3")]
    paired = [q for q in orig if q[1] != "rv32i_bench"]
    check(len(orig) == 22 and len(o3) == 21 and
          [n for _, n in paired] == [n for _, n in o3], "image cohorts")
    for _, n in orig:
        x, r = records["suites"]["rv32i"]["images"][n], refs["o1", n]
        check(x["sha256"] == r["image_sha256"] and x["trace"] == r["trace_sha256"] and
              x["retired"] == int(r["retired"]) and x["expected"] == int(r["expected"]), n)
    groups = {"original":orig, "paired":paired, "o3":o3}
    runs = machines(records, data, refs)
    budget = budgets(data, runs, [n for _, n in orig])
    details, totals = compare(records, runs, groups)
    variants = directions(data, refs, groups)
    oracles = index((r for r in data["d7audit/model"] if r["images"] == "1"), "build", "program", "mode")
    required = ("stock", "P", "A", "B", "S", "M", "C", "U", "W", "FCBSUW")
    check(all((b, n, m) in oracles for b, n in refs for m in required), "missing comparison")
    for (b, n, mode), row in oracles.items():
        check((b, n) in refs and row["retired"] == refs[b, n]["retired"] and
              0 < int(row["retired"]) <= 4 * int(row["cycles"]), (b, n, mode, "model identity"))
        if mode == "stock":
            check(row["cycles"] == refs[b, n]["cycles"], (b, n, "stock cycles"))
    matrix, joint = interactions(data, refs, groups, oracles)
    rows = []
    for x in sorted(budget[:-1], key=lambda x: -x["cycles"]):
        n, c = x["program"], x["cycles"]
        duration = lambda k: D(runs[k, "o1", n]["cycles"]) * (
            1000-D(str(records["designs"][k]["r2r_slack_ps"])))
        choices = ("P", "A", "M", "C", "U", "W")
        first = min(choices, key=lambda m: int(oracles["o1", n, m]["cycles"]))
        rows.append([n.replace("_", r"\_"), f"{c/1e6:.3f}", f"{100*x['idle_recovery']/c:.1f}",
                     f"{100*x['rob_only']/c:.1f}", f"{100*x['no_ready']/c:.1f}",
                     f"{25*x['issue_bank']/c:.1f}", first,
                     f"{100*(1-duration('tag')/duration('sustained')):.1f}"])
    tables = tex("DiagnosisRows", rows) + joint
    display = []
    for mode, label in MODES.items():
        a, b = [variants[mode,g] for g in ("original", "o3")]
        display.append([label, f"{a['bxx_misses']:,}", f"{D(a['accuracy_pct']):.2f}",
                        f"{a['cycles']/1e6:.3f}", f"{D(a['ipc']):.3f}",
                        f"{b['cycles']/1e6:.3f}", f"{D(b['ipc']):.3f}"])
    tables += tex("DirectionRows", display)
    comparisons = []
    for k, label in HARDWARE.items():
        a = totals[k, "original"]
        b = totals.get((k, "o3"))
        comparisons.append([label, HARDWARE[CONTROL[k]] if k in CONTROL else "---",
                            f"{a['cycles']/1e6:.3f}", f"{D(a['ps']):,.2f}",
                            f"{D(a['break_even_ps']):,.2f}" if k in CONTROL else "---",
                            f"{a['ms']:,.2f}", f"{b['ms']:,.2f}" if b else "---"])
    tables += tex("ParityRows", comparisons)
    return {"taxonomy/budgets.csv": as_csv(budget), "taxonomy/joint_total.csv": as_csv(matrix), "taxonomy/steps.csv": as_csv(details),
            "taxonomy/steps_total.csv": as_csv(list(totals.values())),
            "taxonomy/direction_total.csv": as_csv(list(variants.values())), "taxonomy.tex": tables}
