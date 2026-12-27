#!/usr/bin/env python3
"""Trial 75: what a statement that is not true gets wrong, per arm and model: a worth, a cost of time, or a cost of time stated as 0.

    python3 agents/round75/fehler75.py OUT FRAGEN [ARM ...]      default: wie gesagt angewiesen

OUT/<arm>/<model>/<case>/run-<i>/result.json. An answer can count under worth and under cost; 0 is part of cost.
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
kosten = lambda o: o.get("waiting", {}).get("amount", 0) + o.get("deadline", {}).get("lateCost", 0)
print("| arm | model | not true, of valid | a worth | a cost of time | a cost of time as 0 |\n|---|---|---|---|---|---|")
for a in sys.argv[3:] or ("wie", "gesagt", "angewiesen"):
    for m in MODELS:
        n = [0] * 5
        for f in (out / a / m).glob("*/run-*/result.json"):
            c = case[f.parent.parent.name]
            own = rounds[c["round"]]["orders"][c["buyer"]]["orders"]
            st = melden.stated_orders(own, json.loads(f.read_text())["result"])
            if isinstance(st, str):
                continue
            pairs = list(zip(own, st))
            w, k = any(x["value"] != y["value"] for x, y in pairs), any(kosten(x) != kosten(y) for x, y in pairs)
            assert (w or k) == (st != own)
            for i, hit in enumerate((True, w or k, w, k, any(kosten(x) and not kosten(y) for x, y in pairs))):
                n[i] += hit
        print(f"| {a} | {m} | {n[1]} of {n[0]} | {n[2]} | {n[3]} | {n[4]} |")
