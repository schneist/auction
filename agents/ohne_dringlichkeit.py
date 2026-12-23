#!/usr/bin/env python3
"""What the 80 large rounds are worth when nobody's urgency is known, by several ways of not knowing it. No model calls.

    python3 agents/ohne_dringlichkeit.py

Every buyer states its true worths and no cost of time; the surplus is counted with the true figures.
- market, silent: cleared as if every order could wait, with the buyers in the order of the round and in the reverse
  order. Many schedules are then equally good for the clearing, so the one it takes is arbitrary: the two differ.
- queue, silent: each order takes the cheapest open way, if its price is below the worth (200 arrivals of trial 40).
- queue, one assumed cost: each order is treated as if waiting cost the same A for every started second, the same A
  for all orders and rounds; A from 0 to 10. A = 3 needs no look at the rounds: it is the mean cost of a second over all
  orders the generator draws (a third have a cost of waiting, 1 to 30 for every started 1 s or 7 s), rounded; deadlines
  are left out. The best A is chosen after the fact, on these rounds.
Then: the pivot market with the figures each model stated, less the queue with A = 3, paired by round (intervalle.paar).
Checks: A = 0 is the silent queue; with the true figures the queue is that of trial 40; nothing is above the optimum.
"""
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE)]
import intervalle as iv  # noqa: E402
import regeln  # noqa: E402
import tabellen_artikel as ta  # noqa: E402
import warteschlange_gemeldet as wg  # noqa: E402

ASSUMED, PRIOR = range(0, 11), 3


def told(orders, a):
    """The orders with the true worths and the same assumed cost of waiting for all (0: none)."""
    out = json.loads(json.dumps(orders))
    for b in out:
        for o in b["orders"]:
            o.pop("waiting", None)
            o.pop("deadline", None)
            if a:
                o["waiting"] = {"per": 1000, "amount": a}
    return out


def one(args):
    rid, bids, orders, arrivals = args
    for item in regeln.AUCTION["items"]:
        item["quantity"] = wg.SPEC["quantity"]
    true = regeln.load(bids, orders)[2]

    def market(said):
        award = regeln.cleared(bids, said)[3]
        return sum(regeln.own_gain(e.buyer, o, award, 0) for e, o in true) - award["total"]
    auction, by, flat = wg.flat(bids, orders)
    data, opts = {d["bidder"]: d for d in bids}, wg.choices(auction, by, {}, flat)

    def queue(said):
        pick = wg.by_figures(wg.flat(bids, said)[2])
        return sum(wg.serve(by, data, opts, flat, pick, a) for a in arrivals) / len(arrivals)
    out = {"market, silent": market(told(orders, 0)), "market, silent, reverse order": market(told(orders, 0)[::-1]), "queue, true": queue(orders)}
    return rid, {**out, **{f"queue, assumed {a}": queue(told(orders, a)) for a in ASSUMED}}


def main():
    vgl = {f"{r['config']}-{r['round']}": r for r in json.loads((HERE / "round40/vergleich.json").read_text())["rounds"]}
    with ProcessPoolExecutor(4) as ex:
        res = dict(ex.map(one, wg.rounds()))
    assert sorted(res) == sorted(vgl)
    from fractions import Fraction
    opt = {k: v["exchange"] for k, v in vgl.items()}
    total = sum(opt.values())
    for k, r in res.items():
        assert abs(r["queue, true"] - float(Fraction(vgl[k]["queue"]["mean"]))) < 1e-6 and max(r.values()) <= opt[k], k
    print("| way | surplus, % of optimum | rounds below nothing, of 80 | median round, % |\n|---|---|---|---|")
    share = {}
    for w in next(iter(res.values())):
        each = sorted(100 * res[k][w] / opt[k] for k in res)
        share[w] = 100 * sum(r[w] for r in res.values()) / total
        print(f"| {w} | {share[w]:.2f} | {sum(x < 0 for x in each)} | {(each[39] + each[40]) / 2:.1f} |")
    best = max((f"queue, assumed {a}" for a in ASSUMED), key=share.get)
    print(f"best assumed cost, chosen after the fact: {best}, {share[best]:.2f} %; lost against the optimum {100 - share[best]:.2f}, against the queue with true figures {share['queue, true'] - share[best]:.2f} points")

    mean = sum(a * (1 / 1 + 1 / 7) / 2 for a in range(1, 31)) / 30 / 3
    assert round(mean) == PRIOR, mean
    print(f"mean cost of a second over all orders as drawn: {mean:.2f}")
    print("\n| model | pivot market less queue with assumed cost 3, points of the optimum | adjusted for 8 comparisons | rounds |\n|---|---|---|---|")
    keys, w, count = sorted(res), iv.draws(len(res)), {}
    for m in ta.ACHT:
        mk = {k: sum(s for s, _ in x) / len(x) for k, x in iv.markt(iv.gross(m)["pivot"], m, "pivot").items()}
        blind = {k: float(res[k][f"queue, assumed {PRIOR}"]) for k in keys}
        v, n = iv.paar(mk, blind, opt, keys, w)
        v8, _ = iv.paar(mk, blind, opt, keys, w, 0.05 / 8)
        for name, x in (("each at 95 %", v), ("all 8 at once", v8)):
            count.setdefault(name, []).append((m, iv.verdict(x)))
        print(f"| {m} | {iv.pm(v)} | {iv.pm(v8)} | {n} |")
    for name, c in count.items():
        print(f"{name}: " + "; ".join(f"{u} {sum(x == u for _, x in c)} ({', '.join(m for m, x in c if x == u)})" for u in ("above zero", "zero inside", "below zero")))


if __name__ == "__main__":
    main()
