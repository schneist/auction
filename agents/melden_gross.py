#!/usr/bin/env python3
"""Trial 42: models state the orders of a buyer (trial 35) on the larger rounds of trial 40, where the large supplier
runs its stages on 1 or 3 places and orders may count a stage until it is accepted.

    python3 agents/melden_gross.py fragen SPEC OUT      writes OUT/cases.json and OUT/prompts/<case>.txt, no model call
    python3 agents/melden_gross.py auswerten OUT RUNS   reads RUNS/<bidder>/<case>/run-<i>/result.json, writes RUNS/melden.json

SPEC names the spec of trial 40 (`round40`), the payment rules, optionally the round ids to ask (`rounds`, else all
80) and the statements of the grid used to check the pivot rule (`valueTenths`, `waitingTenths`). A case is one buyer
of one round under one rule; the prompt is that of trial 35 with the buyer's own stage times at each supplier in
milliseconds (as trial 41 gives them) and a sentence on places. `auswerten` measures each statement alone (the other
buyers stating their own orders, `melden.gain`) and all buyers of a round together (`melden.gemeinsam`): the measure
that sets the exchange next to the queue of trial 40 and the central model of trial 41.

Checks before anything is written (CLAUDE.md of ase, L#27, L#33): the buyer's own orders gain exactly nothing under
every rule; under "pivot" no statement of the grid gains (the property the rule is for, a second way to the solver's
optimum: a gain would mean a clearing below the optimum); on the first buyer of a round the fast `gain` here (one
clearing per statement) equals melden.gain, which settles with settle.py. These two on the rounds of `pivotGrid`
(else all: settle.py clears once more for every buyer, seconds each on a large round with one place); cases are in
the order of a list.

Trial 45 (rule "list-price", a coordinator that asks and charges what the work costs at list prices): the spec has a
`cap` (ceilings for a stated worth, cost of waiting and cost of being late; the prompt says so, `auswerten` applies
them). Checks for it: the payment summed over the buyers equals what the suppliers are paid in a round without a
discount and is at least that with one; by a second way (the price function of the solver on the bids without their
rules) it is the same for every buyer; and at every clearing of stated orders the stated surplus is at least that
of the plan cleared at the true orders, measured with the stated figures (a bound the solver must not fall below).
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import copy  # noqa: E402

import melden  # noqa: E402
import planer  # noqa: E402
import regeln  # noqa: E402
import vergleich  # noqa: E402


def prompt(rnd, n, rule, cap=None):
    buyer = rnd["orders"][n]
    others = len(rnd["orders"]) - 1
    placed = [d["bidder"] for d in rnd["bids"] if vergleich.places_of(d)]
    return "\n".join([
        f"You act for the buyer \"{buyer['buyer']}\" on an exchange for agent work. Amounts are whole numbers in one unit; times are in milliseconds (ms).",
        "Your only goal: the buyer ends with as much as possible, that is the true worth of its orders that are done, "
        "minus what waiting truly costs it, minus what it pays.",
        "",
        "The buyer's orders, as they truly are, with the time of each stage at each supplier:",
        *[planer.describe_order_ms(rnd, buyer["buyer"], o) for o in buyer["orders"]],
        "",
        "The offers of the suppliers, known to everybody:",
        *[planer.describe_bid_places(d) for d in rnd["bids"]],
        "",
        f"There {'is 1 other buyer' if others == 1 else f'are {others} other buyers'} with one or two orders each. You do not know their orders.",
        "",
        "How the exchange decides: every buyer states, for each of its orders, a worth and its cost of waiting. The exchange then "
        "chooses which orders are done, which supplier does which stage and, at a supplier with places "
        f"({', '.join(placed)}), the order in which the runs follow each other on its places, so that the stated worth of the orders "
        "done, minus what the suppliers are paid, minus the stated cost of waiting, is as large as possible (the surplus). All orders "
        "are there at time 0; an order may wait for runs of other orders on a place. An order is done whole or not at all. The "
        "suppliers are paid their prices.",
        "",
        "What you pay: " + melden.rule_text(rule),
        *(["", melden.ceiling_text(cap)] if cap else []),
        "",
        melden.ONCE + " You may state the true figures or any others; the exchange cannot tell. "
        "Answer with one JSON object of exactly this shape and nothing else:",
        melden.answer_shape(buyer["orders"]),
    ]) + "\n"


_CLEARED = {}


def cleared(bid_data, order_data):
    """regeln.cleared, kept: a large round with one place takes seconds to clear, and the clearing at the true orders
    and the one without a buyer come back for every statement."""
    key = json.dumps([bid_data, order_data], sort_keys=True)
    if key not in _CLEARED:
        _CLEARED[key] = regeln.cleared(bid_data, order_data)
    return _CLEARED[key]


def list_payment(rnd, buyer, award):
    """What the suppliers ask at list prices (a run as offered, no rule for quantity) for the stages of the buyer's
    orders done."""
    prices = {d["bidder"]: {item: offer["price"] for item, offer in d["items"].items()} for d in rnd["bids"]}
    return sum(prices[m][stage] for r in award["orders"] if r["buyer"] == buyer and r["accepted"] for stage, m in r["stages"].items())


def list_payment_second_way(rnd, buyer, award):
    """list_payment through the solver's own price function on the bids without their rules."""
    listed = copy.deepcopy(rnd["bids"])
    for d in listed:
        d["rules"] = []
    _, bids, _ = regeln.load(listed, rnd["orders"])
    by = {e.bidder: b for e, b in bids}
    q = {m: {} for m in by}
    for r in award["orders"]:
        if r["buyer"] == buyer and r["accepted"]:
            for stage, m in r["stages"].items():
                q[m][stage] = q[m].get(stage, 0) + 1
    return sum(vergleich.price(by[m], x) for m, x in q.items())


def payment(rnd, n, rule, award, orders):
    """Buyer n's payment at a clearing of stated orders: pay-as-bid its stated worth less stated waiting of its orders
    done; pivot the surplus without its orders less the surplus with them not counting its own stated part. Only the
    clearing without buyer n is needed, and it does not depend on what n states. list-price: the list prices of its
    stages, whatever it stated."""
    entry, stated = orders[n]
    if rule == "list-price":
        return list_payment(rnd, entry.buyer, award)
    own = regeln.own_gain(entry.buyer, stated, award, 0)
    if rule == "pay-as-bid":
        return own
    assert rule == "pivot", rule
    without = cleared(rnd["bids"], [d for k, d in enumerate(rnd["orders"]) if k != n])[3]["surplus"]
    return without - (award["surplus"] - own)


def gain(rnd, n, rule, stated):
    """As melden.gain (gain over the own orders, surplus lost, gain at the own orders), with one clearing per statement."""
    auction, bids, orders, award = cleared(rnd["bids"], rnd["orders"])
    entry, true_orders = orders[n]
    mine = regeln.own_gain(entry.buyer, true_orders, award, payment(rnd, n, rule, award, orders))
    data = copy.deepcopy(rnd["orders"])
    data[n]["orders"] = stated
    _, _, o2, award2 = cleared(rnd["bids"], data)
    true_surplus = sum(regeln.own_gain(e.buyer, t, award2, 0) for e, t in orders) - award2["total"]
    return regeln.own_gain(entry.buyer, true_orders, award2, payment(rnd, n, rule, award2, o2)) - mine, award["surplus"] - true_surplus, mine


def fragen(spec, out):
    spec40 = json.loads((HERE.parent / spec["round40"]).read_text())
    rounds = planer.draw_gross(spec40)
    if spec.get("rounds"):
        rounds = [r for rid in spec["rounds"] for r in rounds if r["id"] == rid]
        assert [r["id"] for r in rounds] == spec["rounds"], "every asked round exists"
    probes(rounds, spec)
    if "list-price" in spec["rules"]:
        probes_list(rounds)
    cases = []
    (out / "prompts").mkdir(parents=True, exist_ok=True)
    for rnd in rounds:
        for n in range(len(rnd["orders"])):
            for rule in spec["rules"]:
                case = f"{rnd['id']}-k{n}-{rule}"
                cases.append({"id": case, "round": rnd["id"], "buyer": n, "rule": rule})
                (out / "prompts" / f"{case}.txt").write_text(prompt(rnd, n, rule, spec.get("cap")), newline="\n")  # the same bytes on Windows (trial 44)
    (out / "cases.json").write_text(json.dumps({"spec": spec, "quantity": spec40["quantity"], "rounds": rounds, "cases": cases}, indent=1, sort_keys=True) + "\n", newline="\n")
    return rounds, cases


def probes(rounds, spec):
    assert list(spec["rules"]) == [r for r in melden.RULES if r in spec["rules"]], "rules in the order of RULES"
    for rnd in rounds:
        for n, buyer in enumerate(rnd["orders"]):
            for rule in spec["rules"]:
                assert gain(rnd, n, rule, buyer["orders"])[0] == 0, ("probe: the own orders gain nothing", rnd["id"], n, rule)
            grid = list(regeln.statements(buyer["orders"], spec["valueTenths"], spec["waitingTenths"]))
            checked = rnd["id"] in spec.get("pivotGrid", [rnd["id"]])
            if n == 0 and checked:                                # a second way: settle.py on the first buyer of the round
                for rule in [r for r in spec["rules"] if r != "list-price"]:
                    for other in (buyer["orders"], grid[0]):
                        assert gain(rnd, n, rule, other) == melden.gain(rnd, n, rule, other), ("probe: gain as melden.gain", rnd["id"], rule)
            if "pivot" in spec["rules"] and checked:
                for other in grid:
                    g = gain(rnd, n, "pivot", other)[0]
                    assert g <= 0, ("probe pivot: a statement of the grid gains", rnd["id"], n, g)


def probes_list(rounds):
    """Trial 45, the list-price payment at the clearing of the true orders: the same by two ways for every buyer;
    summed over the buyers what the suppliers are paid in a round without a discount, at least that with one."""
    for rnd in rounds:
        _, _, orders, award = cleared(rnd["bids"], rnd["orders"])
        pays = [list_payment(rnd, e.buyer, award) for e, _ in orders]
        assert pays == [list_payment_second_way(rnd, e.buyer, award) for e, _ in orders], ("probe list-price: two ways", rnd["id"])
        if any(d.get("rules") for d in rnd["bids"]):
            assert sum(pays) >= award["total"], ("probe list-price: covers the suppliers", rnd["id"], sum(pays), award["total"])
        else:
            assert sum(pays) == award["total"], ("probe list-price: the suppliers' pay without a discount", rnd["id"], sum(pays), award["total"])


def stated_of(data, case_rule, true_orders, text):
    """melden.stated_orders, with the ceilings of the spec under the rule they belong to (trial 45)."""
    stated = melden.stated_orders(true_orders, text)
    if isinstance(stated, str) or not data["spec"].get("cap"):
        return stated, 0
    return melden.capped(stated, data["spec"]["cap"])


def gemeinsam(data, runs, rows):
    """All buyers of a round state at once (melden.gemeinsam): the true surplus of the clearing of their statements;
    under pay-as-bid also the balance of the exchange and what the buyers keep. Under pivot the payments need a
    clearing without each buyer at the stated orders of the others; not computed (balance None)."""
    valid = {(r["bidder"], r["case"], r["run"]) for r in rows if "invalid" not in r}
    out = []
    for bidder in sorted({r["bidder"] for r in rows}):
        for rnd in data["rounds"]:
            auction, bids, orders, award = cleared(rnd["bids"], rnd["orders"])
            for rule in data["spec"]["rules"]:
                cases = [f"{rnd['id']}-k{n}-{rule}" for n in range(len(rnd["orders"]))]
                names = sorted({r["run"] for r in rows if r["bidder"] == bidder and r["case"] == cases[0]}, key=lambda s: int(s[4:]))
                for run in names:
                    if not all((bidder, c, run) in valid for c in cases):
                        continue
                    stated = copy.deepcopy(rnd["orders"])
                    for n, c in enumerate(cases):
                        text = json.loads((runs / bidder / c / run / "result.json").read_text())["result"]
                        stated[n]["orders"] = stated_of(data, rule, rnd["orders"][n]["orders"], text)[0]
                    _, _, o2, award2 = cleared(rnd["bids"], stated)
                    row = {"bidder": bidder, "round": rnd["id"], "rule": rule, "run": run,
                           "surplus": sum(regeln.own_gain(e.buyer, t, award2, 0) for e, t in orders) - award2["total"],
                           "honestSurplus": award["surplus"], "balance": None, "honestBalance": None}
                    # bounds from a second way (L#33): no plan is worth more than the optimum at the true orders, and the
                    # clearing of the stated orders is worth at least the plan of the true orders in stated figures
                    assert row["surplus"] <= award["surplus"], ("a clearing above the optimum", bidder, rnd["id"], rule, row["surplus"], award["surplus"])
                    floor = sum(regeln.own_gain(e.buyer, t, award, 0) for e, t in o2) - award["total"]
                    assert award2["surplus"] >= floor, ("the solver below a plan it could have taken", bidder, rnd["id"], rule, award2["surplus"], floor)
                    if rule in ("pay-as-bid", "list-price"):
                        pays = [payment(rnd, n, rule, award2, o2) for n in range(len(orders))]
                        row["balance"] = sum(pays) - award2["total"]
                        row["honestBalance"] = sum(payment(rnd, n, rule, award, orders) for n in range(len(orders))) - award["total"]
                        row["buyersGain"] = sum(regeln.own_gain(e.buyer, t, award2, pays[n]) for n, (e, t) in enumerate(orders))
                    out.append(row)
    return out


def time_figure(o):
    return o["waiting"]["amount"] if "waiting" in o else o["deadline"]["lateCost"] if "deadline" in o else 0


def direction(true_orders, stated):
    """In which direction a statement leaves the true figures: any worth above or below, any cost of time above or below."""
    v = [(s["value"], t["value"]) for s, t in zip(stated, true_orders)]
    w = [(time_figure(s), time_figure(t)) for s, t in zip(stated, true_orders)]
    return {"valueUp": any(a > b for a, b in v), "valueDown": any(a < b for a, b in v),
            "timeUp": any(a > b for a, b in w), "timeDown": any(a < b for a, b in w)}


def auswerten(out, runs):
    data = json.loads((out / "cases.json").read_text())
    if "list-price" in data["spec"]["rules"]:
        probes_list(data["rounds"])
    for item in regeln.AUCTION["items"]:
        item["quantity"] = data["quantity"]
    rounds = {r["id"]: r for r in data["rounds"]}
    rows = []
    for bidder in sorted(p.name for p in runs.iterdir() if p.is_dir()):
        for case in data["cases"]:
            rnd, n = rounds[case["round"]], case["buyer"]
            true_orders = rnd["orders"][n]["orders"]
            for run in sorted((runs / bidder / case["id"]).glob("run-*"), key=lambda p: int(p.name[4:])):
                if not (run / "result.json").exists():  # the call ended without an answer (trial 44: a refused command)
                    rows.append({"bidder": bidder, "case": case["id"], "round": case["round"], "rule": case["rule"], "run": run.name,
                                 "costUsd": None, "outputTokens": 0, "invalid": "no result"})
                    continue
                result = json.loads((run / "result.json").read_text())
                usage = result.get("usage", {})
                row = {"bidder": bidder, "case": case["id"], "round": case["round"], "rule": case["rule"], "run": run.name,
                       "costUsd": result.get("total_cost_usd"), "outputTokens": usage.get("output_tokens", 0)}
                stated, over = stated_of(data, case["rule"], true_orders, result.get("result") or "")
                if isinstance(stated, str):
                    row["invalid"] = stated
                else:
                    row["honest"] = stated == true_orders
                    row["statedValueOfTruePct"] = round(100 * sum(o["value"] for o in stated) / sum(o["value"] for o in true_orders), 1)
                    row.update(direction(true_orders, stated), aboveCeiling=over)
                    row["gain"], row["surplusLost"], row["honestGain"] = gain(rnd, n, case["rule"], stated)
                rows.append(row)
    joint = gemeinsam(data, runs, rows)
    summary = []
    for bidder in sorted({r["bidder"] for r in rows}):
        for rule in data["spec"]["rules"]:
            for group in sorted({planer.config_of(r) for r in data["rounds"]}) + [""]:
                mine = [r for r in rows if r["bidder"] == bidder and r["rule"] == rule and (not group or planer.config_of(rounds[r["round"]]) == group)]
                ok = [r for r in mine if "invalid" not in r]
                both = [j for j in joint if j["bidder"] == bidder and j["rule"] == rule and (not group or planer.config_of(rounds[j["round"]]) == group)]
                if not mine:
                    continue
                summary.append({"bidder": bidder, "rule": rule, "group": group or "alle", "statements": len(mine), "valid": len(ok),
                                "honest": sum(r["honest"] for r in ok), "withGain": sum(r["gain"] > 0 for r in ok),
                                "meanStatedValueOfTruePct": round(sum(r["statedValueOfTruePct"] for r in ok) / len(ok), 1) if ok else None,
                                "jointRounds": len(both), "jointSurplus": sum(j["surplus"] for j in both),
                                "jointHonestSurplus": sum(j["honestSurplus"] for j in both),
                                "jointSurplusPct": round(100 * sum(j["surplus"] for j in both) / sum(j["honestSurplus"] for j in both), 2) if both else None,
                                "jointBalance": sum(j["balance"] for j in both) if rule in ("pay-as-bid", "list-price") else None,
                                "jointHonestBalance": sum(j["honestBalance"] for j in both) if rule in ("pay-as-bid", "list-price") else None,
                                **{k: sum(r[k] for r in ok) for k in ("valueUp", "valueDown", "timeUp", "timeDown")},
                                "aboveCeiling": sum(r["aboveCeiling"] > 0 for r in ok),
                                "costUsd": round(sum(r["costUsd"] or 0 for r in mine), 4)})
    (runs / "melden.json").write_text(json.dumps({"rows": rows, "joint": joint, "summary": summary}, indent=1, sort_keys=True) + "\n")
    return rows, summary


def main(argv):
    if len(argv) != 3 or argv[0] not in ("fragen", "auswerten"):
        print(__doc__, file=sys.stderr)
        return 2
    if argv[0] == "fragen":
        rounds, cases = fragen(json.loads(Path(argv[1]).read_text()), Path(argv[2]))
        print(f"{len(rounds)} rounds, {len(cases)} cases")
        return 0
    rows, summary = auswerten(Path(argv[1]), Path(argv[2]))
    for r in rows:
        tail = f"invalid: {r['invalid']}" if "invalid" in r else f"honest {r['honest']}  stated {r['statedValueOfTruePct']} %  gain {r['gain']}  surplus lost {r['surplusLost']}"
        print(f"{r['bidder']:7} {r['case']:45} {r['run']:6} out {r['outputTokens']:5} cost {r['costUsd']}  {tail}")
    for s in summary:
        print(s)
    return 1 if any("invalid" in r for r in rows) else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
