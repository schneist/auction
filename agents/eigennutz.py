"""Bidders that bid for themselves: where pay-as-bid comes to rest (trial 16).

  eigennutz.py RUNDE OUT    RUNDE as auftraege.py writes it (bids at cost), OUT (directory)

Run from the repository root. Positional paths only. Exit codes: 0 ok, 1 invalid input or no rest found, 2 wrong usage.

A calculation, no runs. The bids of RUNDE are taken as each bidder's expected cost until accepted. Every
bidder knows the round and the other bids (complete information) and is paid its bid. In turns each
bidder sets, offer by offer, the price that leaves it the largest margin (price minus cost over the
stages it wins) while the other bids stay: a factor on the cost from 1 (never below cost) to 20 in
steps of 3 %. An offer that wins nothing stays at cost. The turns end when a whole turn changes
nothing (at most 12 turns).

Next to it the saving rule of trial 14 on the bids at cost: a bidder is paid its bid plus what the
round would cost more without it.
"""

from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import abrechnung as ab  # noqa: E402
from auction import winner  # noqa: E402
from auction.canonical import bid_hash  # noqa: E402
from auction.model import parse_bid  # noqa: E402

FACTORS = [1.03 ** k for k in range(0, 102)]
TURNS = 12


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print(__doc__, file=sys.stderr)
        return 2
    runde, out = Path(argv[0]), Path(argv[1])
    try:
        auction, bids = ab._round(runde)
    except ValueError as e:
        return ab._fail(str(e))
    scale = 10 ** auction.minor_units * 1000
    cost = {e.bidder: {i: o["price"] for i, o in e.data["items"].items()} for e, _ in bids}
    data = {e.bidder: copy.deepcopy(e.data) for e, _ in bids}
    factor = {b: {i: 0 for i in items} for b, items in cost.items()}  # index into FACTORS
    solves = 0

    def solve(d):
        nonlocal solves
        solves += 1
        entries = []
        for b in sorted(d):
            bid, issues = parse_bid(d[b], auction)
            if issues:
                raise ValueError(f"{b}: " + "; ".join(i.render() for i in issues))
            entries.append((winner.Entry(b, bid_hash(d[b]), d[b]), bid))
        award = winner.solve(auction, entries, "runde")
        if award["status"] != "optimal":
            raise ValueError(f"the round is {award['status']}")
        return award, {i: w["bidder"] for w in award["winners"] for i in w["quantities"]}

    def total(a):
        return (a["total"] + winner.miss_cost(auction, a.get("missed", [])) + winner.over_cost(auction, a.get("over", {}))) / scale

    def margin(b, d, who):
        return sum(d[b]["items"][i]["price"] - cost[b][i] for i, w in who.items() if w == b)

    try:
        at_cost, who_cost = solve(data)
        savings = {}
        for b in sorted(set(who_cost.values())):
            without, _ = solve({x: d for x, d in data.items() if x != b})
            savings[b] = total(without) - total(at_cost)
        rest = False
        for turn in range(1, TURNS + 1):
            changed = 0
            for b in sorted(data):
                _, who = solve(data)
                for item in sorted(i for i, w in who.items() if w == b):
                    best_k, best = factor[b][item], None
                    for k in range(len(FACTORS)):
                        trial = copy.deepcopy(data)
                        trial[b]["items"][item]["price"] = -(-cost[b][item] * round(FACTORS[k] * 10000) // 10000)
                        _, w = solve(trial)
                        m = margin(b, trial, w)
                        if best is None or m > best:
                            best, best_k = m, k
                        if w.get(item) != b and k > factor[b][item]:
                            break  # past the price at which it loses this stage, and past its present price
                    if best_k != factor[b][item]:
                        changed += 1
                    factor[b][item] = best_k
                    data[b]["items"][item]["price"] = -(-cost[b][item] * round(FACTORS[best_k] * 10000) // 10000)
                # an offer that wins nothing goes back to cost
                _, who = solve(data)
                for item in cost[b]:
                    if who.get(item) != b and factor[b][item] != 0:
                        factor[b][item] = 0
                        data[b]["items"][item]["price"] = cost[b][item]
                        changed += 1
            print(f"turn {turn}: {changed} prices changed", file=sys.stderr)
            if changed == 0:
                rest = True
                break
        final, who = solve(data)
    except ValueError as e:
        return ab._fail(str(e))
    names = sorted(who_cost)
    bidders = {}
    for b in sorted(data):
        won0 = [i for i in names if who_cost[i] == b]
        won = [i for i in names if who.get(i) == b]
        bidders[b] = {"atCost": {"stages": won0, "paid": sum(cost[b][i] for i in won0) / scale},
                      "saving": None if b not in savings else round(savings[b], 6),
                      "selfish": {"stages": {i: round(data[b]["items"][i]["price"] / cost[b][i], 3) for i in won},
                                  "paid": sum(data[b]["items"][i]["price"] for i in won) / scale,
                                  "cost": sum(cost[b][i] for i in won) / scale}}
    result = {"rest": rest, "solves": solves,
              "atCost": {"payments": at_cost["total"] / scale, "paymentsAndWaiting": round(total(at_cost), 6), "assignment": who_cost},
              "savingRule": {"payments": round(at_cost["total"] / scale + sum(savings.values()), 6),
                             "paymentsAndWaiting": round(total(at_cost) + sum(savings.values()), 6)},
              "selfish": {"payments": final["total"] / scale, "paymentsAndWaiting": round(total(final), 6), "assignment": who},
              "bidders": bidders}
    out.mkdir(parents=True, exist_ok=True)
    (out / "eigennutz.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    for key, label in (("atCost", "bids at cost"), ("savingRule", "saving rule"), ("selfish", "selfish bids")):
        r = result[key]
        print(f"{label:13} payments {r['payments']:.4f}, with waiting {r['paymentsAndWaiting']:.4f}")
    print("same assignment" if who == who_cost else "assignment changed: " + ", ".join(f"{i} {who_cost[i]} -> {who.get(i)}" for i in names if who.get(i) != who_cost[i]))
    for b, r in bidders.items():
        s = r["selfish"]
        print(f"bidder {b}: at cost {len(r['atCost']['stages'])} stages paid {r['atCost']['paid']:.4f}"
              + ("" if r["saving"] is None else f" (+ saving {r['saving']:.4f})")
              + f"; selfish {len(s['stages'])} stages paid {s['paid']:.4f}, margin {s['paid'] - s['cost']:.4f}   factors {s['stages']}")
    if not rest:
        return ab._fail(f"no rest after {TURNS} turns")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
