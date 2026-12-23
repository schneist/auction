#!/usr/bin/env python3
"""The queue of trial 40 when its buyers choose by the figures the models STATED under the pivot rule. No model calls.

    python3 agents/warteschlange_gemeldet.py SERIE APPENDIX     SERIE: the folder serie of v62.tgz (branch rohdaten);
                                                                APPENDIX: anhang-c-paper1.md of ase (Table C.6)

The article compares the pivot market, cleared at the stated figures, with a queue whose buyers choose by their true
figures. Here both use the same stated figures: in every round-run with every answer valid under the pivot rule, the
orders come one by one (the 200 orders of arrival of trial 40), each takes the suppliers that leave it the most by its
STATED worth and cost of time at list prices, or none; the surplus is counted with the true figures. It is a
calculation about the figures, not a measurement of what the models would choose in a queue.

References on the same arrivals: "true" (trial 40), "no urgency" (true worths, every cost of time 0), "random" (one of the
open choices or none, each equally likely), "cheapest" (true worth, the choice with the least price, taken if the price is below the worth).

Checks: with the true figures the mean of every round is that of trial 40, exactly; no round is above the optimum; the
surplus of the pivot market and its distance to the true queue are those of Table C.6 (first column). Exit 1 if not.
"""
import json
import random
import sys
from concurrent.futures import ProcessPoolExecutor
from fractions import Fraction
from itertools import product
from pathlib import Path

A = Path(__file__).resolve().parent
sys.path[:0] = [str(A.parent), str(A)]
import intervalle as iv  # noqa: E402
import melden  # noqa: E402
import regeln  # noqa: E402
import tabellen_artikel as ta  # noqa: E402
import vergleich  # noqa: E402
from auction import exchange  # noqa: E402
from auction.order import waiting_cost  # noqa: E402

SERIE = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else None
SPEC = json.loads((A / "round40/spec.json").read_text())


def rounds():
    """The rounds of trial 40 with their drawn orders of arrival, drawn as vergleich_gross.run draws them."""
    for item in regeln.AUCTION["items"]:
        item["quantity"] = SPEC["quantity"]
    for c in SPEC["configs"]:
        rng = random.Random(c["seed"])
        for k in range(c["rounds"]):
            bids, orders = regeln.random_round(rng, c["discount"], tuple(c["buyers"]))
            bids[0]["capacity"][0].update(max=c["capMax"], places=c["places"])
            draws = random.Random(rng.random())
            n = sum(len(b["orders"]) for b in orders)
            yield f"{c['id']}-{k}", bids, orders, [draws.sample(range(n), n) for _ in range(SPEC["samples"])]


def flat(bids, order_data):
    auction, b, orders = regeln.load(bids, order_data)
    return auction, {e.bidder: x for e, x in b}, [o for _, bo in orders for o in bo.orders]


def choices(auction, by, data, orders):
    """Per order the ways to have its stages done: suppliers, stages with their times, list price."""
    out = []
    for o in orders:
        stages = next(w.stages for w in auction.workflows if w.id == o.workflow)
        out.append([(who, [(s, m, exchange.stage_millis(o, by[m].offer(s))) for s, m in zip(stages, who)],
                     sum(by[m].offer(s).price for s, m in zip(stages, who))) for who in product(sorted(by), repeat=len(stages))])
    return out


def serve(by, data, opts, true, pick, arrival):
    """vergleich.serve for the queue, with the choice left to pick(i, open) -> index in open or None."""
    q = {m: {} for m in by}
    free = {m: [0] * vergleich.places_of(data[m]) for m in by if vergleich.places_of(data[m])}
    worth = 0
    for i in arrival:
        offen = []
        for who, stages, cost in opts[i]:
            after = {m: dict(q[m]) for m in q}
            for s, m, _ in stages:
                after[m][s] = after[m].get(s, 0) + 1
            if not all(vergleich.fits(data[m], after[m]) for m in who):
                continue
            now, slots = 0, {m: list(v) for m, v in free.items()}
            for s, m, d in stages:
                if m in slots:
                    k = slots[m].index(min(slots[m]))
                    now = max(now, slots[m][k]) + d
                    slots[m][k] = now
                else:
                    now += d
            offen.append((cost, now, after, slots, who))
        j = pick(i, offen) if offen else None
        if j is None:
            continue
        _, millis, q, free, _ = offen[j]
        worth += true[i].value - waiting_cost(true[i], millis)
    return worth - sum(vergleich.price(by[m], x) for m, x in q.items())


def by_figures(orders):
    def pick(i, offen):
        net = [orders[i].value - c - waiting_cost(orders[i], t) for c, t, *_ in offen]
        j = max(range(len(net)), key=lambda x: net[x])
        return j if net[j] > 0 else None
    return pick


def one_round(args):
    rid, bids, order_data, arrivals = args
    for item in regeln.AUCTION["items"]:
        item["quantity"] = SPEC["quantity"]
    auction, by, true = flat(bids, order_data)
    data, opts = {d["bidder"]: d for d in bids}, choices(auction, by, {}, true)

    def mean(pick):
        r = [serve(by, data, opts, true, pick, a) for a in arrivals]
        return r
    zero = json.loads(json.dumps(order_data))
    for b in zero:
        for o in b["orders"]:
            o.pop("waiting", None)
            o.pop("deadline", None)
    rng = random.Random(rid)

    def zufall(i, offen):
        j = rng.randrange(len(offen) + 1)
        return j if j < len(offen) else None

    def billig(i, offen):
        j = min(range(len(offen)), key=lambda x: offen[x][0])
        return j if offen[j][0] < true[i].value else None
    ref = {"true": mean(by_figures(true)), "no urgency": mean(by_figures(flat(bids, zero)[2])), "random": mean(zufall), "cheapest": mean(billig)}
    out = {}
    for m in ta.ACHT:
        for run in ("run-1", "run-2", "run-3"):
            stated = json.loads(json.dumps(order_data))
            ok = True
            for n, b in enumerate(order_data):
                f = SERIE / m / f"{rid}-k{n}-pivot" / run / "result.json"
                s = melden.stated_orders(b["orders"], json.loads(f.read_text())["result"]) if f.exists() else "none"
                if isinstance(s, str):
                    ok = False
                    break
                stated[n]["orders"] = s
            if ok:
                said = flat(bids, stated)[2]
                # second way: the queue program of trial 40 on the stated orders makes the same choices (surplus in stated figures)
                b = regeln.load(bids, stated)
                for a in arrivals[:3]:
                    assert vergleich.serve(b[0], b[1], bids, [said[i] for i in a], "queue")[0] == serve(by, data, opts, said, by_figures(said), a), ("second way: stated orders", rid, m, run)
                r = mean(by_figures(said))
                out[m, run] = Fraction(sum(r), len(r))
    # the market when every buyer states its true worths and no cost of time, counted with the true figures
    entries = regeln.load(bids, order_data)[2]
    award = regeln.cleared(bids, zero)[3]
    stumm = sum(regeln.own_gain(e.buyer, o, award, 0) for e, o in entries) - award["total"]
    # how much a choice can go wrong: along the true queue, first 3 arrivals
    seen = []

    def merken(i, offen):
        j = by_figures(true)(i, offen)
        k = billig(i, offen)
        net = [true[i].value - c - waiting_cost(true[i], t) for c, t, *_ in offen]
        seen.append((len(offen), j != k, (net[j] if j is not None else 0) - (net[k] if k is not None else 0)))
        return j
    for a in arrivals[:3]:
        serve(by, data, opts, true, merken, a)
    return rid, ref, out, (len(true), seen, stumm)


def main():
    if len(sys.argv) != 3 or not (SERIE / "kimi-k2.5").is_dir():
        print(__doc__, file=sys.stderr)
        return 2
    alle = list(rounds())
    with ProcessPoolExecutor(4) as ex:
        res = {rid: x for rid, *x in ex.map(one_round, alle)}
    vgl = {f"{r['config']}-{r['round']}": r for r in json.loads((A / "round40/vergleich.json").read_text())["rounds"]}
    keys = sorted(vgl)
    opt = {k: vgl[k]["exchange"] for k in keys}
    assert sorted(res) == keys
    for k in keys:
        ref = res[k][0]
        assert Fraction(sum(ref["true"]), len(ref["true"])) == Fraction(vgl[k]["queue"]["mean"]), ("the queue of trial 40", k)
        assert all(max(r) <= opt[k] for r in ref.values()) and all(v <= opt[k] for v in res[k][1].values()), ("above the optimum", k)
    print("check: with true figures the mean of each of the 80 rounds is that of trial 40; no round above the optimum")
    w, total = iv.draws(len(keys)), sum(opt.values())
    print("references, 80 rounds, % of optimum: " + ", ".join(
        f"{r} {100 * sum(sum(res[k][0][r]) / len(res[k][0][r]) for k in keys) / total:.2f}" for r in ("true", "no urgency", "cheapest", "random")))
    assert all(res[k][2][2] <= opt[k] for k in keys), "the silent market above the optimum"
    print(f"market when every buyer states its true worths and no cost of time: {100 * sum(res[k][2][2] for k in keys) / total:.2f} % of optimum")
    three = [100 * sum(sum(res[k][0]["true"][3 * i:3 * i + 3]) / 3 for k in keys) / total for i in range(66)]
    print(f"true queue with 3 drawn arrivals a round instead of 200: {min(three):.2f} to {max(three):.2f} % over 66 disjoint draws")
    seen = [s for k in keys for s in res[k][2][1]]
    n = sum(res[k][2][0] for k in keys)
    calls = n * 3 * len(ta.ACHT)
    je = 14.91 / 42840   # Table S4: USD and calls of the three rules on the large rounds
    print(f"orders in the 80 rounds: {n}, at most {max(res[k][2][0] for k in keys)} a round; one call an order, 3 runs, 8 models: {calls} calls, at the mean cost of a call in Table S4 {calls * je:.2f} USD; two arms {2 * calls} calls, {2 * calls * je:.2f} USD")
    print(f"decisions along the true queue, 3 arrivals: {len(seen)}; open choices: " + ", ".join(f"{c}: {sum(s[0] == c for s in seen)}" for c in sorted({s[0] for s in seen}))
          + f"; the best choice is not the cheapest one in {sum(s[1] for s in seen)} ({100 * sum(s[1] for s in seen) / len(seen):.1f} %)")
    probe = [k for k in keys if k.endswith("-0")]
    print(f"probe, round 0 of each of the {len(probe)} settings: {sum(res[k][2][0] for k in probe)} orders, one run, 8 models, two arms: {sum(res[k][2][0] for k in probe) * 16} calls, {sum(res[k][2][0] for k in probe) * 16 * je:.2f} USD")
    print("\n| model | round-runs | market, stated figures, % | queue, same stated figures, % | queue, true figures, % | market less queue, same stated figures, points | for 8 at once | market less queue with true figures, points |")
    print("|---|---|---|---|---|---|---|---|")
    c7 = Path(sys.argv[2]).read_text()
    urteil, acht = [], []
    for m in ta.ACHT:
        d = iv.gross(m)["pivot"]
        j = [x for x in d["joint"] if x["bidder"] == m and x["rule"] == "pivot"]
        assert {(x["round"], x["run"]) for x in j} == {(k, r) for k in keys for (mm, r) in res[k][1] if mm == m}, ("the same round-runs", m)
        o = sum(x["honestSurplus"] for x in j)
        q = {k: float(Fraction(vgl[k]["queue"]["mean"])) for k in keys}
        mk, qs = {}, {}
        for x in j:
            mk.setdefault(x["round"], []).append(x["surplus"])
            qs.setdefault(x["round"], []).append(float(res[x["round"]][1][m, x["run"]]))
        mk, qs = ({k: sum(v) / len(v) for k, v in y.items()} for y in (mk, qs))
        v, n = iv.paar(mk, qs, opt, keys, w)
        t, _ = iv.paar(mk, q, opt, keys, w)
        assert iv.pm(t) in c7, ("Table C.6", m, iv.pm(t))
        v8, _ = iv.paar(mk, qs, opt, keys, w, 0.05 / 8)
        urteil.append((m, iv.verdict(v)))
        acht.append((m, iv.verdict(v8)))
        print(f"| {m} | {len(j)} | {100 * sum(x['surplus'] for x in j) / o:.2f} | {100 * sum(float(res[x['round']][1][m, x['run']]) for x in j) / o:.2f} | "
              f"{100 * sum(q[x['round']] for x in j) / o:.2f} | {iv.pm(v)} | {iv.pm(v8)} | {iv.pm(t)} |")
    for art in ("above zero", "zero inside", "below zero"):
        x = [m for m, u in urteil if u == art]
        y = [m for m, u in acht if u == art]
        print(f"market less queue with the same stated figures {art}: {len(x)} of 8 ({', '.join(x)}); all 8 tested at once: {len(y)} ({', '.join(y)})")


if __name__ == "__main__":
    sys.exit(main())
