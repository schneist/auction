"""A requirement that may be exceeded at a cost per started step (overCost): lateness that costs by the second."""
import copy
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from auction import winner  # noqa: E402
from auction.cli import main  # noqa: E402
from auction.model import parse_auction  # noqa: E402
from test_requirements import AUCTION, HAVE_HIGHS, auction, bid, entries  # noqa: E402

SLOW = bid("slow", (59, 47100, 1000000), (26, 21400, 1000000))    # 68.5 s together, 85 in all
FAST = bid("fast", (704, 25400, 1000000), (212, 8300, 1000000))   # 33.7 s together, 916 in all


def with_over(per, amount, deadline=60000):
    a = copy.deepcopy(AUCTION)
    a["requirements"] = [{"id": "deadline", "attribute": "millis", "combine": "sum", "max": deadline, "items": ["fix", "report"],
                          "overCost": {"per": per, "amount": amount}},
                         {"id": "reliable", "attribute": "success-ppm", "combine": "product", "min": 500000, "items": ["fix", "report"]}]
    return a


def who(award):
    return {i: w["bidder"] for w in award["winners"] for i in w["quantities"]}


@unittest.skipUnless(HAVE_HIGHS, "highspy not installed")
class Over(unittest.TestCase):
    def test_cheap_lateness_is_taken_and_counted_by_started_steps(self):
        a = auction(with_over(1000, 10))                 # 10 per started second late
        bids = entries(a, SLOW, FAST)
        award = winner.solve(a, bids, "r")
        self.assertEqual(who(award), {"fix": "slow", "report": "slow"})   # 85 + 9 x 10 beats every on-time award
        self.assertEqual(award["over"], {"deadline": 9})                  # 8.5 s late: nine started seconds
        self.assertEqual(winner.over_cost(a, award["over"]), 90)
        self.assertEqual(winner.check_award(a, bids, "r", award, "award"), [])

    def test_dear_lateness_is_avoided(self):
        a = auction(with_over(1000, 100))                # 100 per started second: 900 for slow-slow
        bids = entries(a, SLOW, FAST)
        award = winner.solve(a, bids, "r")
        self.assertEqual(who(award), {"fix": "slow", "report": "fast"})   # 55.4 s, 271
        self.assertEqual(award["over"], {})
        self.assertEqual(winner.check_award(a, bids, "r", award, "award"), [])

    def test_a_little_late_can_beat_on_time(self):
        a = auction(with_over(1000, 100, deadline=55000))  # slow-fast is 0.4 s late: one started second
        bids = entries(a, SLOW, FAST)
        award = winner.solve(a, bids, "r")
        self.assertEqual(who(award), {"fix": "slow", "report": "fast"})   # 271 + 100 beats fast-slow at 730
        self.assertEqual(award["over"], {"deadline": 1})

    def test_check_rejects_a_wrong_count(self):
        a = auction(with_over(1000, 10))
        bids = entries(a, SLOW, FAST)
        award = winner.solve(a, bids, "r")
        for wrong in ({"deadline": 8}, {}, None):
            forged = copy.deepcopy(award)
            if wrong is None:
                del forged["over"]
            else:
                forged["over"] = wrong
            self.assertEqual([i.code for i in winner.check_award(a, bids, "r", forged, "award")], ["InvalidAward"], wrong)

    def test_over_only_with_an_overcost(self):
        a = auction()
        bids = entries(a, SLOW, FAST)
        award = dict(winner.solve(a, bids, "r"), over={})
        self.assertEqual([i.code for i in winner.check_award(a, bids, "r", award, "award")], ["InvalidAward"])

    def test_language(self):
        for change, code in (({"overCost": {"per": 0, "amount": 1}}, "OutOfRange"), ({"overCost": {"per": 1000}}, "MissingField"),
                             ({"overCost": {"per": 1000, "amount": 5}, "missCost": 7}, "InvalidValue")):
            a = with_over(1000, 10)
            a["requirements"][0].update(change)
            _, issues = parse_auction(a)
            self.assertEqual([i.code for i in issues], [code], change)
        a = with_over(1000, 10)
        a["requirements"][1]["overCost"] = {"per": 1, "amount": 1}       # not for a product
        _, issues = parse_auction(a)
        self.assertEqual([i.code for i in issues], ["InvalidValue"])

    def test_report(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            (d / "auction.json").write_text(json.dumps(with_over(1000, 10)))
            for b in (SLOW, FAST):
                (d / "bids" / b["bidder"]).mkdir(parents=True)
                (d / "bids" / b["bidder"] / "bid.json").write_text(json.dumps(b))
                main(["confirm", str(d / "auction.json"), str(d / "bids" / b["bidder"] / "bid.json"), str(d / "bids" / b["bidder"] / "confirm.txt")], io.StringIO(), io.StringIO())
            args = [str(d / "auction.json"), str(d / "round.json")]
            self.assertEqual(main(["close", args[0], str(d / "bids"), args[1]], io.StringIO(), io.StringIO()), 0)
            self.assertEqual(main(["solve", *args, str(d / "award.json")], io.StringIO(), io.StringIO()), 0)
            out = io.StringIO()
            self.assertEqual(main(["report", *args, str(d / "award.json")], out, io.StringIO()), 0)
            self.assertIn("exceeded by 9 x 1000 (started), counted at 0.0090 USD", out.getvalue())
            self.assertIn("with the payments 0.0175 USD", out.getvalue())


if __name__ == "__main__":
    unittest.main()
