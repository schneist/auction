import copy
import io
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from auction.cli import main  # noqa: E402
from auction.contracts import derive_order  # noqa: E402
from auction.model import parse_auction  # noqa: E402

EX = ROOT / "examples" / "agents"
AUCTION = json.loads((EX / "auction.json").read_text())
CONTRACTS = json.loads((EX / "contracts" / "kunde-a.json").read_text())
ORDER = json.loads((EX / "orders" / "kunde-a" / "order.json").read_text())


def derive(data):
    a, issues = parse_auction(AUCTION)
    assert not issues, issues
    return derive_order(data, a)


def codes(change):
    data = copy.deepcopy(CONTRACTS)
    change(data)
    order, issues = derive(data)
    assert (order is None) == bool(issues)
    return sorted({(i.code, i.path) for i in issues})


class DeriveTest(unittest.TestCase):
    def test_example_gives_the_order_written_by_hand(self):
        self.assertEqual(derive(CONTRACTS), (ORDER, []))

    def test_order_without_a_time_value(self):
        data = copy.deepcopy(CONTRACTS)
        del data["orders"][0]["waiting"], data["orders"][1]["deadline"]
        order, issues = derive(data)
        self.assertEqual(issues, [])
        self.assertEqual([sorted(o) for o in order["orders"]],
                         [["id", "minSuccess", "untilAccepted", "value", "workflow"], ["id", "value", "workflow"]])

    def test_faults_in_the_contracts_give_no_order(self):
        def at(i, key, value):
            return lambda d: d["orders"][i].__setitem__(key, value)
        income, waiting = "$.orders[0].income", "$.orders[0].waiting"
        for change, expected in (
            (at(0, "value", 9), ("UnknownField", "$.orders[0].value")),  # a worth beside the contracts is not taken
            (at(0, "income", []), ("EmptyList", income)),
            (at(0, "income", [{"from": "x", "amount": 0}]), ("OutOfRange", f"{income}[0].amount")),
            (at(0, "income", [{"from": "x", "amount": "9"}]), ("WrongType", f"{income}[0].amount")),
            (at(0, "income", [{"from": " ", "amount": 9}]), ("InvalidValue", f"{income}[0].from")),
            (at(0, "waiting", {"per": 1000, "costs": []}), ("EmptyList", f"{waiting}.costs")),
            (at(0, "waiting", {"per": 1000, "amount": 2}), ("UnknownField", f"{waiting}.amount")),
            (at(0, "deadline", CONTRACTS["orders"][1]["deadline"]), ("TwoTimeValues", "$.orders[0]")),
            (at(0, "workflow", "nirgends"), ("UnknownWorkflow", "$.orders[0].workflow")),
            (lambda d: d.__setitem__("auction", "andere"), ("WrongAuction", "$.auction")),
        ):
            self.assertIn(expected, codes(change))


class CommandTest(unittest.TestCase):
    def cli(self, *args):
        out = io.StringIO()
        return main([str(a) for a in args], out, io.StringIO()), out.getvalue()

    def test_from_the_contracts_to_the_closed_orders(self):
        with tempfile.TemporaryDirectory() as t:
            t, a = Path(t), EX / "auction.json"
            order = t / "orders" / "kunde-a" / "order.json"
            self.assertEqual(self.cli("derive-order", a, EX / "contracts" / "kunde-a.json", order)[0], 0)
            self.assertEqual(self.cli("confirm-order", a, order, order.with_name("confirm.txt"))[0], 0)
            code, out = self.cli("close-orders", a, t / "orders", t / "closed.json")
            self.assertEqual((code, "ok closed 1 buyers, 0 rejected" in out), (0, True), out)
            self.assertEqual(json.loads((t / "closed.json").read_text())["orders"][0]["order"], ORDER)

    def test_only_into_the_folder_of_the_buyer(self):
        with tempfile.TemporaryDirectory() as t:
            for wrong in ("kunde-b/order.json", "kunde-a/bid.json", "order.json"):
                code, out = self.cli("derive-order", EX / "auction.json", EX / "contracts" / "kunde-a.json", Path(t) / wrong)
                self.assertEqual((code, "WrongFolder" in out), (1, True), out)
            self.assertEqual(list(Path(t).iterdir()), [])


class FlowTest(unittest.TestCase):
    """The fixed steps of ase/order.flow.json, run in their order without ase: every command is one the runner allows."""

    def test_steps_submit_the_order_and_ask_no_model(self):
        flow = json.loads((ROOT / "ase" / "order.flow.json").read_text())
        allowed = [p["args"] for p in json.loads((ROOT / "ase" / "runner.json").read_text())["programs"]]
        self.assertNotIn('"Hole"', json.dumps(flow))
        steps = [s["args"] for s in flow["term"]["steps"] if s["type"] == "Shell"]
        self.assertEqual([s[1] for s in steps], ["validate", "derive-order", "explain-order", "confirm-order", "check-confirm-order"])
        with tempfile.TemporaryDirectory() as t:
            t = Path(t)
            (t / "auctions/x/contracts").mkdir(parents=True)
            shutil.copy(EX / "auction.json", t / "auctions/x/auction.json")
            shutil.copy(EX / "contracts/kunde-a.json", t / "auctions/x/contracts/kunde-a.json")
            for s in steps:
                self.assertIn(s[:2], allowed)
                args = [str(t / a.replace("${auction}", "x").replace("${buyer}", "kunde-a")) for a in s[2:]]
                out = io.StringIO()
                self.assertEqual(main([s[1], *args], out, io.StringIO()), 0, out.getvalue())
            self.assertEqual(sorted(p.name for p in (t / "auctions/x/orders/kunde-a").iterdir()), ["confirm.txt", "order.json"])


if __name__ == "__main__":
    unittest.main()
