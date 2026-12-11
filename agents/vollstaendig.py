#!/usr/bin/env python3
"""Is a series complete? Every case of FRAGEN/cases.json has, for every model and every run 1..N, a result.

    python3 agents/vollstaendig.py FRAGEN SERIE N MODEL [MODEL ...]

SERIE is the folder `melden.sh` wrote (SERIE/<model>/<case>/run-<i>/result.json). Exit 0 if nothing is missing and
no result is an error, 1 otherwise (the missing ones are counted by model and run, the first five named), 2 usage.
To be run after a series and before its evaluation: lists of parts made for one purpose can lack cases (trial 52:
the wave lists of trial 50 left out the 36 cases of its probe, and the runs ended with exit 0).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path


def missing(fragen, serie, runs, models):
    cases = [c["id"] for c in json.loads((fragen / "cases.json").read_text())["cases"]]
    out = []
    for m in models:
        for c in cases:
            for i in range(1, runs + 1):
                f = serie / m / c / f"run-{i}" / "result.json"
                try:
                    r = json.loads(f.read_text())
                    ok = r.get("is_error") is False and bool(r.get("result"))
                except (OSError, ValueError):
                    ok = False
                if not ok:
                    out.append((m, c, i))
    return len(cases), out


def main(argv):
    if len(argv) < 4 or not argv[2].isdigit():
        print(__doc__, file=sys.stderr)
        return 2
    n, out = missing(Path(argv[0]), Path(argv[1]), int(argv[2]), argv[3:])
    want = n * int(argv[2]) * len(argv[3:])
    print(f"{want - len(out)} of {want} results ({n} cases, {argv[2]} runs, {len(argv[3:])} models)")
    if out:
        by = {}
        for m, _, i in out:
            by[(m, i)] = by.get((m, i), 0) + 1
        print("missing:", ", ".join(f"{m} run-{i}: {k}" for (m, i), k in sorted(by.items())), "; first:", out[:5])
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
