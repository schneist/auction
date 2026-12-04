import random
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

from auction import winner  # noqa: E402
import test_winner as tw  # noqa: E402

try:
    import highspy  # noqa: F401
    HAVE_HIGHS = True
except ImportError:
    HAVE_HIGHS = False
try:
    import pyscipopt  # noqa: F401
    HAVE_SCIP = True
except ImportError:  # optional: only for solver comparisons (pip install pyscipopt)
    HAVE_SCIP = False


def rounds(n, seed):
    rng = random.Random(seed)
    for _ in range(n):
        a, rd = tw.random_round(rng)
        yield a, tw.bids_of(rd, a)


@unittest.skipUnless(HAVE_HIGHS and HAVE_SCIP, "pyscipopt not installed")
class ScipTest(unittest.TestCase):
    def test_same_optimum_as_brute_force(self):
        n_opt = 0
        for case, (a, bids) in enumerate(rounds(120, 20261204)):
            award = winner.solve(a, bids, "r", backend="scip")
            best = tw.brute_force(a, bids)
            if best is None:
                self.assertEqual(award["status"], "infeasible", case)
                continue
            n_opt += 1
            self.assertEqual((award["status"], award["total"]), ("optimal", best), case)
            self.assertEqual(award["solver"]["name"], "SCIP")
            self.assertEqual(winner.check_award(a, bids, "r", award, "award.json"), [], case)
        self.assertGreater(n_opt, 40)


@unittest.skipUnless(HAVE_HIGHS, "highspy not installed")
class StartTest(unittest.TestCase):
    def test_start_from_a_feasible_allocation_keeps_the_optimum(self):
        n = 0
        for case, (a, bids) in enumerate(rounds(120, 20261205)):
            best = tw.brute_force(a, bids)
            if best is None:
                continue
            base = winner.solve(a, bids, "r")
            start = {w["bidder"]: w["quantities"] for w in base["winners"]}
            # a feasible but different start: everything each supplier can deliver
            everything = {e.bidder: {i: o.max for i, o in b.offers} for e, b in bids}
            for sq in (start, everything):
                info = {}
                award = winner.solve(a, bids, "r", start_quantities=sq, info=info)
                self.assertEqual(info["start"], "optimal", case)  # the start was built and handed over
                self.assertEqual((award["status"], award["total"]), ("optimal", best), case)
                self.assertEqual(winner.check_award(a, bids, "r", award, "award.json"), [], case)
            n += 1
        self.assertGreater(n, 40)


if __name__ == "__main__":
    unittest.main()
