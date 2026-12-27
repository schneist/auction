#!/usr/bin/env python3
"""Trial 76: `melden_gross.py auswerten` for every arm and model on its own, 4 at a time, then one file an arm.

    python3 agents/round76/teile76.py SERIE FRAGEN AUS [MODEL ...]      with models only their parts, without them also AUS/serie-<arm>.json.gz

The rows of a model depend on no other model, so the parts together are the rows of one evaluation. A part that is there is kept.
"""
import gzip
import json
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

A = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(A.parent), str(A), str(A / "round73")]
from lauf73 import MODELS  # noqa: E402

ARMS = ("wie", "ohne", "angewiesen")


def main(argv):
    if len(argv) < 3 or not set(argv[3:]) <= set(MODELS):
        print(__doc__, file=sys.stderr)
        return 2
    serie, fragen, aus = (Path(x).resolve() for x in argv[:3])

    def part(job):
        arm, m = job
        folder = aus / "teile" / arm / m
        if (folder / "melden.json").exists():
            return arm, m, "kept"
        folder.mkdir(parents=True, exist_ok=True)
        if not (folder / m).exists():
            (folder / m).symlink_to(serie / arm / m)
        r = subprocess.run([sys.executable, str(A / "melden_gross.py"), "auswerten", str(fragen / arm), str(folder)], capture_output=True, text=True)
        assert r.returncode in (0, 3), (arm, m, r.stderr[-800:])
        return arm, m, f"exit {r.returncode}"

    with ThreadPoolExecutor(4) as ex:
        for x in ex.map(part, [(a, m) for m in argv[3:] or MODELS for a in ARMS]):
            print(*x, flush=True)
    if argv[3:]:
        return 0
    for a in ARMS:
        parts = [json.loads((aus / "teile" / a / m / "melden.json").read_text()) for m in sorted(MODELS)]
        whole = {k: [r for p in parts for r in p[k]] for k in ("rows", "joint", "summary")}
        (aus / f"serie-{a}.json.gz").write_bytes(gzip.compress((json.dumps(whole, indent=1, sort_keys=True) + "\n").encode(), mtime=0))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
