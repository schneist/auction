#!/usr/bin/env python3
"""Trial 73 counted the other way: a buyer whose answer is invalid stays away, its round counts. No model calls.

    python3 agents/round73/ungueltig73.py rechnen SERIE          SERIE: v73/serie of v73.tgz (branch rohdaten); writes round73/ungueltig.json
    python3 agents/round73/ungueltig73.py tabelle [ZUSATZ ...]   with files: exit 1 if a printed row stands in none of them

As agents/gegenprobe_ungueltig.py for Tables 2 to 5: the round-run is cleared without the orders of that buyer, its true surplus is
compared with the optimum of the whole round. Checks (L#27, L#33): 40 round-runs with every answer valid, spread over arms and models,
give the stored surplus; no surplus is above the optimum; every arm and model has three runs in each of the 80 rounds.
"""
import gzip
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from fractions import Fraction
from pathlib import Path

A = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(A.parent), str(A), str(A / "round73")]
import gegenprobe_ungueltig as gu  # noqa: E402
import intervalle as iv  # noqa: E402
import melden  # noqa: E402
import regeln  # noqa: E402
import tabellen_artikel as ta  # noqa: E402

ARMS, OUT = ("melden", "rechnen", "gemeldet"), A / "round73/ungueltig.json"


def stored():
    out = {}
    for a in ARMS:
        for x in json.loads(gzip.open(A / f"round73/serie-{a}.json.gz").read())["joint"]:
            out[a, x["bidder"], x["round"], x["run"]] = x["surplus"]
    return out


def one(job):
    import warteschlange_gemeldet as wg
    serie, (a, m, _, run), (rid, bids, data, _) = job
    for item in regeln.AUCTION["items"]:
        item["quantity"] = wg.SPEC["quantity"]
    said = {}
    for n, b in enumerate(data):
        s = melden.stated_orders(b["orders"], json.loads((Path(serie) / a / m / f"{rid}-k{n}-pivot" / run / "result.json").read_text()).get("result") or "")
        if not isinstance(s, str):
            said[n] = s
    if not said:
        return job[1], [len(data), 0]
    entries = regeln.load(bids, data)[2]
    award = regeln.cleared(bids, [{**data[n], "orders": o} for n, o in said.items()])[3]
    return job[1], [len(data) - len(said), sum(regeln.own_gain(e.buyer, t, award, 0) for n, (e, t) in enumerate(entries) if n in said) - award["total"]]


def rechnen(serie):
    import warteschlange_gemeldet as wg
    have, rounds = stored(), {r[0]: r for r in wg.rounds()}
    alle = [(a, m, rid, run) for a in ARMS for m in ta.ACHT for rid in sorted(rounds) for run in gu.RUNS]
    ok = [k for k in alle if k in have]
    probe = set(ok[:: len(ok) // 40])
    jobs = [(serie, k, rounds[k[2]]) for k in alle if k not in have or k in probe]
    jobs.sort(key=lambda j: -len(j[2][2]))   # the large rounds first
    print(len(jobs), "to clear", flush=True)
    with ProcessPoolExecutor(4) as ex:
        res = dict(ex.map(one, jobs))
    assert all(res[k] == [0, have[k]] for k in probe), "a round-run with every answer valid differs from the stored surplus"
    assert all(v[0] for k, v in res.items() if k not in have), "a round-run without a stored surplus has every answer"
    print(f"check: {len(probe)} round-runs with every answer valid give the stored surplus; {len(res) - len(probe)} with an invalid answer cleared")
    OUT.write_text(json.dumps([[*k, *v] for k, v in sorted(res.items()) if k not in have]).replace("], [", "],\n[") + "\n")


def tabelle(files):
    have, neu = stored(), {tuple(x[:4]): x[5] for x in json.loads(OUT.read_text())}
    vgl = {f"{r['config']}-{r['round']}": r for r in json.loads((A / "round40/vergleich.json").read_text())["rounds"]}
    keys = sorted(vgl)
    opt, queue, w = {k: vgl[k]["exchange"] for k in keys}, {k: float(Fraction(vgl[k]["queue"]["mean"])) for k in keys}, iv.draws(len(keys))
    total = sum(opt.values())
    lines, count = ["| model | round-runs with an invalid answer: B, D, D' | surplus: B | D | D' | D less informed queue | D' less informed queue | D less B |", "|---|---|---|---|---|---|---|---|"], {}
    for m in ta.ACHT:
        S, miss = {}, []
        for a in ARMS:
            v = {k: [have.get((a, m, k, r), neu.get((a, m, k, r))) for r in gu.RUNS] for k in keys}
            assert all(x is not None and x <= opt[k] for k in keys for x in v[k]), "missing or above the optimum"
            S[a] = {k: sum(v[k]) / 3 for k in keys}
            miss.append(sum((a, m, k, r) not in have for k in keys for r in gu.RUNS))
        cells = []
        for name, x, y in (("D less informed queue", S["rechnen"], queue), ("D' less informed queue", S["gemeldet"], queue), ("D less B", S["rechnen"], S["melden"])):
            d = iv.paar(x, y, opt, keys, w)[0]
            count.setdefault(name, {}).setdefault(iv.verdict(d), []).append(m)
            cells.append(iv.pm(d))
        lines.append(f"| {m} | {', '.join(map(str, miss))} | " + " | ".join(f"{100 * sum(S[a].values()) / total:.2f}" for a in ARMS) + " | " + " | ".join(cells) + " |")
    print("\n".join(lines) + "\n")
    for name, c in count.items():
        print(f"{name}: " + "; ".join(f"{u} {len(c.get(u, []))} ({', '.join(c.get(u, []))})" for u in ("below zero", "zero inside", "above zero")))
    if files:
        text = "\n".join(Path(f).read_text() for f in files)
        missing = [x for x in lines if x.startswith("| ") and x not in text]
        print(f"files: {len(missing)} printed rows missing")
        return 1 if missing else 0
    return 0


if __name__ == "__main__":
    a = sys.argv[1:]
    sys.exit(rechnen(str(Path(a[1]).resolve())) if len(a) == 2 and a[0] == "rechnen" else tabelle(a[1:]) if a[:1] == ["tabelle"] else __doc__)
