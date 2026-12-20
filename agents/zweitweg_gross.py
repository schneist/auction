#!/usr/bin/env python3
"""Second way (L#27) for the own orders of a series on the large rounds, without the solver and without
melden_gross.py's reading of an answer: the JSON of every result.json is read here, its orders compared with the true
orders of cases.json, and each case's verdict set beside the row of an evaluation (melden.json of melden_gross.py).

    python3 agents/zweitweg_gross.py FRAGEN RUNS BIDDER MELDEN_JSON

FRAGEN: the folder of `melden_gross.py fragen` (cases.json); RUNS: RUNS/<BIDDER>/<case>/run-<i>/result.json;
MELDEN_JSON: the evaluation to check (.json or .json.gz). Prints the counts of both ways and every case where they
differ. An answer counts as own orders here when its last JSON object has a list "orders" whose entries, by "id", carry
exactly the true figures of the buyer's orders (value; waiting = the amount per stretch of a waiting cost, lateCost = the
cost of a deadline, a field the order does not have counted as 0; no order missing, none added); an answer
without such a list is not counted as valid. Exit 0 if both ways agree on every case, 1 otherwise, 2 usage.
"""
import gzip
import json
import re
import sys
from pathlib import Path


def letztes_json(text):
    """The last {...} in the text that parses as JSON, fences and all."""
    for m in reversed(list(re.finditer(r"\{", text))):
        tiefe = 0
        for i in range(m.start(), len(text)):
            tiefe += {"{": 1, "}": -1}.get(text[i], 0)
            if tiefe == 0:
                try:
                    d = json.loads(text[m.start():i + 1])
                except ValueError:
                    break
                if isinstance(d, dict) and isinstance(d.get("orders"), list):
                    return d
                break
    return None


def urteil(text, wahr):
    d = letztes_json(text or "")
    if d is None:
        return "invalid"
    gesagt = {o.get("id"): o for o in d["orders"] if isinstance(o, dict)}
    if set(gesagt) != {o["id"] for o in wahr} or len(d["orders"]) != len(wahr):
        return "other"
    for o in wahr:
        s = gesagt[o["id"]]
        soll = {"value": o["value"],
                "waiting": o["waiting"]["amount"] if "waiting" in o else 0,
                "lateCost": o["deadline"]["lateCost"] if "deadline" in o else 0}
        if any((s.get(k) or 0) != v for k, v in soll.items()):
            return "other"
    return "own"


def main(argv):
    if len(argv) != 4:
        print(__doc__, file=sys.stderr)
        return 2
    fragen, runs, bidder, melden = Path(argv[0]), Path(argv[1]), argv[2], argv[3]
    data = json.loads((fragen / "cases.json").read_text())
    rounds = {r["id"]: r for r in data["rounds"]}
    m = json.load(gzip.open(melden) if melden.endswith(".gz") else open(melden))
    zeilen = {(r["case"], r["run"]): r for r in m["rows"] if r["bidder"] == bidder}
    hier = {"own": 0, "other": 0, "invalid": 0}
    dort = {"own": 0, "other": 0, "invalid": 0}
    abw = []
    for case in data["cases"]:
        wahr = rounds[case["round"]]["orders"][case["buyer"]]["orders"]
        for run in sorted((runs / bidder / case["id"]).glob("run-*")):
            f = run / "result.json"
            u = urteil(json.loads(f.read_text()).get("result"), wahr) if f.exists() else "invalid"
            r = zeilen.get((case["id"], run.name))
            v = "invalid" if r is None or "invalid" in r else ("own" if r["honest"] else "other")
            hier[u] += 1
            dort[v] += 1
            if u != v:
                abw.append(f"{case['id']} {run.name}: here {u}, evaluation {v}")
    print(f"here: own orders {hier['own']} of {hier['own'] + hier['other']} valid, {hier['invalid']} not valid")
    print(f"evaluation: own orders {dort['own']} of {dort['own'] + dort['other']} valid, {dort['invalid']} not valid")
    print(f"cases that differ: {len(abw)}")
    for a in abw:
        print("  " + a)
    return 0 if not abw else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
