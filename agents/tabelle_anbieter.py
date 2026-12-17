#!/usr/bin/env python3
"""Table 5 of the article (ase `knowledge/o71/entwurf-paper1.md`, Section 6.7, "Eight further models"): the eight models of trials 62 and 63 A.

    python3 agents/tabelle_anbieter.py SCRATCH [ENTWURF]

SCRATCH holds v62/fragen and v62/serie (trial 62) and v63/fragen-ohne-zeit and v63/serie-a (trial 63 A); the large
rounds come from agents/round62/large/<model>-v42.json.gz (written by `melden_gross.py auswerten`). Per model: under
the pivot rule on the large rounds, own orders of the valid answers over three runs and the surplus when all buyers of
a round state at once as a share of the optimum (as in tabelle62.py); on the 30 small rounds, own orders of the valid
answers under the pivot rule and with no rule described, with the costs of time (trial 62) and without them (trial
63 A); and the median stated worth in % of the true worth without the costs of time under twice the pivot payment.
The counts are those of tabelle62.py and vergleich63.py, printed in the article's shape. With ENTWURF, checks that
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
    for m in MODELS:
        eigen, anteil = gross(m)
        zellen = []
        for arm in ("pivot", "ohne-regel"):
            for fragen, serie in (mit, ohne):
                n, own, _, _ = vergleich63.zaehlen(fragen, serie, m, arm)
                zellen.append(f"{own} of {n}")
        med = vergleich63.zaehlen(*ohne, m, "pivot-doppelt")[3]
        t.append(f"| {m} | {eigen} | {anteil} | " + " | ".join(zellen) + f" | {med} |")
    print("\n".join(t))
    if len(argv) == 2:
        missing = [line for line in t if line not in Path(argv[1]).read_text()]
        if missing:
            print(f"draft: {len(missing)} lines not there as printed, first: {missing[0]}", file=sys.stderr)
            return 1
        print("draft: the table stands there as printed")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
