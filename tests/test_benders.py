"""Benders over the supplier choice (auction/benders.py): the same optimum as the MIP on small pilot
rounds, a lower bound never above it, checked awards, and refusal where it does not apply."""
import json
import random
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

from auction import benders, winner  # noqa: E402
from auction.canonical import bid_hash  # noqa: E402
from test_tight import make_auction, random_bid, HAVE_HIGHS  # noqa: E402

try:
    import pyscipopt  # noqa: F401
    HAVE_SCIP = True
except ImportError:
    HAVE_SCIP = False


@unittest.skipUnless(HAVE_HIGHS, "highspy not installed")
class BendersTest(unittest.TestCase):
    def test_same_optimum_as_mip(self):
        from pilot import run_multi
        solved = 0
        for seed in range(1, 7):
            for n_sup, n_items in ((3, 2), (5, 3), (7, 4)):
                for policy in ("total", "incremental"):
                    for variant in ("A", "B"):
                        a, bids, rh, _ = run_multi.instance(seed, n_sup, n_items, policy, variant, 5, 5000.0)
                        case = (seed, n_sup, n_items, policy, variant)
                        self.assertIsNone(benders.applicable(a, bids), case)
                        mip = winner.solve(a, bids, rh)
                        info = {}
                        got = benders.solve(a, bids, rh, time_limit=60, info=info)
                        self.assertEqual(mip["status"], "optimal", case)
                        self.assertEqual(got["status"], "optimal", case)
                        self.assertEqual(got["total"], mip["total"], case)
                        self.assertLessEqual(info["bound"], mip["total"] + 1e-6, case)
                        self.assertEqual(winner.check_award(a, bids, rh, got, "award"), [], case)
                        solved += 1
        self.assertEqual(solved, 72)

    def test_fixed_quantities_get_the_cheapest_rules(self):
        """P10: s19 of seed 1 (30×50, variant A, total) with 59 units of i33 costs 59 × 27,543 (both
        discounts from 21 and from 41 fire). With the quantities fixed, HiGHS 1.16's presolve called
        3,096,792 optimal (the discount from 41 left out); winner.solve therefore solves such models
        without presolve."""
        from dataclasses import replace
        from pilot import run_multi
        a, bids, rh, _ = run_multi.instance(1, 30, 50, "total", "A", 5, 5000.0)
        one = [(e, b) for e, b in bids if e.bidder == "s19"]
        item = next(i for i in a.items if i.id == "i33")
        a1 = replace(a, items=(replace(item, quantity=59),))
        got = winner.solve(a1, one, rh, fixed_quantities={"s19": {"i33": 59}})
        self.assertEqual(got["status"], "optimal")
        self.assertEqual(got["total"], 59 * 27_543)
        self.assertEqual(got["winners"][0]["rules"], ["i33-from-21", "i33-from-41"])

    def test_item_bound_rows_keep_the_optimum(self):
        """Row (c) of winner._item_bound_rows cuts off no award: the optimum without it, priced with
        it, costs the same."""
        from pilot import run_multi
        for seed in range(1, 7):
            for n_sup, n_items in ((3, 2), (5, 3), (7, 4)):
                for policy in ("total", "incremental"):
                    a, bids, rh, _ = run_multi.instance(seed, n_sup, n_items, policy, "B", 5, 5000.0)
                    best = winner.solve(a, bids, rh)
                    q = {w["bidder"]: w["quantities"] for w in best["winners"]}
                    again = winner.solve(a, bids, rh, fixed_quantities=q, item_bounds=True)
                    self.assertEqual((again["status"], again["total"]), ("optimal", best["total"]),
                                     (seed, n_sup, n_items, policy))

    def test_gap_setting_never_claims_optimal(self):
        """With a relative gap HiGHS 1.16 reported gap 0 and a bound equal to an award 887 cents above
        the optimum (P7, seed 10, 10 x 10, variant B, total): such a run is gap-limit, and its bound is
        at most the optimum."""
        from pilot import run_multi
        a, bids, rh, _ = run_multi.instance(10, 10, 10, "total", "B", 5, 5000.0)
        exact = winner.solve(a, bids, rh)
        info = {}
        loose = winner.solve(a, bids, rh, info=info, settings={"mipGap": 1e-4, "threads": 1})
        self.assertEqual(exact["status"], "optimal")
        self.assertEqual(loose["status"], "gap-limit")
        self.assertLessEqual(info["bound"], exact["total"])
        self.assertLessEqual(loose["total"], exact["total"] * (1 + 1e-4))

    def test_refuses_other_rounds(self):
        rng = random.Random(3)
        refused = 0
        for _ in range(40):
            a = make_auction(3, 10)
            bids = []
            for s in range(3):
                got = random_bid(rng, a, f"b{s}", 3, 10)
                if got is not None:
                    bids.append((winner.Entry(f"b{s}", bid_hash(got[0]), got[0]), got[1]))
            why = benders.applicable(a, bids)
            if why is None:
                continue
            refused += 1
            with self.assertRaises(ValueError):
                benders.solve(a, bids, "r", time_limit=5)
        self.assertGreater(refused, 20)



@unittest.skipUnless(HAVE_HIGHS, "highspy not installed")
class AwardTest(unittest.TestCase):
    """winner.award, the `solve` command: Benders where it applies and is verified, else the MIP."""

    def test_benders_award_equals_mip(self):
        from pilot import run_multi
        for seed, n_sup, n_items, policy, variant in ((1, 5, 3, "total", "B"), (2, 7, 4, "incremental", "B"),
                                                      (3, 7, 4, "total", "A")):
            a, bids, rh, _ = run_multi.instance(seed, n_sup, n_items, policy, variant, 5, 5000.0)
            info = {}
            got = winner.award(a, bids, rh, info=info)
            mip = winner.solve(a, bids, rh)
            self.assertEqual(info["benders"], "optimal")
            self.assertEqual(got["status"], "optimal")
            self.assertEqual(got["total"], mip["total"])
            self.assertTrue(got["solver"]["name"].startswith("Benders"))
            self.assertTrue(got["solver"]["verified"][0].endswith("without presolve"))
            self.assertEqual(winner.check_award(a, bids, rh, got, "award"), [])

    def test_unverified_gives_a_bounded_award(self):
        from unittest import mock
        from pilot import run_multi
        a, bids, rh, _ = run_multi.instance(1, 5, 3, "total", "B", 5, 5000.0)
        info = {}
        with mock.patch.object(benders, "verify_master", return_value=([], "refused for the test")):
            got = winner.award(a, bids, rh, info=info)
        self.assertEqual(info["benders"], "unverified")
        self.assertEqual(got["status"], "time-limit")  # not proven: one check refused
        self.assertEqual(got["total"], winner.solve(a, bids, rh)["total"])
        self.assertLessEqual(got["bound"], got["total"])
        self.assertEqual(winner.check_award(a, bids, rh, got, "award"), [])

    def test_time_budget_gives_the_best_award_with_a_bound(self):
        """Pilot P11: past the budget, the best award found with a lower bound on the optimum that
        both solvers confirm; the tie rule does not apply. Instance: P10's 30x10, variant B, seed 3,
        not proven in 500 s; its best known total (P7-P10) is the floor for the bound."""
        from unittest import mock
        from pilot import run_multi
        a, bids, rh, _ = run_multi.instance(3, 30, 10, "total", "B", 5, 5000.0)
        best = min(r["spend"] for r in json.loads((ROOT / "pilot/results/p10-2026-12-07.json").read_text())["runs"]
                   if (r.get("seed"), r.get("items"), r.get("policy"), r.get("variant")) == (3, 10, "total", "B"))
        with mock.patch.object(winner, "AWARD_SECONDS", 2.0):
            got = winner.award(a, bids, rh, order=[e.bidder for e, _ in bids])
        self.assertEqual(got["status"], "time-limit")
        self.assertNotIn("ties", got)
        self.assertLessEqual(got["bound"], best)  # a lower bound of the optimum, never above it
        self.assertLess(got["bound"], got["total"])
        self.assertEqual(len(got["solver"]["boundBy"]), 2 if HAVE_SCIP else 1)
        self.assertEqual(winner.check_award(a, bids, rh, got, "award"), [])

    def test_time_budget_of_the_mip(self):
        from unittest import mock
        from pilot import run_multi
        a, bids, rh, _ = run_multi.instance(3, 30, 10, "total", "B", 5, 5000.0)
        info = {}
        with mock.patch.object(winner, "AWARD_SECONDS", 2.0), \
                mock.patch.object(benders, "applicable", return_value="refused for the test"):
            got = winner.award(a, bids, rh, info=info)
        self.assertEqual((info["benders"], got["solver"]["name"], got["status"]),
                         ("not applicable: refused for the test", "HiGHS", "time-limit"))
        self.assertLess(got["bound"], got["total"])
        self.assertEqual(winner.check_award(a, bids, rh, got, "award"), [])

    def test_check_award_wants_the_bound_exactly_when_not_proven(self):
        from pilot import run_multi
        a, bids, rh, _ = run_multi.instance(1, 5, 3, "total", "B", 5, 5000.0)
        good = winner.award(a, bids, rh)
        bounded = dict(good, status="time-limit", bound=good["total"] - 1)
        self.assertEqual(winner.check_award(a, bids, rh, bounded, "award"), [])
        for bad in (dict(good, status="time-limit"),                              # no bound
                    dict(good, bound=good["total"]),                              # bound on a proven award
                    dict(bounded, bound=good["total"] + 1),                       # above the total
                    dict(bounded, bound=-1), dict(bounded, bound=True), dict(bounded, bound=1.5),
                    dict(bounded, ties={"rule": "earliest submission", "order": [e.bidder for e, _ in bids]}),
                    dict(bounded, winners=[], total=0, bound=0)):
            self.assertNotEqual(winner.check_award(a, bids, rh, bad, "award"), [], bad.get("bound"))

    def test_other_rounds_use_the_mip(self):
        rng = random.Random(5)
        for _ in range(20):
            a = make_auction(3, 10)
            bids = []
            for s in range(3):
                got = random_bid(rng, a, f"b{s}", 3, 10)
                if got is not None:
                    bids.append((winner.Entry(f"b{s}", bid_hash(got[0]), got[0]), got[1]))
            if not bids or benders.applicable(a, bids) is None:
                continue
            info = {}
            got = winner.award(a, bids, "r", info=info)
            self.assertTrue(info["benders"].startswith("not applicable"))
            self.assertEqual(got["solver"]["name"], "HiGHS")
            return
        self.fail("no round that Benders refuses")

    def test_verify_master_refuses_a_bound_below_the_total(self):
        # min 5 c + eta, eta >= 3, eta + 2 c >= 4: optimum 4 (c = 0)
        master = {"cost": [5.0, 1.0], "lb": [0.0, 3.0], "ub": [1.0, float("inf")], "integer": 1,
                  "rows": [(4.0, {1: 1.0, 0: 2.0})]}
        ok, why = benders.verify_master(master, 4)
        self.assertIsNone(why)
        self.assertTrue(ok)
        ok, why = benders.verify_master(master, 5)
        self.assertIsNotNone(why)


if __name__ == "__main__":
    unittest.main()
