"""`repeat` on a sum requirement: an item counts with what it takes until accepted (value x PPM / rate, rounded up)."""
import copy
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from auction import winner  # noqa: E402
from auction.admit import parse_measured  # noqa: E402
from auction.model import parse_auction, parse_bid  # noqa: E402
from test_requirements import AUCTION, HAVE_HIGHS, auction, bid, entries  # noqa: E402

SLOW = bid("slow", (59, 47100, 1000000), (26, 21400, 900000))    # report until accepted: 23778 ms; 70878 ms together
FAST = bid("fast", (704, 25400, 1000000), (212, 8300, 1000000))
FLAKY = bid("flaky", (20, 30000, 450000), (26, 21400, 900000))   # fix until accepted: 66667 ms


def repeated(amount=None, deadline=60000, repeat="success-ppm"):
    a = copy.deepcopy(AUCTION)
    r = {"id": "deadline", "attribute": "millis", "combine": "sum", "max": deadline, "items": ["fix", "report"], "repeat": repeat}
    if amount is not None:
        r["overCost"] = {"per": 1000, "amount": amount}
    a["requirements"] = [r]
    return a


def who(award):
    return {i: w["bidder"] for w in award["winners"] for i in w["quantities"]}


@unittest.skipUnless(HAVE_HIGHS, "highspy not installed")
class Repeat(unittest.TestCase):
    def test_lateness_counts_the_repetitions(self):
        a = auction(repeated(10))
        bids = entries(a, SLOW, FAST)
        award = winner.solve(a, bids, "r")
        self.assertEqual(who(award), {"fix": "slow", "report": "slow"})   # 85 + 11 x 10 beats slow-fast at 271
        self.assertEqual(award["over"], {"deadline": 11})                 # 70.878 s, not the 68.5 s of one attempt each
        self.assertEqual(winner.check_award(a, bids, "r", award, "award"), [])

    def test_a_flaky_bidder_keeps_the_stage_only_while_time_is_cheap(self):
        cheap, dear = auction(repeated(10)), auction(repeated(100))
        award = winner.solve(cheap, entries(cheap, FLAKY, FAST), "r")
        self.assertEqual(who(award), {"fix": "flaky", "report": "flaky"})  # 46 + 31 x 10; nobody set a minimum rate
        self.assertEqual(award["over"], {"deadline": 31})                  # 66.667 + 23.778 s
        award = winner.solve(dear, entries(dear, FLAKY, FAST), "r")
        self.assertEqual(who(award), {"fix": "fast", "report": "flaky"})   # 730 on time beats 46 + 3100
        self.assertEqual(award["over"], {})

    def test_a_hard_deadline_counts_them_too(self):
        bids_of = lambda a: entries(a, SLOW, FAST)  # noqa: E731
        plain = copy.deepcopy(repeated(deadline=69000))
        del plain["requirements"][0]["repeat"]
        plain["requirements"].append({"id": "reliable", "attribute": "success-ppm", "combine": "product", "min": 1, "items": ["fix", "report"]})
        a = auction(plain)
        self.assertEqual(who(winner.solve(a, bids_of(a), "r")), {"fix": "slow", "report": "slow"})   # 68.5 s per attempt
        a = auction(repeated(deadline=69000))
        award = winner.solve(a, bids_of(a), "r")
        self.assertEqual(who(award), {"fix": "slow", "report": "fast"})                              # 70.878 s is too late
        self.assertEqual(winner.check_award(a, bids_of(a), "r", award, "award"), [])

    def test_check_rejects_the_count_of_single_attempts(self):
        a = auction(repeated(10))
        bids = entries(a, SLOW, FAST)
        forged = dict(winner.solve(a, bids, "r"), over={"deadline": 9})
        self.assertEqual([i.code for i in winner.check_award(a, bids, "r", forged, "award")], ["InvalidAward"])

    def test_a_measured_rate_counts(self):
        a = auction(repeated(10))
        bids = entries(a, SLOW, FAST)
        measured = {"slow": {"report": {"success-ppm": 500000}}}          # report until accepted: 42.8 s
        self.assertEqual(parse_measured(measured, a, {e.bidder: b for e, b in bids}), [])
        award = winner.solve(a, bids, "r", measured=measured)
        self.assertEqual(who(award), {"fix": "slow", "report": "fast"})   # slow-slow would be 85 + 30 x 10
        self.assertEqual(winner.check_award(a, bids, "r", award, "award"), [])


class Language(unittest.TestCase):
    def test_counted_value_rounds_up(self):
        a = auction(repeated(10))
        (_, slow), = entries(a, SLOW)
        r = a.requirements[0]
        self.assertEqual(winner.counted_value(r, slow.offer("report")), 23778)   # 21400 / 0.9 = 23777.8
        self.assertEqual(winner.counted_value(r, slow.offer("fix")), 47100)

    def test_the_bid_states_the_rate(self):
        a = auction(repeated(10))
        b = copy.deepcopy(SLOW)
        del b["items"]["report"]["attributes"]["success-ppm"]
        self.assertEqual([i.code for i in parse_bid(b, a)[1]], ["MissingAttribute"])

    def test_only_a_sum_repeats_and_only_by_a_rate(self):
        product = copy.deepcopy(AUCTION)
        product["requirements"][1]["repeat"] = "millis"
        itself = repeated(10, repeat="millis")
        summed = repeated(10, repeat="tokens")
        summed["requirements"].append({"id": "budget", "attribute": "tokens", "combine": "sum", "max": 5, "items": ["fix"]})
        for data in (product, itself):
            self.assertEqual([i.code for i in parse_auction(data)[1]], ["InvalidValue"])
        self.assertIn("InvalidValue", [i.code for i in parse_auction(summed)[1]])


if __name__ == "__main__":
    unittest.main()
