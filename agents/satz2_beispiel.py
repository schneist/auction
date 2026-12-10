#!/usr/bin/env python3
"""Proposition 2 of the article (the pivot rule collects the most), the case its proof has to take care of: a
discount on every unit, under which an order worth nothing can be worth doing for the others. No model call.

    python3 agents/satz2_beispiel.py OUT.json
    python3 agents/satz2_beispiel.py zahlungen OUT.json

Example N (first form). One supplier asks 100 for a report and, from 2 reports on, 60 less for every report: 1
report costs 100, 2 cost 80. Buyer A has an order worth 500, buyer B one worth 1. Both are done (421 against 400
with A alone): B's order is done because it makes A's report cheaper. Under the pivot rule A pays 0 - (421 - 500)
= 79 and B pays 400 - (421 - 1) = -20: the exchange pays B, and it is short 80 - 59 = 21. If B's order carries a
cost of waiting of 1000 a period, it is not done, the surplus is 400, the surplus without B, and B pays 0. So the
type of a buyer at which the others are no better off with it than without it is not "everything is worth
nothing" but "its orders are not worth doing", and that needs a cost of waiting. Every figure is asserted.

zahlungen: the pivot payments of every buyer at the true orders on the 40 large rounds with a discount (rounds and
optima of trial 43), how many are below 0, and the balance of each round, asserted against trial 43.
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


def main(argv):
    if len(argv) == 1:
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
