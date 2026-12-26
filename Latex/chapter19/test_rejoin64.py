"""Reject changes to the workload, hardware or event accounting."""
import unittest

from rejoin64_tables import check, check_regeneration, check_revisions, check_sensitivity, check_retiming, read


class RejoinTests(unittest.TestCase):
    def setUp(self):
        self.data = read()

    def validate(self):
        timing, *_ = check(self.data)
        check_regeneration(self.data, timing)
        check_revisions(self.data)
        check_sensitivity(self.data)
        check_retiming(self.data)

    def reject(self, table, field, value, **where):
        row, = (r for r in self.data[table] if all(r[k] == v for k,v in where.items()))
        row[field] = value
        with self.assertRaises(ValueError):
            self.validate()

    def test_complete(self):
        self.validate()

    def test_preserve_parent(self):
        self.reject("manifest","spareRead","0",core="pivot64")

    def test_cumulative_features(self):
        self.reject("manifest","reads","1",core="bridge64")

    def test_retirement_digest(self):
        self.reject("observed","trace","0"*64,core="rejoin64",key="gzu-validation")

    def test_timer_edges(self):
        self.reject("observed","last","0",core="splice64",key="gzu")

    def test_redirect_ownership(self):
        self.reject("events","whole_surviving","9999999",core="rejoin64",key="gzu")

    def test_adjacent_prefix(self):
        self.reject("events","borrowed","0",core="weave64",key="gzu")

    def test_grant_partition(self):
        self.reject("issue","redirect","1",core="chain64")

    def test_mapped_period(self):
        self.reject("timing","r2r","10",name="reach64")

    def test_compiled_filter(self):
        self.reject("fir","verified_outputs","1023",core="bridge64",opt="o3")

    def test_fir_handoffs(self):
        self.reject("intervals","second","1",core="shelter64",opt="o1")

    def test_mapped_input(self):
        self.reject("regeneration","measured","f"*64,core="pivot64")

    def test_model_drift(self):
        self.reject("floor","floor_clocks","1",rule="spark",window="64",other="5")

    def test_checkpoint_parent(self):
        self.reject("revisions","base","0"*40,core="chain64")

    def test_mixed_cohort(self):
        self.reject("sensitivity","retired","27853338",key="gzu-validation",ordinary="5",
                    plan="rotate",capacity="128")

    def test_handoff_equivalence(self):
        self.reject("ports","rob_block","0",core="pivot64",opt="o3")
