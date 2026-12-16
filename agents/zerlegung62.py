#!/usr/bin/env python3
"""Trial 62: whether a model keeps the worths and whether it keeps the costs of time (waiting, being late) it was given,
separately, for the large rounds and for two texts of the small rounds.

    python3 agents/zerlegung62.py SCRATCH [README]

SCRATCH holds v42/fragen, v45/fragen (questions of trials 42 and 45), v62/fragen and v62/serie (the answers). Counts
valid answers per model and rule: worths all as given ("worth kept"), costs of time all as given ("time kept"), both.
Rows and columns from lists (L#27). With README, checks that the table stands there as printed (L#53).
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import melden  # noqa: E402

MODELS = ["kimi-k2.5", "glm-5", "deepseek-v3.2", "qwen3-235b", "nova-pro", "mistral-large-3", "gpt-oss-120b", "gemma3-27b"]
SAETZE = [("v42", "pivot"), ("v42", "pay-as-bid"), ("v45", "list-price"), ("v62", "pivot"), ("v62", "ohne-regel")]


def main(argv):
    if len(argv) not in (1, 2):
        print(__doc__, file=sys.stderr)
        return 2
    s = Path(argv[0])
    data = {}
    for satz in ("v42", "v45", "v62"):
        d = json.loads((s / satz / "fragen" / "cases.json").read_text())
        data[satz] = ({c["id"]: c for c in d["cases"]}, {r["id"]: r for r in d["rounds"]})
    t = ["| model | rounds | rule | valid | worth kept | time kept | both |", "|---|---|---|---|---|---|---|"]
    for m in MODELS:
        for satz, rule in SAETZE:
            cases, rounds = data[satz]
            n = w = z = b = 0
            for cid, c in cases.items():
                if c["rule"] != rule:
                    continue
                true = rounds[c["round"]]["orders"][c["buyer"]]["orders"]
                for run in (1, 2, 3):
                    text = json.loads((s / "v62" / "serie" / m / cid / f"run-{run}" / "result.json").read_text())["result"]
                    st = melden.stated_orders(true, text)
                    if isinstance(st, str):
                        continue
                    n += 1
                    wk = all(a["value"] == x["value"] for a, x in zip(true, st))
                    zk = all(a.get("waiting") == x.get("waiting") and a.get("deadline") == x.get("deadline") for a, x in zip(true, st))
                    w += wk; z += zk; b += wk and zk
            t.append(f"| {m} | {'large' if satz != 'v62' else 'small'} | {rule} | {n} | {w} | {z} | {b} |")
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
