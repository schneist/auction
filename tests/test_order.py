import copy
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from auction.canonical import bid_hash  # noqa: E402
from auction.cli import main  # noqa: E402
from auction.model import load_json, parse_auction  # noqa: E402
from auction.order import most_for_payments, parse_order, waiting_cost  # noqa: E402

EX = ROOT / "examples" / "agents"
AUCTION = json.loads((EX / "auction.json").read_text())
ORDER = json.loads((EX / "orders" / "kunde-a" / "order.json").read_text())


def codes(order, auction=AUCTION):
    a, issues = parse_auction(auction)
    assert not issues, issues
    _, issues = parse_order(order, a)
    return sorted({i.code for i in issues})


def changed(path, value, base=ORDER, delete=False):
    data = copy.deepcopy(base)
    node = data
    for key in path[:-1]:
        node = node[key]
    if delete:
        del node[path[-1]]
    else:
        node[path[-1]] = value
    return data


class OrderLanguageTest(unittest.TestCase):
    def test_example_is_valid(self):
        self.assertEqual(codes(ORDER), [])

    def test_waiting_counts_every_started_step(self):
        # by hand: 2 cents per started second; 30 s -> 60, 30.001 s -> 31 started seconds -> 62, 1 ms -> 2
        a, _ = parse_auction(AUCTION)
        order, _ = parse_order(ORDER, a)
        first = order.orders[0]
        self.assertEqual([waiting_cost(first, ms) for ms in (0, 1, 30_000, 30_001)], [0, 2, 60, 62])
        self.assertEqual(most_for_payments(first, 30_000), 2500 - 60)
        self.assertLess(most_for_payments(first, 1_250_001), 0)  # 1251 started seconds cost 2502, above the worth of 2500

    def test_deadline_counts_once_and_only_when_late(self):
        a, _ = parse_auction(AUCTION)
        second = parse_order(ORDER, a)[0].orders[1]
        self.assertEqual([waiting_cost(second, ms) for ms in (60_000, 60_001, 600_000)], [0, 150, 150])

    def test_no_time_value_costs_nothing(self):
        a, _ = parse_auction(AUCTION)
        order, issues = parse_order(changed(["orders", 1, "deadline"], None, delete=True), a)
        self.assertEqual(issues, [])
        self.assertEqual(waiting_cost(order.orders[1], 10**9), 0)

    def test_rejections(self):
        cases = {
            "UnknownWorkflow": changed(["orders", 0, "workflow"], "gibt-es-nicht"),
            "TwoTimeValues": changed(["orders", 0, "deadline"], {"max": 1000, "lateCost": 5}),
            "OutOfRange": changed(["orders", 0, "value"], 0),
            "DuplicateOrder": changed(["orders", 1, "id"], "a"),
            "WrongAuction": changed(["auction"], "another"),
            "UnknownField": changed(["orders", 0, "priority"], 1),
            "InvalidValue": changed(["orders", 0, "untilAccepted"], False),
            "MissingField": changed(["orders", 0, "value"], None, delete=True),
            "WrongType": changed(["orders", 0, "waiting"], 7),
        }
        for code, order in cases.items():
            with self.subTest(code=code):
                self.assertEqual(codes(order), [code])
        self.assertEqual(codes(changed(["orders", 0, "minSuccess"], 1_000_001)), ["OutOfRange"])
        self.assertEqual(codes(changed(["orders", 0, "waiting", "per"], 0)), ["OutOfRange"])

    def test_more_orders_than_announced_of_a_stage(self):
        auction = copy.deepcopy(AUCTION)
        auction["items"][1]["quantity"] = 1  # one report announced, the example orders two
        self.assertEqual(codes(ORDER, auction), ["TooMany"])

    def test_auction_without_workflows_takes_no_orders(self):
        auction = copy.deepcopy(AUCTION)
        del auction["workflows"]
        self.assertEqual(codes(ORDER, auction), ["NoWorkflows"])

    def test_floats_are_rejected_before_parsing(self):
        _, issues = load_json('{"auction":"agenten-2026-12","buyer":"kunde-a","orders":[{"id":"a","workflow":"nur-bericht","value":4.5}]}')
        self.assertEqual([i.code for i in issues], ["FloatNotAllowed"])


class WorkflowAnnouncementTest(unittest.TestCase):
    def bad(self, workflows):
        auction = copy.deepcopy(AUCTION)
        auction["workflows"] = workflows
        return sorted({i.code for i in parse_auction(auction)[1]})

    def test_rejections(self):
        self.assertEqual(self.bad([{"id": "w", "stages": ["reparatur", "druck"]}]), ["UnknownItem"])
        self.assertEqual(self.bad([{"id": "w", "stages": ["bericht", "bericht"]}]), ["DuplicateStage"])
        self.assertEqual(self.bad([{"id": "w", "stages": ["bericht"]}, {"id": "w", "stages": ["reparatur"]}]), ["DuplicateWorkflow"])
        self.assertEqual(self.bad([{"id": "w", "stages": []}]), ["EmptyList"])
        self.assertEqual(self.bad([]), ["EmptyList"])

    def test_a_procurement_auction_is_unchanged(self):
        lanes = json.loads((ROOT / "examples" / "lanes" / "auction.json").read_text())
        a, issues = parse_auction(lanes)
        self.assertEqual((issues, a.workflows), ([], ()))


class OrderCommandsTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self._tmp.name)
        self.auction = str(EX / "auction.json")
        self.order = str(EX / "orders" / "kunde-a" / "order.json")

    def tearDown(self):
        self._tmp.cleanup()

    def cli(self, *args):
        out, err = io.StringIO(), io.StringIO()
        return main(list(args), out, err), out.getvalue()

    def test_validate_prints_the_hash_of_the_file(self):
        self.assertEqual(self.cli("validate-order", self.auction, self.order), (0, f"ok {bid_hash(ORDER)}\n"))

    def test_explain_names_worth_waiting_and_hash(self):
        code, out = self.cli("explain-order", self.auction, self.order)
        self.assertEqual(code, 0)
        for part in (bid_hash(ORDER), "buyer     kunde-a", "worth to you: 25.00 USD", "0.02 USD for every started 1 s",
                     "accepted after    30 s: 24.40 USD", "later than 60 s costs you 1.50 USD, once"):
            self.assertIn(part, out)

    def test_confirmation_binds_the_order(self):
        conf = str(self.dir / "confirm.txt")
        self.assertEqual(self.cli("confirm-order", self.auction, self.order, conf)[0], 0)
        self.assertEqual(Path(conf).read_text(), f"auction agenten-2026-12\nbuyer kunde-a\nhash {bid_hash(ORDER)}\n")
        self.assertEqual(self.cli("check-confirm-order", self.auction, self.order, conf)[0], 0)
        other = self.dir / "order.json"
        other.write_text(json.dumps(changed(["orders", 0, "value"], 2501)))
        code, out = self.cli("check-confirm-order", self.auction, str(other), conf)
        self.assertEqual(code, 1)
        self.assertIn("ConfirmationMismatch", out)

    def test_invalid_order_exits_1_and_wrong_usage_2(self):
        bad = self.dir / "order.json"
        bad.write_text(json.dumps(changed(["orders", 0, "workflow"], "gibt-es-nicht")))
        code, out = self.cli("validate-order", self.auction, str(bad))
        self.assertEqual(code, 1)
        self.assertIn("UnknownWorkflow", out)
        self.assertEqual(self.cli("validate-order", self.auction)[0], 2)


if __name__ == "__main__":
    unittest.main()
