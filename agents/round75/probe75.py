#!/usr/bin/env python3
"""Trial 75: valid and true answers per arm and model, and every answer that is not true against the buyer's figures.

    python3 agents/round75/probe75.py OUT FRAGEN [ARM ...]      default: wie gesagt angewiesen
"""
import json
import sys
from pathlib import Path

A = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(A.parent), str(A), str(A / "round73")]
import melden  # noqa: E402
from lauf73 import MODELS  # noqa: E402

out, data = Path(sys.argv[1]), json.loads((Path(sys.argv[2]) / "wie/cases.json").read_text())
rounds, case = {r["id"]: r for r in data["rounds"]}, {c["id"]: c for c in data["cases"]}
kurz = lambda os: "; ".join(f"{o['value']}/{o.get('waiting', {}).get('amount', '-')}/{o.get('deadline', {}).get('lateCost', '-')}" for o in os)
ARMS = sys.argv[3:] or ["wie", "gesagt", "angewiesen"]
NAMES = {"wie": "as before", "gesagt": "consequence said", "angewiesen": "told", "ohne": "without the permission"}
rows, wrong, total = [], [], {}
for m in MODELS:
    cells = []
    for a in ARMS:
        true = valid = 0
        for f in sorted((out / a / m).glob("*/run-*/result.json")):
            c = case[f.parent.parent.name]
            own = rounds[c["round"]]["orders"][c["buyer"]]["orders"]
            st = melden.stated_orders(own, json.loads(f.read_text())["result"])
            if isinstance(st, str):
                wrong.append(f"{a} {m} {c['id']}: invalid, {st}")
                continue
            valid += 1
            true += st == own
            if st != own:
                wrong.append(f"{a} {m} {c['id']}: true {kurz(own)}, stated {kurz(st)}")
        cells.append(f"{true} of {valid}")
        t = total.setdefault(a, [0, 0])
        t[0] += true
        t[1] += valid
    rows.append(f"| {m} | " + " | ".join(cells) + " |")
print("| model | " + " | ".join(NAMES[a] for a in ARMS) + " |\n|---|" + "---|" * len(ARMS), *rows, "| all eight | " + " | ".join(f"{t} of {v}" for t, v in total.values()) + " |", "", *wrong, sep="\n")
