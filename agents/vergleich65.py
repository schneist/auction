#!/usr/bin/env python3
"""Trial 65 against trial 62: room to think before the answer, the same 30 small rounds under `pivot` and `ohne-regel`.

    python3 agents/vergleich65.py MELDEN65 [README]

MELDEN65: the melden.json of trial 65 (`melden.py auswerten`), or the copy agents/round65/serie.json.gz; trial 62 from
agents/round62/serie-small.json.gz. Per model and text, over three runs: own orders of the valid answers in trial 62 and
65, the median output tokens a call in both, and the surplus lost when all buyers of a round state at once, in % of the
optimum, summed over the round-runs in which every buyer gave a valid answer (their number in brackets; the sets
differ). Models and texts from lists (L#27). With README, checks that the table stands there as printed (L#53).
"""
import gzip
import json
import statistics
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
MODELS = ["kimi-k2.5", "glm-5", "deepseek-v3.2", "qwen3-235b", "nova-pro", "mistral-large-3", "gpt-oss-120b", "gemma3-27b"]
RULES = ["pivot", "ohne-regel"]


def lies(p):
    p = Path(p)
    return json.loads(gzip.open(p).read() if p.suffix == ".gz" else p.read_text())


def zeile(d, m, rule):
    rows = [r for r in d["rows"] if r["bidder"] == m and r["rule"] == rule]
    ok = [r for r in rows if "invalid" not in r]
    j = [x for x in d["joint"] if x["bidder"] == m and x["rule"] == rule]
    o = sum(x["honestSurplus"] for x in j)
    verlust = f"{100 - 100 * sum(x['surplus'] for x in j) / o:.2f} ({len(j)})" if o else "–"
    tokens = int(statistics.median(r["outputTokens"] for r in rows)) if rows else 0
    return f"{sum(r['honest'] for r in ok)} of {len(ok)}", tokens, verlust


def main(argv):
    if len(argv) not in (1, 2):
        print(__doc__, file=sys.stderr)
        return 2
    d62, d65 = lies(HERE / "round62" / "serie-small.json.gz"), lies(argv[0])
    t = ["| model | text | own orders, trial 62 | trial 65 (room to think) | output tokens (median), 62 | 65 | loss % of optimum (round-runs), 62 | 65 |",
         "|---|---|---|---|---|---|---|---|"]
    for m in MODELS:
        for rule in RULES:
            e62, k62, v62 = zeile(d62, m, rule)
            e65, k65, v65 = zeile(d65, m, rule)
            t.append(f"| {m} | {rule} | {e62} | {e65} | {k62} | {k65} | {v62} | {v65} |")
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
