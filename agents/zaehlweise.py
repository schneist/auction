#!/usr/bin/env python3
"""Four statements of the article that count models ("six of the eight ...") by the points alone, with the interval of each
difference (L#124). No model calls.

    python3 agents/zaehlweise.py [SCRATCH]

Large rounds, from the stored views of trial 62 (valid answers): time = a cost of time understated, list prices less pivot; worth =
a worth understated, list prices less pivot; kept = costs of time kept less worths kept, under the pivot rule. Small rounds, only with
SCRATCH (v62/fragen, v62/serie, v63/fragen-ohne-zeit, v63/serie-a, as for vergleich63.py): without = worths kept with the costs of
time taken out of the question less with them (Table S2 of the supplement, as printed there). Differences of shares in points; 95 % intervals from drawing rounds again, the same
draws for both shares (intervalle.py). Second way (L#27), asserted: the shares themselves are those of Table C.5, printed by
intervalle.py, and of Table S2, printed by vergleich63.py.

Two more counts of Section 6.1 (second reading of 2026-12-23): parts = on the small rounds under the pivot rule, the loss by the
costs of time alone less the loss by the worths alone (round62/zerlegung/*-pivot-klein.jsonl.gz; the same calculation on the
large rounds must give the rows of Table C.2, asserted); zero = of the stated
costs of waiting that depart from the true one on the large rounds, the share stated as 0 (counts per round in
round62/wartekosten-null.json; with SCRATCH they are counted again from the answers, v42/fragen and v62/sicht-v42-*, written there
if the file is missing, and asserted against zeitfelder.py).
"""
import gzip
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import intervalle as iv  # noqa: E402
import melden  # noqa: E402
import tabellen_artikel as ta  # noqa: E402
import vergleich63  # noqa: E402
import zeitfelder  # noqa: E402

C5 = {"kimi-k2.5": (17.7, 22.1, 15.1, 5.0), "glm-5": (32.4, 16.7, 37.4, 11.6), "deepseek-v3.2": (24.3, 16.0, 6.9, 1.6),
      "qwen3-235b": (39.4, 10.1, 5.8, 0.4), "nova-pro": (9.3, 8.0, 7.1, 0.2), "mistral-large-3": (56.3, 24.5, 44.2, 2.5),
      "gpt-oss-120b": (31.2, 47.8, 50.4, 35.1), "gemma3-27b": (48.6, 13.1, 3.1, 0.2)}


def unterschied(a, b, w):
    """100 * (share of a less share of b); a, b: {round: [hits, answers]}."""
    v = []
    for t in (a, b):
        num, den = (np.array([t[k][i] for k in sorted(t)], float) for i in (0, 1))
        v.append((100 * num.sum() / den.sum(), 100 * (w @ num) / (w @ den)))
    return (v[0][0] - v[1][0], *iv.interval(v[0][1] - v[1][1])), v[0][0], v[1][0]


def zaehle(d, m, rule, trifft):
    out = {}
    for r in d["rows"]:
        if r["bidder"] == m and r["rule"] == rule:
            z = out.setdefault(iv.runde(r), [0, 0])
            if "invalid" not in r:
                z[0] += trifft(r)
                z[1] += 1
    return out


def werte(fragen, serie, m):
    d = json.loads((fragen / "cases.json").read_text())
    rounds, out = {r["id"]: r for r in d["rounds"]}, {}
    for c in d["cases"]:
        if c["rule"] != "pivot":
            continue
        true = rounds[c["round"]]["orders"][c["buyer"]]["orders"]
        z = out.setdefault(c["round"], [0, 0])
        for run in (1, 2, 3):
            st = melden.stated_orders(true, json.loads((serie / m / c["id"] / f"run-{run}" / "result.json").read_text())["result"])
            if not isinstance(st, str):
                z[0] += all(a["value"] == b["value"] for a, b in zip(true, st))
                z[1] += 1
    return out


def teile(models, end, w):
    """Loss by the costs of time alone and by the worths alone, % of the optimum, and their difference with its interval."""
    s = {}
    for m in models:
        for x in map(json.loads, gzip.open(HERE / f"round62/zerlegung/{m}-pivot{end}.jsonl.gz", "rt")):
            z = s.setdefault(x["round"], [0, 0, 0])
            for i, k in enumerate(("T", "W", "optimum")):
                z[i] += x[k]
    t, v, o = (np.array([s[k][i] for k in sorted(s)], float) for i in range(3))
    assert len(o) == w.shape[1], (models, end, len(o))
    d = 100 * (t - v).sum() / o.sum()
    return 100 * t.sum() / o.sum(), 100 * v.sum() / o.sum(), (d, *iv.interval(100 * (w @ (t - v)) / (w @ o)))


NULL = HERE / "round62" / "wartekosten-null.json"


def null_zaehlen(fragen, serie, m):
    """Per round: costs of waiting stated as 0, and all stated ones that depart from the true cost."""
    d = json.loads((fragen / "cases.json").read_text())
    rounds, z = {r["id"]: r for r in d["rounds"]}, {r["id"]: [0, 0] for r in d["rounds"]}
    for c in d["cases"]:
        if c["rule"] != "pivot":
            continue
        true = rounds[c["round"]]["orders"][c["buyer"]]["orders"]
        for run in (1, 2, 3):
            st = melden.stated_orders(true, json.loads((serie / m / c["id"] / f"run-{run}" / "result.json").read_text())["result"])
            for a, b in zip(true, [] if isinstance(st, str) else st):
                if "waiting" in a:
                    said = b["waiting"]["amount"] if "waiting" in b else 0
                    z[c["round"]][0] += said == 0 != a["waiting"]["amount"]
                    z[c["round"]][1] += said != a["waiting"]["amount"]
    f = zeitfelder.zaehlen(fragen, serie, m, "pivot")["waiting"]
    assert [sum(x[i] for x in z.values()) for i in (1, 0)] == f[1:], ("second way: zeitfelder.py", m, f)
    return z


def null_anteil(z, w):
    n, k = (np.array([z[r][i] for r in sorted(z)], float) for i in (0, 1))
    assert len(k) == w.shape[1]
    return int(n.sum()), int(k.sum()), (100 * n.sum() / k.sum(), *iv.interval(100 * (w @ n) / (w @ k)))


def zeile(m, werte_):
    return f"| {m} | " + " | ".join(f"{iv.pm(v)}: {iv.verdict(v)}" for v in werte_) + " |"


def main(argv):
    if len(argv) > 1:
        print(__doc__, file=sys.stderr)
        return 2
    print("| model | time: list less pivot | worth: list less pivot | kept: costs of time less worths |\n|---|---|---|---|")
    n = []
    for m in ta.ACHT:
        d = iv.gross(m)
        t0, t1 = (zaehle(d[r], m, r, lambda r: r["timeDown"]) for r in ("pivot", "list-price"))
        v0, v1 = (zaehle(d[r], m, r, lambda r: r["valueDown"]) for r in ("pivot", "list-price"))
        kt = zaehle(d["pivot"], m, "pivot", lambda r: not (r["timeDown"] or r["timeUp"]))
        kv = zaehle(d["pivot"], m, "pivot", lambda r: not (r["valueDown"] or r["valueUp"]))
        assert len({tuple(sorted(x)) for x in (t0, t1, v0, v1, kt, kv)}) == 1 and len(t0) == 80, m
        n += [sum(z[1] for z in t.values()) for t in (t0, t1)]
        w = iv.draws(80)
        time, a1, a0 = unterschied(t1, t0, w)
        worth, b1, b0 = unterschied(v1, v0, w)
        assert tuple(round(x, 1) for x in (a0, a1, b0, b1)) == C5[m], ("second way: Table C.5", m, a0, a1, b0, b1)
        kept, x, y = unterschied(kt, kv, w)
        print(zeile(m, (time, worth, kept)), f"kept {x:.1f} / {y:.1f} %")
    print(f"valid answers a model and rule: pivot {min(n[::2])} to {max(n[::2])}, list prices {min(n[1::2])} to {max(n[1::2])}")
    c2 = (HERE / "README.md").read_text()
    print("\n| model | small rounds: costs of time alone, % of the optimum | worths alone | difference, points, 95 % interval |\n|---|---|---|---|")
    for name, models in [(m, [m]) for m in ta.ACHT] + [("all eight", ta.ACHT), ("without gemma3-27b", ta.ACHT[:-1])]:
        big = teile(models, "", iv.draws(80))[2]
        if name != "without gemma3-27b":
            row = [x for x in c2.split("\n") if x.startswith(f"| {name.replace('all eight', 'all')} |") and x.endswith(f"| {iv.pm(big)} | {iv.verdict(big)} |")]
            assert row, ("second way: Table C.2", name, iv.pm(big))
        t, v, d = teile(models, "-klein", iv.draws(30))
        print(f"| {name} | {t:.2f} | {v:.2f} | {iv.pm(d)}: {iv.verdict(d)} |")
    if argv:
        s = Path(argv[0])
        print("\n| model | worths kept with the costs of time in the question | own orders without them | difference, points, 95 % interval |\n|---|---|---|---|")
        for m in ta.ACHT:
            mit = werte(s / "v62" / "fragen", s / "v62" / "serie", m)
            ohne = werte(s / "v63" / "fragen-ohne-zeit", s / "v63" / "serie-a", m)
            n1, _, w1, _ = vergleich63.zaehlen(s / "v62" / "fragen", s / "v62" / "serie", m, "pivot")
            n2, o2, _, _ = vergleich63.zaehlen(s / "v63" / "fragen-ohne-zeit", s / "v63" / "serie-a", m, "pivot")
            assert [sum(z[i] for z in t.values()) for t in (mit, ohne) for i in (0, 1)] == [w1, n1, o2, n2], ("second way: Table S2", m)
            assert set(mit) == set(ohne) and len(mit) == 30
            v = unterschied(ohne, mit, iv.draws(30))[0]
            print(f"| {m} | {w1} of {n1} ({100 * w1 / n1:.1f} %) | {o2} of {n2} ({100 * o2 / n2:.1f} %) | {v[0]:+.1f} ({v[1]:+.1f} to {v[2]:+.1f}) |")
        neu = {m: null_zaehlen(s / "v42" / "fragen", s / "v62" / f"sicht-v42-{m}", m) for m in ta.ACHT}
        if not NULL.exists():
            NULL.write_text(json.dumps(neu, sort_keys=True) + "\n", newline="\n")
        assert json.loads(NULL.read_text()) == neu, "wartekosten-null.json is not what the answers give"
    alle = json.loads(NULL.read_text())
    print("\n| model | departing costs of waiting, large rounds | of them stated as 0 | share, 95 % interval |\n|---|---|---|---|")
    for m in ta.ACHT:
        n, k, v = null_anteil(alle[m], iv.draws(80))
        print(f"| {m} | {k} | {n} | {v[0]:.1f} % ({v[1]:.1f} to {v[2]:.1f}) |")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
