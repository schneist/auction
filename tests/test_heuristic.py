"""The greedy start (auction/heuristic.py): a valid cover, and a start never changes the optimum."""
import random
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

from auction.canonical import bid_hash  # noqa: E402
from auction.heuristic import greedy_start  # noqa: E402
from auction import winner  # noqa: E402
from test_tight import make_auction, random_bid, HAVE_HIGHS  # noqa: E402


@unittest.skipUnless(HAVE_HIGHS, "highspy not installed")
class GreedyStartTest(unittest.TestCase):
    def test_cover_and_same_optimum(self):
        rng = random.Random(7)
        started = 0
        for case in range(120):
            quantity = rng.randint(5, 25)
            a = make_auction(3, quantity)
            bids = []
            for s in range(rng.randint(2, 4)):
                got = random_bid(rng, a, f"b{s}", 3, quantity)
                if got is not None:
                    data, b = got
                    bids.append((winner.Entry(f"b{s}", bid_hash(data), data), b))
            if not bids:
                continue
            start = greedy_start(a, [(e.bidder, b) for e, b in bids])
            if start is None:
                continue
            offers = {e.bidder: dict(b.offers) for e, b in bids}
            for it in a.items:
                self.assertEqual(sum(q.get(it.id, 0) for q in start.values()), it.quantity, case)
            for bidder, q in start.items():
                for item, n in q.items():
                    self.assertLessEqual(n, offers[bidder][item].max, case)
            plain = winner.solve(a, bids, "r")
            info = {}
            with_start = winner.solve(a, bids, "r", start_quantities=start, info=info)
            self.assertEqual(plain["status"], with_start["status"], case)
            if plain["status"] == "optimal":
                self.assertEqual(plain["total"], with_start["total"], case)
                self.assertEqual(winner.check_award(a, bids, "r", with_start, "award.json"), [], case)
                started += info.get("start") == "optimal"
        self.assertGreater(started, 40)


if __name__ == "__main__":
    unittest.main()
