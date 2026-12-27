#!/usr/bin/env python3
"""Trial 75: how often the eight state the true figures under the pivot rule when the question is as in trial 62 (wie), when the
consequence of the rule is said (gesagt) and when they are told to state the true figures (angewiesen); and the market with it.

    python3 agents/round75/auswertung75.py [--steht-in README] [FOLDER]      FOLDER with serie-<arm>.json.gz (default agents/round75)

Files of `melden.py auswerten`. Shares: true statements of the valid answers. Differences in points, each arm less wie, with 95 %
intervals from the 30 rounds drawn again (intervalle.draws), both arms on the same draws; "with all 8 at once": the interval at
0.05/8. Surplus: % of the optimum over the round-runs with every answer valid.
The arm ohne (only the sentence that leaves the statement open dropped), asked after
the other three, has tables of its own where serie-ohne.json.gz is there.
--steht-in: exit 1 if a printed table row stands not in that file (ase L#53).
Checks: the rows of each arm are 74 buyers times the runs; no round is above its optimum; one whose answers are all true reaches it.
"""
import gzip
import json
import sys
from pathlib import Path

import numpy as np

A = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(A.parent), str(A)]
import intervalle as iv  # noqa: E402
import tabellen_artikel as ta  # noqa: E402

ARMS = ("wie", "gesagt", "angewiesen")


def lies(folder, arm):
    return json.loads(gzip.open(folder / f"serie-{arm}.json.gz").read())


def ok(d, m):
    return [r for r in d["rows"] if r["bidder"] == m and "invalid" not in r]


def punkte(a, b, m, rounds, w, alpha=0.05):
    """Share of true statements in a less that in b, in points, with its interval; the same draws of rounds for both."""
    def je(d):
        n = {k: [0, 0] for k in rounds}
        for r in ok(d, m):
            n[iv.runde(r)][0] += r["honest"]
            n[iv.runde(r)][1] += 1
        x = np.array([n[k] for k in rounds], float)
        return 100 * x[:, 0].sum() / x[:, 1].sum(), 100 * (w @ x[:, 0]) / (w @ x[:, 1])
    (p, x), (q, y) = je(a), je(b)
    return (p - q, *iv.interval(x - y, alpha))


def probe(d, m):
    rows = [r for r in d["rows"] if r["bidder"] == m]
    runs = {r["run"] for r in rows}
    assert len(rows) == 74 * len(runs) and {r["rule"] for r in rows} == {"pivot"}, (m, len(rows), "rows")
    true = {}
    for r in rows:
        true.setdefault((iv.runde(r), r["run"]), []).append("invalid" not in r and r["honest"])
    for j in d["joint"]:
        if j["bidder"] == m:
            assert j["surplus"] <= j["honestSurplus"], (m, j["round"], "above the optimum")
            assert not all(true[j["round"], j["run"]]) or j["surplus"] == j["honestSurplus"], (m, j["round"], "all true")


def main(argv):
    readme = None
    if argv[:1] == ["--steht-in"]:
        readme, argv = Path(argv[1]).read_text().splitlines(), argv[2:]
    folder = Path(argv[0]) if argv else A / "round75"
    d = {a: lies(folder, a) for a in ARMS}
    old = json.loads(gzip.open(A / "round62/serie-small.json.gz").read())
    old["rows"] = [r for r in old["rows"] if r["rule"] == "pivot"]
    old["joint"] = [j for j in old["joint"] if j["rule"] == "pivot"]
    rounds = sorted({iv.runde(r) for r in old["rows"]})
    assert len(rounds) == 30
    w = iv.draws(30)
    share = lambda x, m: f"{sum(r['honest'] for r in ok(x, m))} of {len(ok(x, m))} ({100 * sum(r['honest'] for r in ok(x, m)) / len(ok(x, m)):.1f} %)"
    a = ["| model | trial 62 | as in trial 62, again | consequence said | told to state the true figures |", "|---|---|---|---|---|"]
    b = ["| model | said less as before, points | told less as before, points | told less said, points |", "|---|---|---|---|"]
    c = ["| model | surplus: as before | consequence said | told | told less as before |", "|---|---|---|---|---|"]
    signs = {}
    for m in ta.ACHT:
        for x in d.values():
            probe(x, m)
        a.append(f"| {m} | " + " | ".join(share(x, m) for x in (old, *d.values())) + " |")
        cells = []
        for name, (p, q) in {"said less as before": ("gesagt", "wie"), "told less as before": ("angewiesen", "wie"), "told less said": ("angewiesen", "gesagt")}.items():
            v, u = punkte(d[p], d[q], m, rounds, w), punkte(d[p], d[q], m, rounds, w, 0.05 / 8)
            signs.setdefault(name, {}).setdefault(iv.verdict(v), []).append(m + ("" if iv.verdict(u) == iv.verdict(v) else " (not with all 8 at once)"))
            cells.append(iv.pm(v))
        b.append(f"| {m} | " + " | ".join(cells) + " |")
        j = {k: iv.markt(d[k], m, "pivot") for k in ARMS}
        opt = {k: v[0][1] for x in j.values() for k, v in x.items()}
        mean = {k: {r: sum(s for s, _ in v) / len(v) for r, v in x.items()} for k, x in j.items()}
        s = [f"{iv.anteil(d[k], m, 'pivot', rounds, w)[0]:.2f} ({sum(map(len, j[k].values()))})" for k in ARMS]
        diff, n = iv.paar(mean["angewiesen"], mean["wie"], {r: opt.get(r, 0) for r in rounds}, rounds, w)
        c.append(f"| {m} | " + " | ".join(s) + f" | {iv.pm(diff)}" + (f" [{n}]" if n < 30 else "") + " |")
    print("\n".join(a + [""] + b + [""] + c + ["", "Round-runs with every answer valid in brackets; [n]: rounds valid in both arms, where fewer than 30.", ""]))
    for name, s in signs.items():
        print(f"{name}: " + "; ".join(f"{k} {len(x)} ({', '.join(x)})" for k, x in s.items()))
    for k, x in d.items():
        full = [m for m in ta.ACHT if 100 * sum(r["honest"] for r in ok(x, m)) >= 95 * len(ok(x, m))]
        print(f"{k}: at least 95 % true: {len(full)} ({', '.join(full) or 'none'}); invalid: " + ", ".join(f"{m} {sum('invalid' in r for r in x['rows'] if r['bidder'] == m)}" for m in ta.ACHT)
              + f"; {sum(r['costUsd'] or 0 for r in x['rows'] if r['bidder'] in ta.ACHT):.4f} USD")
    e = []
    if (folder / "serie-ohne.json.gz").exists():
        d["ohne"] = lies(folder, "ohne")
        e = ["| model | as before | without the sentence | told | without less as before, points | told less without, points | surplus without the sentence |", "|---|---|---|---|---|---|---|"]
        signs = {}
        for m in ta.ACHT:
            probe(d["ohne"], m)
            cells = []
            for name, (p, q) in {"without less as before": ("ohne", "wie"), "told less without": ("angewiesen", "ohne")}.items():
                v, u = punkte(d[p], d[q], m, rounds, w), punkte(d[p], d[q], m, rounds, w, 0.05 / 8)
                signs.setdefault(name, {}).setdefault(iv.verdict(v), []).append(m + ("" if iv.verdict(u) == iv.verdict(v) else " (not with all 8 at once)"))
                cells.append(iv.pm(v))
            j = iv.markt(d["ohne"], m, "pivot")
            e.append(f"| {m} | " + " | ".join(share(d[k], m) for k in ("wie", "ohne", "angewiesen")) + " | " + " | ".join(cells) + f" | {iv.anteil(d['ohne'], m, 'pivot', rounds, w)[0]:.2f} ({sum(map(len, j.values()))}) |")
        print("\n" + "\n".join(e) + "\n")
        for name, s in signs.items():
            print(f"{name}: " + "; ".join(f"{k} {len(x)} ({', '.join(x)})" for k, x in s.items()))
        x = d["ohne"]
        print("ohne: invalid: " + ", ".join(f"{m} {sum('invalid' in r for r in x['rows'] if r['bidder'] == m)}" for m in ta.ACHT) + f"; {sum(r['costUsd'] or 0 for r in x['rows']):.4f} USD")
    f = ["| model | surplus: said less as before | without less as before | told less without |", "|---|---|---|---|"] if e else []
    signs = {}
    for m in ta.ACHT if e else ():
        j = {k: iv.markt(x, m, "pivot") for k, x in d.items()}
        opt = {k: v[0][1] for x in j.values() for k, v in x.items()}
        mean = {k: {r: sum(s for s, _ in v) / len(v) for r, v in x.items()} for k, x in j.items()}
        cells = []
        for name, (p, q) in {"said less as before": ("gesagt", "wie"), "without less as before": ("ohne", "wie"), "told less without": ("angewiesen", "ohne")}.items():
            (v, n), (u, _) = (iv.paar(mean[p], mean[q], {r: opt.get(r, 0) for r in rounds}, rounds, w, x) for x in (0.05, 0.05 / 8))
            signs.setdefault("surplus, " + name, {}).setdefault(iv.verdict(v), []).append(m + ("" if iv.verdict(u) == iv.verdict(v) else " (not with all 8 at once)"))
            cells.append(iv.pm(v) + (f" [{n}]" if n < 30 else ""))
        f.append(f"| {m} | " + " | ".join(cells) + " |")
    print("\n" + "\n".join(f) + "\n")
    for name, s in signs.items():
        print(f"{name}: " + "; ".join(f"{k} {len(x)} ({', '.join(x)})" for k, x in s.items()))
    missing = [z for z in a + b + c + e + f if readme is not None and z not in readme]
    for z in missing:
        print("not in the README:", z)
    return 1 if missing else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
