"""List price with a queue against the auction (trial 17).

  listenpreis.py ORDERS OUT    ORDERS names the measured rounds, the waiting machines, the scarce bidder and cost factors; OUT (json)

Run from the repository root. Positional paths only. Exit codes: 0 ok, 1 invalid input, 2 wrong usage.

A calculation on measured rounds, no solver and no runs. Every order is a flow of stages; a stage is
paid when accepted, so a bidder's price and seconds are those until accepted (cost per attempt and
seconds per attempt, each divided by its success rate). An order with n waiting machines bears
n x usdPerHour / 3600 for every second until its last stage is accepted. One bidder is scarce: it can
fill at most `units` stages of the round.

  list price   every bidder asks its cost x factor. The orders arrive one after the other; each takes
               the assignment that is cheapest for itself (payments + waiting) from what is left of the
               scarce bidder. All orders of arrival are calculated, each equally likely.
  auction      the same prices, one award for all orders: the assignment with the smallest sum of
               payments and waiting, found by trying every assignment.
  pivot        in the auction an order also pays what its presence costs the other orders (their sum
               without it against their sum with it); that money goes to whoever runs the auction.

`waiting.profiles` is a list of profiles, each one count of waiting machines per order. The counts of a
profile are given to the orders in every possible way; the figures are means over those ways.
"""

from __future__ import annotations

import itertools
import json
import sys
from pathlib import Path


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print(__doc__, file=sys.stderr)
        return 2
    path = Path(argv[0])
    spec = json.loads(path.read_text(encoding="utf-8"))
    orders = spec["orders"]
    profiles, per_hour = spec["waiting"]["profiles"], spec["waiting"]["usdPerHour"]
    scarce = spec["scarce"]["bidder"]
    if any(len(c) != len(orders) for c in profiles):
        print(f"error: every profile needs {len(orders)} counts", file=sys.stderr)
        return 1
    # per order: every assignment as (payments at factor 1, seconds, scarce units used, name)
    options = {}
    for o in orders:
        att = json.loads((path.parent / o["round"] / "attributes.json").read_text(encoding="utf-8"))
        stages = list(next(iter(att.values())))
        per_stage = []
        for st in stages:
            per_stage.append([(b, a[st]["costPerAttempt"] / a[st]["successRate"], a[st]["secondsPerAttempt"] / a[st]["successRate"])
                              for b, a in sorted(att.items()) if st in a and a[st]["successRate"] > 0])
        options[o["id"]] = [(sum(x[1] for x in combo), sum(x[2] for x in combo), sum(1 for x in combo if x[0] == scarce), "-".join(x[0] for x in combo))
                            for combo in itertools.product(*per_stage)]
    ids = [o["id"] for o in orders]

    def cost(opt, rate, factor):
        return opt[0] * factor + opt[1] * rate

    def best_joint(which, rates, factor, units):
        """Smallest sum over the orders `which` within `units`; returns (sum, {order: option})."""
        best = None
        for combo in itertools.product(*(options[i] for i in which)):
            if sum(c[2] for c in combo) > units:
                continue
            s = sum(cost(c, rates[i], factor) for i, c in zip(which, combo))
            if best is None or s < best[0] - 1e-12:
                best = (s, dict(zip(which, combo)))
        return best

    rows = []
    for counts, factor in itertools.product(profiles, spec["costFactors"]):
        for units in spec["scarce"]["units"]:
            acc = {"auction": 0.0, "queue": 0.0, "queueWorst": 0.0, "pivot": 0.0, "buyersBetter": 0, "buyersWorse": 0, "buyers": 0,
                   "buyersAuction": 0.0, "differs": 0, "arrivals": 0}
            ways = list(itertools.permutations(counts))
            for way in ways:
                rates = {i: n * per_hour / 3600 for i, n in zip(ids, way)}
                total, award = best_joint(ids, rates, factor, units)
                own_a = {i: cost(award[i], rates[i], factor) for i in ids}
                pivot = {}
                for i in ids:
                    others = [j for j in ids if j != i]
                    without, _ = best_joint(others, rates, factor, units)
                    pivot[i] = max(0.0, (total - own_a[i]) - without)
                own_q = {i: 0.0 for i in ids}
                sums = []
                for arrival in itertools.permutations(ids):
                    left, s, taken = units, 0.0, {}
                    for i in arrival:
                        opt = min((x for x in options[i] if x[2] <= left), key=lambda x: cost(x, rates[i], factor))
                        left -= opt[2]
                        taken[i] = opt[3]
                        own_q[i] += cost(opt, rates[i], factor)
                        s += cost(opt, rates[i], factor)
                    sums.append(s)
                    acc["arrivals"] += 1
                    acc["differs"] += 1 if s > total + 1e-9 else 0
                acc["auction"] += total
                acc["queue"] += sum(sums) / len(sums)
                acc["queueWorst"] += max(sums)
                acc["pivot"] += sum(pivot.values())
                for i in ids:
                    q, a = own_q[i] / len(sums), own_a[i] + pivot[i]
                    acc["buyers"] += 1
                    acc["buyersAuction"] += a
                    acc["buyersBetter"] += 1 if a < q - 1e-9 else 0
                    acc["buyersWorse"] += 1 if a > q + 1e-9 else 0
            n = len(ways)
            rows.append({"counts": counts, "costFactor": factor, "units": units, "auction": round(acc["auction"] / n, 6), "queue": round(acc["queue"] / n, 6),
                         "queueWorst": round(acc["queueWorst"] / n, 6), "lossOfQueue": round(acc["queue"] / acc["auction"] - 1, 4),
                         "arrivalsWorseThanAuction": round(acc["differs"] / acc["arrivals"], 3), "pivotPayments": round(acc["pivot"] / n, 6),
                         "buyersInAuctionWithPivot": round(acc["buyersAuction"] / n, 6),
                         "buyersBetter": acc["buyersBetter"], "buyersWorse": acc["buyersWorse"], "buyers": acc["buyers"]})
    out = Path(argv[1])
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({"rows": rows}, indent=2) + "\n", encoding="utf-8")
    print("counts        factor units  auction   queue  worst   loss  arrivals worse  pivot  buyers+pivot  better/worse of")
    for r in rows:
        print(f"{str(r['counts']):13} {r['costFactor']:6} {r['units']:5}  {r['auction']:.4f}  {r['queue']:.4f} {r['queueWorst']:.4f} {r['lossOfQueue'] * 100:5.1f}%  {r['arrivalsWorseThanAuction']:13.2f} {r['pivotPayments']:.4f}  {r['buyersInAuctionWithPivot']:.4f}       {r['buyersBetter']}/{r['buyersWorse']} of {r['buyers']}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
