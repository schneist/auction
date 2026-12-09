#!/usr/bin/env python3
"""Trial 45, before figures of a new size (CLAUDE.md of ase, L#33): the solver against trying every way on small
random rounds whose stated figures go up to the ceilings of the spec (a worth of 10 000, 300 for a period of
waiting, 4 000 for being late), many of them exactly at the ceiling, as buyers state them when a higher statement
costs nothing. The rounds are drawn as in tests/test_places.py (one or two places, long runs in some).

    python3 agents/decke_probe.py SPEC [CASES]      prints the number of rounds compared; exit 1 at the first difference
"""

from __future__ import annotations

import json
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from auction import exchange  # noqa: E402
from tests.test_exchange import BIDS  # noqa: E402
from tests.test_places import brute_force, clear, one_buyer, with_places  # noqa: E402


def draw(rng, cap):
    bid_data = with_places(BIDS, rng.randint(1, 2))
    for d in bid_data:
        for offer in d["items"].values():
            offer["price"] = rng.randint(5, 500)
            offer["attributes"] = {"millis": rng.randint(5, 120) * 1000, "success-ppm": rng.randint(600, 1000) * 1000}
    bid_data[1]["rules"][0]["then"]["perUnit"] = rng.randint(1, 4)
    if rng.random() < 0.3:
        for d in bid_data:
            for offer in d["items"].values():
                offer["attributes"]["millis"] *= 700
    orders = []
    for k, workflow in enumerate(rng.choice([("reparatur-bericht", "reparatur-bericht"), ("reparatur-bericht", "nur-bericht", "nur-bericht"),
                                             ("nur-bericht", "nur-bericht", "nur-bericht"), ("reparatur-bericht", "nur-bericht")])):
        top = rng.random() < 0.5
        o = {"id": f"o{k}", "workflow": workflow, "value": cap["value"] if top else rng.randint(1, cap["value"])}
        kind = rng.randint(0, 3)
        if kind <= 1:
            o["waiting"] = {"per": rng.choice([1000, 7000]), "amount": cap["waiting"] if rng.random() < 0.5 else rng.randint(1, cap["waiting"])}
        elif kind == 2:
            o["deadline"] = {"max": rng.randint(20, 250) * 1000, "lateCost": cap["lateCost"] if rng.random() < 0.5 else rng.randint(1, cap["lateCost"])}
        if rng.random() < 0.5:
            o["untilAccepted"] = True
        orders.append(o)
    return bid_data, orders


def main(argv):
    cap = json.loads(Path(argv[0]).read_text())["cap"]
    rng = random.Random(45)
    n = int(argv[1]) if len(argv) > 1 else 60
    waited = at_top = 0
    for case in range(n):
        bid_data, orders = draw(rng, cap)
        auction, bids, parsed, award = clear(bid_data, one_buyer(orders))
        best = brute_force(auction, bids, parsed)
        if award["status"] != "optimal" or award["surplus"] != best or exchange.check_clearing(auction, bids, parsed, "r", "o", award, "award"):
            print(f"case {case}: solver {award['status']} {award['surplus']}, every way {best}", file=sys.stderr)
            return 1
        by = {e.bidder: b for e, b in bids}
        o_by = {o.id: o for o in parsed[0][1].orders}
        waited += any(r["accepted"] and r["millis"] > exchange.order_millis(o_by[r["order"]], r["stages"], by) for r in award["orders"])
        at_top += sum(o["value"] == cap["value"] for o in orders)
    print(f"{n} rounds: the solver's surplus is the largest of every way; in {waited} an order waits; {at_top} orders at the ceiling of the worth")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
