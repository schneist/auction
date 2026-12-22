#!/usr/bin/env python3
"""Appendix B of the article: the wording of the questions, written from the functions that made the prompts.

    python3 agents/anhang_b.py OUT.md

Writes, for one buyer of one large round (CASE), the whole question under the pivot rule, then for every other rule
only what differs from it, the question of the small rounds, the wordings of trials 37 and 38, and the question to
the central model for the same round. No model call.

Check before anything is written: the questions made here for CASE are, byte for byte, those that were sent in
trials 41, 42, 45 and 50 (SENT: the SHA-256 of the prompt files of those series, taken from the files the runs read).
"""
from __future__ import annotations

import difflib
import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import melden  # noqa: E402
import melden_gross  # noqa: E402
import planer  # noqa: E402

ROUND, BUYER = "klein-3p-grosser-rabatt-0", 0
SENT = {   # rule -> SHA-256 of the prompt file of CASE as the series read it
    "pivot": "335cec1a91b9b5ee00c3b81ff53b106af0bb1023425fea9ffbe3f4d134954e0b",          # trial 42
    "pay-as-bid": "bed9625cf3a3792f651707ccb0ecd44c139d023c7e788704cf9587b95c4ba13f",     # trial 42
    "list-price": "4ba12b54db0b1624e7aa9a70dd5dee95799cd8c001d5c8e23503f59891b1a87f",     # trial 45
    "pivot-list": "bc45c9e2ed8f9b27a26f8a0769a1960cb8e59e3188a2a68d97ea8a0eb103d180",     # trial 50
    "pivot-fee": "822a42da51dd5ad08f44f02297db44440d0655316500c6cedbb8d5c2cd1b6601",      # trial 50
    "pivot-covered": "be930c433e7f5949a3659e32a617e5e665fbacd49eee807b938b13f390ea3925",  # trial 50
}
SENT_CENTRAL = "15b75d975b17d735fdeddc82897a159cc76503d69e132193bf228183ad74886c"        # trial 41
NAMES = {"pivot": "pivot", "pay-as-bid": "pay-as-bid", "list-price": "list prices", "pivot-list": "pivot at list prices",
         "pivot-fee": "the fee", "pivot-covered": "the covered rule"}


def sha(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def changed(base, other):
    """The paragraphs of `other` that are not in `base`, in order (a paragraph is a line of the prompt)."""
    a, b = base.split("\n"), other.split("\n")
    out = []
    for tag, _, _, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if tag in ("replace", "insert"):
            out += [line for line in b[j1:j2] if line]
    return out


def quote(text):
    return "\n".join("> " + line if line else ">" for line in text.rstrip("\n").split("\n"))


SYSTEMTEXT_68 = "d518c260a44ad5633bb89a8c247d7b814de755aab46a0f15168dc2f7562b6db2"


def main(argv):
    if len(argv) != 1:
        print(__doc__, file=sys.stderr)
        return 2
    spec40 = json.loads((HERE / "round40" / "spec.json").read_text())
    cap = json.loads((HERE / "round45" / "spec.json").read_text())["cap"]
    rnd = [r for r in planer.draw_gross(spec40) if r["id"] == ROUND][0]
    made = {rule: melden_gross.prompt(rnd, BUYER, rule, cap if rule == "list-price" else None) for rule in SENT}
    for rule, text in made.items():
        assert sha(text) == SENT[rule], ("the question as it was sent", rule)
    central = planer.prompt_places(rnd)
    assert sha(central) == SENT_CENTRAL, "the question to the central model as it was sent"
    small = melden.prompt(rnd, BUYER, "pivot")
    lines = ["## Appendix B: the wording of the questions", "",
             f"Every question is one text, sent once, with no tool and, except in the crossed arm of Section 6.2 (B.5), with no "
             f"system text of ours. The texts below are written by "
             f"`agents/anhang_b.py` from the functions that made the prompts of the series; for the buyer shown, the script checks "
             f"that they are, byte for byte, the questions that were sent. The buyer is `kunde-{BUYER}` of the round `{ROUND}`.", "",
             "### B.1 A buyer on a large round, pivot", "", quote(made["pivot"]), ""]
    lines += ["### B.2 The other rules on the large rounds", "",
              "The question is the one of B.1 except for the paragraphs given here.", ""]
    for rule in ("pay-as-bid", "list-price", "pivot-list", "pivot-fee", "pivot-covered"):
        diff = changed(made["pivot"], made[rule])
        assert diff and any(line.startswith("What you pay: ") for line in diff), ("the rule's paragraph differs", rule)
        lines += [f"**{NAMES[rule]}** (`{rule}`)", "", quote("\n\n".join(diff)), ""]
    lines += ["### B.3 The small rounds", "",
              "No supplier has places and the buyer is not given stage times. The question differs from B.1 in its first line, "
              "in the description of the orders and offers, and in the paragraph on how the exchange decides:", "",
              quote("\n\n".join(line for line in changed(made["pivot"], small) if not line.startswith(("- ", "    ")))), "",
              "The rule that looks like pivot and is not (the trap) adds one sentence to the paragraph \"What you pay\" of the pivot rule:", "",
              quote(melden.ZUSCHLAG), "",
              "The pivot rule in words that do not name what a buyer's presence costs the others, first as two totals, then as a "
              "payment with an amount given back:", "",
              quote("What you pay: " + melden.rule_text("pivot", "rechnung")), "",
              quote("What you pay: " + melden.rule_text("pivot", "rabatt")), ""]
    lines += ["### B.4 The central model", "", "One question for a whole round, here the round of B.1:", "", quote(central), ""]
    # B.3 with room to reason (trials 65 and 68): the one line that differs from the question of B.3
    denk = changed(small, melden.prompt(rnd, BUYER, "pivot", nachdenken=True))
    assert len(denk) == 1, "room to reason changes exactly one line"
    lines += ["### B.3a Room to write out reasoning", "",
              "In the arms with room to write out reasoning (Section 6.2) the question differs from B.3 in this one line:", "", quote(denk[0]), ""]
    # B.5: the system text of trial 68 (round68/vorab.md), as the callers read it; its sha256 stands in every result.json
    st = (HERE / "round68" / "systemtext.txt").read_bytes()
    assert hashlib.sha256(st).hexdigest() == SYSTEMTEXT_68, "the system text of trial 68 as it was sent"
    lines += ["### B.5 The system text of the crossed arm", "",
              "In the cells with a system text (Section 6.2) this text was sent as the system text (the platform's `system` "
              "field, or a system message on the rented machines); the questions were those of the cells without it (B.3, "
              "or B.3a):", "",
              quote(st.decode("utf-8").rstrip("\n")), ""]
    Path(argv[0]).write_text("\n".join(lines), newline="\n")
    print(f"{len(lines)} lines, {sum(len(x) for x in lines)} characters; {len(SENT) + 1} questions compared with those sent")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
