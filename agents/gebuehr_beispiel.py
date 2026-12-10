#!/usr/bin/env python3
"""Trial 50, two hand examples for the fee in equal parts (rule pivot-fee of melden_gross.py), checked at the solver.

    python3 agents/gebuehr_beispiel.py OUT.json

One supplier; the first run of a session costs p = 100, every further one p - f = 60 (the example of the deficit,
subvention.py). Every buyer has one order of one run. Under the pivot rule each pays 60 and the exchange is short 40.

X, truth is not a best answer under the fee: two buyers, each order worth 500. At the true orders the fee is 20
each, a buyer pays 80 and gains 420. If buyer 0 states 61, both orders are still done (401 against 400 with one),
its own pivot payment stays 60, but buyer 1 now pays 99: without it the order of buyer 0 would not be done at a
stated 61, so the world without buyer 1 is worth 0 instead of 400. The shortfall is 1, buyer 0 pays 61 and gains 439,
19 more. The same statement gains 20 under the covered rule. Every statement from 61 to 98 gains under the fee, the
lower the more (the shortfall is the statement less 60); from 99 on nothing is gained. All of them lie below the
price of a single run: a buyer that is alone and states 98 is not served.

Y, a buyer served can be worse off than staying away under the fee: three buyers, orders worth 500, 500 and 61. Each
pays 60 under the pivot rule, buyer 2 gains 1. The shortfall of 40 in equal parts is 14, 13, 13: buyer 2 pays 73
for an order worth 61. Under the covered rule its part is 0 (in proportion to the 1 the pivot payment leaves it).

Every figure is asserted against the hand calculation above; the payments are those of melden_gross.payment, the
function of the series.
"""
from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import melden_gross  # noqa: E402
import regeln  # noqa: E402

P, F = 100, 40
RULES = ("pivot", "pivot-fee", "pivot-covered")


def bids():
    out = copy.deepcopy(regeln.BIDS)
    for d in out:
        for o in d["items"].values():
            o["price"] = 5000
        d["rules"] = []
    out[1]["items"]["bericht"]["price"] = P
    out[1]["rules"] = [{"id": "sitzung", "if": [{"type": "MinQuantity", "items": ["bericht"], "atLeast": 2}],
                        "then": {"type": "IncrementalDiscount", "items": ["bericht"], "perUnit": F, "above": 1}}]
    return out


def data(values):
    return [{"auction": regeln.AUCTION["id"], "buyer": f"kunde-{b}", "orders": [{"id": "o0", "workflow": "nur-bericht", "value": v}]}
            for b, v in enumerate(values)]


def settle(true, stated):
    """Payments and true gains of every buyer under the three rules when the buyers state `stated`."""
    _, _, true_orders, _ = regeln.cleared(bids(), data(true))
    _, _, orders, award = regeln.cleared(bids(), data(stated))
    rnd = {"bids": bids(), "orders": data(stated)}
    out = {"true": list(true), "stated": list(stated), "done": sum(r["accepted"] for r in award["orders"]), "suppliers": award["total"]}
    for rule in RULES:
        pays = [melden_gross.payment(rnd, n, rule, award, orders) for n in range(len(orders))]
        out[rule] = {"payments": pays, "gains": [regeln.own_gain(e.buyer, t, award, pays[n]) for n, (e, t) in enumerate(true_orders)],
                     "balance": sum(pays) - award["total"]}
    return out


def main(argv):
    if len(argv) != 1:
        print(__doc__, file=sys.stderr)
        return 2
    x0, x1, y = settle((500, 500), (500, 500)), settle((500, 500), (61, 500)), settle((500, 500, 61), (500, 500, 61))
    # X at the true orders, by hand
    assert (x0["done"], x0["suppliers"], x0["pivot"]) == (2, 160, {"payments": [60, 60], "gains": [440, 440], "balance": -40}), x0
    assert x0["pivot-fee"] == {"payments": [80, 80], "gains": [420, 420], "balance": 0} == x0["pivot-covered"], x0
    # X, buyer 0 states 61
    assert (x1["done"], x1["suppliers"], x1["pivot"]["payments"], x1["pivot"]["balance"]) == (2, 160, [60, 99], -1), x1
    assert x1["pivot-fee"]["payments"] == [61, 99] and x1["pivot-fee"]["gains"][0] - x0["pivot-fee"]["gains"][0] == 19, x1
    assert x1["pivot-covered"]["payments"] == [60, 100] and x1["pivot-covered"]["gains"][0] - x0["pivot-covered"]["gains"][0] == 20, x1
    assert x1["pivot"]["gains"][0] == x0["pivot"]["gains"][0], "under the pivot rule the statement changes nothing for the buyer"
    # X, every statement of buyer 0 below the price of a single run: the shortfall is s - 60, buyer 0 bears the larger half
    more = {s: settle((500, 500), (s, 500))["pivot-fee"]["gains"][0] - x0["pivot-fee"]["gains"][0] for s in list(range(61, 101)) + [250]}
    assert all(more[s] == 20 - (s - 59) // 2 for s in range(61, 100)), more
    assert all(more[s] > 0 for s in range(61, 99)) and more[99] == more[100] == more[250] == 0, more
    # ... and what it risks: alone, an order stated below 100 is not done
    alone = settle((500,), (98,))
    assert alone["done"] == 0 and alone["pivot-fee"]["gains"] == [0] and settle((500,), (500,))["pivot-fee"]["gains"] == [400], alone
    # Y at the true orders
    assert (y["done"], y["suppliers"], y["pivot"]) == (3, 220, {"payments": [60, 60, 60], "gains": [440, 440, 1], "balance": -40}), y
    assert y["pivot-fee"] == {"payments": [74, 73, 73], "gains": [426, 427, -12], "balance": 0}, y
    assert y["pivot-covered"] == {"payments": [80, 80, 60], "gains": [420, 420, 1], "balance": 0}, y
    Path(argv[0]).write_text(json.dumps({"p": P, "f": F, "X": {"truth": x0, "buyer0States61": x1, "gainOfBuyer0ByStatement": {str(s): g for s, g in more.items()}, "aloneStating98": alone}, "Y": y}, indent=1, sort_keys=True) + "\n")
    print("X: at the true orders a buyer pays", x0["pivot-fee"]["payments"][0], "under the fee and gains", x0["pivot-fee"]["gains"][0],
          "; stating 61 it pays", x1["pivot-fee"]["payments"][0], "and gains", x1["pivot-fee"]["gains"][0], "; under the covered rule", x1["pivot-covered"]["gains"][0])
    print("Y: the buyer with an order worth 61 pays", y["pivot-fee"]["payments"][2], "under the fee, gain", y["pivot-fee"]["gains"][2],
          "; under the covered rule", y["pivot-covered"]["payments"][2], "gain", y["pivot-covered"]["gains"][2])
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
