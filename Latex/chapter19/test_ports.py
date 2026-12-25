"""Assure the two load pipes, timers and clock boundaries stay distinguishable."""
from decimal import Decimal as D
from io import StringIO
import csv
import unittest
import ports_tables as ports
from summary import csv_text


class CumulativePorts(unittest.TestCase):
    def setUp(self):
        self.data = ports.read()

    def table(self, name):
        result = ports.render(self.data, csv_text)
        return list(csv.DictReader(StringIO(result["ports/" + name + ".csv"])))

    def test_scope_and_time(self):
        timer = self.table("timer")
        self.assertEqual(len(timer), 2 * len(ports.TIMER))
        for key, n in zip(ports.CASES, (27853338, 27880413)):
            timed = {r["core"]:r for r in timer if r["key"] == key}
            self.assertEqual({int(x["retired"]) for x in timed.values()}, {n})
            for c,r in timed.items():
                self.assertEqual(D(r["estimated_ms"]), D(r["cycles"])*D(r["ps"])/10**9)
                self.assertEqual(D(r["all_ms"]), D(r["cycles"])*D(r["all_ps"])/10**9)
                if c in ports.PARENT:
                    base = timed[ports.PARENT[c]]
                    gain = D(base["estimated_ms"])/D(r["estimated_ms"])
                    self.assertEqual(D(r["parent_speedup"]), round(gain, 8))
            if key == "gzu":
                self.assertEqual(int(timed["pqueue"]["cycles"])-int(timed["ptwin"]["cycles"]),213528)
                self.assertLess(D(timed["plink"]["estimated_ms"]),D(timed["ptag"]["estimated_ms"]))
                self.assertGreater(D(timed["plink"]["all_ms"]),D(timed["ptag"]["all_ms"]))

    def test_program_cohorts(self):
        times, totals = self.table("times"), self.table("totals")
        self.assertEqual(len(times), 45 * len(ports.MAIN))
        self.assertEqual(len(totals), 2 * len(ports.MAIN))
        for t in totals:
            runs = [r for r in times if (r["core"],r["opt"]) == (t["core"],t["opt"])]
            self.assertEqual(len(runs),22)
            self.assertIn("fir", {r["name"] for r in runs})
            self.assertNotIn("dsp", {r["name"] for r in runs})
            self.assertEqual(int(t["retired"]), {"o1":142662227, "o3":138590048}[t["opt"]])
            self.assertEqual(int(t["cycles"]),sum(int(r["cycles"]) for r in runs))
            self.assertEqual(D(t["estimated_ms"]),sum(D(r["estimated_ms"]) for r in runs))
            self.assertEqual(D(t["all_ms"]),sum(D(r["all_ms"]) for r in runs))

    def test_fault_injection(self):
        for name,keys in {
            "timing": ("electrical","clk_q","overall","netlist_sha256"),
            "hardware": ("image","result","retired","trace","group4","branchMiss","forwarded"),
            "observed": ("loads","issue1","retire1","idle4","last","whole_loads","whole_ramCommitted"),
            "fir": ("kernel_end","verified_outputs","cycles"),
            "kernel": ("successful","ordered_writes","clocks"),
            "bound": ("product","clocks"),
            "trace": ("bank","grant","port","response","retire"),
            "occupancy": ("trace","occupiedRows","pending"),
            "repeat": ("electrical","rtl_manifest_sha256","overall","cells","um2","r2r_from"),
            "relax": ("retired","trace","load2"),
        }.items():
            row = self.data[name][0]
            for key in keys:
                with self.subTest(data=name,field=key):
                    old,row[key] = row[key], "-1"
                    with self.assertRaises(ValueError):
                        ports.check(self.data)
                    row[key] = old

    def test_second_port_and_retime(self):
        for name,core,key,value in [
                ("probes","ptwin","grant_span","1"),
                ("responses","ptwin","address_parts","0"),
                ("responses","pfinish","simultaneous","0"),
                ("observed","pfinish","whole_simultaneous","99999999"),
                ("hardware","pslice","issued","1"),
                ("hardware","pfinish","contention","-1"),
                ("observed","pfinish","fetch","1")]:
            with self.subTest(table=name,core=core,field=key):
                row=next(r for r in self.data[name] if r["core"] == core)
                old,row[key]=row[key],value
                with self.assertRaises(ValueError):
                    ports.check(self.data)
                row[key]=old

    def test_missing_or_duplicate_runs(self):
        for name in ("hardware","observed","micro","probes","responses","kernel","bound","fir","repeat","relax"):
            with self.subTest(table=name):
                rows=self.data[name]
                saved=rows.pop()
                with self.assertRaises(ValueError):
                    ports.check(self.data)
                rows.append(rows[0])
                with self.assertRaises(ValueError):
                    ports.check(self.data)
                rows[-1]=saved

    def test_worked_comparisons(self):
        # Timer bound and integer clock budget for at least 2.4 IPC.
        bound = {int(r["load"]): int(r["clocks"]) for r in self.data["bound"]}
        retired = int(self.data["bound"][0]["retired"])
        self.assertEqual(retired * 5 // 12 - bound[2], 88556)
        self.assertLessEqual(bound[3] * 2, retired)
        self.assertGreater(bound[4] * 2, retired)
        self.assertEqual(round(D(retired) / bound[5], 4), D("1.7402"))

        # Use Ptag's time and Pfinish's cycles, both from the full O1 batch.
        totals = {r["core"]: r for r in self.table("totals") if r["opt"] == "o1"}
        target_ps = D(totals["ptag"]["estimated_ms"]) * 10**9 / int(totals["pfinish"]["cycles"])
        self.assertEqual(round(target_ps), 905)
        self.assertEqual(round(D(10**6) / D(totals["pfinish"]["clock_mhz"]) - target_ps), 181)

        # Faster filter at O3, slower whole program. O1 reverses the kernel choice.
        filt = {(r["core"], r["opt"]): r for r in self.table("filter")}
        twin, finish = filt["ptwin", "o3"], filt["pfinish", "o3"]
        self.assertLess(D(twin["estimated_us"]), D(finish["estimated_us"]))
        self.assertGreater(D(twin["full_us"]), D(finish["full_us"]))
        self.assertGreater(D(filt["ptwin", "o1"]["estimated_us"]),
                           D(filt["pfinish", "o1"]["estimated_us"]))
        outside = lambda r: int(r["full_cycles"]) - int(r["kernel_cycles"])
        self.assertEqual(outside(twin) - outside(finish), 1218)
