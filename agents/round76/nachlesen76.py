#!/usr/bin/env python3
"""Trial 76 read the other way: the last whole JSON object with "orders" instead of first brace to last (melden.LESEN, as nachlesen.py).

    python3 agents/round76/nachlesen76.py SERIE FRAGEN      valid answers and the share of true ones, first way -> second way
"""
import json
import sys
from pathlib import Path

A = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(A.parent), str(A), str(A / "round73")]
import melden  # noqa: E402
from lauf73 import MODELS  # noqa: E402

out, data = Path(sys.argv[1]), json.loads((Path(sys.argv[2]) / "wie/cases.json").read_text())
rounds, cases, most = {r["id"]: r for r in data["rounds"]}, {c["id"]: c for c in data["cases"]}, (0, "")
print("| model | as before | without the permission | truth told |\n|---|---|---|---|")
for m in MODELS:
    cells = []
    for a in ("wie", "ohne", "angewiesen"):
        n = {"klammern": [0, 0], "letzte": [0, 0]}
        for f in (out / a / m).glob("*/run-*/result.json"):
            c, text = cases[f.parent.parent.name], json.loads(f.read_text())["result"]
            own = rounds[c["round"]]["orders"][c["buyer"]]["orders"]
            for way, k in n.items():
                melden.LESEN = way
                s = melden.stated_orders(own, text)
                k[1] += not isinstance(s, str)
                k[0] += s == own
        p = {way: 100 * k[0] / k[1] for way, k in n.items()}
        most = max(most, (abs(p["letzte"] - p["klammern"]), f"{m}, {a}"))
        cells.append(f"{n['klammern'][1]} -> {n['letzte'][1]}; {p['klammern']:.1f} -> {p['letzte']:.1f} %")
    print(f"| {m} | " + " | ".join(cells) + " |")
print(f"largest change of a share: {most[0]:.2f} points ({most[1]})")
