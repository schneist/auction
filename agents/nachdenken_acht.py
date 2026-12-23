#!/usr/bin/env python3
"""In how many answers do the eight models of the cloud API report reasoning of their own? (Section 8 of the article; ase L#117)

    python3 agents/nachdenken_acht.py SERIES [SERIES ...]     SERIES: v62/serie v64/serie ... (raw answers, branch rohdaten)

Counts the kept answers (result.json) below each folder with at least one block under bedrock.reasoning, which bedrock.py fills from
the reasoningContent of the message. Room to write reasoning in the answer itself (trials 65 and 68) does not count here.
"""
import json
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

EIGHT = "kimi-k2.5 glm-5 deepseek-v3.2 qwen3-235b nova-pro mistral-large-3 gpt-oss-120b gemma3-27b".split()


def count(folder):
    n = Counter()
    for f in folder.rglob("result.json"):
        b = json.loads(f.read_text()).get("bedrock")
        if b is None:
            continue                     # another way of calling
        n["answers"] += 1
        n["reasoning"] += bool(b["reasoning"])
    return folder.name, n


def main(argv):
    if not argv or not all(Path(a).is_dir() for a in argv):
        print(__doc__, file=sys.stderr)
        return 2
    folders = [d for a in argv for m in EIGHT for d in sorted(Path(a).resolve().rglob(m)) if d.is_dir()]
    total = {m: Counter() for m in EIGHT}
    with ProcessPoolExecutor(max_workers=3) as ex:
        for m, n in ex.map(count, folders):
            total[m] += n
    print("| model | answers | with reasoning reported |\n|---|---|---|")
    for m in EIGHT:
        print(f"| {m} | {total[m]['answers']} | {total[m]['reasoning']} |")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
