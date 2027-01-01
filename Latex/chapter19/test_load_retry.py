import csv
from pathlib import Path
import unittest

import check_load_retry as retry


class LoadRetry(unittest.TestCase):
    def test_two_chains(self):
        with (Path(__file__).parent / "replay/load_retry.csv").open() as src:
            rows = list(csv.DictReader(src))
        self.assertEqual(len(rows), 18)
        self.assertEqual(len({row["stream"] for row in rows}), 1)
        self.assertEqual(len({row["signature"] for row in rows}), 1)
        timing = {}
        for row in rows:
            wait, ordered = int(row["wait"]), int(row["ordered"])
            self.assertEqual(int(row["attempts"]), 14 if ordered or wait else 8)
            self.assertEqual(int(row["grants"]), 8)
            times = tuple(int(row[k]) for k in ("first", "lane", "survives", "retired_at"))
            self.assertEqual(timing.setdefault((wait, ordered), times), times)
        self.assertEqual(len(timing), 6)
        self.assertEqual(timing[0, 1], (11, 2, 17, 23))
        self.assertEqual(timing[0, 0], (11, 2, 11, 17))

    def test_match_cancel_to_prior_edge_and_lane(self):
        def edge(cycle, pcs="-,-,-,-", mask="0"):
            return dict(cycle=str(cycle), retry_previous=mask, issue_pcs=pcs)

        events = [edge(i) for i in range(1, 11)]
        events.extend([edge(11, "80000050,80000054,80000028,8000002c"), edge(12, mask="12")])
        selected, canceled = retry.read_attempts(events)
        self.assertEqual(selected[retry.EXAMPLE], [(11, 2)])
        self.assertEqual(canceled, {(11, 2), (11, 3)})
        with self.assertRaisesRegex(ValueError, "empty lane"):
            retry.read_attempts(events + [edge(13, mask="12")])
