"""Check that a faster CoreMark run cannot silently change a control."""
import unittest
from stride64_tables import check, read


class StrideTests(unittest.TestCase):
    def setUp(self):
        self.d = read()

    def edit(self, table, field, value, **where):
        r, = [row for row in self.d[table] if all(row[k] == v for k,v in where.items())]
        r[field] = value
        with self.assertRaises(ValueError):
            check(self.d)

    def test_unchanged(self):
        check(self.d)

    def test_specific_validation_image(self):
        self.edit("observed","image","0"*64,core="spark64",key="gzu-validation")

    def test_timer_edge(self):
        self.edit("observed","last","42",core="jet64",key="gzu")

    def test_loss_partition(self):
        self.edit("issue","unavailable","0",core="glide64")

    def test_clock_boundary(self):
        self.edit("timing","overall","900",name="spark64")

    def test_fir(self):
        self.edit("fir","verified_outputs","1023",core="prism64",opt="o3")

    def test_filter_cycles(self):
        self.edit("fir","kernel_cycles","6189",core="spark64",opt="o3")

    def test_product_recurrence(self):
        self.edit("products","adjacent_grant_gaps","6*4095",core="spark64",name="recurrence")

    def test_confirmed_grants(self):
        self.edit("memory","gaps","2x127",core="spark64",wait="0",region="dependent_loads")

    def test_rename_count(self):
        self.edit("manifest","prf","80",core="trim64")

    def test_pointer_study(self):
        self.edit("linked","load_chain","0",name="core_bench_list")

    def test_model_set(self):
        self.d["bounds"].pop()
        with self.assertRaises(ValueError):
            check(self.d)
