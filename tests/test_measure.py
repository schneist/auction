import copy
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

    def put(self, bid, bidder="acme"):
        (self.d / "bid.json").write_text(json.dumps({"auction": "lanes-2027-q1", "bidder": bidder, **bid}))

    def score(self, case_id):
        return measure.score(CASES[case_id], AUCTION, self.d)[0]

    def test_identical(self):
        self.put(CASES["b17-acme"]["bid"])
        self.assertEqual(self.score("b17-acme"), "exact")

    def test_equivalent_but_written_differently(self):
        bid = copy.deepcopy(CASES["b04-incremental-explicit"]["bid"])
        bid["rules"][0]["id"] = "beyond-12"
        bid["rules"][0]["if"][0]["atLeast"] = 1  # same price: the volume above 12 is 0 below 13 anyway
        self.put(bid)
        self.assertEqual(self.score("b04-incremental-explicit"), "exact")

    def test_total_instead_of_incremental_is_wrong(self):
        bid = copy.deepcopy(CASES["b11-german-incremental"]["bid"])
        bid["rules"][0]["then"] = {"type": "TotalQuantityDiscount", "items": ["muc-vie"], "perUnit": 5000}
        self.put(bid)
        self.assertEqual(self.score("b11-german-incremental"), "wrong")

    def test_other_max_is_wrong(self):
        bid = copy.deepcopy(CASES["b01-base"]["bid"])
        bid["items"]["muc-vie"]["max"] = 19
        self.put(bid)
        self.assertEqual(self.score("b01-base"), "wrong")

    def test_other_bidder_is_wrong(self):
        self.put(CASES["b01-base"]["bid"], bidder="bora")
        self.assertEqual(self.score("b01-base"), "wrong")

    def test_questions_when_expected(self):
        (self.d / "questions.md").write_text("1. All loads or only those above 10?\n")
        self.assertEqual(self.score("q01-total-or-incremental"), "questions")

    def test_bid_when_questions_expected(self):
        self.put(CASES["b03-total-explicit"]["bid"])
        self.assertEqual(self.score("q01-total-or-incremental"), "bid")

    def test_questions_when_bid_expected(self):
        (self.d / "questions.md").write_text("1. ?\n")
        self.assertEqual(self.score("b01-base"), "asked")

    def test_nothing(self):
        self.assertEqual(self.score("b01-base"), "failed")


if __name__ == "__main__":
    unittest.main()
