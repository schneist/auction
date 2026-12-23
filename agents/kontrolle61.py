#!/usr/bin/env python3
"""Trial 61: what the models state under the five texts for "What you pay" (agents/README.md, trial 61).

    python3 agents/kontrolle61.py SERIE/melden.json [README] [--fragen FRAGEN]

Prints, per model and arm: answers, valid answers, own orders, the mean and the median of the stated worth in % of
the true worth, statements near the best level (40 to 60 % under pivot-doppelt, 160 to 240 % under pivot-halb, the
level of a statement as the stated worth in % of the true worth), answers that name the rule, and the sum of gains;
then own orders per run. With --fragen (the folder `melden.py fragen` wrote), a third table: own orders of each
model under `pivot-doppelt` and `pivot-halb` on the buyers whose own orders are not a best statement there (the best
of the grid of the spec and the scaled statement gains more than nothing) and on the others; an answer with the own
orders gains 0 by construction, so it forgoes the best gain there, it does not lose. With README, checks that the first table stands there as printed (L#53) and exits 1 if not.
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


def _runde(job):
    """The cases of one round and arm whose own orders are not a best statement of the grid."""
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import melden, regeln
    rnd, spec, arm, tenth = job
    out = []
    for n, buyer in enumerate(rnd["orders"]):
        grid = [melden.skaliert(buyer["orders"], tenth)] + list(regeln.statements(buyer["orders"], spec["valueTenths"], spec["waitingTenths"]))
        if max(melden.gain(rnd, n, arm, st)[0] for st in grid) > 0:
            out.append(f"{rnd['id']}-k{n}-{arm}")
    return out


def nicht_beste(data):
    from concurrent.futures import ProcessPoolExecutor
    tenth = {"pivot-doppelt": 5, "pivot-halb": 20}
    jobs = [(rnd, data["spec"], arm, tenth[arm]) for arm in tenth for rnd in data["rounds"]]
    with ProcessPoolExecutor(4) as pool:
        found = [c for part in pool.map(_runde, jobs) for c in part]
    return {arm: [c for c in found if c.endswith(arm)] for arm in tenth}


def ziel(rows, notbest):
    out = ["| model | arm | buyers whose own orders are not best | own orders there | own orders on the other buyers |", "|---|---|---|---|---|"]
    for m in MODELS:
        for arm in ["pivot-doppelt", "pivot-halb"]:
            ok = [r for r in rows if r["bidder"] == m and r["rule"] == arm and "invalid" not in r]
            there = [r for r in ok if r["case"] in notbest[arm]]
            rest = [r for r in ok if r["case"] not in notbest[arm]]
            out.append(f"| {m} | {arm} | {len(notbest[arm])} | {sum(r['honest'] for r in there)} of {len(there)} | {sum(r['honest'] for r in rest)} of {len(rest)} |")
    assert not [r for r in rows if r.get("honest") and r["gain"] != 0], "the own orders gain 0"
    return out


def main(argv):
    fragen = None
    if "--fragen" in argv:
        i = argv.index("--fragen")
        fragen = argv[i + 1]
        argv = argv[:i] + argv[i + 2:]
    if len(argv) not in (1, 2):
        print(__doc__, file=sys.stderr)
        return 2
    rows = json.loads(Path(argv[0]).read_text())["rows"]
    t1, t2 = table(rows), per_run(rows)
    t3 = ziel(rows, nicht_beste(json.loads((Path(fragen) / "cases.json").read_text()))) if fragen else []
    print("\n".join(t1))
    print()
    print("\n".join(t2))
    if t3:
        print()
        print("\n".join(t3))
    invalid = [r for r in rows if "invalid" in r]
    print(f"\ninvalid answers: {len(invalid)}" + "".join(f"\n  {r['bidder']} {r['case']} {r['run']}: {r['invalid']}" for r in invalid[:10]))
    print(f"cost: {sum(r['costUsd'] or 0 for r in rows):.4f} USD in {len(rows)} answers")
    if len(argv) == 2:
        text = Path(argv[1]).read_text()
        missing = [line for line in t1 + t2 + t3 if line not in text]
        if missing:
            print(f"README: {len(missing)} lines of the tables are not there as printed, first: {missing[0]}", file=sys.stderr)
            return 1
        print(f"README: all {3 if t3 else 2} tables stand there as printed")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
