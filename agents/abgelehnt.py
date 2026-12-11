#!/usr/bin/env python3
"""Calls the harness refused in the sessions of a run folder (ase L#60).

    python3 agents/abgelehnt.py RUNS

RUNS holds `<arm>/<bidder>/run-<i>/result.json` as `eigen.sh`, `mehrere.sh` and `verbund.sh` write them. Prints, for
each arm and bidder, the sessions with a refused call and the refused calls a session, and the three commands
refused most often. To be run on the probe of a series before the series: a refused call means the release does
not fit what the models do, costs a turn, and can fail a check for a reason that is ours (trial 31, first probe;
trial 56, the report sessions). Exit 0: no session has a refused call; 1: at least one has; 2: wrong call or no
result found.
"""
import json
import sys
from collections import Counter
from pathlib import Path


def main(argv):
    if len(argv) != 1 or not Path(argv[0]).is_dir():
        print(__doc__, file=sys.stderr)
        return 2
    cells, commands = {}, Counter()
    for f in sorted(Path(argv[0]).glob("*/*/run-*/result.json")):
        refused = json.loads(f.read_text()).get("permission_denials", [])
        cells.setdefault((f.parts[-4], f.parts[-3]), []).append(len(refused))
        for x in refused:
            commands[str(x.get("tool_input", {}).get("command", x.get("tool_name", "?")))[:100]] += 1
    if not cells:
        print(f"no result.json under {argv[0]}", file=sys.stderr)
        return 2
    for (arm, bidder), counts in cells.items():
        print(f"{arm:22} {bidder:7} sessions with a refused call {sum(c > 0 for c in counts)} of {len(counts)}, refused calls a session {sum(counts) / len(counts):.2f}")
    sessions, hit = sum(len(c) for c in cells.values()), sum(x > 0 for c in cells.values() for x in c)
    print(f"sessions with a refused call: {hit} of {sessions}")
    for command, n in commands.most_common(3):
        print(f"  {n} times: {command}")
    return 1 if hit else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
