"""agents/intervalle.py: the intervals from drawing the rounds again, against cases known from another way."""
import statistics
import sys
import unittest
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parent.parent / "agents")]
import intervalle as i  # noqa: E402


class Intervals(unittest.TestCase):
    def test_a_share_of_single_answers_has_the_width_of_the_binomial(self):
        n = 100
        p, lo, hi = i.ratio([1, 0] * (n // 2), [1] * n, i.draws(n))
        self.assertEqual(50, p)
        self.assertTrue(19 <= hi - lo <= 20.5, "2 * 1.96 * 5 points")

    def test_answers_of_a_round_stay_together(self):
        n = 100
        one, ten = (i.ratio([k, 0] * (n // 2), [k] * n, i.draws(n)) for k in (1, 10))
        self.assertEqual(one, ten, "ten equal answers a round say no more than one")

    def test_rounds_that_all_agree_leave_no_width(self):
        self.assertEqual((25, 25, 25), i.ratio([1] * 30, [4] * 30, i.draws(30)))

    def test_the_median_is_the_median_of_the_answers_drawn(self):
        rounds = [f"r{k}" for k in range(7)]
        rows = [{"bidder": "m", "rule": "x", "case": f"r{k % 7}-k{k}-x", "statedValueOfTruePct": (37 * k) % 101} for k in range(20)]
        w = i.draws(7)[:300]
        naive = [statistics.median([r["statedValueOfTruePct"] for r in rows for _ in range(d[int(r["case"][1])])]) for d in w]
        self.assertEqual((statistics.median(r["statedValueOfTruePct"] for r in rows), *i.interval(naive)),
                         i.median({"rows": rows}, "m", "x", rounds, w), "weighted median against repeated answers")

    def test_the_tables_agree_with_those_of_the_article(self):
        out = i.tables()   # asserts the second ways of the docstring
        self.assertEqual(8, len(out["strict"]) - 2)


if __name__ == "__main__":
    unittest.main()
