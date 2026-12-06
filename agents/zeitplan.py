"""The scarce bidder over time: a flow has a run time, and not every stage is needed at once (trial 18).

  zeitplan.py ORDERS OUT    ORDERS as for listenpreis.py, with `scarce.atOnce` instead of `scarce.units`; OUT (json)

Run from the repository root. Positional paths only. Exit codes: 0 ok, 1 invalid input, 2 wrong usage.

A calculation on measured rounds, no solver and no runs. Prices and seconds are those until accepted, as
in listenpreis.py. The stages of an order run one after the other; an order with n waiting machines
bears n x usdPerHour / 3600 for every second from the start of the round until its last stage is done.
The scarce bidder runs at most `atOnce` stages at the same time and any number one after the other; a
stage given to it may have to wait for it. The other bidders start at once.

  auction      one award and one timetable for all orders: bidder per stage and the order in which the
               scarce bidder takes its stages, with the smallest sum of payments and waiting (every
               assignment and every order of the scarce bidder's stages tried).
  whole flow   list price, first come, first served: the orders arrive one after the other at the
               start; each books its whole flow at once, cheapest for itself, behind the bookings there.
  stage        list price, bought when needed: a stage is bought when the stage before it is done,
               cheapest for the order from then on (it counts the later stages without waiting), behind
               what the scarce bidder has taken until then. Equal times in the order of arrival.
  count        the model of trials 4 to 17: the scarce bidder fills at most `atOnce` stages in the round,
               nobody waits for it. Shown to see what the round loses when time is left out.

Means over every way of giving the counts of a profile to the orders and, for the list price, over
every order of arrival.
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
    orders, scarce = spec["orders"], spec["scarce"]["bidder"]
    profiles, per_hour = spec["waiting"]["profiles"], spec["waiting"]["usdPerHour"]
    if any(len(c) != len(orders) for c in profiles):
        print(f"error: every profile needs {len(orders)} counts", file=sys.stderr)
        return 1
    ids = [o["id"] for o in orders]
    stage_offers = {}  # order -> list per stage of (bidder, price, seconds)
    for o in orders:
        att = json.loads((path.parent / o["round"] / "attributes.json").read_text(encoding="utf-8"))
        # the order of the stages is that of the round's items; the keys of attributes.json are sorted by name
        stages = [x["id"] for x in json.loads((path.parent / o["round"] / "auction.json").read_text(encoding="utf-8"))["items"]]
        stage_offers[o["id"]] = [[(b, a[st]["costPerAttempt"] / a[st]["successRate"], a[st]["secondsPerAttempt"] / a[st]["successRate"])
                                  for b, a in sorted(att.items()) if st in a and a[st]["successRate"] > 0] for st in stages]
    combos = {i: list(itertools.product(*stage_offers[i])) for i in ids}

    def run(plan, sequence, at_once, free=None):
        """plan: {order: combo}; sequence: scarce stages (order, k) in the order the scarce bidder takes them.
        Returns ({order: finish}, free) or None when a later stage is listed before an earlier one of its order."""
        free = sorted(free) if free else [0.0] * at_once
        pos = {x: n for n, x in enumerate(sequence)}
        done = {i: 0.0 for i in plan}
        nxt = {i: 0 for i in plan}

        def advance(i):
            while nxt[i] < len(plan[i]) and plan[i][nxt[i]][0] != scarce:
                done[i] += plan[i][nxt[i]][2]
                nxt[i] += 1
        for i in plan:
            advance(i)
        for (i, k) in sequence:
            if nxt[i] != k:
                return None
            start = max(done[i], free[0])
            done[i] = start + plan[i][k][2]
            free[0] = done[i]
            free.sort()
            nxt[i] += 1
            advance(i)
        return done, free

    def pay(combo, factor):
        return sum(x[1] for x in combo) * factor

    rows = []
    for counts, factor, at_once in itertools.product(profiles, spec["costFactors"], spec["scarce"]["atOnce"]):
        acc = {k: 0.0 for k in ("auction", "whole", "stage", "count", "scarceStages", "scarceWaited")}
        ways = list(itertools.permutations(counts))
        for way in ways:
            rate = {i: n * per_hour / 3600 for i, n in zip(ids, way)}
            # auction with a timetable
            best = None
            for combo in itertools.product(*(combos[i] for i in ids)):
                plan = dict(zip(ids, combo))
                jobs = [(i, k) for i in ids for k, x in enumerate(plan[i]) if x[0] == scarce]
                base = sum(pay(plan[i], factor) for i in ids)
                for seq in set(itertools.permutations(jobs)):
                    r = run(plan, seq, at_once)
                    if r is None:
                        continue
                    s = base + sum(rate[i] * r[0][i] for i in ids)
                    if best is None or s < best[0] - 1e-12:
                        waited = sum(r[0][i] for i in ids) - sum(sum(x[2] for x in plan[i]) for i in ids)
                        best = (s, len(jobs), waited)
            acc["auction"] += best[0]
            acc["scarceStages"] += best[1]
            acc["scarceWaited"] += best[2]
            # the count model: at most at_once scarce stages, no waiting
            c = min(sum(pay(x, factor) + rate[i] * sum(y[2] for y in x) for i, x in zip(ids, combo))
                    for combo in itertools.product(*(combos[i] for i in ids))
                    if sum(1 for x in combo for y in x if y[0] == scarce) <= at_once)
            acc["count"] += c
            whole = stage = 0.0
            arrivals = list(itertools.permutations(ids))
            for arrival in arrivals:
                # whole flow booked on arrival
                free, s = [0.0] * at_once, 0.0
                for i in arrival:
                    opts = []
                    for combo in combos[i]:
                        seq = [(i, k) for k, x in enumerate(combo) if x[0] == scarce]
                        d, f = run({i: combo}, seq, at_once, free)
                        opts.append((pay(combo, factor) + rate[i] * d[i], f))
                    cost, free = min(opts, key=lambda x: x[0])
                    s += cost
                whole += s
                # stage by stage, bought when the stage before is done
                free, s = [0.0] * at_once, 0.0
                ready = [(0.0, n, i, 0) for n, i in enumerate(arrival)]
                while ready:
                    ready.sort()
                    t, n, i, k = ready.pop(0)
                    later = min(pay(c, factor) + rate[i] * sum(x[2] for x in c) for c in itertools.product(*stage_offers[i][k + 1:])) if k + 1 < len(stage_offers[i]) else 0.0
                    choice = None
                    for b, price, sec in stage_offers[i][k]:
                        end = (max(t, min(free)) if b == scarce else t) + sec
                        v = price * factor + rate[i] * (end - t) + later
                        if choice is None or v < choice[0] - 1e-12:
                            choice = (v, b, price, end)
                    _, b, price, end = choice
                    if b == scarce:
                        free.sort()
                        free[0] = end
                    s += price * factor
                    if k + 1 < len(stage_offers[i]):
                        ready.append((end, n, i, k + 1))
                    else:
                        s += rate[i] * end
                stage += s
            acc["whole"] += whole / len(arrivals)
            acc["stage"] += stage / len(arrivals)
        n = len(ways)
        rows.append({"counts": counts, "costFactor": factor, "atOnce": at_once, **{k: round(v / n, 6) for k, v in acc.items()},
                     "lossWhole": round(acc["whole"] / acc["auction"] - 1, 4), "lossStage": round(acc["stage"] / acc["auction"] - 1, 4),
                     "countOverAuction": round(acc["count"] / acc["auction"] - 1, 4)})
    out = Path(argv[1])
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({"rows": rows}, indent=2) + "\n", encoding="utf-8")
    print("counts        factor at once  auction  whole flow   by stage  count model  scarce stages  seconds waited")
    for r in rows:
        print(f"{str(r['counts']):13} {r['costFactor']:6} {r['atOnce']:7}  {r['auction']:.4f}  {r['whole']:.4f} {r['lossWhole'] * 100:+5.1f}%  {r['stage']:.4f} {r['lossStage'] * 100:+5.1f}%  "
              f"{r['count']:.4f} {r['countOverAuction'] * 100:+5.1f}%  {r['scarceStages']:6.2f} {r['scarceWaited']:10.1f}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
