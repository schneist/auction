#!/usr/bin/env python3
"""Trial 62: the three rules of the large rounds for the models in Bedrock, the counterpart of Table 1 of the article.

    python3 agents/tabelle62.py SICHTEN [README]

SICHTEN is the folder with sicht-v42-<model>/melden.json (pivot, pay-as-bid; questions of trial 42) and
sicht-v45-<model>/melden.json (list-price; questions of trial 45), written by `melden_gross.py auswerten`, or the folder
round62/large with the same files kept as <model>-v42.json.gz and <model>-v45.json.gz. Prints per
model and rule, over the three runs: answers, valid answers, own orders, the median of the stated worth in % of the
true worth, answers with a worth above the true one, and the surplus when all buyers of a round state at once as a
share of the optimum (summed over the rounds where every buyer has a valid answer, all three runs), with the rounds
counted. With README, checks that the table stands there as printed (L#53). Rows from lists (L#27).
"""
import gzip
import json
import statistics
import sys
from pathlib import Path

MODELS = ["kimi-k2.5", "glm-5", "deepseek-v3.2", "qwen3-235b", "nova-pro", "mistral-large-3", "gpt-oss-120b", "gemma3-27b"]
RULES = [("pivot", "v42"), ("pay-as-bid", "v42"), ("list-price", "v45")]


def zeile(sichten, m, rule, satz):
    gz = Path(sichten) / f"{m}-{satz}.json.gz"
    d = json.loads(gzip.open(gz).read() if gz.exists() else (Path(sichten) / f"sicht-{satz}-{m}" / "melden.json").read_text())
    rows = [r for r in d["rows"] if r["bidder"] == m and r["rule"] == rule]
    ok = [r for r in rows if "invalid" not in r]
    joint = [j for j in d["joint"] if j["bidder"] == m and j["rule"] == rule]
    surplus = sum(j["surplus"] for j in joint)
    optimum = sum(j["honestSurplus"] for j in joint)
    med = f"{statistics.median(r['statedValueOfTruePct'] for r in ok):.1f}" if ok else "–"
    share = f"{100 * surplus / optimum:.2f}" if optimum else "–"
    return (f"| {m} | {rule} | {len(rows)} | {len(ok)} | {sum(r['honest'] for r in ok)} | {med} | "
            f"{sum(r['statedValueOfTruePct'] > 100 for r in ok)} | {share} | {len(joint)} |")


def main(argv):
    if len(argv) not in (1, 2):
        print(__doc__, file=sys.stderr)
        return 2
    t = ["| model | rule | answers | valid | own orders | median % of worth | worth above the true | surplus, % of optimum (all at once) | round-runs |",
         "|---|---|---|---|---|---|---|---|---|"]
    for m in MODELS:
        for rule, satz in RULES:
            t.append(zeile(argv[0], m, rule, satz))
    print("\n".join(t))
    if len(argv) == 2:
        text = Path(argv[1]).read_text()
        missing = [line for line in t if line not in text]
        if missing:
            print(f"README: {len(missing)} lines not there as printed, first: {missing[0]}", file=sys.stderr)
            return 1
        print("README: the table stands there as printed")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
