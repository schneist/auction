#!/usr/bin/env python3
"""What the stated costs of time are worth when the market knows all but their amounts. No model calls.

    python3 agents/mittlere_dringlichkeit.py SERIE PARTS     SERIE: folder serie of v62.tgz (branch rohdaten); PARTS: folder for
                                                             finished parts, one file a round and model; a new start goes on from them

In the market of the article an agent states amounts only: whether an order has a cost of waiting (and for which period) or a
deadline (and when) is taken from the order itself (melden.stated_orders). A coordinator could therefore put in an average
amount instead of asking: 16 for a cost of waiting and 200 for being late, the rounded means of what regeln.random_round
draws (1 to 30, 1 to 400). A coordinator may have a poor idea of the average, so also half and twice these amounts.
Answers the reader of 23 December: ohne_dringlichkeit.py withholds the kind of each order too, which the market never asks for.

Printed: the 80 large rounds with the true worths and average amounts (market and queue); per model the surplus of the pivot market with
the stated worths and the stated amounts, less that with the same stated worths and average amounts, over the same
round-runs, paired by round (intervalle.paar), also for 8 models at once.

One round (HEAVY) takes the solver minutes a clearing. There only the average is calculated with stated worths, not the half and the twice.

Second way (L#27), asserted: with the stated worths and the TRUE amounts every round-run (without HEAVY) gives the loss of
round62/zerlegung (zerlegung_verlust.py, Table 3, "of it: worths"); the surplus with the stated amounts is the stored one of trial 62;
no round above the optimum. With equal amounts several schedules can be equally good; "reverse order" lists the buyers the other way round.
"""
import gzip
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE)]
import intervalle as iv  # noqa: E402
import melden  # noqa: E402
import regeln  # noqa: E402
import tabellen_artikel as ta  # noqa: E402
import warteschlange_gemeldet as wg  # noqa: E402

WAIT, LATE, HEAVY = 16, 200, "gross-1p-grosser-rabatt-3"
FACTORS = {"average": (1, 1), "half": (1, 2), "twice": (2, 1)}


def assumed(orders, factor):
    a, b = FACTORS[factor]
    return [{**o, **({"waiting": {**o["waiting"], "amount": WAIT * a // b}} if "waiting" in o else {}),
             **({"deadline": {**o["deadline"], "lateCost": LATE * a // b}} if "deadline" in o else {})} for o in orders]


def one(args):
    """A round with the true worths (model "all") or with those one model stated, in all runs with every answer valid."""
    (rid, bids, data, arrivals), m, serie, parts = args
    part = Path(parts) / f"{rid}-{m}.json"
    if part.exists():
        return rid, {tuple(k): v for k, v in json.loads(part.read_text())}
    for item in regeln.AUCTION["items"]:
        item["quantity"] = wg.SPEC["quantity"]
    true = regeln.load(bids, data)[2]

    def market(orders):
        award = regeln.cleared(bids, [{**b, "orders": o} for b, o in zip(data, orders)])[3]
        return sum(regeln.own_gain(e.buyer, o, award, 0) for e, o in true) - award["total"]
    own = [b["orders"] for b in data]
    out = {}
    if m == "all":
        auction, by, flat = wg.flat(bids, data)
        d, opts = {x["bidder"]: x for x in bids}, wg.choices(auction, by, {}, flat)
        out["all", "", "market, true"] = market(own)
        for f in FACTORS:
            z = [assumed(o, f) for o in own]
            out["all", "", f"market, {f}"] = market(z)
            if f == "average":
                turned = regeln.cleared(bids, [{**b, "orders": o} for b, o in zip(data, z)][::-1])[3]
                out["all", "", "market, average, reverse order"] = sum(regeln.own_gain(e.buyer, o, turned, 0) for e, o in true) - turned["total"]
            pick = wg.by_figures(wg.flat(bids, [{**b, "orders": o} for b, o in zip(data, z)])[2])
            out["all", "", f"queue, {f}"] = float(sum(wg.serve(by, d, opts, flat, pick, a) for a in arrivals)) / len(arrivals)
    else:
        for run in ("run-1", "run-2", "run-3"):
            said = []
            for n, o in enumerate(own):
                p = Path(serie) / m / f"{rid}-k{n}-pivot" / run / "result.json"
                said.append(melden.stated_orders(o, json.loads(p.read_text())["result"]) if p.exists() else "none")
            if any(isinstance(x, str) for x in said):
                continue
            worths = [[{**t, "value": s["value"]} for t, s in zip(o, x)] for o, x in zip(own, said)]
            if rid != HEAVY:
                out[m, run, "true amounts"] = market(worths)
            for f in FACTORS if rid != HEAVY else ("average",):
                out[m, run, f] = market([assumed(w, f) for w in worths])
    part.with_suffix(".tmp").write_text(json.dumps([[list(k), v] for k, v in out.items()]))
    part.with_suffix(".tmp").rename(part)
    return rid, out


def main(argv):
    serie, parts, models = argv[0], Path(argv[1]).resolve(), list(ta.ACHT)
    parts.mkdir(parents=True, exist_ok=True)
    opt = {f"{r['config']}-{r['round']}": r["exchange"] for r in json.loads((HERE / "round40/vergleich.json").read_text())["rounds"]}
    with ProcessPoolExecutor(4) as ex:
        res = {}
        for rid, x in ex.map(one, ((r, m, serie, parts) for heavy in (True, False) for m in ("all", *models) for r in wg.rounds() if (r[0] == HEAVY) == heavy)):
            res.setdefault(rid, {}).update(x)
    keys = sorted(opt)
    assert sorted(res) == keys and all(v <= opt[k] + 1e-9 for k in keys for v in res[k].values()), "above the optimum"
    assert all(res[k]["all", "", "market, true"] == opt[k] for k in keys), "true figures give the optimum"
    w = iv.draws(len(keys))
    print("| true worths and … amounts | market, % of optimum | queue, % of optimum |\n|---|---|---|")
    for f in FACTORS:
        print(f"| {f} | " + " | ".join(f"{100 * sum(float(res[k]['all', '', f'{x}, {f}']) for k in keys) / sum(opt.values()):.2f}" for x in ("market", "queue")) + " |")
    print(f"| average, reverse order | {100 * sum(res[k]['all', '', 'market, average, reverse order'] for k in keys) / sum(opt.values()):.2f} | – |")
    print("\n| model | round-runs | stated worths and amounts, % | average amounts, % | stated less average, points | for 8 at once | stated less half the average | stated less twice the average |\n" + "|---" * 8 + "|")
    count = {}
    for m in models:
        stored = {(x["round"], x["run"]): x["surplus"] for x in iv.gross(m)["pivot"]["joint"] if x["bidder"] == m and x["rule"] == "pivot"}
        runs = [(k, r) for k in keys for (mm, r, x) in res[k] if mm == m and x == "average"]
        assert set(runs) == set(stored), ("the same round-runs", m)
        for k, r in runs:
            res[k][m, r, "stated"] = stored[k, r]
        o = sum(opt[k] for k, _ in runs)
        share = {x: 100 * sum(res[k][m, r, x] for k, r in runs) / o for x in ("stated", "average")}
        worths = {(z["round"], z["run"]): z for z in map(json.loads, gzip.open(HERE / f"round62/zerlegung/{m}-pivot.jsonl.gz", "rt").read().splitlines())}
        assert set(worths) == set(runs) and all(res[k][m, r, "true amounts"] == opt[k] - worths[k, r]["W"] for k, r in runs if k != HEAVY), ("second way: Table 3", m)
        per = {}
        for k, r in runs:
            for x in ("stated", *FACTORS):
                if (m, r, x) in res[k]:
                    per.setdefault(x, {}).setdefault(k, []).append(res[k][m, r, x])
        per = {x: {k: sum(v) / len(v) for k, v in y.items()} for x, y in per.items()}
        d = {f: iv.paar(per["stated"], per[f], opt, keys, w)[0] for f in FACTORS}
        d8 = iv.paar(per["stated"], per["average"], opt, keys, w, 0.05 / 8)[0]
        for name, v in (*((f, d[f]) for f in FACTORS), ("average, 8 at once", d8)):
            count.setdefault(name, {}).setdefault(iv.verdict(v), []).append(m)
        print(f"| {m} | {len(runs)} | {share['stated']:.2f} | {share['average']:.2f} | {iv.pm(d['average'])} | {iv.pm(d8)} | {iv.pm(d['half'])} | {iv.pm(d['twice'])} |")
    print()
    for name, c in count.items():
        print(f"stated less {name}: " + "; ".join(f"{u} {len(c.get(u, []))} ({', '.join(c.get(u, []))})" for u in ("below zero", "zero inside", "above zero")))


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]) if len(sys.argv) == 3 else __doc__)
