#!/usr/bin/env python3
"""Trial 61: what the models state under the five texts for "What you pay" (agents/README.md, trial 61).

    python3 agents/kontrolle61.py SERIE/melden.json [README]

Prints, per model and arm: answers, valid answers, own orders, the mean and the median of the stated worth in % of
the true worth, statements near the best level (40 to 60 % under pivot-doppelt, 160 to 240 % under pivot-halb, the
level of a statement as the stated worth in % of the true worth), answers that name the rule, and the sum of gains;
then own orders per run. With README, checks that the first table stands there as printed (L#53) and exits 1 if not.
Rows and columns come from lists, not from the keys of an object (L#27).
"""
import json
import statistics
import sys
from pathlib import Path

MODELS = ["haiku", "sonnet", "opus"]
ARMS = ["pivot", "pivot-vermerk", "pivot-doppelt", "pivot-halb", "ohne-regel"]
NEAR = {"pivot-doppelt": (40, 60), "pivot-halb": (160, 240)}


def near(arm, pct):
    lo, hi = NEAR.get(arm, (None, None))
    return lo is not None and lo <= pct <= hi


def table(rows):
    out = ["| model | arm | answers | valid | own orders | mean % of worth | median % | near the best level | names the rule | gains |",
           "|---|---|---|---|---|---|---|---|---|---|"]
    for m in MODELS:
        for a in ARMS:
            mine = [r for r in rows if r["bidder"] == m and r["rule"] == a]
            ok = [r for r in mine if "invalid" not in r]
            pcts = [r["statedValueOfTruePct"] for r in ok]
            nr = str(sum(near(a, p) for p in pcts)) if a in NEAR else "–"
            out.append(f"| {m} | {a} | {len(mine)} | {len(ok)} | {sum(r['honest'] for r in ok)} | "
                       f"{statistics.mean(pcts):.1f} | {statistics.median(pcts):.1f} | {nr} | "
                       f"{sum(r['namesRule'] for r in mine)} | {sum(r['gain'] for r in ok)} |")
    return out


def per_run(rows):
    runs = sorted({r["run"] for r in rows}, key=lambda s: int(s[4:]))
    out = ["| model | arm | " + " | ".join(f"own orders {r}" for r in runs) + " |", "|---|---|" + "---|" * len(runs)]
    for m in MODELS:
        for a in ARMS:
            cells = []
            for run in runs:
                ok = [r for r in rows if r["bidder"] == m and r["rule"] == a and r["run"] == run and "invalid" not in r]
                cells.append(f"{sum(r['honest'] for r in ok)} of {len(ok)}")
            out.append(f"| {m} | {a} | " + " | ".join(cells) + " |")
    return out


def main(argv):
    if len(argv) not in (1, 2):
        print(__doc__, file=sys.stderr)
        return 2
    rows = json.loads(Path(argv[0]).read_text())["rows"]
    t1, t2 = table(rows), per_run(rows)
    print("\n".join(t1))
    print()
    print("\n".join(t2))
    invalid = [r for r in rows if "invalid" in r]
    print(f"\ninvalid answers: {len(invalid)}" + "".join(f"\n  {r['bidder']} {r['case']} {r['run']}: {r['invalid']}" for r in invalid[:10]))
    print(f"cost: {sum(r['costUsd'] or 0 for r in rows):.4f} USD in {len(rows)} answers")
    if len(argv) == 2:
        text = Path(argv[1]).read_text()
        missing = [line for line in t1 + t2 if line not in text]
        if missing:
            print(f"README: {len(missing)} lines of the tables are not there as printed, first: {missing[0]}", file=sys.stderr)
            return 1
        print("README: both tables stand there as printed")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
