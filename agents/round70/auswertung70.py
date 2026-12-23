#!/usr/bin/env python3
"""Trial 70, the series: arm C (choose a way) against arm S (state figures, a program chooses). Written while the series ran,
before any of its answers was looked at; measures and predictions: ase knowledge/o71/versuch-wahl-statt-meldung.md, addendum.

    python3 agents/round70/auswertung70.py packen OUT FILE.json.gz     every round-run with what was answered (no reasons)
    python3 agents/round70/auswertung70.py [FILE.json.gz]              tables and the rows of the predictions (default serie.json.gz)
    python3 agents/round70/auswertung70.py zusatz OUTPUT [SUPPLEMENT]  the same tables cut to the columns of the supplement (S6), from
                                                                       the output of the line above; exit 1 if a row is not in SUPPLEMENT

Pairs: round and run with every answer readable in both arms; a round counts once, with the mean of its pairs; 95 %
intervals from 40000 draws of the rounds (intervalle.py), and the same for 8 comparisons at once (Bonferroni).
Checks: each round-run is played again from the answers kept and gives the surplus kept; nothing is above the optimum;
an arm S whose figures are all true is the queue with true figures; the arm against itself is 0.
"""
import gzip
import json
import statistics
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent.parent), str(HERE.parent)]
import intervalle as iv  # noqa: E402
import tabellen_artikel as ta  # noqa: E402
import wahl_oder_meldung as w70  # noqa: E402
import warteschlange_gemeldet as wg  # noqa: E402

KEYS = {"C": "choice", "R": "choice", "S": "value", "T": "value"}


def packen(out, target):
    rows = []
    for f in sorted((out / "chains").glob("*.json")):
        c = json.loads(f.read_text())
        c["answers"], c["usd"], c["tokens"] = {}, 0.0, [0, 0]
        for o in c["orders"]:
            r = w70.kept(out / c["model"] / f"{c['round']}-{c['arm']}-o{o['order']}" / f"run-{c['run']}")
            a = w70.last_object(r["result"], KEYS[c["arm"]])
            c["answers"][o["order"]] = {k: v for k, v in a.items() if k in ("choice", "value", "waiting", "lateCost")} if a else None
            c["usd"] += r["total_cost_usd"]
            c["tokens"] = [c["tokens"][0] + r["usage"]["input_tokens"], c["tokens"][1] + r["usage"]["output_tokens"]]
        c["usd"] = round(c["usd"], 8)
        rows.append(c)
    with gzip.GzipFile(target, "wb", mtime=0) as g:
        g.write(json.dumps(rows, separators=(",", ":")).encode())
    print(f"{len(rows)} round-runs, {sum(len(c['orders']) for c in rows)} answers, {sum(c['usd'] for c in rows):.4f} USD, from {w70.cost_of(out):.4f} USD in the folder")


def one(args):
    """A round: every round-run played again; and arm S once more with the true worths and only the stated costs of time."""
    raw, mine = args
    for item in w70.regeln.AUCTION["items"]:
        item["quantity"] = wg.SPEC["quantity"]
    rnd, out = w70.Round(*raw), []
    for c in mine:
        given = {int(k): v for k, v in c["answers"].items()}
        s, seen = w70.play(rnd, c["run"], c["arm"], lambda i, _: json.dumps(given[i]) if given[i] else "")
        assert (s, [x["bad"] is None for x in seen]) == (c["surplus"], [x["bad"] is None for x in c["orders"]]), ("played again", rnd.rid, c["model"], c["arm"], c["run"])
        row = {k: c[k] for k in ("model", "round", "arm", "run", "surplus", "true")} | {"seen": seen, "ok": all(x["bad"] is None for x in seen)}
        if c["arm"] in ("S", "T"):
            said = {}
            for i, a in given.items():
                o = rnd.orders[i][1]
                x = w70.melden.stated_orders([o], json.dumps({"orders": [{**a, "id": o["id"]}]})) if a else "none"
                said[i] = None if isinstance(x, str) else x[0]
            row["own"] = [said[i] == rnd.orders[i][1] for i in said if said[i]]
            row["zero"] = [("waiting" if "waiting" in rnd.orders[i][1] else "deadline") not in said[i] for i in said
                           if said[i] and {"waiting", "deadline"} & set(rnd.orders[i][1])]
            row["worth"] = [100 * said[i]["value"] / rnd.orders[i][1]["value"] for i in said if said[i]]
            mixed = [{**o, **{}} if not said.get(i) else {**{k: v for k, v in said[i].items()}, "value": o["value"]} for i, (_, o) in enumerate(rnd.orders)]
            order = wg.flat(rnd.bids, [{**rnd.order_data[0], "orders": [m | {"id": f"x{i}"} for i, m in enumerate(mixed)]}])[2]
            row["times only"] = rnd.surplus(wg.by_figures(order), c["run"])
            assert not all(row["own"]) or not row["ok"] or s == c["true"], ("true figures give the true queue", rnd.rid)
        out.append(row)
    return out


def per_round(rows, key):
    out = {}
    for r in rows:
        out.setdefault(r["round"], []).append(r[key])
    return {k: sum(v) / len(v) for k, v in out.items()}


def main(path):
    kept = json.loads(gzip.decompress(path.read_bytes()))
    by = {}
    for c in kept:
        by.setdefault(c["round"], []).append(c)
    with ProcessPoolExecutor(4) as ex:
        rows = [r for x in ex.map(one, ((r, by[r[0]]) for r in wg.rounds() if r[0] in by), chunksize=4) for r in x]
    opt = {f"{r['config']}-{r['round']}": r["exchange"] for r in json.loads((HERE.parent / "round40/vergleich.json").read_text())["rounds"]}
    assert all(r["surplus"] <= opt[r["round"]] for r in rows), "above the optimum"
    keys = sorted(opt)
    w = iv.draws(len(keys))
    models = [m for m in ta.ACHT if any(r["model"] == m for r in rows)]
    print(f"{len(rows)} round-runs, {sum(len(r['seen']) for r in rows)} answers, {sum(x['bad'] is not None for r in rows for x in r['seen'])} not readable; {sum(c['usd'] for c in kept):.4f} USD")
    print("\n| model | pairs | C, % of optimum | S | queue, true figures | C less S, points | for 8 at once | C less true queue | S less true queue | C less S with true worths | C less pivot market | S less pivot market |\n" + "|---" * 12 + "|")
    f = {}
    for m in models:
        mine = {a: {(r["round"], r["run"]): r for r in rows if (r["model"], r["arm"]) == (m, a) and r["ok"]} for a in "CS"}
        pairs = sorted(set(mine["C"]) & set(mine["S"]))
        c, s = [mine["C"][p] for p in pairs], [mine["S"][p] for p in pairs]
        val = {"C": per_round(c, "surplus"), "S": per_round(s, "surplus"), "T": per_round(c, "true"), "W": per_round(s, "times only")}
        d = lambda a, b, alpha=0.05: iv.paar(val[a], val[b], opt, keys, w, alpha)[0]
        assert d("C", "C") == (0.0, 0.0, 0.0)
        pivot = {k: sum(x for x, _ in v) / len(v) for k, v in iv.markt(iv.gross(m)["pivot"], m, "pivot").items()}
        share = {a: 100 * sum(val[a].values()) / sum(opt[k] for k in val[a]) for a in "CST"}
        f[m] = {"CS": d("C", "S"), "CS8": d("C", "S", 0.05 / 8), "CT": d("C", "T"), "ST": d("S", "T"), "CW": d("C", "W")}
        val["P"] = pivot
        print(f"| {m} | {len(pairs)} in {len(val['C'])} rounds | {share['C']:.2f} | {share['S']:.2f} | {share['T']:.2f} | {iv.pm(f[m]['CS'])} | {iv.pm(f[m]['CS8'])} | "
              f"{iv.pm(f[m]['CT'])} | {iv.pm(f[m]['ST'])} | {iv.pm(f[m]['CW'])} | {iv.pm(d('C', 'P'))} | {iv.pm(d('S', 'P'))} |")
    print("\nAll round-runs, an answer that cannot be read leaves its order out:\n| model | C, % of optimum | S, % of optimum |\n|---|---|---|")
    for m in models:
        x = [[r for r in rows if (r["model"], r["arm"]) == (m, a)] for a in "CS"]
        print(f"| {m} | " + " | ".join(f"{100 * sum(r['surplus'] for r in y) / sum(opt[r['round']] for r in y):.2f}" for y in x) + " |")
    print("\n| model | C: best way, time changes it | C: best way, other decisions | C: loss a decision, time changes it | other | C: first way told | S: all figures true | S: cost of time stated as 0 | S: median worth, % | S: best way |\n" + "|---" * 10 + "|")
    n = lambda x: f"{sum(x)} of {len(x)} ({100 * sum(x) / len(x):.1f} %)"
    for m in models:
        cs = [x for r in rows if (r["model"], r["arm"]) == (m, "C") for x in r["seen"] if x["bad"] is None]
        ss = [r for r in rows if (r["model"], r["arm"]) == (m, "S")]
        t, o = [x for x in cs if x["time"]], [x for x in cs if not x["time"]]
        print(f"| {m} | {n([x['lost'] == 0 for x in t])} | {n([x['lost'] == 0 for x in o])} | {statistics.mean(x['lost'] for x in t):.1f} | {statistics.mean(x['lost'] for x in o):.1f} | "
              f"{n([x['first'] for x in cs])} | {n([x for r in ss for x in r['own']])} | {n([x for r in ss for x in r['zero']])} | {statistics.median(x for r in ss for x in r['worth']):.1f} | "
              f"{n([x['lost'] == 0 for r in ss for x in r['seen'] if x['bad'] is None])} |")
    helps = [m for m in f if f[m]["CS"][0] >= 5 and f[m]["CS8"][1] > 0]
    three = [m for m in helps if f[m]["CT"][0] >= -5 and f[m]["CW"][0] >= 5]
    low = [m for m in f if f[m]["CT"][0] <= -5 and f[m]["ST"][0] <= -5]
    fine = [m for m in f if f[m]["ST"][0] >= -5]
    worse = [m for m in f if f[m]["CS"][0] <= -5 and f[m]["CS8"][2] < 0]
    print("\nPredictions, written before the first call:")
    for row, holds, who in ((1, len(three) >= 5, three), (2, len(helps) >= 5 > len(three), helps), (3, len(helps) <= 1 and len(low) >= 5, low), (4, len(fine) >= 5, fine), (5, len(worse) >= 5, worse)):
        print(f"row {row}: {'holds' if holds else 'does not hold'}; {len(who)} of {len(f)} ({', '.join(who) or 'none'})")
    print(f"C helps for {len(helps)} of {len(f)}: {', '.join(helps) or 'none'}")


def zusatz(output, supplement=None):
    blocks = [[[c.strip() for c in x.strip("|").split("|")] for x in b.split("\n") if x.startswith("|")] for b in output.read_text().split("\n\n")]
    first, second = next(b for b in blocks if b and len(b[0]) == 12), next(b for b in blocks if b and len(b[0]) == 10)
    lines = []
    for b, columns in ((first, (0, 1, 2, 3, 4, 5, 6)), (first, (0, 7, 8, 9, 10, 11)), (second, (0, 1, 2, 5, 9)), (second, (0, 6, 7, 8))):
        lines += ["| " + " | ".join(row[c] for c in columns) + " |" if row[0] != "---" else "|" + "---|" * len(columns) for row in b] + [""]
    print("\n".join(lines))
    missing = [x for x in lines if x not in supplement.read_text()] if supplement else []
    print(f"supplement: {len(missing)} lines missing" if missing else "supplement: the tables stand there as printed" if supplement else "", file=sys.stderr)
    return 1 if missing else 0


if __name__ == "__main__":
    if sys.argv[1:2] == ["packen"] and len(sys.argv) == 4:
        packen(Path(sys.argv[2]).resolve(), Path(sys.argv[3]).resolve())
    elif sys.argv[1:2] == ["zusatz"] and len(sys.argv) in (3, 4):
        sys.exit(zusatz(*map(Path, sys.argv[2:])))
    elif len(sys.argv) <= 2:
        main(Path(sys.argv[1]) if len(sys.argv) == 2 else HERE / "serie.json.gz")
    else:
        sys.exit(__doc__)
