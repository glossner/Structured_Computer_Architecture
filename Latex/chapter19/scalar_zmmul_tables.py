"""Check and pair scalar extension runs without mixing ISA streams or intervals."""
import re
from decimal import Decimal as D
from scalar_zmmul.collect import NAMES, EXTRA
from weighting_tables import rows, macro, require

OLD = {"zero": ("Zero", 1), "cache": ("Zero cache", 1), "tetra": ("Tetra", 4), "octo": ("Octo", 8)}
ALIASES = {"issuestaged": "staged", "issuecycle": "cycle"}
PREFIX = "scalar_zmmul/"


def read():
    return {name: rows(PREFIX + name + ".csv")
            for name in ("mapped", "short", "hundred", "legacy", "legacy_mapped", "simulators")}


def index(data, fields):
    result = {tuple(r[k] for k in fields.split()): r for r in data}
    require(len(result) == len(data), "duplicate observation")
    return result


def timings(data, names):
    require([r["core"] for r in data] == list(names), "mapped configuration list")
    for r in data:
        require(all(re.fullmatch("[0-9a-f]{64}", r[k]) for k in ("netlist", "rtl_manifest")), "digest")
        require(0 < int(r["flops"]) < int(r["cells"]) and D(r["um2"]) > 0, "mapped inventory")
        require(0 < D(r["r2r"]) <= D(r["overall"]), "path boundary")
        require(all(r[k + end] for k in ("r2r", "overall") for end in ("_from", "_to")), "endpoints")
    return {r["core"]: r for r in data}


def pairs(data, timing, clocks):
    runs = index(data["short"], "core build variant")
    refs = index(rows("ilp/coremark.csv"), "core build")
    profiles = {r["id"]: r for r in rows("processors.csv") if r["suite"] == "rv32i"}
    multi = {r["core"]: r for r in rows("throughput/timing.csv")}
    require(len(runs) == 3*(len(NAMES) + len(EXTRA)), "short rows")
    for name in NAMES:
        key = ALIASES.get(name, name)
        n = int(key[-1]) if key.startswith(("simul", "solo")) else 1
        profile = profiles[key if n == 1 else key[:-1] + "1"]
        label = profile["label"] if n == 1 else profile["label"][:-1] + str(n)
        if key.startswith(("simul", "solo")):
            old = multi[key]
            ps, all_ps, area = map(D, (old["r2r"], old["overall"], old["um2"]))
        else:
            old = timing[key]
            ps, all_ps, area = map(D, (old["r2r_period_ps"], old["all_path_period_ps"], str(old["area_um2"])))
        new = clocks[name]
        zps, zall, za = map(D, (new["r2r"], new["overall"], new["um2"]))
        for build in (("o1", "o3") if name in EXTRA else ("o1",)):
            base, soft, hard = [runs[name, build, mode] for mode in ("base", "soft", "hard")]
            require(soft == dict(base, variant="soft"), ("changed RV32I replay", name, build))
            for row, isa, core in ((base, "rv32i", "tag"), (hard, "rv32i_zmmul", "mulflow")):
                ref = refs[core, build]
                require(row["isa"] == isa and int(row["harts"]) == n, "ISA or hart count")
                require(all(row[f] == ref[f] for f in ("image", "trace")), ("image or trace", name))
                require(int(row["retired"]) == n*int(ref["retired"]), "retirements")
                harts = list(map(int, row["hart_cycles"].split()))
                require(len(harts) == n and min(harts) > 0 and max(harts) == int(row["cycles"]), "makespan")
            i, c = int(base["retired"]), int(base["cycles"])
            zi, zc = int(hard["retired"]), int(hard["cycles"])
            t, zt = c*ps/10**6, zc*zps/10**6
            yield dict(core=name, build=build, label=label, harts=n, width=profile["width"],
                       depth=profile["stages"], rob_per_hart=profile["rob"], base_retired=i,
                       base_cycles=c, base_ipc=f"{i/c:.7f}", base_ps=ps, base_all_ps=all_ps,
                       base_um2=area, base_us=f"{t:.7f}", soft_on_z_us=f"{c*zps/10**6:.7f}",
                       z_retired=zi, z_cycles=zc, z_ipc=f"{zi/zc:.7f}", z_ps=zps, z_all_ps=zall,
                       z_um2=za, z_us=f"{zt:.7f}", z_MHz=f"{10**6/zps:.6f}",
                       z_all_MHz=f"{10**6/zall:.6f}", relative_time=f"{zt/t:.7f}", speedup=f"{t/zt:.7f}")


def legacy(data):
    clocks = timings(data["legacy_mapped"], OLD)
    runs = index(data["legacy"], "core thread program isa")
    require(len(runs) == 3*sum(n for _, n in OLD.values()), "legacy coverage")
    results = []
    for name, (label, n) in OLD.items():
        for h in range(n):
            hz, a, b = [runs[name, str(h), program, isa] for program, isa in
                        (("mul_hazards", "rv32i_zmmul"), ("legacy_dot", "rv32i"), ("legacy_dot", "rv32i_zmmul"))]
            for r, count in zip((hz, a, b), (103, 567, 205)):
                ref = runs["zero", "0", r["program"], r["isa"]]
                require(int(r["spike_retired"]) == count and int(r["cycles"]) > 0, "reference length")
                require(all(r[k] == ref[k] and re.fullmatch("[0-9a-f]{64}", r[k])
                            for k in ("image", "signature")), "legacy signature or ELF")
            require(a["signature"] == b["signature"] and a["image"] != b["image"], "dot pair")
            if h == 0:
                ps = D(clocks[name]["r2r"])
                results.append([label, str(n), a["cycles"], b["cycles"], f"{ps:.1f}",
                                f'{D(clocks[name]["overall"]):.1f}', f'{D(clocks[name]["um2"]):,.0f}',
                                *[f'{int(r["cycles"])*ps/10**6:.3f}' for r in (a, b)]])
    return macro("ProductLegacyRows", results)


def hundred(data, timing, clocks):
    old = index(rows("coremark/observed.csv"), "key")
    require([r["key"] for r in data["hundred"]] == ["gzu", "gzu-validation"], "GU inputs")
    results = []
    for r in data["hundred"]:
        prev = old[r["key"],]
        require(prev["core"] == "mulflow" and r["core"] == "tag", "GU designs")
        require(all(r[f] == prev[f] for f in ("image", "trace", "begin", "end", "retired",
                    "products", "loads", "stores", "controls", "conditional")), "GU workload or interval")
        m = {k: int(v) for k, v in r.items() if k not in ("key", "core", "image", "trace")}
        n, c = m["retired"], m["cycles"]
        require(0 < m["first"] <= m["last"] <= m["total"] and c == m["last"]-m["first"]+1, "cycles")
        for field, count in [("issue", m["grants"]), ("retire", n)]:
            hist = [m[field + str(i)] for i in range(5)]
            require(min(hist) >= 0 and sum(hist) == c and sum(i*j for i, j in enumerate(hist)) == count, field)
        require(sum(m[f"idle{i}"] for i in range(6)) == m["retire0"], "idle")
        require(m["none"] + m["noPending"] == m["issue0"], "no issue")
        require(m["memEnd"] == m["loads"] + m["stores"] and
                -m["split"] <= m["memEnd"]-m["access"] <= m["forwardedTotal"], "memory")
        label = "Perf." if r["key"] == "gzu" else "Valid."
        for core, row, ps in (("Flow32", prev, D(timing["mulflow"]["r2r_period_ps"])),
                              ("Tag+Z", r, D(clocks["tag"]["r2r"]))):
            cycles = int(row["cycles"])
            results.append([label, core, f"{n:,}", f"{cycles:,}", f"{n/cycles:.4f}",
                            f"{ps:.2f}", f"{cycles*ps/10**9:.3f}"])
    return macro("ProductHundredRows", results)


def render(data, controls, csv_text):
    require([r["core"] for r in data["simulators"]] == NAMES, "simulator list")
    for sim in data["simulators"]:
        require(re.fullmatch("[0-9a-f]{40}", sim["control_checkout"]), "control checkout")
        require(all(re.fullmatch("[0-9a-f]{64}", sim[k + "_simulator_sha256"])
                    for k in ("control", "z")), "simulator digest")
    timing = {r["processor"]: r for r in controls}
    clocks = timings(data["mapped"], NAMES)
    table = list(pairs(data, timing, clocks))
    full, sample = [], []
    for r in table:
        label = r["label"]
        if r["build"] == "o1":
            width = r["width"] + "/" + (r["depth"] or "--")
            full.append([label, width, r["rob_per_hart"] or "--",
                         *[f"{D(r[k]):.3f}" for k in ("base_ipc", "z_ipc")],
                         *[f"{D(r[k]):.1f}" for k in ("z_MHz", "z_all_MHz")],
                         f'{r["z_cycles"]:,}', *[f"{D(r[k]):.1f}" for k in ("base_us", "z_us")],
                         f'{D(r["speedup"]):.2f}'])
        if r["core"] in EXTRA:
            sample.append([label, r["build"].upper(), f'{r["base_cycles"]:,}', f'{r["z_cycles"]:,}',
                           *[f"{D(r[k]):.1f}" for k in ("base_us", "z_us")], f'{D(r["speedup"]):.2f}'])
    panels = (macro("ProductExtensionRows", full) + macro("ProductSampleRows", sample)
              + legacy(data) + hundred(data, timing, clocks))
    return {PREFIX + "comparisons.csv": csv_text(table), PREFIX + "panels.tex": panels}
