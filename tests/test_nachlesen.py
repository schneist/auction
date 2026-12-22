"""An answer read by its last whole JSON object (melden.LESEN = "letzte", agents/nachlesen.py)."""
import json
import sys
import unittest
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parent.parent), str(Path(__file__).resolve().parent.parent / "agents")]
import melden  # noqa: E402

TRUE = [{"id": "x", "value": 10}]
FINAL = '{"orders": []}'


class LastAnswer(unittest.TestCase):
    def tearDown(self):
        melden.LESEN = "klammern"

    def test_the_draft_reads_from_the_first_brace_to_the_last(self):
        self.assertEqual("klammern", melden.LESEN, "the stored series keep their reading")
        self.assertTrue(melden.stated_orders(TRUE, "cost {a, b}, so " + FINAL).startswith("not JSON"))

    def test_a_formula_or_a_draft_before_the_answer_is_no_error(self):
        for text in ("cost {a, b}, so " + FINAL, '{"orders": [1]} no, better: ' + FINAL, FINAL + " and {this} is why"):
            self.assertEqual(FINAL, melden.last_answer(text), "the last whole object counts")

    def test_one_object_reads_the_same_both_ways(self):
        for text in (FINAL, "```json\n" + FINAL + "\n```", '{"orders": [{"orders": 1}]}', "no answer", "{broken", "{broken}", '{"answer": 1}'):
            melden.LESEN = "klammern"
            a = melden.stated_orders(TRUE, text)
            melden.LESEN = "letzte"
            self.assertEqual(a, melden.stated_orders(TRUE, text), "one object: both ways the same")

    def test_the_stored_change_touches_only_answers_that_were_no_json(self):
        import nachlesen
        import nachlesen_tabelle as t
        delta = t.load(t.HERE / "nachlesen/delta.json.gz")
        key = lambda r: (r["bidder"], r["case"], r["rule"], r["run"])  # noqa: E731
        for name, d in delta["series"].items():
            data = t.load(t.HERE / name)
            was = {key(r): r for r in data["rows"]}
            for r in d["rows"]:
                self.assertTrue(was[key(r)]["invalid"].startswith(nachlesen.UNREAD), "only answers that were no JSON")
                self.assertNotIn("invalid", r)
            have = {(j["bidder"], j["round"], j["rule"], j["run"]) for j in data["joint"]}
            self.assertFalse(have & {(j["bidder"], j["round"], j["rule"], j["run"]) for j in d["joint"]}, "a round-run twice")


if __name__ == "__main__":
    unittest.main()
