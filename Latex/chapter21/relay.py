"""Read the Relay8 performance control and all three treatments from Chapter 20."""
import csv
from pathlib import Path

HERE = Path(__file__).resolve().parent
LAB = HERE.parent / "chapter20" / "relay"
LABELS = ["Off", "Value", "Name", "Both"]


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def data(name):
    with (LAB / (name + ".csv")).open(newline="") as f:
        return list(csv.DictReader(f))


def group(rows):
    single = [r for r in rows if r["case"] == "gzu" and r["mode"] == "cached" and r["harts"] == "1"]
    single.sort(key=lambda r: int(r["policy"]))
    require([r["policy"] for r in single] == list("0123"), "need four distinct one-hart controls")
    return single


def matched(groups, threads):
    runs, harts = group(groups), group(threads)
    require(len({(r["image"], r["source"]) for r in runs}) == 1, "different guest")
    require(len({(t["begin"], t["end"], t["body"]) for t in harts}) == 1, "timer moved")
    results = []
    for index, (r, t) in enumerate(zip(runs, harts)):
        n = int(t["timed"])
        c = int(t["clocks"])
        require(t["hart"] == "0" and r["timed"] == t["timed"] and
                n == 34359338 == int(t["end"]) - int(t["begin"]), "instructions")
        require(c == int(r["makespan"]) == int(t["last"]) - int(t["first"]) + 1 and
                t["ipc"] == r["ipc"] == f"{n / c:.9f}", "clock range")
        # The shared cache replay counter in groups.csv has a different scope.
        v, m, rv, rm, a, b, d, retries = [int(t[k]) for k in
            ("vp", "mr", "wrongV", "wrongR", "okV", "okR", "discarded", "replay")]
        require(min(v, m, rv, rm, a, b, d, retries) >= 0 and
                v + m == a + b + rv + rm + d and rv + rm == retries, "hart counters")
        require((v > 0) == bool(index & 1) and (m > 0) == bool(index & 2), "policy bits")
        results.append((c, n, v, m, retries))
    return results


def render(results):
    lines = []
    for i, (cycles, n, values, names, replays) in enumerate(results):
        change = cycles - results[0][0]
        lines.append(" & ".join([str(i), LABELS[i], f"{cycles:,}", f"{n / cycles:.4f}",
                       f"{change:+,}" if change else "0", f"{values:,}", f"{names:,}",
                       f"{replays:,}"]) + r" \\")
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    rows = matched(data("groups"), data("threads"))
    require((HERE / "modes.tex").read_text() == render(rows), "Relay8 rows changed")
    print("Checked four Relay8 settings with the same GU100 performance image.")
