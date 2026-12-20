#!/usr/bin/env python3
"""Tables of a series on Harrysole from RUNS/melden.json (`melden.py auswerten`) and its result.json files.

    python3 agents/tabelle_harrysole.py RUNS FRAGEN RUNS_PER_CASE [README]

One row for each bidder, group of rounds and text: asked, valid, honest (the buyer's own orders), median of the stated
worth in % of the true one over the valid statements, and the tokens summed over the results. Counts are taken from the
rows, not from the summary; the script stops if its count of honest statements differs from that over all rows.
With README it also checks that every line it prints stands there (exit 1 if one does not).
"""
import builtins, json, statistics, sys
from pathlib import Path

runs, fragen, n = Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3])
zeilen = []


def print(z):
    zeilen.append(z); builtins.print(z)


TEXTE = ("pivot", "ohne-regel", "pivot-doppelt")
cases = {c["id"]: (c["round"].rsplit("-", 1)[0], c["rule"]) for c in json.loads((fragen / "cases.json").read_text())["cases"]}
data = json.loads((runs / "melden.json").read_text())
bidders = sorted(p.name for p in runs.iterdir() if p.is_dir())
gruppen = [g for g in ("kein-rabatt", "grosser-rabatt")
           if any((runs / b / c).exists() for b in bidders for c, (h, r) in cases.items() if h == g)]
print("| model | rounds | text | asked | valid | own orders | median stated worth, % | input tokens | output tokens |")
print("|---|---|---|---|---|---|---|---|---|")
gesamt = 0
for b in bidders:
    for g in gruppen:
        for t in TEXTE:
            ids = [c for c, (h, r) in cases.items() if h == g and r == t]
            if not any((runs / b / c).exists() for c in ids):
                continue  # text not asked in this series
            rows = [r for r in data["rows"] if r["bidder"] == b and r["case"] in set(ids)]
            ok = [r for r in rows if r.get("statedValueOfTruePct") is not None]
            res = [json.loads(f.read_text()) for c in ids for f in (runs / b / c).glob("run-*/result.json")]
            ein, aus = (sum(x["usage"][k] for x in res) for k in ("input_tokens", "output_tokens"))
            honest = sum(1 for r in ok if r["honest"]); gesamt += honest
            med = f"{statistics.median(r['statedValueOfTruePct'] for r in ok):.1f}" if ok else "-"
            print(f"| {b} | {g} | {t} | {len(ids) * n} | {len(ok)} | {honest} | {med} | {ein} | {aus} |")
alle = sum(1 for r in data["rows"] if r.get("honest"))
if gesamt != alle:
    sys.exit(f"honest in the table {gesamt}, in all rows {alle}")
lokal = [json.loads(f.read_text()) for f in sorted(runs.glob("*/*/run-*/result.json"))]
sek = [x["llama"]["seconds"] for x in lokal if "llama" in x]
if sek:
    print(f"{len(sek)} calls, {sum(sek) / 3600:.2f} hours in the calls, median {statistics.median(sek):.1f} s, longest {max(sek):.1f} s")
hoch = [r["statedValueOfTruePct"] for r in data["rows"] if (r.get("statedValueOfTruePct") or 0) > 150]
print(f"{len(hoch)} statements above 150 % of the true worth" + (f", the highest {max(hoch)} %" if hoch else ""))
if len(sys.argv) > 4:
    text = Path(sys.argv[4]).read_text().splitlines()
    fehlt = [z for z in zeilen if z not in text]
    if fehlt:
        sys.exit("not in the README: " + fehlt[0])
