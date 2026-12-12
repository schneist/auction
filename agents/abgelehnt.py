#!/usr/bin/env python3
"""Calls the harness refused in the sessions of a run folder (ase L#60).

    python3 agents/abgelehnt.py RUNS

RUNS holds `<arm>/<bidder>/run-<i>/result.json` as `eigen.sh`, `mehrere.sh` and `verbund.sh` write them. Prints, for
each arm and bidder, the sessions with a refused call and the refused calls a session, and the three commands
refused most often. To be run on the probe of a series before the series: a refused call means the release does
not fit what the models do, costs a turn, and can fail a check for a reason that is ours (trial 31, first probe;
trial 56, the report sessions). Exit 0: no session has a refused call; 1: at least one has; 2: wrong call or no
result found.

Since trial 57 (ase L#61) it also prints the sessions that wrote their opening part to the provider's cache
themselves (more than COLD tokens written), by bidder and run: a series whose sessions do not all start alike
with respect to the cache needs that said beside its sizes. This count does not change the exit code.
"""
import json
import sys
from collections import Counter
from pathlib import Path

COLD = 20000


def main(argv):
    if len(argv) != 1 or not Path(argv[0]).is_dir():
        print(__doc__, file=sys.stderr)
        return 2
    cells, commands, cold, most = {}, Counter(), Counter(), 0
    for f in sorted(Path(argv[0]).glob("*/*/run-*/result.json")):
        result = json.loads(f.read_text())
        refused = result.get("permission_denials", [])
        written = result.get("usage", {}).get("cache_creation_input_tokens", 0)
        if written > COLD:
            cold[(f.parts[-3], f.parts[-2])] += 1
        else:
            most = max(most, written)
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
    print(f"sessions that wrote more than {COLD} tokens to the cache: {sum(cold.values())} of {sessions} (the others at most {most})")
    for (bidder, run), n in sorted(cold.items(), key=lambda x: (x[0][0], int(x[0][1][4:]))):
        print(f"  {bidder} {run}: {n}")
    return 1 if hit else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
