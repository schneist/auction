#!/usr/bin/env python3
"""Tables 2 to 5 of the article counted the other way: a buyer whose answer is invalid stays away, its round counts. No model calls.

    python3 agents/gegenprobe_ungueltig.py rechnen SERIE PARTS   SERIE: folder serie of v62.tgz (branch rohdaten); PARTS: that of
                                                                 mittlere_dringlichkeit.py; writes round62/ungueltig.json
    python3 agents/gegenprobe_ungueltig.py tabelle [ZUSATZ ...]  with files: exit 1 if a printed line stands in none of them

The article leaves a round-run out as soon as one answer in it is invalid. Here such a round-run is cleared without the
orders of the buyers that gave no valid answer, and its true surplus is compared with the optimum of the whole round, so an
invalid answer costs what the missing orders would have brought. The eight, 80 large rounds, three runs, three rules (1920
round-runs a rule); for the pivot rule also the two parts of the loss (Table 3), the market with average amounts for the
costs of time and the stated queue (Table 5; a buyer without a valid answer does not come to the queue either). Two
clearings of one round (mittlere_dringlichkeit.HEAVY) take the solver minutes each; they start first.

Checks (L#27, L#33): 41 round-runs with every answer valid, spread over models and rules, give the stored surplus; no
surplus is above the optimum; over the round-runs with every answer valid the differences are those of Tables 4, 5 and C.6
(printed as "article" and looked for in the files); every model and rule has three runs in each of the 80 rounds.
"""
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from fractions import Fraction
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE)]
import intervalle as iv  # noqa: E402
import melden  # noqa: E402
import regeln  # noqa: E402
import tabellen_artikel as ta  # noqa: E402

RUNS, RULES, OUT = ("run-1", "run-2", "run-3"), ("pivot", "pay-as-bid", "list-price"), HERE / "round62/ungueltig.json"


def stored():
    """{(model, round, rule, run): surplus} of the round-runs with every answer valid."""
    return {(m, x["round"], x["rule"], x["run"]): x["surplus"] for m in ta.ACHT for d in iv.gross(m).values() for x in d["joint"] if x["bidder"] == m}


def one(args):
    import mittlere_dringlichkeit as md
    import warteschlange_gemeldet as wg
    import zerlegung_verlust as zv
    serie, m, rule, run, (rid, bids, data, arrivals), was = args
    for item in regeln.AUCTION["items"]:
        item["quantity"] = wg.SPEC["quantity"]
    cap = json.loads((HERE / "round45/spec.json").read_text())["cap"]
    said = {}
    for n, b in enumerate(data):
        p = Path(serie) / m / f"{rid}-k{n}-{rule}" / run / "result.json"
        s = melden.stated_orders(b["orders"], json.loads(p.read_text()).get("result") or "") if p.exists() else "none"
        if not isinstance(s, str):
            said[n] = melden.capped(s, cap)[0] if rule == "list-price" else s
    entries = regeln.load(bids, data)[2]

    def market(orders):
        if not orders:
            return 0
        award = regeln.cleared(bids, [{**data[n], "orders": o} for n, o in orders.items()])[3]
        return sum(regeln.own_gain(e.buyer, t, award, 0) for n, (e, t) in enumerate(entries) if n in orders) - award["total"]
    out = {"missing": len(data) - len(said)}
    if "S" in was:
        out["S"] = market(said)
    if "parts" in was:
        out["W"] = market({n: zv.nur_werte(data[n]["orders"], s) for n, s in said.items()})
        out["T"] = market({n: zv.nur_zeit(data[n]["orders"], s) for n, s in said.items()})
    if "average" in was:
        out["average"] = market({n: md.assumed([{**t, "value": o["value"]} for t, o in zip(data[n]["orders"], s)], "average") for n, s in said.items()})
    if "queue" in was:
        auction, by, true = wg.flat(bids, data)
        d, opts = {x["bidder"]: x for x in bids}, wg.choices(auction, by, {}, true)
        flat = wg.flat(bids, [{**b, "orders": said.get(n, b["orders"])} for n, b in enumerate(data)])[2]
        there = [n in said for n, b in enumerate(data) for _ in b["orders"]]
        r = [wg.serve(by, d, opts, true, wg.by_figures(flat), [i for i in a if there[i]]) for a in arrivals]
        out["queue"] = float(Fraction(sum(r), len(r)))
    return (m, rid, rule, run), out


def rechnen(serie, parts):
    import mittlere_dringlichkeit as md
    import warteschlange_gemeldet as wg
    have, rounds = stored(), {r[0]: r for r in wg.rounds()}
    alle = [(m, rid, rule, run) for rule in RULES for m in ta.ACHT for rid in sorted(rounds) for run in RUNS]
    probe = {k for k in [k for k in alle if k in have][:: len(have) // 40]}
    jobs = []
    for k in alle:
        m, rid, rule, run = k
        was = (["S"] if k not in have or k in probe else []) + (["parts"] if k not in have and rule == "pivot" else []) + (["queue"] if rule == "pivot" else []) + (["average"] if k not in have and rule == "pivot" else [])
        if was:
            jobs.append((serie, m, rule, run, rounds[rid], was))
    jobs.sort(key=lambda j: not (j[4][0] == md.HEAVY and "average" in j[5]))
    with ProcessPoolExecutor(4) as ex:
        res = {}
        for n, (k, v) in enumerate(ex.map(one, jobs), 1):
            res[k] = v
            if n % 200 == 0:
                print(n, "of", len(jobs), flush=True)
    for m, rid, rule, run in have:
        if rule == "pivot":
            done = {tuple(k): v for k, v in json.loads((Path(parts) / f"{rid}-{m}.json").read_text())}
            res[m, rid, rule, run]["average"] = done[m, run, "average"]
    assert all(res[k]["S"] == have[k] and not res[k]["missing"] for k in probe), "a round-run with every answer valid differs from the stored surplus"
    assert all(v["missing"] for k, v in res.items() if k not in have), "a round-run without a stored surplus has every answer"
    print(f"check: {len(probe)} round-runs with every answer valid give the stored surplus; {sum(k not in have for k in res)} round-runs with an invalid answer cleared")
    OUT.write_text(json.dumps([[*k, v] for k, v in sorted(res.items())]).replace("], [", "],\n[") + "\n")


def tabelle(files):
    have, neu = stored(), {tuple(x[:4]): x[4] for x in json.loads(OUT.read_text())}
    vgl = {f"{r['config']}-{r['round']}": r for r in json.loads((HERE / "round40/vergleich.json").read_text())["rounds"]}
    keys = sorted(vgl)
    opt, queue, w, total = {k: vgl[k]["exchange"] for k in keys}, {k: float(Fraction(vgl[k]["queue"]["mean"])) for k in keys}, iv.draws(len(keys)), sum(r["exchange"] for r in vgl.values())
    parts = {m: {(z["round"], z["run"]): z for z in map(json.loads, iv.gzip.open(HERE / f"round62/zerlegung/{m}-pivot.jsonl.gz", "rt").read().splitlines())} for m in ta.ACHT}

    def value(m, k, rule, run, what):
        key = (m, k, rule, run)
        if what == "S":
            return have[key] if key in have else neu[key]["S"]
        if what in "WT":
            return opt[k] - parts[m][k, run][what] if key in have else neu[key][what]
        return neu[key][what]

    def per(m, rule, what, all_):
        out = {}
        for k in keys:
            v = [value(m, k, rule, r, what) for r in RUNS if all_ or (m, k, rule, r) in have]
            assert not all_ or len(v) == 3
            assert all(x <= opt[k] + 1e-9 for x in v), "above the optimum"
            if v:
                out[k] = sum(v) / len(v)
        return out
    diff = lambda a, b: iv.paar(a, b, opt, keys, w)[0]  # noqa: E731
    lines, article, flips, count = [], [], [], {}

    def pair(name, m, a, b, compare=True):
        """a, b: functions of all_ giving {round: value}. The difference with every round-run; notes it where the verdict changes."""
        old, new = diff(a(False), b(False)), diff(a(True), b(True))
        article.append((name, m, iv.pm(old), iv.verdict(old)))
        count.setdefault(name, {}).setdefault(iv.verdict(new), []).append(m)
        if iv.verdict(old) != iv.verdict(new):
            flips.append(f"{name}, {m}: {iv.pm(old)} in the article, {iv.pm(new)} here")
        return iv.pm(new)
    lines += ["| model | round-runs with an invalid answer: pivot, pay-as-bid, list prices | pivot market, % of optimum | less the informed queue: pivot | pay-as-bid | list prices |", "|---|---|---|---|---|---|"]
    for m in ta.ACHT:
        S = {r: (lambda a, m=m, r=r: per(m, r, "S", a)) for r in RULES}
        miss = [sum((m, k, r, x) not in have for k in keys for x in RUNS) for r in RULES]
        lines.append(f"| {m} | {', '.join(map(str, miss))} | {100 * sum(S['pivot'](True).values()) / total:.2f} | " + " | ".join(pair(f"{r} less informed queue", m, S[r], lambda a: queue) for r in RULES) + " |")
    lines += ["", "| model | pay-as-bid less pivot | list prices less pivot | pivot: costs of time alone lose more than worths alone by | less the stated queue | less the market with average amounts |", "|---|---|---|---|---|---|"]
    for m in ta.ACHT:
        P = lambda what, r="pivot", m=m: (lambda a: per(m, r, what, a))  # noqa: E731
        lines.append(f"| {m} | {pair('pay-as-bid less pivot', m, P('S', 'pay-as-bid'), P('S'))} | {pair('list prices less pivot', m, P('S', 'list-price'), P('S'))} | "
                     f"{pair('worths alone less costs of time alone', m, P('W'), P('T'))} | {pair('pivot less stated queue', m, P('S'), P('queue'))} | {pair('pivot less average amounts', m, P('S'), P('average'))} |")
    print("\n".join(lines) + f"\n\n{len(ta.ACHT) * len(keys) * len(RUNS)} round-runs of the eight under each rule\n")
    for name, c in count.items():
        print(f"{name}: " + "; ".join(f"{u} {len(c.get(u, []))} ({', '.join(c.get(u, []))})" for u in ("below zero", "zero inside", "above zero")))
    lines.append(f"{len(flips)} of {len(article)} comparisons change the side of zero they are shown on:")
    print("\n" + "\n".join([lines[-1], *flips]))
    if files:
        text = "\n".join(Path(f).read_text() for f in files)
        assert "\n### S15" in text, "the supplement's S15 is not among the files"
        missing = [x for x in lines if x.startswith("| ") and x not in text]
        rest = "".join(t.split("\n### S15")[0] for t in (Path(f).read_text() for f in files))   # not where the new figures stand
        strange = [x for x in article if x[2] not in rest]
        c2 = [y for y in rest.split("\n") if y.startswith("| ")]   # Table C.2 weighs round-runs, not rounds: other figures, the same side of zero
        strange = [x for x in strange if x[0] != "worths alone less costs of time alone" or not any(y.startswith(f"| {x[1]} |") and y.endswith(f"| {x[3]} |") for y in c2)]
        print(f"files: {len(missing)} printed lines missing, {len(strange)} differences of the article not found {strange[:3]}")
        return 1 if missing or strange else 0
    return 0


if __name__ == "__main__":
    a = sys.argv[1:]
    if len(a) == 3 and a[0] == "rechnen":
        serie = str(Path(a[1]).resolve())
        sys.exit(rechnen(serie, a[2]))
    sys.exit(tabelle(a[1:]) if a[:1] == ["tabelle"] else __doc__)
