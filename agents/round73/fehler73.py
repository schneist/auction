#!/usr/bin/env python3
"""Trial 73: which figures are wrong in the valid answers, and what the errors cost the buyer's own agent. No model calls.

    python3 agents/round73/fehler73.py RAW      RAW: v73/ of v73.tgz (branch rohdaten), with fragen/ and serie/

Per arm and model: the wrong figures of all figures of that kind (worth, cost of waiting, cost of being late), of these the ones that
are the first part alone; answers whose errors cost their own buyer something with the others truthful (`gain` of
melden_gross.py), and the most. Second way (L#27): the answers are read here again without melden.stated_orders (the last whole JSON
object, figures compared by id) and have to give the same verdict wherever the evaluation counts them as valid, apart from a cost of being late or of waiting
stated for an order that has none, which the evaluation leaves out (counted here). Also: D against arm D of trial 67 (small rounds).
"""
import gzip
import json
import sys
from pathlib import Path

A = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(A.parent), str(A), str(A / "round73")]
import lauf73  # noqa: E402
import vergleich67 as v67  # noqa: E402
import zweitweg_gross as zw  # noqa: E402

FIELDS = {"value": lambda o: o["value"], "waiting": lambda o: o["waiting"]["amount"] if "waiting" in o else None,
          "lateCost": lambda o: o["deadline"]["lateCost"] if "deadline" in o else None}


def main(argv):
    if len(argv) != 1:
        print(__doc__, file=sys.stderr)
        return 2
    raw = Path(argv[0])
    rounds = {r["id"]: r for r in json.loads((raw / "fragen/melden/cases.json").read_text())["rounds"]}
    print("| arm | model | worth wrong (first part alone) | waiting wrong (first part alone) | being late wrong (first part alone) | errors that cost the own buyer, answers (most) | not valid | a cost of time added to an order without it |\n|---|---|---|---|---|---|---|---|")
    honest, sums = {}, {}
    for arm in lauf73.ARMS:
        data = json.loads(gzip.open(A / f"round73/serie-{arm}.json.gz").read())
        for m in lauf73.MODELS:
            n, wrong, first = ({f: 0 for f in FIELDS} for _ in range(3))
            added, rows = 0, [r for r in data["rows"] if r["bidder"] == m]
            ok = [r for r in rows if "invalid" not in r]
            for r in ok:
                k = int(r["case"][:-len("-pivot")].rsplit("-k", 1)[1])
                rnd = rounds[r["round"]]
                given = {g["id"]: g for g in zw.letztes_json(json.loads((raw / "serie" / arm / m / r["case"] / r["run"] / "result.json").read_text())["result"])["orders"]}
                bad = extra = False
                for o in rnd["orders"][k]["orders"]:
                    for f, true in FIELDS.items():
                        t, g = true(o), given[o["id"]].get(f) or 0
                        g = int(g) if isinstance(g, int) or isinstance(g, str) and g.isdigit() else -1   # -1: not a whole number
                        if t is None:
                            extra |= g != 0
                            continue
                        n[f] += 1
                        if g != t:
                            bad, wrong[f] = True, wrong[f] + 1
                            first[f] += g == rnd["lage"][f"{k}/{o['id']}"][f][0]
                assert bad != r["honest"], ("two readings differ", arm, m, r["case"], r["run"])
                added += extra
            assert all(r["gain"] <= 0 and not (r["honest"] and r["gain"]) for r in ok), "Proposition 1"
            for f in FIELDS:
                w, a = sums.get((arm, f), (0, 0))
                sums[arm, f] = (w + wrong[f], a + n[f])
            cost = [-r["gain"] for r in ok if r["gain"] < 0]
            honest[arm, m] = 100 * sum(r["honest"] for r in ok) / len(ok)
            print(f"| {arm} | {m} | " + " | ".join(f"{wrong[f]} of {n[f]} ({first[f]})" for f in FIELDS) + f" | {len(cost)} ({max(cost, default=0)}) | {len(rows) - len(ok)} | {added} |")
    print("\nwrong figures over the eight, worth, waiting, being late: " + "; ".join(f"{arm} " + ", ".join("{} of {}".format(*sums[arm, f]) for f in FIELDS) for arm in lauf73.ARMS))
    small = v67.lesen("round67/serie-D.json.gz")
    print("\ntrue statements in D, large rounds less small rounds (trial 67), points; D' less D, points:")
    for m in lauf73.MODELS:
        z = [r for r in v67.zeilen(small, "pivot", m) if "invalid" not in r]
        s = 100 * sum(r["honest"] for r in z) / len(z)
        print(f"{m}: {honest['rechnen', m]:.1f} against {s:.1f}: {honest['rechnen', m] - s:+.1f}; D' less D {honest['gemeldet', m] - honest['rechnen', m]:+.1f}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
