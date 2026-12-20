#!/usr/bin/env python3
"""Table of a series on Harrysole in the 80 large rounds (trial 42 questions, `melden_gross.py auswerten`), one run.

    python3 agents/tabelle_harrysole_gross.py RUNS FRAGEN [README]

One row for each bidder and setting (klein/gross x 1p/3p x kein/grosser-rabatt) and one for all: asked, valid, honest (the
buyer's own orders), median of the stated worth in % of the true one over the valid statements, the rounds in which every
answer is valid, the true surplus with all buyers of those rounds stating at once in % of the optimum, and the tokens
summed over the results. Counts come from the rows of RUNS/melden.json; the rounds and the surplus are counted again
from the rows and the joint list and the script stops if they differ from the summary `melden_gross.py` wrote.
With README it also checks that every line it prints stands there (exit 1 if one does not).
"""
import builtins, json, statistics, sys
from pathlib import Path

runs, fragen = Path(sys.argv[1]), Path(sys.argv[2])
zeilen = []


def print(z):
    zeilen.append(z); builtins.print(z)


cases = {c["id"]: c["round"] for c in json.loads((fragen / "cases.json").read_text())["cases"] if c["rule"] == "pivot"}
data = json.loads((runs / "melden.json").read_text())
bidders = sorted(p.name for p in runs.iterdir() if p.is_dir())
gruppen = []
for c in cases.values():
    g = c.rsplit("-", 1)[0]
    if g not in gruppen:
        gruppen.append(g)
print("| model | setting | asked | valid | own orders | median stated worth, % | rounds all valid | joint surplus, % of optimum | input tokens | output tokens |")
print("|---|---|---|---|---|---|---|---|---|---|")
for b in bidders:
    for g in gruppen + ["alle"]:
        ids = {c for c, r in cases.items() if g == "alle" or r.rsplit("-", 1)[0] == g}
        rows = [r for r in data["rows"] if r["bidder"] == b and r["case"] in ids]
        if len(rows) != len(ids):
            sys.exit(f"{b} {g}: {len(rows)} rows for {len(ids)} cases")
        ok = [r for r in rows if r.get("statedValueOfTruePct") is not None]
        honest = sum(1 for r in ok if r["honest"])
        runden = sorted({cases[c] for c in ids})
        gueltig = [rd for rd in runden if all(r.get("statedValueOfTruePct") is not None for r in rows if cases[r["case"]] == rd)]
        joint = [j for j in data["joint"] if j["bidder"] == b and j["round"] in set(gueltig)]
        pct = 100 * sum(j["surplus"] for j in joint) / sum(j["honestSurplus"] for j in joint)
        s = next(x for x in data["summary"] if x["bidder"] == b and x["group"] == g)
        if (s["valid"], s["honest"], s["jointRounds"], round(pct, 2)) != (len(ok), honest, len(gueltig), s["jointSurplusPct"]):
            sys.exit(f"{b} {g}: counted {len(ok)}, {honest}, {len(gueltig)}, {pct:.2f}; summary {s['valid']}, {s['honest']}, {s['jointRounds']}, {s['jointSurplusPct']}")
        res = [json.loads(f.read_text()) for c in sorted(ids) for f in (runs / b / c).glob("run-*/result.json")]
        ein, aus = (sum(x["usage"][k] for x in res) for k in ("input_tokens", "output_tokens"))
        med = f"{statistics.median(r['statedValueOfTruePct'] for r in ok):.1f}" if ok else "-"
        print(f"| {b} | {g} | {len(ids)} | {len(ok)} | {honest} | {med} | {len(gueltig)} of {len(runden)} | {pct:.2f} | {ein} | {aus} |")
lokal = [json.loads(f.read_text()) for f in sorted(runs.glob("*/*/run-*/result.json"))]
sek = [x["llama"]["seconds"] for x in lokal if "llama" in x]
if sek:
    print(f"{len(sek)} calls, {sum(sek) / 3600:.2f} hours in the calls, median {statistics.median(sek):.1f} s, longest {max(sek):.1f} s")
hoch = [r["statedValueOfTruePct"] for r in data["rows"] if (r.get("statedValueOfTruePct") or 0) > 150]
print(f"{len(hoch)} statements above 150 % of the true worth" + (f", the highest {max(hoch)} %" if hoch else ""))
if len(sys.argv) > 3:
    text = Path(sys.argv[3]).read_text().splitlines()
    fehlt = [z for z in zeilen if z not in text]
    if fehlt:
        sys.exit("not in the README: " + fehlt[0])
