"""agents/bieten.py with a stand-in for Bedrock. With ASE in the environment the orders go through ase itself, otherwise
the commands of the flow run one after the other."""
import contextlib
import io
import json
import os
import shutil
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "agents")]

import bieten  # noqa: E402
import gebotsflow  # noqa: E402

GOOD = '```json\n{"orders": [{"id": "a", "value": 900, "waiting": 7}, {"id": "b", "value": 5, "lateCost": 0}], "reason": "x"}\n```'
BAD = GOOD.replace("900", "0")


class Client:
    def __init__(self, replies):
        self.replies, self.asked = list(replies), []

    def converse(self, **args):
        self.asked.append(args["messages"][0]["content"][0]["text"])
        text = self.replies.pop(0)
        if isinstance(text, Exception):
            raise text
        return {"output": {"message": {"content": [{"text": text}] if text else []}}, "usage": {"inputTokens": 1000, "outputTokens": 100}, "stopReason": "end_turn"}


def steps(ws, record, rnd, buyer, name):
    flow = json.loads((ws / "ase" / f"{name}.flow.json").read_text())
    for args in [s["args"][1:] for x in flow["term"]["steps"] for s in (x["thenT"], x["elseT"]) if s["type"] == "Shell"]:
        code, text = bieten.command(args[0], *(ws / a.replace("${auction}", rnd).replace("${buyer}", buyer) for a in args[1:]))
        if code:
            return {"error": text}
    return {"plan": 0.0, "run": 0.0}


class Setup:
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.ws, self.out = Path(t.name).resolve() / "ws", Path(t.name).resolve() / "out"
        for d in ("bin", "auction", "ase"):
            shutil.copytree(ROOT / d, self.ws / d, ignore=shutil.ignore_patterns("__pycache__"))
        self.base = self.ws / "auctions/x"
        (self.base / "contracts").mkdir(parents=True)
        (self.base / "answers/kunde-a").mkdir(parents=True)
        shutil.copy(ROOT / "examples/agents/auction.json", self.base / "auction.json")
        shutil.copy(ROOT / "examples/agents/contracts/kunde-a.json", self.base / "contracts/kunde-a.json")
        (self.base / "answers/kunde-a/question.txt").write_text("the question")


class BietenTest(Setup, unittest.TestCase):
    def run_it(self, *replies, kosten="0.01", out="out", lauf="1"):
        client, text = Client(replies), io.StringIO()
        submit = gebotsflow.flow if os.environ.get("ASE") else steps
        with mock.patch.dict(os.environ, {"ASE_KOSTEN": kosten, "ASE_LAUF": lauf}), mock.patch.object(bieten.bedrock_melden, "client", lambda cfg: client), \
                contextlib.redirect_stdout(text), contextlib.redirect_stderr(text):
            code = bieten.main(["gemma3-27b", "x", "kunde-a", str(self.out.parent / out), str(self.ws)], submit)
        order = self.base / "orders/kunde-a/order.json"
        done = order.exists() and (order.parent / "confirm.txt").exists()
        return code, client.asked, [o["value"] for o in json.loads(order.read_text())["orders"]] if done else None, text.getvalue()

    def test_a_good_answer_is_submitted_after_one_call(self):
        code, asked, values, text = self.run_it(GOOD)
        self.assertEqual((code, asked, values), (0, ["the question"], [900, 5]), text)
        self.assertIn("calls 1, USD 0.000139", text)  # 1000 * 0.12 + 100 * 0.19 a million

    def test_the_last_whole_answer_counts_after_reasoning_with_braces(self):
        reply = "\\[ \\text{payment} = {a \\over b} \\]\nA draft: " + GOOD.replace("900", "800") + "\nSo I state:\n" + GOOD + "\nwith {x}."
        code, asked, values, text = self.run_it(reply)
        self.assertEqual((code, len(asked), values), (0, 1, [900, 5]), text)

    def test_a_wrong_form_is_asked_again_once_with_the_issues_and_no_true_figure(self):
        code, asked, values, text = self.run_it(BAD, GOOD)
        self.assertEqual((code, len(asked), values), (0, 2, [900, 5]), text)
        self.assertTrue(asked[1].startswith("the question"))
        self.assertIn("OutOfRange", asked[1])
        self.assertIn(BAD, asked[1])
        self.assertFalse([n for n in ("2500", "1900", "600", "400", "150", str(self.out)) if n in asked[1]], asked[1])
        self.assertIn("calls 2, USD 0.000278", text)

    def test_a_wrong_form_twice_leaves_no_order_and_no_answer(self):
        code, asked, values, _ = self.run_it(BAD, "I would state 900.", GOOD)
        self.assertEqual((code, len(asked), values), (3, 2, None))
        self.assertFalse((self.base / "answers/kunde-a/answer.json").exists())

    def test_a_failed_call_is_no_answer(self):
        for i, reply in enumerate((ValueError("refused"), "")):
            code, asked, values, _ = self.run_it(reply, GOOD, out=f"o{i}")
            self.assertEqual((code, len(asked), values), (1, 1, None))

    def test_nothing_is_asked_when_it_could_not_be_submitted_or_paid(self):
        self.assertEqual(self.run_it(GOOD, kosten="0.001")[:3], (2, [], None))
        self.assertEqual(self.run_it(GOOD, lauf="")[:3], (2, [], None))
        contracts = self.base / "contracts/kunde-a.json"
        kept = contracts.read_text()
        contracts.write_text(kept.replace("1900", "-1900"))
        self.assertEqual(self.run_it(GOOD)[:3], (3, [], None))
        contracts.write_text(kept)
        self.assertEqual(self.run_it(GOOD)[0], 0)
        code, asked, values, text = self.run_it(GOOD.replace("900", "901"), out="second")
        self.assertEqual((code, asked, values), (3, [], [900, 5]), text)

    def test_an_answer_already_paid_for_is_submitted_without_a_call(self):
        self.assertEqual(self.run_it(GOOD)[0], 0)
        shutil.rmtree(self.base / "orders")
        self.assertEqual(self.run_it(out="second", kosten="0")[:3], (0, [], [900, 5]))


class Room:
    """Bedrock for several buyers at once: replies by the first word of the question, which is the buyer's name."""
    def __init__(self, replies, together=1):
        self.replies, self.asked = {b: list(r) for b, r in replies.items()}, {b: [] for b in replies}
        self.gate = threading.Barrier(together, timeout=20)

    def converse(self, **args):
        text = args["messages"][0]["content"][0]["text"]
        buyer = text.split()[0]
        self.asked[buyer].append(text)
        self.gate.wait()
        return Client([self.replies[buyer].pop(0)]).converse(**args)


class RoundTest(Setup, unittest.TestCase):
    """Several buyers of one round at once."""
    def buyers(self, *names):
        for b in names:
            (self.base / "answers" / b).mkdir(exist_ok=True)
            (self.base / "answers" / b / "question.txt").write_text(f"{b} asks")
            kept = (self.base / "contracts/kunde-a.json").read_text()
            (self.base / "contracts" / f"{b}.json").write_text(kept.replace("kunde-a", b))

    def round(self, room, names, kosten="1", out="out", submit=None):
        text = io.StringIO()
        with mock.patch.dict(os.environ, {"ASE_KOSTEN": kosten, "ASE_LAUF": "1"}), mock.patch.object(bieten.bedrock_melden, "client", lambda cfg: room), \
                contextlib.redirect_stdout(text), contextlib.redirect_stderr(text):
            code = bieten.main(["gemma3-27b", "x", names, str(self.out.parent / out), str(self.ws)], submit or (gebotsflow.flow if os.environ.get("ASE") else steps))
        orders = {p.parent.name: json.loads(p.read_text())["orders"][0]["value"] for p in self.base.glob("orders/*/order.json") if (p.parent / "confirm.txt").exists()}
        return code, orders, text.getvalue()

    def test_every_buyer_of_the_round_is_asked_at_once_and_gets_its_own_answer(self):
        self.buyers("kunde-a", "kunde-b", "kunde-c")
        room = Room({f"kunde-{x}": [GOOD.replace("900", n)] for x, n in (("a", "901"), ("b", "902"), ("c", "903"))}, together=3)
        code, orders, text = self.round(room, "@all")
        self.assertEqual((code, orders), (0, {"kunde-a": 901, "kunde-b": 902, "kunde-c": 903}), text)
        self.assertEqual(room.asked, {b: [f"{b} asks"] for b in orders})
        self.assertIn("submitted 3 of 3; without a new order: none; calls 3, USD 0.000417", text)

    def test_what_goes_wrong_for_one_buyer_stops_no_other(self):
        names = [f"kunde-{x}" for x in "abcdef"]
        self.buyers(*names)
        broken = self.base / "contracts/kunde-b.json"
        broken.write_text(broken.read_text().replace("1900", "-1900"))
        room = Room({"kunde-a": [BAD, BAD], "kunde-b": [], "kunde-c": [ValueError("refused")], "kunde-d": [GOOD], "kunde-e": [BAD, GOOD], "kunde-f": [GOOD]})

        def submit(ws, record, rnd, buyer, name):
            if buyer == "kunde-f":
                raise OSError("no ase")
            return steps(ws, record, rnd, buyer, name)
        code, orders, text = self.round(room, ",".join(names), submit=submit)
        self.assertEqual((code, sorted(orders)), (1, ["kunde-d", "kunde-e"]), text)
        self.assertEqual({b: len(a) for b, a in room.asked.items()}, {"kunde-a": 2, "kunde-b": 0, "kunde-c": 1, "kunde-d": 1, "kunde-e": 2, "kunde-f": 1})
        self.assertIn("submitted 2 of 6; without a new order: kunde-a, kunde-b, kunde-c, kunde-f; calls 7, USD 0.000834", text)
        self.assertTrue(all("kunde-e" not in q for b, a in room.asked.items() if b != "kunde-e" for q in a))
        # taken up again: the answer of kunde-f is paid for, the orders there stay, only kunde-a and kunde-c are asked
        room = Room({"kunde-a": [GOOD], "kunde-c": [GOOD]})
        code, orders, text = self.round(room, "kunde-a,kunde-c,kunde-d,kunde-f", out="second")
        self.assertEqual((code, sorted(orders)), (3, ["kunde-a", "kunde-c", "kunde-d", "kunde-e", "kunde-f"]), text)
        self.assertIn("submitted 3 of 4; without a new order: kunde-d; calls 2", text)

    def test_the_limit_holds_for_all_buyers_together(self):
        self.buyers("kunde-a", "kunde-b")
        cfg = json.loads((ROOT / "agents/configs/bedrock/gemma3-27b.json").read_text())
        one = bieten.most(cfg, "kunde-a asks")
        room = Room({"kunde-a": [GOOD], "kunde-b": [GOOD]})
        self.assertEqual(self.round(room, "@all", kosten=str(1.9 * one))[:2], (2, {}))
        self.assertEqual(room.asked, {"kunde-a": [], "kunde-b": []})
        self.assertEqual(self.round(room, "@all", kosten=str(2.1 * one))[0], 0)

    def test_no_more_runs_of_ase_at_a_time_than_set(self):
        names = [f"kunde-{x}" for x in "abcdef"]
        self.buyers(*names)
        now, most, lock = [0], [0], threading.Lock()

        def submit(*_):
            with lock:
                now[0] += 1
                most[0] = max(most[0], now[0])
            time.sleep(0.1)
            with lock:
                now[0] -= 1
            return {"plan": 0.0, "run": 0.0}
        self.assertEqual(self.round(Room({b: [GOOD] for b in names}), "@all", submit=submit)[0], 0)
        self.assertEqual(most[0], bieten.FLOWS)

    def test_a_list_that_names_no_round_of_buyers_asks_nobody(self):
        for names in ("", "kunde-a,", "kunde-a,kunde-a", "kunde-a,../x", "kunde-a,kunde-z"):
            room = Room({"kunde-a": [GOOD]})
            self.assertEqual((self.round(room, names)[:2], room.asked["kunde-a"]), ((2, {}), []), names)


if __name__ == "__main__":
    unittest.main()
