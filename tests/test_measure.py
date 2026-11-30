import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "measure"))

from auction.model import parse_auction  # noqa: E402
import run as measure  # noqa: E402

AUCTION = parse_auction(json.loads((ROOT / "examples/lanes/auction.json").read_text()))[0]
CASES = {c["id"]: c for c in json.loads((ROOT / "measure/cases.json").read_text())["cases"]}


class ScoreTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.d = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def bid(self, expr, bidder="acme"):
        (self.d / "bid.json").write_text(json.dumps({"auction": "lanes-2027-q1", "bidder": bidder, "bid": expr}))

    def test_order_of_branches_does_not_matter(self):
        case = CASES["l03-acme"]
        expr = json.loads(json.dumps(case["bid"]))
        expr["bids"].reverse()
        expr["bids"][1]["bids"].reverse()
        self.bid(expr)
        self.assertEqual(measure.score(case, AUCTION, self.d)[0], "exact")

    def test_nested_same_operator_is_flattened(self):
        case = CASES["l09-xor-three"]
        a, b, c = case["bid"]["bids"]
        self.bid({"type": "Xor", "bids": [a, {"type": "Xor", "bids": [b, c]}]})
        self.assertEqual(measure.score(case, AUCTION, self.d)[0], "exact")

    def test_other_price_is_wrong(self):
        case = CASES["l01-per-load"]
        self.bid({"type": "Atomic", "bundle": {"muc-vie": 10}, "price": 95000})
        self.assertEqual(measure.score(case, AUCTION, self.d)[0], "wrong")

    def test_xor_instead_of_or_is_wrong(self):
        case = CASES["l05-or-two"]
        self.bid(dict(case["bid"], type="Xor"))
        self.assertEqual(measure.score(case, AUCTION, self.d)[0], "wrong")

    def test_other_bidder_is_wrong(self):
        case = CASES["l01-per-load"]
        self.bid(case["bid"], bidder="bora")
        self.assertEqual(measure.score(case, AUCTION, self.d)[0], "wrong")

    def test_questions_when_expected(self):
        (self.d / "questions.md").write_text("1. How many loads exactly?\n")
        self.assertEqual(measure.score(CASES["q01-about"], AUCTION, self.d)[0], "questions")

    def test_bid_when_questions_expected(self):
        self.bid({"type": "Atomic", "bundle": {"muc-vie": 10}, "price": 950000})
        self.assertEqual(measure.score(CASES["q01-about"], AUCTION, self.d)[0], "bid")

    def test_questions_when_bid_expected(self):
        (self.d / "questions.md").write_text("1. ?\n")
        self.assertEqual(measure.score(CASES["l01-per-load"], AUCTION, self.d)[0], "asked")

    def test_nothing(self):
        self.assertEqual(measure.score(CASES["l01-per-load"], AUCTION, self.d)[0], "failed")


if __name__ == "__main__":
    unittest.main()
