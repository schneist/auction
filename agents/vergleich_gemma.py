#!/usr/bin/env python3
"""The same model in two ways (ase knowledge/o71/entwurf-paper1.md, Section 6.4): gemma3-27b on the 30 small rounds
of trial 62 under the pivot rule, three runs, called through the cloud API (round62/serie-small.json.gz) and locally
on Harrysole (llama.cpp, quantised Q4_K_M, temperature 1.0, top_p 0.95, top_k 64; round62/llama/gemma3-27b-melden.json.gz,
from the branch harrysole-llama-o71-20261218 at 56fc09f).

    python3 agents/vergleich_gemma.py           prints the table and the interval
    python3 agents/vergleich_gemma.py --readme  also checks that the table stands so in agents/README.md (L#53)

Own orders: answers that state exactly the buyer's own orders, over the valid answers; by group of rounds and in all.
All at once: the true surplus when every buyer of a round states at once, as a share of the optimum, over the
round-runs in which every answer is valid (as in Table 8 of the article). The difference of the two shares of own
orders with a 95 % interval from 2000 draws of the 74 buyers with replacement (each buyer with its three runs in both
ways; one generator, seeded with "gemma-diff").

Second ways (asserted): the counts per run of the local series equal the report of the Harrysole session (30, 27 and
29 of 74); the count through the API equals Table 8 of tabellen_artikel.py (56 of 222); the share all at once through
the API equals the point of Figure 3 (abbildung1_neu.py, 67.78).
"""
import gzip
import json
import random
import sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
DRAWS = 2000


def lies(p):
    return json.load(gzip.open(HERE / p))


def kaeufer(row):
    return row["case"].rsplit("-pivot", 1)[0]


def wege():
    api = lies("round62/serie-small.json.gz")
    api = {"rows": [r for r in api["rows"] if r["bidder"] == "gemma3-27b" and r["rule"] == "pivot"],
           "joint": [j for j in api["joint"] if j["bidder"] == "gemma3-27b" and j["rule"] == "pivot"]}
    lokal = lies("round62/llama/gemma3-27b-melden.json.gz")
    return [("locally (llama.cpp, Q4_K_M)", lokal), ("cloud API", api)]


def ehrlich(d):
    out = defaultdict(list)
    for r in d["rows"]:
        if "invalid" not in r:
            out[kaeufer(r)].append(r["honest"])
    return out


def anteil(by, sel):
    return 100 * sum(sum(by[k]) for k in sel) / sum(len(by[k]) for k in sel)


def tabelle():
    zeilen = ["| gemma3-27b, pivot rule | own orders, no discount | own orders, large discount | own orders, all | "
              "all at once, % of optimum |", "|---|---|---|---|---|"]
    werte = {}
    for name, d in wege():
        by = ehrlich(d)
        n = sum(len(v) for v in by.values())
        h = sum(sum(v) for v in by.values())
        g = {grp: (sum(sum(by[k]) for k in by if k.startswith(grp)), sum(len(by[k]) for k in by if k.startswith(grp)))
             for grp in ("kein-rabatt", "grosser-rabatt")}
        o = sum(j["honestSurplus"] for j in d["joint"])
        s = 100 * sum(j["surplus"] for j in d["joint"]) / o
        werte[name] = (by, h, n, s, len(d["joint"]), d)
        zeilen.append(f"| {name} | {g['kein-rabatt'][0]} of {g['kein-rabatt'][1]} | {g['grosser-rabatt'][0]} of "
                      f"{g['grosser-rabatt'][1]} | {h} of {n} ({100 * h / n:.2f} %) | {s:.2f} ({len(d['joint'])} round-runs) |")
    return zeilen, werte


def main(argv):
    zeilen, werte = tabelle()
    (lname, (lby, lh, ln, ls, _, ld)), (aname, (aby, ah, an, as_, _, _)) = werte.items()
    # second ways
    je_lauf = [sum(r["honest"] for r in ld["rows"] if r["run"] == f"run-{i}" and "invalid" not in r) for i in (1, 2, 3)]
    assert je_lauf == [30, 27, 29], ("probe: the report of Harrysole", je_lauf)
    assert (ah, an) == (56, 222), ("probe: Table 8", ah, an)
    assert f"{as_:.2f}" == "67.78", ("probe: Figure 3", as_)
    ks = sorted(lby)
    assert ks == sorted(aby) and len(ks) == 74, len(ks)
    diff = anteil(lby, ks) - anteil(aby, ks)
    rng = random.Random("gemma-diff")
    d = []
    for _ in range(DRAWS):
        sel = [rng.choice(ks) for _ in ks]
        d.append(anteil(lby, sel) - anteil(aby, sel))
    d.sort()
    lo, hi = d[int(0.025 * DRAWS) - 1], d[int(0.975 * DRAWS) - 1]
    zeilen.append("")
    zeilen.append(f"difference of own orders, locally less cloud API: {diff:.2f} points, 95 % interval {lo:.2f} to "
                  f"{hi:.2f} ({DRAWS} draws of the 74 buyers)")
    text = "\n".join(zeilen)
    print(text)
    if "--readme" in argv:
        readme = (HERE / "README.md").read_text()
        assert text in readme, "the table is not so in agents/README.md"
        print("README: table found")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
