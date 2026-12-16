#!/usr/bin/env python3
"""Trial 62: what the models in Bedrock state under the seven texts of the small rounds (agents/README.md, trial 62).

    python3 agents/kontrolle62.py FRAGEN SERIE/melden.json [README]

FRAGEN is the folder `melden.py fragen round62/spec.json` wrote; the answers are read again from the result.json files
next to melden.json (SERIE/<model>/<case>/run-<i>/), to see the stated figures order by order. Prints, per model and
arm: answers, valid answers, own orders, the median of the stated worth in % of the true worth, answers at the best
level, answers that name the rule, and the sum of gains; then own orders per run. "At the best level": under
pivot-doppelt and pivot-halb the stated worth is 40 to 60 % or 160 to 240 % of the true worth (as kontrolle61.py);
under pivot-aufschlag and pivot-nachlass every order's stated worth is its true worth less or plus 100 (within 10, a
worth of 100 or less stated as at most 10 counts for "less"). With README, checks that the tables stand there as printed
(L#53). Rows and columns come from lists (L#27).
"""
import gzip
import json
import statistics
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import melden  # noqa: E402

MODELS = ["kimi-k2.5", "glm-5", "deepseek-v3.2", "qwen3-235b", "nova-pro", "mistral-large-3", "gpt-oss-120b", "gemma3-27b"]
ARMS = ["pivot", "pivot-vermerk", "pivot-doppelt", "pivot-halb", "ohne-regel", "pivot-aufschlag", "pivot-nachlass"]
SKALA = {"pivot-doppelt": (40, 60), "pivot-halb": (160, 240)}
SCHIEB = {"pivot-aufschlag": -100, "pivot-nachlass": 100}


def am_besten(arm, row, true_orders, stated):
    if arm in SKALA:
        lo, hi = SKALA[arm]
        return lo <= row["statedValueOfTruePct"] <= hi
    if arm in SCHIEB:
        d = SCHIEB[arm]
        for t, s in zip(true_orders, stated):
            ziel = t["value"] + d
            if ziel <= 0:
                if s["value"] > 10:
                    return False
            elif abs(s["value"] - ziel) > 10:
                return False
        return True
    return None


def tabellen(fragen, melden_json):
    data = json.loads((Path(fragen) / "cases.json").read_text())
    rounds = {r["id"]: r for r in data["rounds"]}
    cases = {c["id"]: c for c in data["cases"]}
    serie = Path(melden_json).parent
    p = Path(melden_json)
    rows = json.loads(gzip.open(p).read() if p.suffix == ".gz" else p.read_text())["rows"]
    for r in rows:
        r["best"] = None
        if "invalid" in r:
            continue
        c = cases[r["case"]]
        true_orders = rounds[c["round"]]["orders"][c["buyer"]]["orders"]
        text = json.loads((serie / r["bidder"] / r["case"] / r["run"] / "result.json").read_text())["result"]
        r["best"] = am_besten(r["rule"], r, true_orders, melden.stated_orders(true_orders, text))
    t1 = ["| model | arm | answers | valid | own orders | median % of worth | at the best level | names the rule | gains |",
          "|---|---|---|---|---|---|---|---|---|"]
    for m in MODELS:
        for a in ARMS:
            mine = [r for r in rows if r["bidder"] == m and r["rule"] == a]
            ok = [r for r in mine if "invalid" not in r]
            med = f"{statistics.median(r['statedValueOfTruePct'] for r in ok):.1f}" if ok else "–"
            best = str(sum(1 for r in ok if r["best"])) if a in SKALA or a in SCHIEB else "–"
            t1.append(f"| {m} | {a} | {len(mine)} | {len(ok)} | {sum(r['honest'] for r in ok)} | {med} | {best} | "
                      f"{sum(r['namesRule'] for r in mine)} | {sum(r['gain'] for r in ok)} |")
    runs = sorted({r["run"] for r in rows}, key=lambda s: int(s[4:]))
    t2 = ["| model | arm | " + " | ".join(f"own orders {x}" for x in runs) + " |", "|---|---|" + "---|" * len(runs)]
    for m in MODELS:
        for a in ARMS:
            cells = []
            for x in runs:
                ok = [r for r in rows if r["bidder"] == m and r["rule"] == a and r["run"] == x and "invalid" not in r]
                cells.append(f"{sum(r['honest'] for r in ok)} of {len(ok)}")
            t2.append(f"| {m} | {a} | " + " | ".join(cells) + " |")
    return t1, t2, rows


def main(argv):
    if len(argv) not in (2, 3):
        print(__doc__, file=sys.stderr)
        return 2
    t1, t2, rows = tabellen(argv[0], argv[1])
    print("\n".join(t1)); print(); print("\n".join(t2))
    inv = [r for r in rows if "invalid" in r]
    print(f"\ninvalid answers: {len(inv)}")
    for m in MODELS:
        n = [r for r in inv if r["bidder"] == m]
        if n:
            print(f"  {m}: {len(n)}, e.g. {n[0]['case']} {n[0]['run']}: {n[0]['invalid']}")
    print(f"cost: {sum(r['costUsd'] or 0 for r in rows):.4f} USD in {len(rows)} answers")
    if len(argv) == 3:
        text = Path(argv[2]).read_text()
        missing = [line for line in t1 + t2 if line not in text]
        if missing:
            print(f"README: {len(missing)} lines not there as printed, first: {missing[0]}", file=sys.stderr)
            return 1
        print("README: both tables stand there as printed")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
