#!/usr/bin/env python3
"""Does the pivot rule still make the true worth a best answer when the clearing uses average amounts for the costs of time?
An example with the solver that it does not. No model calls.

    python3 agents/durchschnitt_beispiel.py     the first buyer, in the order of the 80 large rounds, that ends below zero with its true worths

All buyers state their true worths; the clearing and the pivot payment take 16 for waiting and 200 for being late (mittlere_dringlichkeit.py);
the gain is counted with the true figures. The same buyer then states 1 for each worth, the others as before. Asserted: it ends higher;
and with the true costs of time in the clearing the same buyer does not end below zero with its true worths, nor higher with 1 (Proposition 1).
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE)]
import melden  # noqa: E402
import mittlere_dringlichkeit as md  # noqa: E402
import regeln  # noqa: E402
import warteschlange_gemeldet as wg  # noqa: E402


def gains(bids, data, true, change, average):
    """What every buyer ends with by its true figures; change: buyer index -> its orders with other worths."""
    own = [change.get(n, b["orders"]) for n, b in enumerate(data)]
    used = [{**b, "orders": md.assumed(o, "average") if average else o} for b, o in zip(data, own)]
    auction, b, orders, award = regeln.cleared(bids, used)
    paid = {x["buyer"]: x["payment"] for x in melden.abrechnen(auction, b, orders, award, "pivot")["buyers"]}
    return [regeln.own_gain(e.buyer, o, award, paid.get(e.buyer, 0)) for e, o in true], [paid.get(e.buyer, 0) for e, _ in true]


def main():
    for item in regeln.AUCTION["items"]:
        item["quantity"] = wg.SPEC["quantity"]
    for seen, (rid, bids, data, _) in enumerate(r for r in wg.rounds() if r[0] != md.HEAVY):
        true = regeln.load(bids, data)[2]
        got, paid = gains(bids, data, true, {}, True)
        for n, g in enumerate(got):
            if g >= 0:
                continue
            low = {n: [{**o, "value": 1} for o in data[n]["orders"]]}
            other, _ = gains(bids, data, true, low, True)
            exact, _ = gains(bids, data, true, {}, False)
            exact_low, _ = gains(bids, data, true, low, False)
            assert other[n] > g and exact[n] >= 0 and exact[n] >= exact_low[n], (rid, n)
            print(f"round {rid} (number {seen + 1}), buyer {data[n]['buyer']}: {data[n]['orders']}")
            print(f"average amounts, true worths stated: pays {paid[n]}, ends with {g}; worth 1 stated: ends with {other[n]}")
            print(f"true costs of time in the clearing: ends with {exact[n]}; worth 1 stated: {exact_low[n]}")
            return 0
    print("none found")
    return 1


if __name__ == "__main__":
    sys.exit(main())
