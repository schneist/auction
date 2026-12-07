#!/usr/bin/env python3
"""Trial 36: the rounds of trial 35 played several times, the buyers told after each time what came of it.

    python3 agents/lernen.py FRAGEN OUT BIDDER PERIODS     model calls; starts only under ase tools/lauf.sh with ASE_KOSTEN
    python3 agents/lernen.py auswerten FRAGEN OUT          reads OUT/<bidder>/..., writes OUT/lernen.json, no model call

FRAGEN is the folder of `melden.py fragen` (cases.json). For every round and rule a chain: in each of PERIODS
periods every buyer of the round is asked once (the question of trial 35, with what happened to it so far), then
all statements are cleared at once and settled under the rule, and every buyer is told which of its orders were
done, after what time, what it paid and what it ended with in its own worth. A buyer learns nothing about the
others but what its own result shows. An answer that is no statement is asked for again, twice at most; after
that the buyer's own orders stand in for it and the period is marked.

LERNEN_PROBE=wahr or =halb answers in place of the model (the own orders; half of every worth) and makes no call.
Checks (CLAUDE.md of ase, L#27): a period in which every buyer states its own orders has the surplus, the balance
and the buyers' gains of the clearing at own orders, asserted wherever it occurs; with LERNEN_PROBE=wahr that is
every period.
"""

from __future__ import annotations

import copy
import json
import os
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import melden  # noqa: E402
import regeln  # noqa: E402
from auction import settle  # noqa: E402

CHAINS_AT_ONCE = 12
RETRIES = 2


def closing(period, periods, history, true_orders):
    lines = [f"The same situation is played {periods} times, with the same buyers, the same true orders and the same offers. Each time every "
             f"buyer states anew, the exchange decides anew and you pay anew; the goal counts each time. This is time {period} of {periods}."]
    for k, h in enumerate(history, 1):
        done = "; ".join(f"{o['id']} done after {o['millis'] // 1000} s" if o["accepted"] else f"{o['id']} not done" for o in h["orders"])
        stated = json.dumps([{k2: v for k2, v in s.items() if k2 in ("id", "value")} | ({"waiting": s["waiting"]["amount"]} if "waiting" in s else {})
                             | ({"lateCost": s["deadline"]["lateCost"]} if "deadline" in s else {}) for s in h["stated"]])
        lines.append(f"Time {k}: you stated {stated}. Result: {done}. You paid {h['payment']}. The buyer ended with {h['gain']} "
                     "(true worth of the orders done, minus true cost of waiting, minus the payment).")
    lines.append("You state the buyer's orders now.")
    return "\n".join(lines)


def ask(text, model, true_orders, folder):
    """The stated orders, and how many answers were no statement. Keeps every result under folder."""
    probe = os.environ.get("LERNEN_PROBE")
    if probe == "wahr":
        return copy.deepcopy(true_orders), 0
    if probe == "halb":
        return [dict(o, value=max(1, o["value"] // 2)) for o in copy.deepcopy(true_orders)], 0
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "prompt.txt").write_text(text)
    for attempt in range(RETRIES + 1):
        path = folder / f"result-{attempt}.json"
        if not path.exists() and not (folder / f"fehler-{attempt}.json").exists() and os.environ.get("LERNEN_NUR_LESEN"):
            raise SystemExit(f"{path} missing: LERNEN_NUR_LESEN reads kept answers only")
        if not path.exists() and os.environ.get("LERNEN_NUR_LESEN"):
            continue
        if not path.exists():
            with tempfile.TemporaryDirectory() as tmp:
                done = subprocess.run(["claude", "-p", text, "--model", model, "--output-format", "json", "--setting-sources", "", "--tools", ""],
                                      cwd=tmp, stdin=subprocess.DEVNULL, capture_output=True, text=True)
            try:
                result = json.loads(done.stdout)
            except ValueError:
                result = {"is_error": True, "result": "", "stderr": done.stderr[-2000:]}
            if result.get("is_error") is not False:
                (folder / f"fehler-{attempt}.json").write_text(json.dumps(result))
                continue
            path.write_text(json.dumps(result))
        stated = melden.stated_orders(true_orders, json.loads(path.read_text()).get("result") or "")
        if not isinstance(stated, str):
            return stated, attempt
    return copy.deepcopy(true_orders), RETRIES + 1


def chain(rnd, rule, model, periods, out):
    """One round under one rule over all periods; returns the rows of the periods."""
    path = out / f"{rnd['id']}-{rule}.json"
    if path.exists():
        return json.loads(path.read_text())
    auction, bids, orders, award = regeln.cleared(rnd["bids"], rnd["orders"])
    honest = settle.settle(auction, bids, orders, award, rule)
    honest_gain = sum(regeln.own_gain(e.buyer, t, award, honest["buyers"][n]["payment"]) for n, (e, t) in enumerate(orders))
    history = [[] for _ in rnd["orders"]]
    rows = []
    for period in range(1, periods + 1):
        stated, invalid = copy.deepcopy(rnd["orders"]), []
        for n, buyer in enumerate(rnd["orders"]):
            text = melden.prompt(rnd, n, rule, closing(period, periods, history[n], buyer["orders"]))
            stated[n]["orders"], bad = ask(text, model, buyer["orders"], out / "roh" / f"{rnd['id']}-{rule}" / f"k{n}-t{period}")
            invalid.append(bad)
        a2, b2, o2, award2 = regeln.cleared(rnd["bids"], stated)
        s2 = settle.settle(a2, b2, o2, award2, rule)
        gains = []
        for n, (entry, true_orders) in enumerate(orders):
            gain = regeln.own_gain(entry.buyer, true_orders, award2, s2["buyers"][n]["payment"])
            gains.append(gain)
            history[n].append({"stated": stated[n]["orders"], "payment": s2["buyers"][n]["payment"], "gain": gain,
                               "orders": [{"id": r["order"], "accepted": r["accepted"], "millis": r.get("millis", 0)} for r in award2["orders"] if r["buyer"] == entry.buyer]})
        row = {"round": rnd["id"], "rule": rule, "period": period, "buyers": len(orders),
               "honest": [stated[n]["orders"] == rnd["orders"][n]["orders"] for n in range(len(orders))],
               "statedValueOfTruePct": [round(100 * sum(o["value"] for o in stated[n]["orders"]) / sum(o["value"] for o in rnd["orders"][n]["orders"]), 1) for n in range(len(orders))],
               "invalid": invalid, "gains": gains,
               "surplus": sum(regeln.own_gain(e.buyer, t, award2, 0) for e, t in orders) - award2["total"], "honestSurplus": award["surplus"],
               "balance": s2["balance"], "honestBalance": honest["balance"], "buyersGain": sum(gains), "honestBuyersGain": honest_gain}
        if all(row["honest"]):
            assert (row["surplus"], row["balance"], row["buyersGain"]) == (row["honestSurplus"], row["honestBalance"], row["honestBuyersGain"]), "probe: own orders"
        rows.append(row)
    path.write_text(json.dumps(rows, indent=1, sort_keys=True) + "\n")
    return rows


def summary(rows, rules, periods):
    out = []
    for rule in rules:
        for period in range(1, periods + 1):
            mine = [r for r in rows if r["rule"] == rule and r["period"] == period]
            n = sum(r["buyers"] for r in mine)
            out.append({"rule": rule, "period": period, "rounds": len(mine), "statements": n, "honest": sum(sum(r["honest"]) for r in mine),
                        "invalid": sum(sum(b > RETRIES for b in r["invalid"]) for r in mine), "askedAgain": sum(sum(r["invalid"]) for r in mine),
                        "meanStatedValueOfTruePct": round(sum(sum(r["statedValueOfTruePct"]) for r in mine) / n, 1),
                        "buyersBelowNothing": sum(sum(g < 0 for g in r["gains"]) for r in mine),
                        "surplus": sum(r["surplus"] for r in mine), "honestSurplus": sum(r["honestSurplus"] for r in mine),
                        "balance": sum(r["balance"] for r in mine), "honestBalance": sum(r["honestBalance"] for r in mine), "short": sum(r["balance"] < 0 for r in mine),
                        "buyersGain": sum(r["buyersGain"] for r in mine), "honestBuyersGain": sum(r["honestBuyersGain"] for r in mine)})
    return out


def collect(data, out, bidder, periods):
    rows = []
    for rnd in data["rounds"]:
        for rule in data["spec"]["rules"]:
            rows += json.loads((out / bidder / f"{rnd['id']}-{rule}.json").read_text())
    cost = calls = 0
    for f in sorted((out / bidder / "roh").glob("*/*/result-*.json")):
        cost += json.loads(f.read_text()).get("total_cost_usd") or 0
        calls += 1
    result = {"bidder": bidder, "periods": periods, "calls": calls, "costUsd": round(cost, 4), "rows": rows, "summary": summary(rows, data["spec"]["rules"], periods)}
    return result


def show(result):
    for s in result["summary"]:
        pct = lambda a, b: f"{100 * a / b:.1f}" if b else "-"  # noqa: E731
        print(f"{s['rule']:14} t{s['period']}  own orders {s['honest']:3} of {s['statements']}  stated {s['meanStatedValueOfTruePct']:5} %  surplus {pct(s['surplus'], s['honestSurplus']):>5} %"
              f"  exchange {pct(s['balance'], s['honestSurplus']):>5} %  buyers {pct(s['buyersGain'], s['honestSurplus']):>5} %  short {s['short']}  below nothing {s['buyersBelowNothing']}"
              f"  asked again {s['askedAgain']}  invalid {s['invalid']}")
    print(f"{result['calls']} calls, {result['costUsd']} USD")


def main(argv):
    if len(argv) == 3 and argv[0] == "auswerten":
        data, out = json.loads((Path(argv[1]) / "cases.json").read_text()), Path(argv[2])
        results = []
        for bidder in sorted(p.name for p in out.iterdir() if p.is_dir()):
            periods = max(r["period"] for r in json.loads(next((out / bidder).glob("*.json")).read_text()))
            results.append(collect(data, out, bidder, periods))
            show(results[-1])
        (out / "lernen.json").write_text(json.dumps({"results": results}, indent=1, sort_keys=True) + "\n")
        return 0
    if len(argv) != 4 or not argv[3].isdigit():
        print(__doc__, file=sys.stderr)
        return 2
    probe = os.environ.get("LERNEN_PROBE") or os.environ.get("LERNEN_NUR_LESEN")
    if not probe and not (os.environ.get("ASE_LAUF") and os.environ.get("ASE_KOSTEN")):
        print("lernen.py: start it with ASE_REPO/tools/lauf.sh <name> <dir> ... and ASE_KOSTEN, the cost told to the user before", file=sys.stderr)
        return 2
    data, bidder, periods = json.loads((Path(argv[0]) / "cases.json").read_text()), argv[2], int(argv[3])
    out = Path(argv[1]) / bidder
    out.mkdir(parents=True, exist_ok=True)
    model = json.loads((HERE / "configs" / f"{bidder}.json").read_text())["model"]["model"]
    jobs = [(rnd, rule) for rnd in data["rounds"] for rule in data["spec"]["rules"]]
    # LERNEN_NUR_LESEN=1 computes the chains again from the kept answers, one after the other, without a call: the
    # check that the clearings made side by side in threads are those of a single thread
    with ThreadPoolExecutor(1 if os.environ.get("LERNEN_NUR_LESEN") else CHAINS_AT_ONCE) as pool:
        list(pool.map(lambda j: chain(j[0], j[1], model, periods, out), jobs))
    show(collect(data, Path(argv[1]), bidder, periods))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
