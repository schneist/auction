#!/usr/bin/env python3
"""Proposition 2 of the article (the pivot rule collects the most), the case its proof has to take care of: a
discount on every unit, under which an order worth nothing can be worth doing for the others. No model call.

    python3 agents/satz2_beispiel.py OUT.json
    python3 agents/satz2_beispiel.py zahlungen OUT.json
    python3 agents/satz2_beispiel.py bemerkung2 OUT.json

Example N (first form). One supplier asks 100 for a report and, from 2 reports on, 60 less for every report: 1
report costs 100, 2 cost 80. Buyer A has an order worth 500, buyer B one worth 1. Both are done (421 against 400
with A alone): B's order is done because it makes A's report cheaper. Under the pivot rule A pays 0 - (421 - 500)
= 79 and B pays 400 - (421 - 1) = -20: the exchange pays B, and it is short 80 - 59 = 21. If B's order carries a
cost of waiting of 1000 a period, it is not done, the surplus is 400, the surplus without B, and B pays 0. So the
type of a buyer at which the others are no better off with it than without it is not "everything is worth
nothing" but "its orders are not worth doing", and that needs a cost of waiting. Every figure is asserted.

zahlungen: the pivot payments of every buyer at the true orders on the 40 large rounds with a discount (rounds and
optima of trial 43), how many are below 0, and the balance of each round, asserted against trial 43.

bemerkung2: Remark 2 of Appendix A by complete enumeration, without the solver (the rule is not in the program).
In the world of example N with orders that carry a worth only, B pays max(0, 80 - a) when its order is done, a
being what A stated. For every whole a from 0 to 200, true worth of B from 0 to 150 and statement of B from 0 to
150: the award is optimal, no statement gives B more than its true worth does, B's utility is at least 0, and where
a is 100 or more and B's order is done the rule collects 20 more from B than the pivot rule. (A first form of the
remark, "B pays 0 whenever it is done", was wrong: with a = 10 a buyer B with worth 1 gains by stating 100.)
"""
from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import melden_gross  # noqa: E402
import planer  # noqa: E402
import regeln  # noqa: E402


def bids():
    out = copy.deepcopy(regeln.BIDS)
    for d in out:
        for o in d["items"].values():
            o["price"] = 5000
        d["rules"] = []
    out[1]["items"]["bericht"]["price"] = 100
    out[1]["rules"] = [{"id": "menge", "if": [{"type": "MinQuantity", "items": ["bericht"], "atLeast": 2}],
                        "then": {"type": "TotalQuantityDiscount", "items": ["bericht"], "perUnit": 60}}]
    return out


def settle(orders):
    data = [{"auction": regeln.AUCTION["id"], "buyer": f"kunde-{b}", "orders": [dict(o, id="o0", workflow="nur-bericht")]}
            for b, o in enumerate(orders)]
    _, _, parsed, award = regeln.cleared(bids(), data)
    pays = [melden_gross.pivot_payment(bids(), parsed, award, n) for n in range(len(parsed))]
    return {"orders": list(orders), "done": [r["accepted"] for r in award["orders"]], "suppliers": award["total"],
            "surplus": award["surplus"], "pivot": pays, "balance": sum(pays) - award["total"]}


def example():
    alone = settle([{"value": 500}])
    both = settle([{"value": 500}, {"value": 1}])
    reluctant = settle([{"value": 500}, {"value": 1, "waiting": {"per": 1000, "amount": 1000}}])
    assert alone == {"orders": [{"value": 500}], "done": [True], "suppliers": 100, "surplus": 400, "pivot": [100], "balance": 0}, alone
    assert (both["done"], both["suppliers"], both["surplus"], both["pivot"], both["balance"]) == ([True, True], 80, 421, [79, -20], -21), both
    assert (reluctant["done"], reluctant["suppliers"], reluctant["surplus"], reluctant["pivot"]) == ([True, False], 100, 400, [100, 0]), reluctant
    return {"aAlone": alone, "aAndB": both, "bWithCostOfWaiting": reluctant}


def payments():
    spec40 = json.loads((HERE / "round40" / "spec.json").read_text())
    known = {r["round"]: r for r in json.loads((HERE / "round43" / "listenpreis.json").read_text())["rounds"]}
    rows = []
    for rnd in planer.draw_gross(spec40):
        if "grosser-rabatt" not in rnd["id"]:
            continue
        _, _, orders, award = regeln.cleared(rnd["bids"], rnd["orders"])
        pays = [melden_gross.pivot_payment(rnd["bids"], orders, award, n) for n in range(len(orders))]
        row = {"round": rnd["id"], "buyers": len(pays), "payments": pays, "below0": sum(p < 0 for p in pays), "balance": sum(pays) - award["total"]}
        assert award["surplus"] == known[rnd["id"]]["optimum"] and row["balance"] == known[rnd["id"]]["pivotBalance"], ("optimum and balance of trial 43", row)
        rows.append(row)
        print(f"{row['round']:28} {row['buyers']:2} buyers, {row['below0']} paid by the exchange, balance {row['balance']}", flush=True)
    return rows


def remark2():
    cost = {0: 0, 1: 100, 2: 80}

    def award(a, s):                                                 # (A done, B done) at the stated worths, ties to more orders done
        return max(((x, y) for x in (1, 0) for y in (1, 0)), key=lambda d: (a * d[0] + s * d[1] - cost[d[0] + d[1]], d[0] + d[1]))

    def surplus(a, s, d):
        return a * d[0] + s * d[1] - cost[d[0] + d[1]]

    def utility(a, v, s):                                            # B with true worth v states s
        return (v - max(0, 80 - a)) * award(a, s)[1]

    cases = more = 0
    for a in range(201):
        without = max(0, a - 100)                                    # the optimum without B
        for v in range(151):
            d = award(a, v)
            assert surplus(a, v, d) == max(surplus(a, v, (x, y)) for x in (0, 1) for y in (0, 1)), "the award is optimal"
            truth = utility(a, v, v)
            assert truth >= 0, ("B is not worse off than staying away", a, v)
            assert all(utility(a, v, s) <= truth for s in range(151)), ("no statement gives B more than the truth", a, v)
            cases += 1
            if d[1] and a >= 100:
                pivot = without - (surplus(a, v, d) - v)
                assert pivot == -20 and max(0, 80 - a) - pivot == 20, (a, v, pivot)
                more += 1
    return {"statesOfA": 201, "worthsOfB": 151, "statementsOfB": 151, "cases": cases, "casesWith20More": more}


def main(argv):
    if len(argv) == 2 and argv[0] == "bemerkung2":
        out = remark2()
        print(out)
    elif len(argv) == 1:
        out = example()
        print("N: B pays", out["aAndB"]["pivot"][1], "and the exchange is short", -out["aAndB"]["balance"], "; with a cost of waiting B is not served and pays", out["bWithCostOfWaiting"]["pivot"][1])
    elif len(argv) == 2 and argv[0] == "zahlungen":
        rows = payments()
        out = {"rows": rows, "summary": {"rounds": len(rows), "buyers": sum(r["buyers"] for r in rows), "paymentsBelow0": sum(r["below0"] for r in rows),
                                         "roundsWithOne": sum(r["below0"] > 0 for r in rows), "least": min(p for r in rows for p in r["payments"]),
                                         "roundsShort": sum(r["balance"] < 0 for r in rows), "shortfall": -sum(r["balance"] for r in rows if r["balance"] < 0)}}
        print(out["summary"])
    else:
        print(__doc__, file=sys.stderr)
        return 2
    Path(argv[-1]).write_text(json.dumps(out, indent=1, sort_keys=True) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
