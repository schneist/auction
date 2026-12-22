"""agents/bieten.py with a stand-in for Bedrock. With ASE in the environment the orders go through ase itself, otherwise
the commands of the flow run one after the other."""
import contextlib
import io
import json
import os
import shutil
import sys
import tempfile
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


class BietenTest(unittest.TestCase):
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


if __name__ == "__main__":
    unittest.main()
