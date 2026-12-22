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
from auction.contracts import derive_order, state_order  # noqa: E402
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


ANSWER = {"orders": [{"id": "a", "value": 900, "waiting": 7}, {"id": "b", "value": 1, "lateCost": 0}], "reason": "x"}


class StateTest(unittest.TestCase):
    """The figures an agent states: they go into the order as stated, also when the contracts add up to others."""

    def state(self, change=lambda d: None):
        answer = copy.deepcopy(ANSWER)
        change(answer)
        a, _ = parse_auction(AUCTION)
        return state_order(CONTRACTS, answer, a)

    def test_stated_figures_replace_the_sums_and_nothing_else(self):
        expected = copy.deepcopy(ORDER)
        expected["orders"][0].update(value=900, waiting={"per": 1000, "amount": 7})
        expected["orders"][1]["value"] = 1
        del expected["orders"][1]["deadline"]  # a cost of being late of 0
        self.assertEqual(self.state(), (expected, []))

    def test_faults_of_form_are_named_without_the_true_figures(self):
        def first(key, value):
            return lambda d: d["orders"][0].__setitem__(key, value)
        for change, code in (
            (first("value", 0), "OutOfRange"), (first("value", "900"), "WrongType"), (first("waiting", -1), "OutOfRange"),
            (first("lateCost", 3), "UnknownField"), (lambda d: d["orders"][0].pop("waiting"), "MissingField"),
            (lambda d: d["orders"].reverse(), "OtherOrders"), (lambda d: d["orders"].pop(), "OtherOrders"),
            (lambda d: d.__setitem__("orders", {}), "WrongType"), (lambda d: d.__setitem__("answer", 1), "UnknownField"),
        ):
            order, issues = self.state(change)
            self.assertEqual((order, [i.code for i in issues]), (None, [code]))
            text = " ".join(i.render() for i in issues)
            self.assertFalse([n for n in ("2500", "1900", "600", "400", "150") if n in text], text)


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

    def test_the_agent_step_sees_the_question_and_writes_only_its_answer(self):
        flow = json.loads((ROOT / "ase" / "order-model.flow.json").read_text())
        allowed = [p["args"] for p in json.loads((ROOT / "ase" / "runner.json").read_text())["programs"]]
        steps = [branch for s in flow["term"]["steps"] for branch in (s["thenT"], s["elseT"])]  # every step is a branch of a check
        self.assertEqual([s["type"] for s in steps].count("Abort"), len(flow["term"]["steps"]))
        holes = [s for s in steps if s["type"] == "Hole"]
        self.assertEqual(len(holes), 1)
        self.assertEqual(json.dumps(flow).count('"Hole"'), 2)  # the step and the permission for it
        self.assertEqual(holes[0]["envelope"]["pathPrefix"], "auctions/${auction}/answers/${buyer}/")
        self.assertEqual(holes[0]["envelope"]["shellAllowlist"], [])
        self.assertEqual([s["path"] for s in steps if s["type"] == "ReadFile"], ["auctions/${auction}/answers/${buyer}/question.txt"])
        commands = [s["args"] for s in steps if s["type"] == "Shell"] + [holes[0]["verify"]["args"]]
        self.assertEqual([c for c in commands if c[:2] not in allowed], [])
        with tempfile.TemporaryDirectory() as t:
            t = Path(t)
            answer = t / "auctions/x/answers/kunde-a/answer.json"
            answer.parent.mkdir(parents=True)
            answer.write_text(json.dumps(ANSWER))
            (t / "auctions/x/contracts").mkdir()
            shutil.copy(EX / "auction.json", t / "auctions/x/auction.json")
            shutil.copy(EX / "contracts/kunde-a.json", t / "auctions/x/contracts/kunde-a.json")
            for c in [commands[-1], *commands[:-1]]:
                args = [str(t / a.replace("${auction}", "x").replace("${buyer}", "kunde-a")) for a in c[2:]]
                out = io.StringIO()
                self.assertEqual(main([c[1], *args], out, io.StringIO()), 0, out.getvalue())
            self.assertEqual(json.loads((t / "auctions/x/orders/kunde-a/order.json").read_text())["orders"][0]["value"], 900)

    def test_the_flow_for_a_given_answer_has_no_agent_step(self):
        flow = json.loads((ROOT / "ase" / "order-answer.flow.json").read_text())
        self.assertNotIn('"Hole"', json.dumps(flow))
        self.assertEqual((flow["envelope"]["allowedOps"], flow["envelope"]["maxDepth"]), (["ReadFile", "Shell"], 0))
        shell = [s["args"][1] for x in flow["term"]["steps"] for s in (x["thenT"], x["elseT"]) if s["type"] == "Shell"]
        self.assertEqual(shell, ["validate", "check-answer", "state-order", "explain-order", "confirm-order", "check-confirm-order"])


if __name__ == "__main__":
    unittest.main()
