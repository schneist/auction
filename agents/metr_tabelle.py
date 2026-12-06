#!/usr/bin/env python3
"""Table for trial 29 from the published runs of METR (not part of this repository).

    python3 -I agents/metr_tabelle.py RUNS.jsonl agents/round29/tabelle.json

RUNS.jsonl is reports/time-horizon-1-1/data/raw/runs.jsonl of github.com/METR/eval-analysis-public. Only sums per
class of task and model are written, and the hash of the file read. Classes by the time a human needs
(`human_minutes`): under 15, 15 to 60, 60 to 240, from 240 minutes on. SWAA (single short answers) is left out.
"""
import collections
import hashlib
import json
import statistics
import sys

MODELS = [("gross", "Claude Opus 4.6 (Inspect)"), ("klein", "Claude 3.7 Sonnet (Inspect)")]
CLASSES = [("k1", 0, 15), ("k2", 15, 60), ("k3", 60, 240), ("k4", 240, None)]


def main(argv):
    raw = open(argv[0], "rb").read()
    rows = [json.loads(line) for line in raw.decode().splitlines() if line.strip()]
    table = {"source": "METR eval-analysis-public, reports/time-horizon-1-1/data/raw/runs.jsonl", "sha256": hashlib.sha256(raw).hexdigest(),
             "runsRead": len(rows), "classes": [], "models": [{"id": m, "alias": a} for m, a in MODELS]}
    for cid, low, high in CLASSES:
        inside = [r for r in rows if r["task_source"] != "SWAA" and r["human_minutes"] >= low and (high is None or r["human_minutes"] < high)]
        entry = {"id": cid, "minutesFrom": low, "minutesBelow": high, "tasks": len({r["task_id"] for r in inside}), "models": []}
        costs = collections.OrderedDict()
        for r in sorted(inside, key=lambda r: r["task_id"]):
            costs.setdefault(r["task_id"], r["human_cost"])
        entry["humanCostMedianCents"] = round(statistics.median(costs.values()) * 100)
        for mid, alias in MODELS:
            runs = [r for r in inside if r["alias"] == alias]
            assert runs and all(r["tokens_count"] for r in runs), (cid, alias)
            entry["models"].append({"id": mid, "runs": len(runs), "accepted": sum(r["score_binarized"] for r in runs),
                                    "tokens": round(sum(r["tokens_count"] for r in runs))})
        table["classes"].append(entry)
    open(argv[1], "w").write(json.dumps(table, indent=1) + "\n")
    for c in table["classes"]:
        print(c["id"], c["tasks"], c["humanCostMedianCents"], [(m["id"], m["runs"], m["accepted"], m["tokens"]) for m in c["models"]])
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
