import copy
import io
import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from auction.canonical import bid_hash, canonical  # noqa: E402
from auction.cli import main  # noqa: E402
from auction.explain import explain  # noqa: E402
from auction.model import load_json, max_value, parse_auction, parse_bid  # noqa: E402

EX = ROOT / "examples" / "lanes"
AUCTION_DATA = json.loads((EX / "auction.json").read_text())
BID_DATA = json.loads((EX / "bids" / "acme" / "bid.json").read_text())


def auction(data=None):
    a, issues = parse_auction(data if data is not None else AUCTION_DATA)
    assert not issues, issues
    return a


def codes(issues):
    return sorted(i.code for i in issues)


def atomic(bundle, price):
    return {"type": "Atomic", "bundle": bundle, "price": price}


def bid_with(expr, **top):
    data = {"auction": "lanes-2027-q1", "bidder": "acme", "bid": expr}
    data.update(top)
    return data


class AuctionTest(unittest.TestCase):
    def test_example_is_valid(self):
        a = auction()
        self.assertEqual(a.id, "lanes-2027-q1")
        self.assertEqual(len(a.items), 3)

    def test_unknown_and_missing_fields(self):
        data = copy.deepcopy(AUCTION_DATA)
        data["extra"] = 1
        del data["title"]
        _, issues = parse_auction(data)
        self.assertEqual(codes(issues), ["MissingField", "UnknownField"])

    def test_duplicate_item(self):
        data = copy.deepcopy(AUCTION_DATA)
        data["items"].append(dict(data["items"][0]))
        _, issues = parse_auction(data)
        self.assertEqual(codes(issues), ["DuplicateItem"])

    def test_unknown_operator(self):
        data = copy.deepcopy(AUCTION_DATA)
        data["rules"]["operators"] = ["Xor", "And"]
        _, issues = parse_auction(data)
        self.assertEqual(codes(issues), ["InvalidValue"])

    def test_bad_kind_and_currency(self):
        data = copy.deepcopy(AUCTION_DATA)
        data["kind"] = "lottery"
        data["currency"] = "eur"
        _, issues = parse_auction(data)
        self.assertEqual(codes(issues), ["InvalidValue", "InvalidValue"])


class BidTest(unittest.TestCase):
    def check(self, data):
        return parse_bid(data, auction())

    def test_example_is_valid(self):
        bid, issues = self.check(BID_DATA)
        self.assertEqual(issues, [])
        self.assertEqual(bid.bidder, "acme")
        self.assertEqual(max_value(bid.expr), 1700000 + 200000)

    def test_unknown_item(self):
        _, issues = self.check(bid_with(atomic({"muc-ber": 1}, 100)))
        self.assertEqual(codes(issues), ["UnknownItem"])

    def test_quantity_out_of_range(self):
        for q in (0, -1, 21):
            _, issues = self.check(bid_with(atomic({"muc-vie": q}, 100)))
            self.assertEqual(codes(issues), ["OutOfRange"], q)

    def test_price_must_be_positive_integer(self):
        _, issues = self.check(bid_with(atomic({"muc-vie": 1}, 0)))
        self.assertEqual(codes(issues), ["OutOfRange"])
        _, issues = self.check(bid_with(atomic({"muc-vie": 1}, "100")))
        self.assertEqual(codes(issues), ["WrongType"])

    def test_bool_is_not_an_integer(self):
        _, issues = self.check(bid_with(atomic({"muc-vie": True}, 100)))
        self.assertEqual(codes(issues), ["WrongType"])
        _, issues = self.check(bid_with(atomic({"muc-vie": 1}, True)))
        self.assertEqual(codes(issues), ["WrongType"])

    def test_empty_bundle(self):
        _, issues = self.check(bid_with(atomic({}, 100)))
        self.assertEqual(codes(issues), ["EmptyList"])

    def test_operator_needs_two_bids(self):
        _, issues = self.check(bid_with({"type": "Xor", "bids": [atomic({"muc-vie": 1}, 1)]}))
        self.assertEqual(codes(issues), ["EmptyList"])

    def test_unknown_type(self):
        _, issues = self.check(bid_with({"type": "And", "bids": []}))
        self.assertEqual(codes(issues), ["InvalidValue"])

    def test_unknown_field_in_atom(self):
        expr = atomic({"muc-vie": 1}, 100)
        expr["note"] = "cheap"
        _, issues = self.check(bid_with(expr))
        self.assertEqual(codes(issues), ["UnknownField"])

    def test_too_deep(self):
        a = atomic({"muc-vie": 1}, 1)
        inner = {"type": "Xor", "bids": [a, a]}
        mid = {"type": "Or", "bids": [inner, a]}
        top = {"type": "Xor", "bids": [mid, a]}  # depth 3, auction allows 2
        _, issues = self.check(bid_with(top))
        self.assertEqual(codes(issues), ["TooDeep"])

    def test_too_many_atoms(self):
        data = copy.deepcopy(AUCTION_DATA)
        data["rules"]["maxAtoms"] = 2
        _, issues = parse_bid(BID_DATA, auction(data))
        self.assertEqual(codes(issues), ["TooManyAtoms"])

    def test_operator_not_allowed(self):
        data = copy.deepcopy(AUCTION_DATA)
        data["rules"]["operators"] = ["Xor"]
        _, issues = parse_bid(BID_DATA, auction(data))
        self.assertEqual(codes(issues), ["OperatorNotAllowed"])

    def test_auction_mismatch_and_bad_bidder(self):
        _, issues = self.check(bid_with(atomic({"muc-vie": 1}, 1), auction="other", bidder="Acme Ltd"))
        self.assertEqual(codes(issues), ["AuctionMismatch", "InvalidValue"])


class JsonTest(unittest.TestCase):
    def test_float_rejected(self):
        _, issues = load_json('{"price": 9.5}')
        self.assertEqual(codes(issues), ["FloatNotAllowed"])

    def test_exponent_rejected(self):
        _, issues = load_json('{"price": 1e3}')
        self.assertEqual(codes(issues), ["FloatNotAllowed"])

    def test_nan_rejected(self):
        _, issues = load_json('{"price": NaN}')
        self.assertEqual(codes(issues), ["InvalidJson"])

    def test_duplicate_key_rejected(self):
        _, issues = load_json('{"price": 1, "price": 2}')
        self.assertEqual(codes(issues), ["DuplicateKey"])

    def test_broken_json(self):
        _, issues = load_json('{"price": ')
        self.assertEqual(codes(issues), ["InvalidJson"])


class HashTest(unittest.TestCase):
    def test_independent_of_key_order_and_whitespace(self):
        text = (EX / "bids" / "acme" / "bid.json").read_text()
        reordered = json.dumps(dict(reversed(list(BID_DATA.items()))), indent=7)
        self.assertEqual(bid_hash(load_json(text)[0]), bid_hash(load_json(reordered)[0]))

    def test_changes_with_price(self):
        changed = copy.deepcopy(BID_DATA)
        changed["bid"]["bids"][1]["price"] += 1
        self.assertNotEqual(bid_hash(BID_DATA), bid_hash(changed))

    def test_canonical_form(self):
        self.assertEqual(canonical({"b": 1, "a": ["x", 2]}), b'{"a":["x",2],"b":1}')


class ExplainTest(unittest.TestCase):
    def test_matches_committed_example(self):
        a = auction()
        bid, _ = parse_bid(BID_DATA, a)
        text = explain(bid, a, bid_hash(BID_DATA))
        self.assertEqual(text, (EX / "bids" / "acme" / "explain.md").read_text())

    def test_wording(self):
        a = auction()
        bid, _ = parse_bid(BID_DATA, a)
        text = explain(bid, a, "sha256:x")
        self.assertIn("1.2 supply 10 loads/week Truckload Munich to Vienna [muc-vie], 10 loads/week Truckload Vienna to Munich [vie-muc] for 17,000.00 EUR in total", text)
        self.assertIn("you receive 19,000.00 EUR in total", text)

    def test_sale_wording(self):
        data = copy.deepcopy(AUCTION_DATA)
        data["kind"] = "sale"
        data["minorUnits"] = 0
        a = auction(data)
        bid, _ = parse_bid(bid_with(atomic({"sbg-lnz": 2}, 1234567)), a)
        text = explain(bid, a, "sha256:x")
        self.assertIn("buy 2 loads/week Truckload Salzburg to Linz [sbg-lnz] for 1,234,567 EUR in total", text)
        self.assertIn("you pay", text)


class CliTest(unittest.TestCase):
    def run_cli(self, *args):
        out, err = io.StringIO(), io.StringIO()
        code = main(list(args), out, err)
        return code, out.getvalue(), err.getvalue()

    def test_validate_ok(self):
        code, out, _ = self.run_cli("validate", str(EX / "auction.json"), str(EX / "bids/acme/bid.json"))
        self.assertEqual(code, 0)
        self.assertEqual(out.strip(), "ok " + bid_hash(BID_DATA))

    def test_validate_invalid_exit_1(self):
        bad = Path(self.tmp) / "bad.json"
        bad.write_text(json.dumps(bid_with(atomic({"muc-vie": 99}, 1))))
        code, out, _ = self.run_cli("validate", str(EX / "auction.json"), str(bad))
        self.assertEqual(code, 1)
        self.assertIn("error OutOfRange at", out)
        self.assertIn("$.bid.bundle.muc-vie", out)

    def test_missing_file_exit_1(self):
        code, out, _ = self.run_cli("validate", str(EX / "auction.json"), "/nonexistent/bid.json")
        self.assertEqual(code, 1)
        self.assertIn("FileUnreadable", out)

    def test_usage_exit_2(self):
        for args in ([], ["solve", "x"], ["validate"], ["explain", "a"], ["validate", "a", "b", "c"]):
            code, _, err = self.run_cli(*args)
            self.assertEqual(code, 2, args)
            self.assertIn("usage", err)

    def test_explain_refuses_invalid_bid(self):
        bad = Path(self.tmp) / "bad.json"
        bad.write_text('{"auction": "lanes-2027-q1", "bidder": "acme", "bid": {"type": "Atomic", "bundle": {"muc-vie": 1}, "price": 9.5}}')
        out_md = Path(self.tmp) / "explain.md"
        code, out, _ = self.run_cli("explain", str(EX / "auction.json"), str(bad), str(out_md))
        self.assertEqual(code, 1)
        self.assertIn("FloatNotAllowed", out)
        self.assertFalse(out_md.exists())

    def test_entry_script(self):
        r = subprocess.run(
            [sys.executable, str(ROOT / "bin" / "auction.py"), "validate", str(EX / "auction.json")],
            capture_output=True, text=True,
        )
        self.assertEqual((r.returncode, r.stdout.strip()), (0, "ok auction lanes-2027-q1"))

    def setUp(self):
        import tempfile
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = self._tmp.name

    def tearDown(self):
        self._tmp.cleanup()


if __name__ == "__main__":
    unittest.main()
