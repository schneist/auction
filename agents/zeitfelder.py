#!/usr/bin/env python3
"""Trials 62 and 64: how the models state the costs of time on the small rounds, per model and field.

    python3 agents/zeitfelder.py FRAGEN SERIE RULE [README]

FRAGEN: the questions (`melden.py fragen`); SERIE: the answers (SERIE/<model>/<case>/run-<i>/result.json). Over the
valid answers under RULE and every order that has the field: the cost of waiting ("waiting") and the cost of being late
("lateCost") as stated against the true one: fields, departing (stated differs from true), stated as 0 (the field
deleted, melden.stated_orders), in % of the fields. Models and fields from lists (L#27). With README, checks that the
table stands there as printed (L#53).
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import melden  # noqa: E402

MODELS = ["kimi-k2.5", "glm-5", "deepseek-v3.2", "qwen3-235b", "nova-pro", "mistral-large-3", "gpt-oss-120b", "gemma3-27b"]
FIELDS = [("waiting", "waiting", "amount"), ("lateCost", "deadline", "lateCost")]


def zaehlen(fragen, serie, m, rule):
    d = json.loads((fragen / "cases.json").read_text())
    rounds = {r["id"]: r for r in d["rounds"]}
    z = {name: [0, 0, 0] for name, _, _ in FIELDS}
    for c in d["cases"]:
        if c["rule"] != rule:
            continue
        true = rounds[c["round"]]["orders"][c["buyer"]]["orders"]
        for run in sorted((serie / m / c["id"]).glob("run-*")):
            f = run / "result.json"
            if not f.exists():
                continue
            st = melden.stated_orders(true, json.loads(f.read_text())["result"])
            if isinstance(st, str):
                continue
            for t, s in zip(true, st):
                for name, field, inner in FIELDS:
                    if field not in t:
                        continue
                    wahr = t[field][inner]
                    gesagt = s[field][inner] if field in s else 0
                    z[name][0] += 1
                    z[name][1] += gesagt != wahr
                    z[name][2] += gesagt == 0
    return z


def main(argv):
    if len(argv) not in (3, 4):
        print(__doc__, file=sys.stderr)
        return 2
    fragen, serie, rule = Path(argv[0]), Path(argv[1]), argv[2]
    t = ["| model | waiting: fields | departing % | stated 0 % | lateCost: fields | departing % | stated 0 % |",
         "|---|---|---|---|---|---|---|"]
    for m in MODELS:
        if not (serie / m).exists():
            continue
        z = zaehlen(fragen, serie, m, rule)
        zellen = []
        for name, _, _ in FIELDS:
            n, ab, null = z[name]
            zellen += [str(n), f"{100 * ab / n:.1f}" if n else "–", f"{100 * null / n:.1f}" if n else "–"]
        t.append(f"| {m} | " + " | ".join(zellen) + " |")
    print("\n".join(t))
    if len(argv) == 4:
        missing = [line for line in t if line not in Path(argv[3]).read_text()]
        if missing:
            print(f"README: {len(missing)} lines not there as printed, first: {missing[0]}", file=sys.stderr)
            return 1
        print("README: the table stands there as printed")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
