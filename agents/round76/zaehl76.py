#!/usr/bin/env python3
"""Trial 76, a second way: true answers read from the raw answers without melden.py, and the surplus less the informed queue from the rows
`joint` without intervalle.py, each against the tables that auswertung76.py printed.

    python3 agents/round76/zaehl76.py SERIE FRAGEN README      exit 1 if a cell differs
"""
import gzip
import json
import re
import sys
from collections import defaultdict
from fractions import Fraction
from pathlib import Path

A = Path(__file__).resolve().parent.parent
ARMS = ("wie", "ohne", "angewiesen")
serie, fragen, readme = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]).read_text()
readme = readme[readme.index("## Trial 76, the series"):]
d = json.loads((fragen / "wie/cases.json").read_text())
rounds, cases = {r["id"]: r for r in d["rounds"]}, {c["id"]: c for c in d["cases"]}
number = lambda x: int(x) if isinstance(x, str) and re.fullmatch(r"\d+", x) else x


def read(own, text):
    """(valid, true) of one answer."""
    try:
        given = json.loads(text[text.index("{"):text.rindex("}") + 1])["orders"]
        assert [x["id"] for x in given] == [o["id"] for o in own]
    except (ValueError, KeyError, TypeError, AssertionError):
        return False, False
    valid = true = True
    for o, x in zip(own, given):
        want = [("value", o["value"], 1)] + ([("waiting", o["waiting"]["amount"], 0)] if "waiting" in o else [])
        want += [("lateCost", o["deadline"]["lateCost"], 0)] if "deadline" in o else []
        for key, right, least in want:
            y = number(x.get(key))
            valid &= type(y) is int and y >= least
            true &= y == right
    return valid, valid and true


table = lambda head: {r.split(" | ")[0].strip("| "): [c.strip(" |") for c in r.split(" | ")[1:]] for r in readme[readme.index(head):].split("\n\n")[0].splitlines()[2:]}
one, two = table("| model | true statements: main trial"), table("| model | surplus less informed queue")
v = {f"{r['config']}-{r['round']}": r for r in json.loads((A / "round40/vergleich.json").read_text())["rounds"]}
joint = {a: json.loads(gzip.open(A / f"round76/serie-{a}.json.gz").read())["joint"] for a in ARMS}
bad = 0
for m in one:
    for i, a in enumerate(ARMS):
        n = [read(rounds[cases[f.parent.parent.name]["round"]]["orders"][cases[f.parent.parent.name]["buyer"]]["orders"], json.loads(f.read_text())["result"])
             for f in (serie / a / m).glob("*/run-*/result.json")]
        valid, true = sum(x for x, _ in n), sum(y for _, y in n)
        s = defaultdict(list)
        for j in joint[a]:
            if j["bidder"] == m and j.get("surplus") is not None and not j.get("invalid"):
                s[f"{j['config']}-{j['round']}" if "config" in j else j["round"]].append(j["surplus"])
        less = 100 * (sum(Fraction(sum(x), len(x)) for x in s.values()) - sum(Fraction(v[k]["queue"]["mean"]) for k in s)) / sum(v[k]["exchange"] for k in s)
        cell, there = f"{true} of {valid} ({100 * true / valid:.1f} %)", two[m][i].split(" (")[0]
        for x, y in ((cell, one[m][i + 1]), (f"{float(less):+.2f}", there)):
            if x != y:
                bad += 1
                print("differs:", m, a, x, "in the README:", y)
print(f"{len(one) * len(ARMS)} cells of true statements and as many differences to the informed queue, {bad} differ")
sys.exit(bad > 0)
