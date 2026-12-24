"""Reconcile the D7 slot ledgers, calibration and conditional recovery controls."""
import csv
from math import isclose
from pathlib import Path
from statistics import geometric_mean

from call_tables import paths
from retirement_tables import index, text

HERE = Path(__file__).resolve().parent
SAMPLES = ("original22", "o1paired", "o3paired")


def check(ok, why):
    if not ok:
        raise ValueError(f"D7 audit mismatch in {why}")


def read():
    names = {"repair": "suite stages timing timeline summary", "ilp": "observations",
             "d7audit": "model traces calibration conservation fir bounds rank attribution overlap"}
    tables = {}
    for parent, files in names.items():
        for key in files.split():
            with (HERE / parent / (key + ".csv")).open() as stream:
                tables[key] = list(csv.DictReader(stream))
    return tables


def tex(macro, body):
    return ("\\newcommand{\\" + macro + "}{%\n" +
            "\n".join(" & ".join(row) + r" \\" for row in body) + "\n}\n")


def close(a, b):
    return isclose(float(a), float(b), rel_tol=1e-8, abs_tol=1e-8)


def account(r):
    q = {k: int(v) for k, v in r.items() if k not in ("build", "program", "image_sha256", "trace_sha256")}
    n, c = q["retired"], q["cycles"]
    supply = [n, *[q[f"front{i}"]*4 for i in range(1, 5)],
              q["front0"]*4-q["decoded"], q["truncated"], q["canceledDecode"],
              q["dropReserve"], q["dropDispatch"], q["dispatched"]-n]
    issue = [n, q["issued"]-n, 4*q["redirects"], q["unissued"], q["lateSample"],
             q["loadRaw"], q["aluRaw"], q["aliases"], q["bank"], q["ports"]]
    commit = [n, *[q[f"lost{i}"] for i in range(1, 13)]]
    return supply, issue, commit


def validate_repairs(records, rows, observations):
    suite = index(rows["suite"], "core", "build", "name")
    timing = index(rows["timing"], "core")
    totals = index(rows["summary"], "core", "build", "images")
    timeline = index(rows["timeline"], "core", "cycle")
    check(len(suite)==86 and len(timing)==2 and len(totals)==6, "recovery cohort")
    same = set(rows["suite"][0]) - {"core", "period_ps", "time_us", "speedup"}
    for core in ("checkpoint", "prefix"):
        design = records["designs"][core]
        info = timing[core,]
        paths(design, info, index([r for r in rows["stages"] if r["core"]==core], "group"))
        check(timeline[core,"22"]["repair"] == "1" and timeline[core,"22"]["mem"] == "wait" and
              timeline[core,"23"]["fetch_pc"] == "80000030" and
              timeline[core,"40"]["repaired_miss"] == "1", "repair example")
        for (opt, name), ref in observations.items():
            r = suite[core, opt, name]
            before = suite["checkpoint", opt, name]
            check(all(r[k]==before[k] for k in same), (core, opt, name))
            check((r["trace"],r["image_sha256"],r["retired"],r["result"]) ==
                  (ref["trace_sha256"],ref["image_sha256"],ref["retired"],ref["expected"]), name)
            check(int(r["repairs"]) == int(r["canceled"])+int(r["repairedMisses"])
                  and int(r["retiredMisses"]) == int(r["late"])+int(r["repairedMisses"])
                  and int(r["redirects"]) == int(r["late"])+int(r["repairs"]), "correction accounting")
            check(close(r["time_us"], int(r["cycles"])*float(info["r2r"])/1e6), name)
            if opt=="o1":
                check(int(r["cycles"])==design["cycles"][name], name)
        for opt, size in (("o1","22"),("o1","21"),("o3","21")):
            group = [r for (c,b,n),r in suite.items() if c==core and b==opt and
                     (size=="22" or n!="rv32i_bench")]
            total = totals[core,opt,size]
            check(len(group)==int(size) and all(sum(int(r[k]) for r in group)==int(total[k])
                   for k in ("cycles","retired","repairs","canceled","gap_saved","saved")), "repair totals")
            check(close(total["r2r_ms"], sum(float(r["time_us"]) for r in group)/1000), "repair time")


def interventions(rows, model, period):
    keys = ("build","program")
    ranks = index(rows["rank"], *keys)
    changes = index(rows["attribution"], *keys, "start", "end")
    joint = index(rows["overlap"], *keys, "combination")
    check((len(ranks),len(changes),len(joint))==(46,2070,322), "interventions")
    for key, m in model.items():
        base = int(model[key[:2]+("stock",)]["cycles"])
        c = int(m["cycles"])
        check(close(m["parity_period_ps"], period*base/c) and
              close(m["delta_at_base_clock_ms"], period*(base-c)/1e9), key)
    for key, r in ranks.items():
        ordered = [r[f"rank_{i}"] for i in range(1,8)]
        check(set(ordered)==set("PCNWUAM"), key)
        values = [int(model[key+(m,)]["saved_cycles"]) for m in ordered]
        check(values==sorted(values, reverse=True) and all(
            close(r["equal_clock_ms_saved_"+m], v*period/1e9) for m,v in zip(ordered,values)), key)
    for (b,n,x,y), r in changes.items():
        a, z = model[b,n,x], model[b,n,y]
        delta = int(a["cycles"])-int(z["cycles"])
        check(delta==int(r["saved_cycles"]) and close(r["saved_ms_at_same_period"],delta*period/1e9)
              and close(r["start_ipc"], a["ipc"]) and close(r["end_ipc"], z["ipc"]), (b,n,x,y))
    for (b,n,combo), r in joint.items():
        isolated = sum(int(model[b,n,m]["saved_cycles"]) for m in combo)
        together = int(model[b,n,combo]["saved_cycles"])
        check(int(r["sum_isolated_cycles"])==isolated and int(r["actual_joint_cycles_saved"])==together
              and int(r["interaction_cycles"])==together-isolated,(b,n,combo))


def render(records, rows):
    ref = index([r for r in rows["observations"] if r["build"] in ("o1","o3")], "build","program")
    stock = index(rows["traces"], "build", "program")
    ledger = index(rows["conservation"], "build", "program")
    model = index(rows["model"], "build", "program", "mode")
    bounds = index(rows["bounds"], "build", "program")
    groups = {(g, "ALL"): [k for k in ref if k[0]==("o3" if g=="o3paired" else "o1")
                           and (g=="original22" or k[1]!="rv32i_bench")] for g in SAMPLES}
    modes = {m for b,n,m in model}
    check(len(ref)==43 and ref.keys()==stock.keys() and len(modes)==38 and len(model)==46*38
          and ledger.keys()==bounds.keys()==(ref.keys() | groups.keys()), "matrix")
    calibration = {r["model"]: r["observed"] for r in rows["calibration"]}
    check(len(calibration)==len(set(calibration.values()))==47, "calibration")
    validate_repairs(records, rows, ref)
    for k, obs in ref.items():
        r, slots = stock[k], ledger[k]
        check(all(r[a]==obs[b] for a,b in calibration.items()) and all(
            r[c]==obs[c] for c in ("image_sha256","trace_sha256")), k)
        for prefix, actual in zip(("supply_", "issue_", "commit_"), account(r)):
            check([int(v) for f,v in slots.items() if f.startswith(prefix)] == actual, (k,prefix))
        for variant in ("w4n16","w4n32","w4n64","latFour","headModel"):
            check(bounds[k][variant+"_cycles"]==obs[variant], (k,variant))
    for k, slots in ledger.items():
        members = groups.get(k, [k])
        n, c = [sum(int(ref[m][field]) for m in members) for field in ("retired","cycles")]
        check(c==int(slots["cycles"]) and int(slots["slots"])==4*c, k)
        for prefix in ("supply_", "issue_", "commit_"):
            losses = {f:int(v) for f,v in slots.items() if f.startswith(prefix)}
            check(min(losses.values())>=0 and sum(losses.values())==4*c and
                  losses[prefix+"retired"]==n, (k,prefix))
            if k in groups:
                check(all(v==sum(int(ledger[m][f]) for m in members) for f,v in losses.items()), k)
        for mode in modes:
            t = model[k+(mode,)]
            samples = [model[m+(mode,)] for m in members]
            cycles = sum(int(s["cycles"]) for s in samples)
            check(int(t["cycles"])==cycles and int(t["retired"])==n and close(t["ipc"], n/cycles)
                  and close(t["gm_ipc"],geometric_mean(int(r["retired"])/int(r["cycles"]) for r in samples))
                  and int(t["at_least_2"])==sum(int(r["retired"])>=2*int(r["cycles"]) for r in samples)
                  and int(t["saved_cycles"])==c-cycles and (mode!="stock" or cycles==c), (k,mode))
    interventions(rows,model,1000-float(records["designs"]["drain"]["r2r_slack_ps"]))
    f = index(rows["fir"], "case")
    for (label,), r in f.items():
        check(int(r["last"])-int(r["start_exclusive"])==int(r["cycles"]) and
              abs(int(r["retired"])/int(r["cycles"])-float(r["ipc"]))<.000001, label)
    check(int(f["short-all",]["cycles"])==records["designs"]["drain"]["cycles"]["rv32i_bench"], "DSP")
    summary = []
    for mode in ("stock","U","W","C","B","A","M","P","F","D","CALU","PCALU","FCALU","FCBSUW"):
        a,b = [model[g, "ALL", mode] for g in ("original22","o3paired")]
        summary.append([mode if mode!="stock" else "D7", f'{float(a["ipc"]):.3f}',
                        f'{float(b["ipc"]):.3f}',a["at_least_2"],b["at_least_2"]])
    details = []
    for opt,n in sorted(ref):
        values = {m:model[opt,n,m] for m in ("stock","P","M","A","FCBSUW")}
        r = stock[opt,n]
        details.append(dict(build=opt, program=n, cycles=r["cycles"], retired=r["retired"],
                            grant4=int(r["issue4"])/int(r["cycles"]),
                            eligible4=int(r["ready4"])/int(r["cycles"]),
                            post_redirect=int(r["bubbles"])/int(r["cycles"]),
                            **{"ipc_"+m:s["ipc"] for m,s in values.items()}))
    names = {"coremark":"CoreMark", "dhrystone":"Dhrystone", "rv32i_bench":"FIR and dot"}
    body = [[names.get(r["program"],r["program"]), f'{100*r["eligible4"]:.2f}',
             f'{100*r["grant4"]:.2f}', *[f'{float(r["ipc_"+m]):.3f}' for m in
               ("stock","P","A","M","FCBSUW")]] for r in details if r["build"]=="o1"]
    return {"d7audit.tex":tex("DSevenModes",summary)+tex("DSevenPrograms",body), "d7audit/programs.csv":text(details)}
