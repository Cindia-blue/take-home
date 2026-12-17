import json
import unittest
from decimal import Decimal
from pathlib import Path
from scale_model import assumptions, break_even, calibrated_costs, project, simulate


class ScaleModelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.config = json.loads(Path(__file__).with_name("scenarios.json").read_text())
        source = Path(__file__).parent/cls.config["source_summary"]
        cls.measured = json.loads(source.read_text())
        cls.costs = calibrated_costs(cls.measured, {})

    def test_break_even_both_directions_and_no_advantage(self):
        cases = [
            ((100, 0, 1, 3), {"from": 50, "through": None}),
            ((100, 0, 3, 3), None),
            ((0, 100, 3, 1), {"from": 0, "through": 50}),
            ((0, 100, 1, 3), {"from": 0, "through": None}),
            ((100, 0, 3, 1), None),
        ]
        for args, expected in cases:
            with self.subTest(args=args):
                actual = break_even(*args)["proposed_nonworse_integer_starts"]
                self.assertEqual(actual, expected)
                if actual is not None:
                    for r in [actual["from"], actual["through"]]:
                        if r is not None:
                            pf, df, pl, dl = (Decimal(str(x)) for x in args)
                            self.assertLessEqual(pf+r*pl, df+r*dl)

    def test_exact_decimal_tie_in_both_break_even_directions(self):
        # Reviewer S01's original independent reproductions.
        self.assertEqual(break_even(0.07, 0, 0.01, 0.02)["proposed_nonworse_integer_starts"],
                         {"from": 7, "through": None})
        self.assertEqual(break_even(0, 0.58, 0.02, 0.01)["proposed_nonworse_integer_starts"],
                         {"from": 0, "through": 58})
        self.assertEqual(break_even(0.8, 0.1, 0.1, 0.2)["proposed_nonworse_integer_starts"],
                         {"from": 7, "through": None})
        self.assertEqual(break_even(0.1, 0.8, 0.2, 0.1)["proposed_nonworse_integer_starts"],
                         {"from": 0, "through": 7})

    def test_large_scale_uses_scalar_counts_and_updates(self):
        a = assumptions({"task_updates_per_task": 2, "harness_updates_per_harness": 3})
        r = project(100000, 100, 100, a, self.costs)
        self.assertEqual(r["logical_pairs"], 10000000)
        self.assertEqual(r["hypothetical_starts"], 1000000000)
        p, f = r["methods"]["proposed"], r["methods"]["full_prebuild"]
        self.assertEqual(p["initial_component_preparation_jobs"], 100100)
        self.assertEqual(p["component_update_jobs"], 200300)
        self.assertEqual(f["pair_update_assembly_jobs"], 50000000)

    def test_full_dedup_reduces_bytes_without_erasing_pair_work(self):
        no = project(20, 3, 1, assumptions({"full_prebuild_deduplication": 0}), self.costs)
        yes = project(20, 3, 1, assumptions({"full_prebuild_deduplication": 1}), self.costs)
        f0, f1 = [r["methods"]["full_prebuild"] for r in (no, yes)]
        self.assertLess(f1["initial_estimated_physical_bytes"], f0["initial_estimated_physical_bytes"])
        self.assertEqual(f0["initial_pair_assembly_jobs"], f1["initial_pair_assembly_jobs"])
        self.assertEqual(f0["initial_build_work_seconds"], f1["initial_build_work_seconds"])

    def test_contains_cases_where_proposed_loses(self):
        rows = simulate(self.config, self.measured)["scenarios"]
        cached = [r for r in rows if r["profile"] == "cached-dynamic-with-frequent-updates"]
        self.assertTrue(all(r["methods"]["dynamic"]["aggregate_preparation_work_seconds"]
                            < r["methods"]["proposed"]["aggregate_preparation_work_seconds"] for r in cached))
        self.assertTrue(any(r["lowest_modeled_work_method"] == "full_prebuild" for r in rows))

    def test_reject_invalid_and_unknown_assumptions(self):
        for changes in [{"dynamic_cache_hit_rate": 1.01}, {"concurrency": 0},
                        {"task_updates_per_task": -1}, {"concurrency": True},
                        {"full_prebuild_pair_assembly_seconds": float("nan")}, {"typo": 1}]:
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                assumptions(changes)


if __name__ == "__main__":
    unittest.main()
