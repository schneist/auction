#!/usr/bin/env python3
"""Appendix D of the article: calls, cost and duration of every series with model calls.

    python3 agents/anhang_d.py OUT.md

Calls and cost are summed from the result files of the series (one row a call, `costUsd` as the command-line tool
reported it, at list price). Durations are not in the result files: PARTS holds, for every series, how many runs
of `melden.sh` or `planer.sh` went side by side and the shortest and longest of them in seconds, as the README of
the trial states them (taken there from the files `<name>.dauer` of ase `tools/lauf.sh`); None where none was kept.
The second run of trial 52 cost less than the first because more of the question was read from the provider's cache
(the same text had been sent minutes before); the answers are new ones. The same holds for runs 2 and 3 of trial 53.
Trial 54 was stopped once by the account's usage limit; the questions asked before the stop were written to the
cache again in run 2, which is why it cost more than trial 53 on the same rounds. Trial 55 asked one model only.
Run 3 of trial 60 waited 4.5 hours for room in the account's usage window and cost as much as run 1 (31.47 and
31.43 USD; run 2, minutes after run 1, 20.03).

A second table has the series that ran whole sessions of the models' own loop (trials 20, 31, 56, 57 and 58): sessions
and cost by the tool's count, from the `sum` of their evaluations, checked against the README the same way.

Check before anything is written: calls and cost of every series are those the README states (EXPECT, typed from
the README, a second way to the sums), and the total is the sum of the rounded costs.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
MODELS = ("haiku", "sonnet", "opus")

# series: label, trial, result files, which runs count as new calls of this series (None: all)
SERIES = [
    ("Small rounds: pivot, pay-as-bid, the covered rule", 35, ["round35/serie.json"], None),
    ("Small rounds: pivot in two other wordings", 37, ["round37/serie-rabatt.json", "round37/serie-rechnung.json"], None),
    ("Small rounds: the trap, in two wordings", 38, ["round38/serie-klar.json", "round38/serie-rechnung.json"], None),
    ("Large rounds: the central model", 41, ["round41/serie-gross.json"], None),
    ("Large rounds: pivot and pay-as-bid", 42, ["round42/serie.json"], None),
    ("Large rounds: list prices", 45, ["round45/serie.json"], None),
    ("16 large rounds, two more runs", 47, ["round47/serie-pivot-pay-as-bid.json", "round47/serie-list-price.json"], ("run-2", "run-3")),
    ("40 rounds with a discount: three rules around the deficit", 50, ["round50/serie.json"], None),
    ("The same 40 rounds, two more runs", 52, ["round52/serie-haiku.json", "round52/serie-sonnet.json", "round52/serie-opus.json"], ("run-2", "run-3")),
    ("58 more rounds where the pivot rule is short: the fee and the covered rule, three runs", 53,
     ["round53/serie-haiku.json", "round53/serie-sonnet.json", "round53/serie-opus.json"], None),
    ("The same 58 rounds, both rules in a second wording, three runs", 54,
     ["round54/serie-haiku.json", "round54/serie-sonnet.json", "round54/serie-opus.json"], None),
    ("The same 58 rounds, the covered rule in both wordings side by side, opus, two runs", 55,
     ["round55/serie-erste.json", "round55/serie-zweite.json"], None),
    ("The same 58 rounds, the Threshold rule beside the covered rule, three runs", 60,
     ["round60/serie-haiku.json", "round60/serie-sonnet.json", "round60/serie-opus.json"], None),
]
ONE_MODEL = {55: ("opus",)}
# sessions of the models' own loop: label, trial, evaluation, sessions (as the README states them), cost by the tool's count
SESSIONS = [
    ("Single runs of repair and report in one session, 3 tasks, 3 models", 20, "round20/eigen.json", 90, 7.05),
    ("Sessions of 2 and 4 orders, sonnet and opus (without 4 probe sessions, 0.78 USD)", 31, "round31/mehrere.json", 20, 4.62),
    ("Repair and report in one session against two, 3 tasks, 3 models, 10 runs", 56, "round56/verbund.json", 270, 18.34),
    ("The same with a control session (repair of one task, report on another) and a report alone", 57, "round57/verbund57.json", 450, 30.90),
    ("One session with a second project lying beside it, against the session without it and the control session, 3 runs (without 3 probe sessions, 0.26 USD)", 58,
     "round58/verbund58.json", 81, 6.16),
]
EXPECT = {35: (1998, 25.09), 37: (1332, 9.51), 38: (1332, 24.09), 41: (240, 11.46), 42: (3570, 53.12), 45: (1785, 29.24),
          47: (2214, 28.53), 50: (2574, 36.35), 52: (5148, 57.61), 53: (5670, 63.70), 54: (5670, 71.88), 55: (1260, 37.63),
          60: (5670, 82.93)}
# trial -> (runs side by side, shortest s, longest s, waves one after the other) or None
PARTS = {35: None, 37: None, 38: None, 41: (12, 242, 1323, 1), 42: (15, 1452, 2622, 1), 45: (15, 929, 1109, 1),
         47: (None, 430, 2292, None), 50: (15, 552, 602, 2), 52: "4 waves of 15 side by side, 2363 s in all",
         53: "3 waves (one a run) of 15 side by side, 3233 s in all",
         54: "waves of 15 side by side; stopped once at the account's usage limit, 749 s and 2400 s after it",
         55: "5 lists of each wording side by side, 1526 s",
         60: "3 waves (one a run) of 15 side by side, 3983 s in all; the third 4.5 hours after the second"}


def rows_of(files, runs):
    out = []
    for f in files:
        data = json.loads((HERE / f).read_text())
        out += [r for r in data["rows"] if runs is None or r["run"] in runs]
    return out


def table(series=SERIES, expect=EXPECT):
    out = []
    for label, trial, files, runs in series:
        rows = rows_of(files, runs)
        cost = {m: sum(r["costUsd"] or 0 for r in rows if r["bidder"] == m) for m in MODELS}
        assert {r["bidder"] for r in rows} == set(ONE_MODEL.get(trial, MODELS)), ("the models of the series", trial)
        total = sum(cost.values())
        calls, said = expect[trial]
        assert len(rows) == calls and abs(total - said) < 0.011, ("calls and cost as the README states them", trial, len(rows), round(total, 4))
        out.append({"label": label, "trial": trial, "calls": len(rows), "cost": {m: round(cost[m], 2) for m in MODELS}, "total": round(total, 2),
                    "said": said})
    return out


def duration(trial):
    p = PARTS.get(trial)
    if p is None:
        return "not kept"
    if isinstance(p, str):
        return p
    side, low, high, waves = p
    if side is None:
        return f"parts of {low} to {high} s"
    if waves == 1:
        return f"{side} side by side, {low} to {high} s each"
    return f"{waves} waves of {side} side by side, {low} and {high} s"


def main(argv):
    if len(argv) != 1:
        print(__doc__, file=sys.stderr)
        return 2
    rows = table()
    lines = ["## Appendix D: calls, cost and duration of every series", "",
             "Cost is what the provider's command-line tool reported for each call, at list price, in USD. A series ran as several "
             "runs side by side, each asking its cases one after the other; the duration is that of the runs.", "",
             "| series | trial | calls | haiku | sonnet | opus | all | duration of the runs |", "|---|---|---|---|---|---|---|---|"]
    for r in rows:
        cost = {m: f"{r['cost'][m]:.2f}" if m in ONE_MODEL.get(r["trial"], MODELS) else "not asked" for m in MODELS}
        lines.append(f"| {r['label']} | {r['trial']} | {r['calls']} | {cost['haiku']} | {cost['sonnet']} | {cost['opus']} | "
                     f"{r['said']:.2f} | {duration(r['trial'])} |")
    total = round(sum(r["said"] for r in rows), 2)
    lines.append(f"| all | | {sum(r['calls'] for r in rows)} | | | | {total:.2f} | |")
    lines += ["", "Sessions of the models' own agent loop (Section 3), cost by the tool's own count, which charges a write to the cache at twice the input price:", "",
              "| series | trial | sessions | USD |", "|---|---|---|---|"]
    spent = 0.0
    for label, trial, file, sessions, said in SESSIONS:
        data = json.loads((HERE / file).read_text())
        cli = data["sum"]["cli"]
        assert abs(cli - said) < 0.006, ("cost as the README states it", trial, cli)
        counted = data["sum"].get("sessions") or sum(c["runs"] if "runs" in c else c["sessions"] for c in data["cells"])
        assert counted == sessions, ("sessions as the README states them", trial, counted)
        lines.append(f"| {label} | {trial} | {sessions} | {said:.2f} |")
        spent += said
    lines.append(f"| all | | {sum(x[3] for x in SESSIONS)} | {spent:.2f} |")
    lines.append("")
    Path(argv[0]).write_text("\n".join(lines), newline="\n")
    print("\n".join(lines[5:]))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
