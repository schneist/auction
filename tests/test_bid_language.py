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
from auction.less import best_price, consistency_issues, payment  # noqa: E402
from auction.model import load_json, parse_auction, parse_bid  # noqa: E402

EX = ROOT / "examples" / "lanes"
AUCTION_DATA = json.loads((EX / "auction.json").read_text())
BID_DATA = json.loads((EX / "bids" / "acme" / "bid.json").read_text())


def auction(data=None):
    a, issues = parse_auction(data if data is not None else AUCTION_DATA)
    assert not issues, issues
    return a


def bid(data=None, a=None):
    b, issues = parse_bid(data if data is not None else BID_DATA, a or auction())
    assert not issues, issues
    return b


def codes(issues):
    return sorted(i.code for i in issues)


def with_rule(rule, exclusive=None):
    d = copy.deepcopy(BID_DATA)
    d["rules"].append(rule)
    if exclusive is not None:
        d["exclusive"] = exclusive
    return d


def rule(rid, cond, then):
    return {"id": rid, "if": cond, "then": then}


MQ = lambda items, n: {"type": "MinQuantity", "items": items, "atLeast": n}  # noqa: E731
MS = lambda items, n: {"type": "MinSpend", "items": items, "atLeast": n}  # noqa: E731


class AuctionTest(unittest.TestCase):
    def test_example_is_valid(self):
        self.assertEqual(len(auction().items), 3)

    def test_unknown_and_missing_fields(self):
        d = copy.deepcopy(AUCTION_DATA)
        d["kind"] = "sale"
        del d["title"]
        self.assertEqual(codes(parse_auction(d)[1]), ["MissingField", "UnknownField"])

    def test_rule_limits(self):
        d = copy.deepcopy(AUCTION_DATA)
        d["rules"]["maxRules"] = 99
        self.assertEqual(codes(parse_auction(d)[1]), ["OutOfRange"])

    def test_duplicate_item(self):
        d = copy.deepcopy(AUCTION_DATA)
        d["items"].append(dict(d["items"][0]))
        self.assertEqual(codes(parse_auction(d)[1]), ["DuplicateItem"])


class BidTest(unittest.TestCase):
    def check(self, data):
        return codes(parse_bid(data, auction())[1])

    def test_example_is_valid(self):
        b = bid()
        self.assertEqual([r.id for r in b.rules], ["volume-mv", "spend-bonus", "subcontractor"])

    def test_id_with_trailing_newline(self):
        """'$' in the id pattern also matches before a final newline; such an id would break confirm.txt."""
        d = copy.deepcopy(BID_DATA)
        d["bidder"] = "acme\n"
        self.assertEqual(self.check(d), ["InvalidValue"])
        a = copy.deepcopy(AUCTION_DATA)
        a["id"], a["currency"] = "lanes\n", "EUR\n"
        self.assertEqual(codes(parse_auction(a)[1]), ["InvalidValue", "InvalidValue"])

    def test_unknown_item(self):
        d = copy.deepcopy(BID_DATA)
        d["items"]["muc-ber"] = {"price": 1, "max": 1}
        self.assertEqual(self.check(d), ["UnknownItem"])

    def test_max_above_demand(self):
        d = copy.deepcopy(BID_DATA)
        d["items"]["sbg-lnz"]["max"] = 11
        self.assertEqual(self.check(d), ["OutOfRange"])

    def test_bool_and_float_are_not_amounts(self):
        d = copy.deepcopy(BID_DATA)
        d["items"]["muc-vie"]["price"] = True
        self.assertEqual(self.check(d), ["WrongType"])
        self.assertEqual(codes(load_json('{"price": 9.5}')[1]), ["FloatNotAllowed"])

    def test_condition_on_item_not_offered(self):
        d = with_rule(rule("x", [MQ(["muc-vie"], 1)], {"type": "TotalQuantityDiscount", "items": ["muc-ber"], "perUnit": 1}))
        self.assertEqual(self.check(d), ["UnknownItem"])

    def test_unknown_effect(self):
        d = with_rule(rule("x", [MQ(["muc-vie"], 1)], {"type": "Rebate", "amount": 1}))
        self.assertEqual(self.check(d), ["InvalidValue"])

    def test_incremental_needs_threshold(self):
        d = with_rule(rule("x", [MQ(["muc-vie"], 1)], {"type": "IncrementalDiscount", "items": ["muc-vie"], "perUnit": 1}))
        self.assertEqual(self.check(d), ["MissingField"])

    def test_markup_takes_quantity_conditions_only(self):
        d = with_rule(rule("x", [MS(["muc-vie"], 100)], {"type": "Markup", "items": ["muc-vie"], "perUnit": 1, "above": 0}))
        self.assertEqual(self.check(d), ["InvalidValue"])

    def test_discount_may_not_reach_price(self):
        d = with_rule(rule("x", [MQ(["muc-vie"], 1)], {"type": "TotalQuantityDiscount", "items": ["muc-vie"], "perUnit": 90000}))
        self.assertIn("DiscountTooHigh", self.check(d))

    def test_lump_sum_may_not_exceed_the_price(self):
        self.assertEqual(self.check(with_rule(rule("x", [MQ(["muc-vie"], 1)], {"type": "LumpSumDiscount", "amount": 100}))), [])
        d = with_rule(rule("x", [MQ(["muc-vie"], 1)], {"type": "LumpSumDiscount", "amount": 96000}))
        self.assertIn("DiscountTooHigh", self.check(d))  # one load costs 950.00, the discount is 960.00

    def test_markup_before_a_discount_counts(self):
        # up then down: +300 above 5, -500 above 10 on a base of 400 stays positive everywhere
        d = copy.deepcopy(BID_DATA)
        d["items"]["sbg-lnz"]["price"] = 400
        d["rules"] = [rule("up", [MQ(["sbg-lnz"], 6)], {"type": "Markup", "items": ["sbg-lnz"], "perUnit": 300, "above": 5}),
                      rule("down", [MQ(["sbg-lnz"], 9)], {"type": "IncrementalDiscount", "items": ["sbg-lnz"], "perUnit": 500, "above": 8})]
        self.assertEqual(self.check(d), [])

    def test_too_many_rules_and_conditions(self):
        a = copy.deepcopy(AUCTION_DATA)
        a["rules"] = {"maxRules": 2, "maxConditions": 1}
        self.assertEqual(codes(parse_bid(BID_DATA, auction(a))[1]), ["TooMany"])

    def test_exclusive_groups(self):
        self.assertEqual(self.check(with_rule(rule("x", [MQ(["vie-muc"], 5)], {"type": "TotalQuantityDiscount", "items": ["vie-muc"], "perUnit": 100}),
                                              exclusive=[["volume-mv", "x"]])), [])
        self.assertEqual(self.check(with_rule(rule("x", [MQ(["vie-muc"], 5)], {"type": "TotalQuantityDiscount", "items": ["vie-muc"], "perUnit": 100}),
                                              exclusive=[["volume-mv", "nope"]])), ["UnknownRule"])
        d = copy.deepcopy(BID_DATA)
        d["exclusive"] = [["volume-mv", "subcontractor"]]
        self.assertEqual(self.check(d), ["InvalidValue"])

    def test_amounts_must_stay_exact_in_a_solver(self):
        d = copy.deepcopy(BID_DATA)
        d["items"]["muc-vie"]["price"] = 2 ** 53 // 20  # 20 units reach 2**53
        self.assertEqual(self.check(d), ["AmountTooLarge"])
        d["items"]["muc-vie"]["price"] = 2 ** 53 // 21 - 10 ** 7  # with the other items still below
        self.assertEqual(self.check(d), [])

    def test_duplicate_rule_id(self):
        d = with_rule(copy.deepcopy(BID_DATA["rules"][0]))
        self.assertEqual(self.check(d), ["DuplicateRule"])


class ManyItemsTest(unittest.TestCase):
    """Positivity is checked exactly per group of items tied by discounts, also when all items
    together have far too many quantity combinations (here 101**3)."""

    def setUp(self):
        self.a = auction({"id": "many", "title": "t", "currency": "EUR", "minorUnits": 2,
                          "items": [{"id": f"i{k}", "name": f"Item {k}", "unit": "units", "quantity": 100} for k in range(3)],
                          "rules": {"maxRules": 8, "maxConditions": 2}})

    def bid(self, rules):
        return {"auction": "many", "bidder": "acme", "items": {f"i{k}": {"price": 400, "max": 100} for k in range(3)},
                "rules": rules, "exclusive": []}

    def test_up_then_down_is_valid(self):
        # i0: +300 above 5, -500 above 8: never below zero, but the discounts alone exceed the base price
        rules = [rule("up", [MQ(["i0"], 6)], {"type": "Markup", "items": ["i0"], "perUnit": 300, "above": 5}),
                 rule("down", [MQ(["i0"], 9)], {"type": "IncrementalDiscount", "items": ["i0"], "perUnit": 500, "above": 8}),
                 rule("all", [MQ(["i0", "i1", "i2"], 1)], {"type": "LumpSumMarkup", "amount": 10000})]
        self.assertEqual(codes(parse_bid(self.bid(rules), self.a)[1]), [])

    def test_negative_price_in_one_group_is_found(self):
        # 500 off each unit above 10 on a price of 400: at 100 units 40,000 - 45,000 < 0
        # (above 40 would stay positive: 40,000 - 30,000; the total counts, not the unit price)
        rules = [rule("down", [MQ(["i1"], 11)], {"type": "IncrementalDiscount", "items": ["i1"], "perUnit": 500, "above": 10})]
        self.assertEqual(codes(parse_bid(self.bid(rules), self.a)[1]), ["DiscountTooHigh"])

    def test_discount_over_two_items_ties_them(self):
        # a total quantity discount on i1 + i2 of 399 is fine; 400 reaches the price at every quantity
        ok = [rule("d", [MQ(["i1", "i2"], 10)], {"type": "TotalQuantityDiscount", "items": ["i1", "i2"], "perUnit": 399})]
        bad = [rule("d", [MQ(["i1", "i2"], 10)], {"type": "TotalQuantityDiscount", "items": ["i1", "i2"], "perUnit": 400})]
        self.assertEqual(codes(parse_bid(self.bid(ok), self.a)[1]), [])
        self.assertEqual(codes(parse_bid(self.bid(bad), self.a)[1]), ["DiscountTooHigh"])


class PriceTest(unittest.TestCase):
    """The price function, by hand (amounts in cents)."""

    def setUp(self):
        self.b = bid()

    def test_below_threshold(self):
        self.assertEqual(best_price(self.b, {"muc-vie": 9}), (855000, set()))

    def test_total_quantity_discount_on_every_unit(self):
        self.assertEqual(best_price(self.b, {"muc-vie": 10}), (900000, {"volume-mv"}))

    def test_markup_above_threshold_only(self):
        self.assertEqual(best_price(self.b, {"sbg-lnz": 9}), (366000, {"subcontractor"}))

    def test_markup_cannot_be_left_out(self):
        self.assertTrue(consistency_issues(self.b, {"sbg-lnz": 9}, set()))

    def test_spend_counts_discounts(self):
        # 14 MV and 14 VM: base 13,300 + 12,600 = 25,900; with volume-mv: 25,200 >= 25,000 -> bonus
        price, fired = best_price(self.b, {"muc-vie": 14, "vie-muc": 14})
        self.assertEqual((price, fired), (2520000 - 100000, {"volume-mv", "spend-bonus"}))

    def test_discount_that_breaks_its_spend_condition(self):
        # 10 MV and 16 VM: base 9,500 + 14,400 = 23,900 < 25,000: no bonus; 10 MV, 17 VM: 24,800 no; 11/17: 25,750 -> 25,200 with volume
        self.assertEqual(best_price(self.b, {"muc-vie": 11, "vie-muc": 17})[1], {"volume-mv", "spend-bonus"})
        self.assertEqual(payment(self.b, {"muc-vie": 11, "vie-muc": 17}, {"volume-mv", "spend-bonus"}), 990000 + 1530000 - 100000)

    def test_incremental_discount(self):
        b = bid(json.loads((EX / "round/bids/bora/bid.json").read_text()))
        self.assertEqual(best_price(b, {"muc-vie": 15, "vie-muc": 10}), (15 * 92000 + 10 * 94000 - 5 * 8000, {"big-volume"}))

    def test_exclusive_picks_the_better_discount(self):
        b = bid(json.loads((EX / "round/bids/carla/bid.json").read_text()))
        self.assertEqual(best_price(b, {"sbg-lnz": 10}), (380000 - 30000, {"linz-bonus"}))
        self.assertEqual(best_price(b, {"sbg-lnz": 8}), (304000 - 30000, {"linz-bonus"}))  # 300 bonus beats 8 x 20 = 160
        self.assertEqual(payment(b, {"sbg-lnz": 8}, {"linz-volume"}), 304000 - 16000)
        self.assertTrue(consistency_issues(b, {"sbg-lnz": 8}, {"linz-volume", "linz-bonus"}))


class HashTest(unittest.TestCase):
    def test_independent_of_key_order_and_whitespace(self):
        text = (EX / "bids" / "acme" / "bid.json").read_text()
        reordered = json.dumps(dict(reversed(list(BID_DATA.items()))), indent=7)
        self.assertEqual(bid_hash(load_json(text)[0]), bid_hash(load_json(reordered)[0]))

    def test_changes_with_price(self):
        changed = copy.deepcopy(BID_DATA)
        changed["items"]["muc-vie"]["price"] += 1
        self.assertNotEqual(bid_hash(BID_DATA), bid_hash(changed))

    def test_canonical_form(self):
        self.assertEqual(canonical({"b": 1, "a": ["x", 2]}), b'{"a":["x",2],"b":1}')


class ExplainTest(unittest.TestCase):
    def test_matches_committed_example(self):
        a = auction()
        self.assertEqual(explain(bid(), a, bid_hash(BID_DATA)), (EX / "bids/acme/explain.md").read_text())

    def test_names_the_discount_type(self):
        text = explain(bid(), auction(), "sha256:x")
        self.assertIn("50.00 EUR off EVERY unit", text)
        self.assertIn("MORE for each unit above 8", text)
        self.assertIn("9,000.00 EUR  (rules: volume-mv)", text)


class CliTest(unittest.TestCase):
    def run_cli(self, *args):
        out, err = io.StringIO(), io.StringIO()
        return main(list(args), out, err), out.getvalue(), err.getvalue()

    def test_validate_ok(self):
        code, out, _ = self.run_cli("validate", str(EX / "auction.json"), str(EX / "bids/acme/bid.json"))
        self.assertEqual((code, out.strip()), (0, "ok " + bid_hash(BID_DATA)))

    def test_usage_exit_2(self):
        for args in ([], ["solvex", "x"], ["validate"], ["explain", "a"]):
            self.assertEqual(self.run_cli(*args)[0], 2, args)

    def test_entry_script(self):
        r = subprocess.run([sys.executable, str(ROOT / "bin" / "auction.py"), "validate", str(EX / "auction.json")],
                           capture_output=True, text=True)
        self.assertEqual((r.returncode, r.stdout.strip()), (0, "ok auction lanes-2027-q1"))


if __name__ == "__main__":
    unittest.main()
