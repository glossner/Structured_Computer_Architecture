"""Derive Chapter 19's 100-iteration tables from whole numbers."""
import re

from weighting_tables import macro, require, rows

LABELS = {"ci1": "Tag C1", "ci3": "Tag C3", "cz1": "Flow C1", "cz3": "Flow C3",
          "czu": "Flow CU", "gz2": "Flow G2", "gzu": "Flow GU", "scout": "Scout C3"}
KEYS = list(LABELS)[:-1]
CRC = ["seedcrc", "crclist", "crcmatrix", "crcstate", "crcfinal"]
GOLD = [[0xe9f5, 0xe714, 0x1fd7, 0x8e3a, 0x988c], [0x18f2, 0xe3c1, 0x0747, 0x8d84, 0x844d]]


def read():
    data = {}
    for name in ("references", "observed", "schedules"):
        data[name] = [{k: v if k in ("key", "core", "image", "trace", "arch", "version", "flags")
                       else int(v) for k, v in row.items()} for row in rows(f"coremark/{name}.csv")]
    data["ps"] = {}
    for study, field, name in [("throughput", "core", "tag"), ("products/flow", "name", "mulflow"),
                               ("blocks", "core", "scout")]:
        t, = [r for r in rows(study + "/timing.csv") if r[field] == name]
        data["ps"][name] = float(t["r2r"])
    return data


def validate(data):
    def check_order(name, expected):
        require([r["key"] for r in data[name]] == expected, name)
        return {r["key"]: r for r in data[name]}
    refs = check_order("references", KEYS + [k + "-validation" for k in KEYS])
    runs = check_order("observed", [*LABELS, "czu-validation", "gzu-validation"])
    models = check_order("schedules", KEYS)
    for k, r in refs.items():
        require([r[c] for c in CRC] == GOLD[k.endswith("-validation")], ("CRCs", k))
        require(r["arch"] == ("rv32i" if k.startswith("ci") else "rv32i_zmmul"), k)
        require(0 < r["begin"] < r["end"] < r["retired"] and r["text"] > 0, k)
        require(re.fullmatch("[0-9a-f]{64}", r["image"]), k)
        primary = refs[k.split("-")[0]]
        require(all(r[f] == primary[f] for f in ("version", "flags")), ("flags", k))
    for k, r in runs.items():
        a = refs["ci3" if k == "scout" else k]
        core = "scout" if k == "scout" else "tag" if k.startswith("ci") else "mulflow"
        require(r["core"] == core and r["image"] == a["image"], ("binary", k))
        require(re.fullmatch("[0-9a-f]{64}", r["trace"]), k)
        require((r["begin"], r["end"]) == (a["begin"], a["end"]), ("interval", k))
        n, c = r["retired"], r["cycles"]
        require(n == a["end"] - a["begin"] and 0 < n <= 4*c, k)
        require(0 < r["first"] <= r["last"] <= r["total"] and c == r["last"]-r["first"]+1, k)
        for word, count in [("issue", r["grants"]), ("retire", n)]:
            hist = [r[word + str(i)] for i in range(5)]
            require(min(hist) >= 0 and sum(hist) == c and
                    sum(i*t for i, t in enumerate(hist)) == count, (word, k))
        require(sum(r[f"idle{i}"] for i in range(6)) == r["retire0"], ("idle", k))
        require(r["noPending"] + r["none"] == r["issue0"], ("issue0", k))
        require(r["loads"] + r["stores"] == r["memEnd"] and
                -r["split"] <= r["memEnd"]-r["access"] <= r["forwardedTotal"], ("memory", k))
        require((r["products"] > 0) == (core == "mulflow"), k)
        require(0 <= r["mulEntries"] <= r["mulWords"] <= n and
                0 <= r["mulControls"] <= r["mulWords"], ("helper", k))
    require(runs["ci3"]["trace"] == runs["scout"]["trace"], "same Tag/Scout stream")
    for k, m in models.items():
        require(m["roi"] == runs[k]["retired"], ("trace", k))
        require(0 < m["chain"] <= m["floorAlu2"] <= m["floor"] <= runs[k]["cycles"], ("bounds", k))
        require(m["floor"] <= m["head"] and m["floorAlu2"] <= m["headAlu2"], k)
        if k.startswith("ci"):
            require(m["headAlu2"] == m["head"] and m["load4"] == m["both4"], k)
        for probe in ("p6", "p4"):
            require(sum(m[probe+t] for t in ("Zero", "Store", "Port", "Read")) == runs[k]["loads"],
                    ("preview accounting", k))
        require(all(4*v >= m["roi"] for t, v in m.items()
                    if not t.startswith(("p6", "p4")) and
                    t not in ("key", "roi", "floor", "floorAlu2", "chain")), ("width", k))
    return refs, runs, models


def render(data):
    refs, runs, models = validate(data)
    timed, whole, mix, lost, bounds, choices = [], [], [], [], [], []
    for k, label in LABELS.items():
        r = runs[k]
        a = refs["ci3" if k == "scout" else k]
        n, c = r["retired"], r["cycles"]
        ps = data["ps"][r["core"]]
        timed.append([label, f"{a['text']:,}", f"{n:,}", f"{c:,}", f"{n/c:.4f}", f"{c*ps/1e9:.3f}"])
        whole.append([label, f"{a['retired']:,}", f"{r['total']:,}", f"{a['retired']/r['total']:.4f}",
                      f"{r['total']*ps/1e9:.3f}"])
        mix.append([label, *[f"{100*r[f]/n:.1f}" for f in ("loads", "stores", "products", "controls")],
                    f"{1000*r['redirects']/n:.1f}", f"{100*r['rob']/c:.1f}", f"{100*r['issue0']/c:.1f}"])
        lost.append([label, *[f"{100*r[f'idle{i}']/c:.1f}" for i in range(6)],
                     f"{100*(c-r['retire0'])/c:.1f}"])
        if k in models:
            m = models[k]
            bounds.append([label, f"{n/c:.3f}", *[f"{n/m[f]:.3f}" for f in
                           ("chain", "floor", "head", "uniform4", "onePort", "unit")]])
            choices.append([label, *[f"{n/m[f]:.3f}" for f in
                            ("head", "headAlu2", "probe6", "probe4", "load4", "both4", "both2", "fast")]])
    return "".join(macro("Hundred" + name, table) for name, table in
                   [("Timed", timed), ("Whole", whole), ("Mix", mix), ("Idle", lost),
                    ("Bounds", bounds), ("Changes", choices)])
