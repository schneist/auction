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
        # the points a reader of the article computed from the stored results with a script of their own (2026-12-22)
        row = lambda t, m: next(x for x in out[t] if x.startswith(f"| {m} |"))  # noqa: E731
        for m, queue, runs in (("qwen3-235b", "| -4.88 (", "| +21.19 | +26.45 | +22.71 | +17.69 ("), ("gemma3-27b", "| -16.21 (", "| +32.99 | +44.93 | +39.87 | +31.20 ("),
                               ("mistral-large-3", "| -11.18 (", "| +7.49 | +12.51 | +11.97 |"), ("glm-5", "| -13.51 (", "| +5.43 | +9.61 | +3.72 | +6.39 (")):
            self.assertIn(queue, row("queue", m), "the better simpler rule against the queue")
            self.assertIn(runs, row("runs", m), "each run alone")

    def test_a_rounded_zero_has_no_minus(self):
        self.assertEqual("-0.06 (-0.15 to 0.00)", i.pm((-0.06, -0.15, -0.0003)))


if __name__ == "__main__":
    unittest.main()
