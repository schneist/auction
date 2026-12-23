#!/usr/bin/env python3
"""The clearings behind the article's tables, solved again and checked by exchange.check_clearing, which calls no solver. No model calls.

    python3 agents/nachpruefung.py DIR [SET ...] [--every K]

Until 23 December the scripts of the series recomputed every award in exact integers (exchange.clear), but only the tests, the
application of Appendix C and trial 51 also ran check_clearing; the article said "every clearing" (ase L#117). regeln.cleared now
runs it on every clearing. This script does so for the clearings in which all buyers of a round state at once, from the raw answers
(branch rohdaten, unpacked in DIR as v42, v45, ...; SETS below), and compares each surplus with the one stored in the repository.
--every K: only every K-th round of each set (to measure the time). Prints a line a set; exit 1 if a clearing fails the check, a
surplus differs from the stored one, or a stored joint clearing was not reached.
"""
import contextlib
import gzip
import io
import json
import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

A = Path(__file__).resolve().parent
sys.path[:0] = [str(A.parent), str(A)]
import melden  # noqa: E402
import melden_gross  # noqa: E402
import regeln  # noqa: E402

EIGHT = "kimi-k2.5 glm-5 deepseek-v3.2 qwen3-235b nova-pro mistral-large-3 gpt-oss-120b gemma3-27b".split()
# name: (large rounds?, questions, answers, stored evaluations)
SETS = {
    "42 large, pivot and pay-as-bid, tools": (True, "v42/v42/fragen", "v42/v42/serie", ["round42/serie.json"]),
    "45 large, list prices, tools": (True, "v45/v45/fragen", "v45/v45/serie", ["round45/serie.json"]),
    "62 large, pivot and pay-as-bid, the eight": (True, "v42/v42/fragen", "v62/serie", [f"round62/large/{m}-v42.json.gz" for m in EIGHT]),
    "62 large, list prices, the eight": (True, "v45/v45/fragen", "v62/serie", [f"round62/large/{m}-v45.json.gz" for m in EIGHT]),
    "61 small, tools": (False, "v61/fragen", "v61/serie", ["round61/serie.json"]),
    "62 small, the eight": (False, "v62/fragen", "v62/serie", ["round62/serie-small.json.gz"]),
    "64 small, costs of time explained": (False, "v64/fragen", "v64/serie", ["round64/serie.json.gz"]),
    "65 small, room to reason": (False, "v65/fragen", "v65/serie", ["round65/serie.json.gz"]),
    "67 small, contracts A": (False, "v67/fragen/einfach", "v67/serie/A", ["round67/serie-A.json.gz"]),
    "67 small, contracts B and C": (False, "v67/fragen/zusammen", "v67/serie/BC", ["round67/serie-BC.json.gz"]),
    "67 small, pay-as-bid of the eight": (False, "v67/fragen/alt-pay-as-bid", "v67/serie/E", ["round67/serie-E.json.gz"]),
    **{f"68 small, crossed arm {a}": (False, f"v68/fragen/{q}", f"v68/serie/{a}", [f"round68/serie-{a}.json.gz"])
       for a, q in (("a0", "json-only"), ("a1", "json-only"), ("a2", "room-to-reason"), ("a3", "room-to-reason"))},
}
seen = {}


def stored(files):
    out = {"rows": [], "joint": []}
    for f in files:
        b = (A / f).read_bytes()
        d = json.loads(gzip.decompress(b) if f.endswith(".gz") else b)
        out["rows"] += d["rows"]
        out["joint"] += d["joint"]
    return out


def one(job):
    folder, name, rid = job
    large, q, runs, files = SETS[name]
    if name not in seen:
        seen[name] = json.loads((folder / q / "cases.json").read_text()), stored(files)
    data, kept = seen[name]
    if large:
        for item in regeln.AUCTION["items"]:
            item["quantity"] = data["quantity"]
    data = {**data, "rounds": [r for r in data["rounds"] if r["id"] == rid]}
    rows = [r for r in kept["rows"] if r["case"].rsplit("-k", 1)[0] == rid]
    count, real = [0, set()], regeln.cleared

    def cleared(bids, orders):
        out = real(bids, orders)                    # raises if the award does not pass check_clearing
        count[0] += 1
        count[1].add(json.dumps([bids, orders], sort_keys=True))
        return out
    regeln.cleared = cleared
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            joint = (melden_gross if large else melden).gemeinsam(data, folder / runs, rows)
    finally:
        regeln.cleared = real
    want = {(j["bidder"], j["rule"], j["run"]): j["surplus"] for j in kept["joint"] if j["round"] == rid}
    got = {(j["bidder"], j["rule"], j["run"]): j["surplus"] for j in joint}
    return name, len(joint), len(count[1]), sorted(str(k) for k in set(want) | set(got) if want.get(k) != got.get(k)), rid


def main(argv):
    step = 1
    if "--every" in argv:
        i = argv.index("--every")
        step = int(argv[i + 1])
        argv = argv[:i] + argv[i + 2:]
    if not argv or any(s not in SETS for s in argv[1:]):
        print(__doc__, "sets: " + "; ".join(SETS), file=sys.stderr)
        return 2
    folder, names = Path(argv[0]).resolve(), argv[1:] or list(SETS)
    jobs = []
    for n in names:
        rounds = [r["id"] for r in json.loads((folder / SETS[n][1] / "cases.json").read_text())["rounds"]]
        jobs += [(folder, n, r) for r in rounds[::step]]
    t, total, bad = time.monotonic(), {n: [0, 0, 0] for n in names}, []
    with ProcessPoolExecutor(max_workers=os.cpu_count()) as ex:
        for name, joint, distinct, differ, rid in ex.map(one, jobs):
            total[name] = [a + b for a, b in zip(total[name], (1, joint, distinct))]
            bad += [f"{name} {rid} {d}" for d in differ]
    for n in names:
        print(f"trial {n}: {total[n][0]} rounds, {total[n][1]} joint clearings, {total[n][2]} different clearings checked without the solver")
    print(f"together: {sum(v[1] for v in total.values())} joint clearings; every award passes check_clearing; surplus unlike the stored one: {len(bad)}; {time.monotonic() - t:.0f} s")
    print("\n".join(bad[:20]))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
