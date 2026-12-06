"""Orders that arrive over time: a fixed price for the scarce bidder against an auction at every event (trial 23).

  ankunft.py SPEC OUT    SPEC (json, see round23/spec.json), OUT (json)

Run from the repository root. Positional paths only. Exit codes: 0 ok, 1 invalid input, 2 wrong usage.

A calculation on measured rounds, no solver and no runs. Prices and seconds are those until accepted
(cost and seconds per attempt divided by the rate). SPEC.orders orders arrive, in groups of `burst` at
the same moment, a group every burst x secondsBetweenOrders seconds, so the load is the same for every
burst; tasks in turn, the count of waiting machines of an order drawn with the seed. The stages of an
order run one after the other. The scarce bidder runs `atOnce` stages at a time, the others start at
once. What is compared is the cost of the whole: every stage at its bidder's cost, plus for every
order count x usdPerHour / 3600 for each second from its arrival until its last stage is done.

  list price   the scarce bidder asks its cost times a markup (the markup is money that changes hands,
               not a cost of the whole). A stage is bought when the stage before it is done, cheapest
               for its order (price, own waiting behind what the scarce bidder has taken, the later
               stages counted at the list price without waiting). First come, first served.
  auction      held again whenever an order arrives, a stage is done or the scarce bidder is free:
               among the stages that can start, which go to the scarce bidder and in which order
               (the largest count per second of work first), with the smallest sum of cost and waiting
               for them, the later stages counted without waiting. Only stages that start now are
               bound; a stage that waits for the scarce bidder is decided again at the next event.
               It knows nothing of later arrivals. With a reserve the scarce bidder's cost counts
               times the markup in the award (not in the cost of the whole): a price for the room it
               takes from orders still to come.
"""

from __future__ import annotations

import itertools
import json
import random
import sys
from pathlib import Path


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print(__doc__, file=sys.stderr)
        return 2
    path = Path(argv[0])
    spec = json.loads(path.read_text(encoding="utf-8"))
    scarce, at_once = spec["scarce"]["bidder"], spec["scarce"]["atOnce"]
    per_hour = spec["waiting"]["usdPerHour"]
    offers = {}  # task -> list per stage of (bidder, cost, seconds)
    for t, d in spec["tasks"].items():
        att = json.loads((path.parent / d / "attributes.json").read_text(encoding="utf-8"))
        # the order of the stages is that of the round's items; the keys of attributes.json are sorted by name
        stages = [x["id"] for x in json.loads((path.parent / d / "auction.json").read_text(encoding="utf-8"))["items"]]
        offers[t] = [[(b, a[st]["costPerAttempt"] / a[st]["successRate"], a[st]["secondsPerAttempt"] / a[st]["successRate"])
                      for b, a in sorted(att.items()) if st in a and a[st]["successRate"] > 0] for st in stages]
        if any(not any(b != scarce for b, _, _ in st) for st in offers[t]):
            print(f"error: {t} has a stage only the scarce bidder offers", file=sys.stderr)
            return 1
    tasks = list(offers)

    def later(task, k, rate, markup):
        """Cheapest way through the stages after k for an order with this rate, without waiting."""
        return sum(min(c * (markup if b == scarce else 1) + rate * s for b, c, s in st) for st in offers[task][k + 1:])

    def list_price(orders, markup):
        free, total = [0.0] * at_once, 0.0
        ready = [(arr, n, 0) for n, (arr, _, _) in enumerate(orders)]
        while ready:
            ready.sort()
            t, n, k = ready.pop(0)
            arr, task, rate = orders[n]
            choice = None
            for b, c, s in offers[task][k]:
                end = (max(t, min(free)) if b == scarce else t) + s
                v = c * (markup if b == scarce else 1) + rate * (end - t) + later(task, k, rate, markup)
                if choice is None or v < choice[0] - 1e-12:
                    choice = (v, b, c, end)
            _, b, c, end = choice
            if b == scarce:
                free.sort()
                free[0] = end
            total += c
            if k + 1 < len(offers[task]):
                ready.append((end, n, k + 1))
            else:
                total += rate * (end - arr)
        return total

    def auction(orders, reserve):
        free, total = [0.0] * at_once, 0.0
        pending = []  # (n, k) stages that can start
        events = sorted({arr for arr, _, _ in orders})
        coming = {}  # time -> list of (n, k) that become ready
        for n, (arr, _, _) in enumerate(orders):
            coming.setdefault(arr, []).append((n, 0))
        while events:
            t = events.pop(0)
            pending += coming.pop(t, [])
            if not pending:
                continue
            alt = {}  # stage -> (value, cost, seconds) of its best other bidder
            for n, k in pending:
                _, task, rate = orders[n]
                alt[(n, k)] = min((c + rate * s + later(task, k, rate, reserve), c, s) for b, c, s in offers[task][k] if b != scarce)
            own = {(n, k): next(((c, s) for b, c, s in offers[orders[n][1]][k] if b == scarce), None) for n, k in pending}
            cand = sorted((x for x in pending if own[x] is not None), key=lambda x: -orders[x[0]][2] / own[x][1])
            best = None
            for r in range(len(cand) + 1):
                for sub in itertools.combinations(cand, r):  # kept in the order of the largest count per second
                    f = sorted(free)
                    v = sum(alt[x][0] for x in pending if x not in sub)
                    for x in sub:
                        end = max(t, f[0]) + own[x][1]
                        v += own[x][0] * reserve + orders[x[0]][2] * (end - t) + later(orders[x[0]][1], x[1], orders[x[0]][2], reserve)
                        f[0] = end
                        f.sort()
                    if best is None or v < best[0] - 1e-12:
                        best = (v, sub)
            sub = best[1]
            still = []
            new_events = set()
            start = []  # (stage, cost, seconds)
            for x in sub:  # in the order of the award: the first takes a free place, the others wait
                free.sort()
                if free[0] <= t + 1e-12:
                    start.append((x, own[x][0], own[x][1]))
                    free[0] = t + own[x][1]
                else:
                    still.append(x)  # decided again when the scarce bidder is free
                    new_events.add(free[0])
            start += [(x, alt[x][1], alt[x][2]) for x in pending if x not in sub]
            for (n, k), c, s in start:
                arr, task, rate = orders[n]
                end = t + s
                total += c
                new_events.add(end)
                if k + 1 < len(offers[task]):
                    coming.setdefault(end, []).append((n, k + 1))
                else:
                    total += rate * (end - arr)
            pending = still
            events = sorted(set(events) | {e for e in new_events if e > t + 1e-12} | set(coming))
        return total

    rng = random.Random(spec["seed"])
    draws = [[rng.choice(spec["waiting"]["counts"]) for _ in range(spec["orders"])] for _ in range(spec["draws"])]
    rows = []
    for gap, burst in itertools.product(spec["secondsBetweenOrders"], spec["burst"]):
        acc = {**{f"auction{m}": 0.0 for m in spec["markups"]}, **{f"list{m}": 0.0 for m in spec["markups"]}}
        for counts in draws:
            orders = [((n // burst) * burst * gap, tasks[n % len(tasks)], c * per_hour / 3600) for n, c in enumerate(counts)]
            for m in spec["markups"]:
                acc[f"auction{m}"] += auction(orders, m)
                acc[f"list{m}"] += list_price(orders, m)
        n = len(draws)
        base = acc[f"auction{spec['markups'][0]}"]
        rows.append({"secondsBetweenOrders": gap, "burst": burst, "auction": round(base / n, 6),
                     "list": {str(m): round(acc[f"list{m}"] / base - 1, 4) for m in spec["markups"]},
                     "auctionWithReserve": {str(m): round(acc[f"auction{m}"] / base - 1, 4) for m in spec["markups"]}})
    total = sum(r["auction"] for r in rows)
    overall = {k: {str(m): sum(r["auction"] * (1 + r[k][str(m)]) for r in rows) / total - 1 for m in spec["markups"]} for k in ("list", "auctionWithReserve")}
    one = {k: min(v, key=v.get) for k, v in overall.items()}
    out = Path(argv[1])
    out.parent.mkdir(parents=True, exist_ok=True)
    for r in rows:
        r["listOverAuctionBothAtOneMarkup"] = round((1 + r["list"][one["list"]]) / (1 + r["auctionWithReserve"][one["auctionWithReserve"]]) - 1, 4)
        r["listOverAuctionEachAtItsBest"] = round((1 + min(r["list"].values())) / (1 + min(r["auctionWithReserve"].values())) - 1, 4)
    out.write_text(json.dumps({"rows": rows, "overall": {k: {m: round(x, 4) for m, x in v.items()} for k, v in overall.items()},
                               "bestSingleMarkup": one}, indent=2) + "\n", encoding="utf-8")
    for k, name in (("list", "list price"), ("auctionWithReserve", "auction with a reserve")):
        print(f"{name}: cost of the whole over the auction at cost, by markup of the scarce bidder; * the best markup for the row")
        print("seconds burst  at cost  " + "  ".join(f"x{m:<6}" for m in spec["markups"]))
        for r in rows:
            bm = min(r[k], key=r[k].get)
            print(f"{r['secondsBetweenOrders']:7} {r['burst']:5}  {r['auction']:.4f}  " +
                  "  ".join(f"{r[k][str(m)] * 100:5.1f}%{'*' if str(m) == bm else ' '}" for m in spec["markups"]))
        print("all rows                " + "  ".join(f"{overall[k][str(m)] * 100:5.1f}% " for m in spec["markups"]))
    print(f"list price over the auction: one markup for all rows (list x{one['list']}, auction x{one['auctionWithReserve']}), and each at the best markup of the row")
    for r in rows:
        print(f"{r['secondsBetweenOrders']:7} {r['burst']:5}  {r['listOverAuctionBothAtOneMarkup'] * 100:6.1f}%  {r['listOverAuctionEachAtItsBest'] * 100:6.1f}%")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
