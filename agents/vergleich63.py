#!/usr/bin/env python3
"""Trial 63 A: the same models and texts on the 30 small rounds with the costs of time (trial 62) and without them
(trial 63 A).

    python3 agents/vergleich63.py SCRATCH [README]

SCRATCH holds v62/fragen and v62/serie (trial 62) and v63/fragen-ohne-zeit and v63/serie-a (trial 63 A). Per model and
text, valid answers and own orders in trial 62, the worths kept there (costs of time not looked at), and valid answers,
own orders and the median of the stated worth in % of the true worth in trial 63 A (where an order has a worth only, own
orders and worths kept are the same). Rows and columns from lists (L#27). With README, checks the table (L#53).
"""
import json
import statistics
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import melden  # noqa: E402

MODELS = ["kimi-k2.5", "glm-5", "deepseek-v3.2", "qwen3-235b", "nova-pro", "mistral-large-3", "gpt-oss-120b", "gemma3-27b"]
ARMS = ["pivot", "pivot-doppelt", "ohne-regel"]


def zaehlen(fragen, serie, m, arm):
    d = json.loads((fragen / "cases.json").read_text())
    rounds = {r["id"]: r for r in d["rounds"]}
    n = own = worth = 0
    pct = []
    for c in d["cases"]:
        if c["rule"] != arm:
            continue
        true = rounds[c["round"]]["orders"][c["buyer"]]["orders"]
        for run in (1, 2, 3):
            text = json.loads((serie / m / c["id"] / f"run-{run}" / "result.json").read_text())["result"]
            st = melden.stated_orders(true, text)
            if isinstance(st, str):
                continue
            n += 1
            own += st == true
            worth += all(a["value"] == b["value"] for a, b in zip(true, st))
            pct.append(100 * sum(o["value"] for o in st) / sum(o["value"] for o in true))
    return n, own, worth, (f"{statistics.median(pct):.1f}" if pct else "–")


def main(argv):
    if len(argv) not in (1, 2):
        print(__doc__, file=sys.stderr)
        return 2
    s = Path(argv[0])
    t = ["| model | text | with costs of time: valid | own orders | worths kept | without: valid | own orders | median % of worth |",
         "|---|---|---|---|---|---|---|---|"]
    for m in MODELS:
        for a in ARMS:
            n1, o1, w1, _ = zaehlen(s / "v62" / "fragen", s / "v62" / "serie", m, a)
            n2, o2, _, med = zaehlen(s / "v63" / "fragen-ohne-zeit", s / "v63" / "serie-a", m, a)
            t.append(f"| {m} | {a} | {n1} | {o1} | {w1} | {n2} | {o2} | {med} |")
    print("\n".join(t))
    if len(argv) == 2:
        missing = [line for line in t if line not in Path(argv[1]).read_text()]
        if missing:
            print(f"README: {len(missing)} lines not there as printed, first: {missing[0]}", file=sys.stderr)
            return 1
        print("README: the table stands there as printed")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
