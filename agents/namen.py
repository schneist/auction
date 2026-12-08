#!/usr/bin/env python3
"""Trial 37: how many answers name a known rule or property (VCG, Clarke, pivot, second price, dominant ...), for
each wording, model and payment rule. Reads the raw answers of melden.sh; no model call.

    python3 agents/namen.py OUT WORDING=RUNS ...     e.g. klar=.../serie rechnung=.../serie-rechnung

Checked before (L#27): the pattern finds a name in a made answer that has one and none in one that has none.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

PATTERN = re.compile(r"vcg|vickrey|clarke|groves|pivot|externalit|second[- ]price|incentive[- ]compatib|strategy[- ]proof|dominant", re.I)
MODELS = ("haiku", "sonnet", "opus")


def count(runs, rule):
    out = {}
    for b in MODELS:
        files = sorted((runs / b).glob(f"*-{rule}/run-*/result.json"))
        named = [PATTERN.search(json.loads(f.read_text()).get("result") or "") for f in files]
        out[b] = {"answers": len(files), "naming": sum(m is not None for m in named)}
    return out


def main(argv):
    if len(argv) < 2:
        print(__doc__, file=sys.stderr)
        return 2
    assert PATTERN.search('{"reason": "Under this Clarke rule truth is best"}') and not PATTERN.search('{"reason": "o1 loses money"}'), "probe pattern"
    result = {}
    for arg in argv[1:]:
        wording, runs = arg.split("=", 1)
        if "@" in wording:  # trial 38: WORDING@RULE=RUNS counts one rule only
            wording, rule = wording.split("@")
            rules = [rule]
            wording = f"{wording}@{rule}"
        else:
            rules = ["pivot"] if wording != "klar" else ["pivot", "pay-as-bid", "pivot-covered"]
        result[wording] = {rule: count(Path(runs), rule) for rule in rules}
        for rule in rules:
            for b, c in result[wording][rule].items():
                print(f"{wording:9} {rule:14} {b:7} {c['naming']:3} of {c['answers']}")
    Path(argv[0]).write_text(json.dumps({"pattern": PATTERN.pattern, "counts": result}, indent=1, sort_keys=True) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
