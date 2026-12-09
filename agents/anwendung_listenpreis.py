#!/usr/bin/env python3
"""Trial 48: what does money from outside buy? Pivot with its shortfall covered from outside against pivot at list
prices (trial 43), which never needs any, on the rounds of trial 32 with the measured line. A calculation, no runs.

    python3 agents/anwendung_listenpreis.py agents/round32/spec.json agents/round32/anwendung.json agents/round48/subvention.json

For every setting of trial 32 with the measured line the same rounds are drawn again (same seed, same order of
draws). The exchange clears once with the bids as they are (the optimum; pivot may be short) and once as if no
supplier gave a discount (pivot at list prices: truthful, never short, the suppliers are paid what their real bids
ask). What the second clearing is really worth is its worth to the buyers less the real cost of its quantities.

Checks before anything is written (CLAUDE.md of ase, L#27, L#33): surplus, surplus of the purchase in turn, payments
to the suppliers and the balance under pivot of every setting are those of trial 32, to the unit; the clearing at
list prices is never worth more than the optimum; its worth by a second way (the buyers' own worth of settle.py);
the clearing at list prices costs quantity times list price; under pivot at list prices the buyers' payments cover the
suppliers at list prices and so at their real prices.
"""

from __future__ import annotations

import copy
import json
import random
import sys
from fractions import Fraction
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import anwendung  # noqa: E402
import vergleich  # noqa: E402
from auction import exchange, settle  # noqa: E402

SEED = "{seed}-{waiting}-{places}-{discount}"


def one_round(rng, table, assumed, offer, places, waiting):
    """The draws of anwendung.one_round in the same order, then the clearing at list prices."""
    n = assumed["buyers"] * assumed["ordersPerBuyer"]
    orders_data = anwendung.draw_orders(rng, table, assumed, waiting)
    share = assumed["fixedSharePct"]
    bids_data = [anwendung.bid_data("gross", offer["gross"], n, places, anwendung.MEASURED, assumed["discountFrom"], share),
                 anwendung.bid_data("klein", offer["klein"], n, None, anwendung.MEASURED, assumed["discountFrom"], share)]
    auction, bids, orders = anwendung.load(anwendung.announcement(table, n), bids_data, orders_data)
    award = exchange.clear(auction, bids, orders, "r", "o")
    assert award["status"] == "optimal"
    turn = anwendung.in_turn(random.Random(rng.random()), bids, orders, places)
    pivot = settle.settle(auction, bids, orders, award, "pivot")
    listed = copy.deepcopy(bids_data)
    for d in listed:
        d["rules"] = []
    la, lb, lo = anwendung.load(anwendung.announcement(table, n), listed, orders_data)
    laward = exchange.clear(la, lb, lo, "r", "o")
    assert laward["status"] == "optimal" and exchange.check_clearing(la, lb, lo, "r", "o", laward, "award") == []
    s = settle.settle(la, lb, lo, laward, "pivot")
    by = {e.bidder: b for e, b in bids}
    q = {w["bidder"]: w["quantities"] for w in laward["winners"]}
    real = sum(vergleich.price(by[m], x) for m, x in q.items())
    assert laward["total"] == sum(offer[m][c][0] * k for m, x in q.items() for c, k in x.items()), "at list prices: quantity times list price"
    worth = laward["surplus"] + laward["total"]
    assert worth == sum(settle.own_worth(laward, e.buyer) for e, _ in lo), "second way: the buyers' own worth"
    at_list = worth - real
    assert at_list <= award["surplus"], ("no clearing above the optimum", at_list, award["surplus"])
    assert s["buyersPay"] >= laward["total"] >= real, ("pivot at list prices covers the suppliers", s["buyersPay"], laward["total"], real)
    return award, turn, pivot, at_list, s["buyersPay"] - real


def ratio(a, b):
    return round(float(Fraction(a, b)), 2) if b > 0 else None


def run(spec, base, earlier):
    table = json.loads((base / spec["table"]).read_text())
    assumed = spec["assumed"]
    offer = anwendung.offers(table, assumed)
    old = {(c["waiting"], c["places"]): c for c in earlier["configs"] if c["discountPct"] == anwendung.MEASURED}
    rows = []
    for waiting in spec["waiting"]:
        for places in spec["capacityOfGross"]:
            rng = random.Random(SEED.format(seed=spec["seed"], waiting=waiting, places=places, discount=anwendung.MEASURED))
            row = {"waiting": waiting, "places": places, "rounds": spec["rounds"], "surplus": 0, "inTurnSurplus": 0, "suppliers": 0,
                   "pivotBalance": 0, "pivotShortRounds": 0, "outside": 0, "listSurplus": 0, "listBalance": 0, "listBelowOptimumRounds": 0,
                   "lostAtListInShortRounds": 0}
            for _ in range(spec["rounds"]):
                award, turn, pivot, at_list, list_balance = one_round(rng, table, assumed, offer, places, waiting)
                row["surplus"] += award["surplus"]
                row["inTurnSurplus"] += turn[0]
                row["suppliers"] += award["total"]
                row["pivotBalance"] += pivot["balance"]
                row["pivotShortRounds"] += pivot["balance"] < 0
                row["outside"] += max(0, -pivot["balance"])
                row["listSurplus"] += at_list
                row["listBalance"] += list_balance
                row["listBelowOptimumRounds"] += at_list < award["surplus"]
                row["lostAtListInShortRounds"] += (award["surplus"] - at_list) if pivot["balance"] < 0 else 0
            o = old[(waiting, places)]
            same = (row["surplus"], row["inTurnSurplus"], row["suppliers"], row["pivotBalance"], row["pivotShortRounds"]) == \
                   (o["surplus"], o["inTurnSurplus"], o["suppliers"], o["rules"]["pivot"]["balance"], o["rules"]["pivot"]["short"])
            assert same, ("probe: the rounds of trial 32", waiting, places, row, o)
            row["lostAtList"] = row["surplus"] - row["listSurplus"]
            row["lostAtListPct"] = round(float(Fraction(row["lostAtList"], row["surplus"]) * 100), 2)
            row["listOverInTurn"] = row["listSurplus"] - row["inTurnSurplus"]
            row["netOutside"] = max(0, -row["pivotBalance"])
            row["lostAtListPerOutside"] = ratio(row["lostAtList"], row["outside"])
            row["lostAtListPerNetOutside"] = ratio(row["lostAtList"], row["netOutside"])
            rows.append(row)
            print(json.dumps(row), flush=True)
    return {"spec": spec, "tableSha256": table["sha256"], "configs": rows}


def main(argv):
    if len(argv) != 3:
        print(__doc__, file=sys.stderr)
        return 2
    spec_path = Path(argv[0])
    result = run(json.loads(spec_path.read_text()), spec_path.parent, json.loads(Path(argv[1]).read_text()))
    Path(argv[2]).write_text(json.dumps(result, indent=1, ensure_ascii=False, sort_keys=True) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
