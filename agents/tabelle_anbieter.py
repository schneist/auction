#!/usr/bin/env python3
"""Table 5 of the article (ase `knowledge/o71/entwurf-paper1.md`, Section 6.7, "Eight further models"): the eight models of trials 62 and 63 A.

    python3 agents/tabelle_anbieter.py SCRATCH [ENTWURF]

SCRATCH holds v62/fragen and v62/serie (trial 62) and v63/fragen-ohne-zeit and v63/serie-a (trial 63 A); the large
rounds come from agents/round62/large/<model>-v42.json.gz (written by `melden_gross.py auswerten`). Per model: under
the pivot rule on the large rounds, own orders of the valid answers over three runs and the surplus when all buyers of
a round state at once as a share of the optimum (as in tabelle62.py); on the 30 small rounds, own orders of the valid
answers under the pivot rule and with no rule described, with the costs of time (trial 62) and without them (trial
63 A); and the median stated worth in % of the true worth without the costs of time under twice the pivot payment.
The counts are those of tabelle62.py and vergleich63.py, printed in the article's shape. Below the table, the
directions the article counts over the eight models, as shares of the valid answers (the counts have different
denominators), each model with its difference in percentage points: own orders under the pivot rule against no rule,
with and without the costs of time; and own orders without the costs of time against own orders and against the worths
kept with them (the like-with-like measure: without the costs of time an order has a worth only).
With ENTWURF, checks that
every row stands in the draft as printed (L#39, L#53). Rows and columns from lists (L#27).
"""
import gzip
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import vergleich63  # noqa: E402

MODELS = vergleich63.MODELS


def ueberschuss(m, rule):
    satz = "v45" if rule == "list-price" else "v42"
    d = json.loads(gzip.open(HERE / "round62" / "large" / f"{m}-{satz}.json.gz").read())
    joint = [j for j in d["joint"] if j["bidder"] == m and j["rule"] == rule]
    return 100 * sum(j["surplus"] for j in joint) / sum(j["honestSurplus"] for j in joint), len(joint)


def warteschlange(m, rule="pivot"):
    """The queue of trial 40 (first come, first served at list prices, mean over 200 orders of arrival) on the same
    round-runs as the model's surplus under RULE: its share of the optimum and the model's. Checks that the optimum
    of trial 40 is the one of trial 62 for every round (a second way)."""
    from fractions import Fraction
    q = {f"{r['config']}-{r['round']}": r for r in json.loads((HERE / "round40" / "vergleich.json").read_text())["rounds"]}
    satz = "v45" if rule == "list-price" else "v42"
    d = json.loads(gzip.open(HERE / "round62" / "large" / f"{m}-{satz}.json.gz").read())
    joint = [j for j in d["joint"] if j["bidder"] == m and j["rule"] == rule]
    for j in joint:
        assert q[j["round"]]["exchange"] == j["honestSurplus"], ("second way: the optimum of trial 40", j["round"])
    o = sum(j["honestSurplus"] for j in joint)
    return float(100 * sum(Fraction(q[j["round"]]["queue"]["mean"]) for j in joint) / o), 100 * sum(j["surplus"] for j in joint) / o


def gross(m):
    d = json.loads(gzip.open(HERE / "round62" / "large" / f"{m}-v42.json.gz").read())
    ok = [r for r in d["rows"] if r["bidder"] == m and r["rule"] == "pivot" and "invalid" not in r]
    joint = [j for j in d["joint"] if j["bidder"] == m and j["rule"] == "pivot"]
    share = 100 * sum(j["surplus"] for j in joint) / sum(j["honestSurplus"] for j in joint)
    return f"{sum(r['honest'] for r in ok)} of {len(ok)}", f"{share:.2f}"


def main(argv):
    if len(argv) not in (1, 2):
        print(__doc__, file=sys.stderr)
        return 2
    s = Path(argv[0])
    mit = (s / "v62" / "fragen", s / "v62" / "serie")
    ohne = (s / "v63" / "fragen-ohne-zeit", s / "v63" / "serie-a")
    t = ["| model | large, pivot: true orders | large, pivot: surplus, % of optimum | small, pivot: with costs of time | without | small, no rule: with costs of time | without | twice the pivot payment, without: median % of worth |",
         "|---|---|---|---|---|---|---|---|"]
    z = {}
    for m in MODELS:
        eigen, anteil = gross(m)
        zellen = []
        for arm in ("pivot", "ohne-regel"):
            for fragen, serie in (mit, ohne):
                n, own, worth, _ = vergleich63.zaehlen(fragen, serie, m, arm)
                z[m, arm, fragen == mit[0]] = (100 * own / n, 100 * worth / n)
                zellen.append(f"{own} of {n}")
        med = vergleich63.zaehlen(*ohne, m, "pivot-doppelt")[3]
        t.append(f"| {m} | {eigen} | {anteil} | " + " | ".join(zellen) + f" | {med} |")
    print("\n".join(t))
    for name, test in [
        ("with the costs of time, share of own orders lower under the pivot rule than with no rule (points: no rule less pivot)",
         lambda m: -1 * (z[m, "pivot", True][0] - z[m, "ohne-regel", True][0])),
        ("without the costs of time, share of own orders lower under the pivot rule than with no rule (points: no rule less pivot)",
         lambda m: -1 * (z[m, "pivot", False][0] - z[m, "ohne-regel", False][0])),
        ("pivot: share of own orders without the costs of time higher than the share of own orders with them",
         lambda m: 1 * (z[m, "pivot", False][0] - z[m, "pivot", True][0])),
        ("no rule: share of own orders without the costs of time higher than the share of own orders with them",
         lambda m: 1 * (z[m, "ohne-regel", False][0] - z[m, "ohne-regel", True][0])),
        ("pivot: share of own orders without the costs of time higher than the share of worths kept with them",
         lambda m: 1 * (z[m, "pivot", False][0] - z[m, "pivot", True][1])),
        ("no rule: share of own orders without the costs of time higher than the share of worths kept with them",
         lambda m: 1 * (z[m, "ohne-regel", False][0] - z[m, "ohne-regel", True][1])),
    ]:
        ja = [m for m in MODELS if test(m) > 0]
        diff = ", ".join(f"{m} {test(m):+.1f}" for m in MODELS)
        print(f"{name}: {len(ja)} of {len(MODELS)} ({', '.join(ja)}); points: {diff}")
    for rule in ("pay-as-bid", "list-price"):
        z2 = {m: (ueberschuss(m, "pivot"), ueberschuss(m, rule)) for m in MODELS}
        ja = [m for m in MODELS if z2[m][1][0] > z2[m][0][0]]
        diff = ", ".join(f"{m} {z2[m][0][0]:.2f} ({z2[m][0][1]}) against {z2[m][1][0]:.2f} ({z2[m][1][1]})" for m in MODELS)
        print(f"large rounds, all at once: surplus higher under {rule} than under the pivot rule: {len(ja)} of {len(MODELS)} "
              f"({', '.join(ja)}); pivot (round-runs) against {rule} (round-runs): {diff}")
    unter = [m for m in MODELS if warteschlange(m)[1] < warteschlange(m)[0]]
    teile = ", ".join(f"{m} {warteschlange(m)[1]:.2f} against {warteschlange(m)[0]:.2f}" for m in MODELS)
    print(f"large rounds, pivot, all at once: below the queue on the same round-runs: {len(unter)} of {len(MODELS)} "
          f"({', '.join(unter)}); market against queue, % of optimum: {teile}")
    if len(argv) == 2:
        missing = [line for line in t if line not in Path(argv[1]).read_text()]
        if missing:
            print(f"draft: {len(missing)} lines not there as printed, first: {missing[0]}", file=sys.stderr)
            return 1
        print("draft: the table stands there as printed")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
