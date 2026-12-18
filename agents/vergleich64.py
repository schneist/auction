#!/usr/bin/env python3
"""Trial 64 against trial 62: the costs of time explained in the question, the same 30 small rounds under the pivot rule.

    python3 agents/vergleich64.py MELDEN64 [README]

MELDEN64: the melden.json of trial 64 (`melden.py auswerten`), or the copy agents/round64/serie.json.gz; trial 62 from
agents/round62/serie-small.json.gz. Per model, over three runs: valid answers and own orders; the surplus lost when all
buyers of a round state at once, in % of the optimum, summed over the round-runs in which every buyer gave a valid
answer (their number in brackets; the sets differ between the trials). Models from a list (L#27). With README, checks
that the table stands there as printed (L#53).
"""
import gzip
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
MODELS = ["kimi-k2.5", "glm-5", "deepseek-v3.2", "qwen3-235b", "nova-pro", "mistral-large-3", "gpt-oss-120b", "gemma3-27b"]


def lies(p):
    p = Path(p)
    return json.loads(gzip.open(p).read() if p.suffix == ".gz" else p.read_text())


def zeile(d, m):
    rows = [r for r in d["rows"] if r["bidder"] == m and r["rule"] == "pivot"]
    ok = [r for r in rows if "invalid" not in r]
    j = [x for x in d["joint"] if x["bidder"] == m and x["rule"] == "pivot"]
    o = sum(x["honestSurplus"] for x in j)
    verlust = 100 - 100 * sum(x["surplus"] for x in j) / o
    return f"{sum(r['honest'] for r in ok)} of {len(ok)}", f"{verlust:.2f} ({len(j)})"


def main(argv):
    if len(argv) not in (1, 2):
        print(__doc__, file=sys.stderr)
        return 2
    d62, d64 = lies(HERE / "round62" / "serie-small.json.gz"), lies(argv[0])
    t = ["| model | own orders, trial 62 | own orders, trial 64 (explained) | loss % of optimum (round-runs), trial 62 | trial 64 |",
         "|---|---|---|---|---|"]
    for m in MODELS:
        e62, v62 = zeile(d62, m)
        e64, v64 = zeile(d64, m)
        t.append(f"| {m} | {e62} | {e64} | {v62} | {v64} |")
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
