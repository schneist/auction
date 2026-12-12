#!/usr/bin/env python3
"""Addendum to trial 59: what the models state for the cost of time under each price of a statement. A count on
stored results, no clearing, no model call.

    python3 agents/zeitangabe.py [--readme README.md]

The gain of the exchange over a queue is mostly the sequence in which orders are served, and the best rules of
thumb sort by the cost of waiting (`preisfindung.py`). So: does the cost of time a model states for a buyer follow
the payment rule as the worth does? `melden_gross.py auswerten` wrote for every statement whether any order's cost
of time (the amount of its cost of waiting, or the late cost of its deadline) is stated above or below the true one
(`timeUp`, `timeDown`). Counted here by rule and model, apart for the buyers that have an order with a cost of time
and for those that have none (they can only state one where there is none).

- pivotal, the 80 large rounds (trials 42 and 44): every statement is the buyer's own orders, so no cost of time
  departs; these rows were written before the directions were, and the count uses `honest`.
- free, the 80 large rounds (trial 45).
- all three, the 16 rounds of trial 47 in three runs: like with like. On the 80 rounds the directions under
  pay-as-bid were not written, so the charged rule stands on these rounds only.

Checks before anything is printed (CLAUDE.md of ase, L#27, a second way): under the free rule the statements that
are the buyer's own orders and those with a worth above the true one are the counts of Table 1 of the article,
typed here from the README of trial 45 (544, 87, 48 and 22, 292, 427 of 595); the 80 rounds have 595 buyers and the
16 rounds 123; a statement that is the buyer's own orders departs in nothing; no buyer without a cost of time
states a lower one; by hand, a true cost of waiting of 5 stated as 3 is "below" and nothing else.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

MODELS = ["haiku", "sonnet", "opus", "gemini-hydrogen-low"]
NAMES = {"haiku": "haiku", "sonnet": "sonnet", "opus": "opus", "gemini-hydrogen-low": "second provider, smallest"}
# rule in the files, its name in the article, the files, what the row says of rounds and runs
PARTS = [("pivot", "pivotal", ["round42/serie.json", "round44/serie.json"], "80 rounds, 1 run"),
         ("list-price", "free (list prices)", ["round45/serie.json"], "80 rounds, 1 run"),
         ("pivot", "pivotal", ["round47/serie-pivot-pay-as-bid.json"], "16 rounds, 3 runs"),
         ("list-price", "free (list prices)", ["round47/serie-list-price.json"], "16 rounds, 3 runs"),
         ("pay-as-bid", "charged (pay-as-bid)", ["round47/serie-pivot-pay-as-bid.json"], "16 rounds, 3 runs")]
TABLE_1 = {"haiku": (544, 22), "sonnet": (87, 292), "opus": (48, 427)}  # free rule: own orders, a worth above the true one (README, trial 45)


def count():
    import melden_gross
    import planer
    hand = melden_gross.direction([{"value": 100, "waiting": {"per": 1000, "amount": 5}}], [{"value": 100, "waiting": {"per": 1000, "amount": 3}}])
    assert hand == {"valueUp": False, "valueDown": False, "timeUp": False, "timeDown": True}, ("probe by hand", hand)
    rounds = planer.draw_gross(json.loads((HERE / "round40" / "spec.json").read_text()))
    timed = {(r["id"], n): any("waiting" in o or "deadline" in o for o in b["orders"]) for r in rounds for n, b in enumerate(r["orders"])}
    assert len(rounds) == 80 and len(timed) == 595, (len(rounds), len(timed))
    out = []
    for rule, name, files, where in PARTS:
        rows = [r for f in files for r in json.loads((HERE / f).read_text())["rows"] if r["rule"] == rule]
        for model in MODELS:
            mine = [r for r in rows if r["bidder"] == model]
            if not mine:
                continue
            buyers = {(r["round"], int(r["case"][len(r["round"]) + 2:].split("-")[0])) for r in mine}
            runs = len({r["run"] for r in mine})
            assert len(mine) == len(buyers) * runs and len(buyers) == (595 if where.startswith("80") else 123), ("probe: the buyers", rule, model, len(mine))
            valid = [r for r in mine if "invalid" not in r]
            if rule == "pivot" and where.startswith("80"):
                assert all(r["honest"] for r in valid), ("probe: pivotal on the 80 rounds", model)
            else:
                assert all("timeUp" in r for r in valid), ("the directions are written", rule, model)
            has = lambda r: timed[(r["round"], int(r["case"][len(r["round"]) + 2:].split("-")[0]))]
            assert not any(r["honest"] and (r.get("timeUp") or r.get("timeDown") or r.get("valueUp") or r.get("valueDown")) for r in valid), "probe: own orders depart in nothing"
            assert not any(r.get("timeDown") for r in valid if not has(r)), "probe: nothing below no cost of time"
            if rule == "list-price" and where.startswith("80"):
                assert (sum(r["honest"] for r in valid), sum(r["valueUp"] for r in valid)) == TABLE_1[model], ("probe: Table 1", model)
            with_time = [r for r in valid if has(r)]
            out.append({"rule": name, "where": where, "model": NAMES[model], "statements": len(mine), "valid": len(valid), "own": sum(r["honest"] for r in valid),
                        "withTime": len(with_time), "below": sum(bool(r.get("timeDown")) for r in with_time), "above": sum(bool(r.get("timeUp")) for r in with_time),
                        "both": sum(bool(r.get("timeDown") and r.get("timeUp")) for r in with_time),
                        "without": len(valid) - len(with_time), "withoutStatesOne": sum(bool(r.get("timeUp")) for r in valid if not has(r))})
    return out


def tables(rows):
    lines = ["| price of a statement | rounds and runs | model | valid statements | the buyer's own orders | statements of buyers with a cost of time (a cost of waiting or a deadline) | "
             "of them: a lower cost of time for at least one order | a higher one for at least one order | both | statements of buyers without a cost of time | of them: states one |",
             "|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        lines.append(f"| {r['rule']} | {r['where']} | {r['model']} | {r['valid']} of {r['statements']} | {r['own']} | {r['withTime']} | {r['below']} | {r['above']} | {r['both']} | "
                     f"{r['without']} | {r['withoutStatesOne']} |")
    return lines


def main(argv):
    if argv and (len(argv) != 2 or argv[0] != "--readme"):
        print(__doc__, file=sys.stderr)
        return 2
    lines = tables(count())
    print("\n".join(lines))
    if argv:
        text = Path(argv[1]).read_text().split("\n")
        missing = [x for x in lines if x not in text]
        assert not missing, f"not in {argv[1]}: {missing}"
        print(f"the {len(lines)} rows of the table stand in {argv[1]}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
