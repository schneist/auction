#!/usr/bin/env python3
"""Trial 56: is there an economy of scope between the two stages of an order (repair, then report)?

One session of the model's own loop does both stages (arm zusammen, as eigen.sh in trial 20); against it two fresh
sessions in the same harness, the first with the repair as its goal, the second with the report, in the work
directory the first one left (arm getrennt). The two goals are the two halves of the goal of TASK/ganz.flow.json.

    verbund.py ziel TASK zusammen|reparatur|bericht       prints the goal of a session
    verbund.py auswerten RUNS TARIFF OUT.json             RUNS as verbund.sh writes it

Cost is counted by TARIFF (5-minute cache write) as in trials 20 and 31; on every session the cost with the cache
write at twice the input price must be what the CLI reports (a second way; the script stops if not). A pair is a
run number of a task and bidder whose two arms were started at the same moment; pairs count where both arms are
accepted by TASK/check.sh. The difference getrennt less zusammen is split by kind of token, and the parts must
sum to it. Reading, fixed before the series: an economy of scope for a bidder if zusammen costs less than getrennt
in the pairs by the exact sign test (two-sided, p < 0.05); its size is 1 - zusammen / getrennt over the means.
"""
import json
import statistics as st
import sys
from pathlib import Path

from formulierung import two_sided

CUT = " Schreibe danach REPORT.md als Abnahmebericht:"
NAMES = {"mahnung": "mahnung", "lager": "lager", "folge": "gruss"}
BIDDERS = ("haiku", "sonnet", "opus")
KINDS = (("input", "input_tokens", "input"), ("output", "output_tokens", "output"),
         ("cacheWrite", "cache_creation_input_tokens", "cacheWrite"), ("cacheRead", "cache_read_input_tokens", "cacheRead"))


def goal(task, which):
    whole = json.loads((Path(task) / "ganz.flow.json").read_text())["term"]["steps"][0]["goal"]
    assert whole.count(CUT) == 1, "the goal has no single place to cut"
    repair, report = whole.split(CUT)
    return {"zusammen": whole, "reparatur": repair, "bericht": "Der Build ist grün. Schreibe REPORT.md als Abnahmebericht:" + report}[which]


def session(d, p):
    """One session: cost by kind of token, checked against the CLI's own count."""
    r = json.loads((d / "result.json").read_text())
    u = r["usage"]
    parts = {name: u[key] * p[price] / 1e6 for name, key, price in KINDS}
    one_hour = sum(parts.values()) - parts["cacheWrite"] + u["cache_creation_input_tokens"] * 2 * p["input"] / 1e6
    if abs(one_hour - r["total_cost_usd"]) > 0.0005:
        raise SystemExit(f"{d}: cost {one_hour:.4f} by the tariff (one hour), CLI {r['total_cost_usd']:.4f}")
    return {"parts": parts, "tokens": {name: u[key] for name, key, _ in KINDS}, "cost": sum(parts.values()),
            "cli": r["total_cost_usd"], "seconds": r["duration_ms"] / 1000, "turns": r["num_turns"]}


def accepted(d):
    f = d / "check.txt"
    lines = f.read_text().strip().splitlines() if f.exists() else []
    return bool(lines) and lines[-1].startswith("OK")


def add(a, b):
    return {"parts": {k: a["parts"][k] + b["parts"][k] for k in a["parts"]}, "tokens": {k: a["tokens"][k] + b["tokens"][k] for k in a["tokens"]},
            "cost": a["cost"] + b["cost"], "cli": a["cli"] + b["cli"], "seconds": a["seconds"] + b["seconds"], "turns": a["turns"] + b["turns"]}


def auswerten(runs, tariff_path, out):
    runs, tariff = Path(runs), json.loads(Path(tariff_path).read_text())["perMillionTokens"]
    cells, total_cli, sessions = [], 0.0, 0
    for folder, task in NAMES.items():
        for bidder in BIDDERS:
            p, rows, started = tariff[bidder], [], {"zusammen": 0, "getrennt": 0}
            ok = {"zusammen": 0, "reparatur": 0, "getrennt": 0}
            for dz in sorted((runs / f"zusammen-{folder}" / bidder).glob("run-*"), key=lambda x: int(x.name[4:])):
                d1, d2 = runs / f"getrennt1-{folder}" / bidder / dz.name, runs / f"getrennt2-{folder}" / bidder / dz.name
                have = [(d / "result.json").exists() for d in (dz, d1, d2)]
                started["zusammen"] += have[0]
                started["getrennt"] += have[1]
                z = session(dz, p) if have[0] else None
                g1 = session(d1, p) if have[1] else None
                g2 = session(d2, p) if have[2] else None
                for s in (z, g1, g2):
                    if s:
                        total_cli, sessions = total_cli + s["cli"], sessions + 1
                az, a1, a2 = have[0] and accepted(dz), have[1] and accepted(d1), have[2] and accepted(d2)
                ok["zusammen"] += az
                ok["reparatur"] += a1
                ok["getrennt"] += a2
                if az and a1 and a2:
                    g = add(g1, g2)
                    diff = {k: g["parts"][k] - z["parts"][k] for k in g["parts"]}
                    assert abs(sum(diff.values()) - (g["cost"] - z["cost"])) < 1e-9, "the parts do not sum to the difference"
                    rows.append({"run": dz.name, "zusammen": z, "reparatur": g1, "bericht": g2, "getrennt": g, "difference": diff})
            if not started["zusammen"]:
                continue
            cell = {"task": task, "bidder": bidder, "started": started, "accepted": ok, "pairs": len(rows)}
            if rows:
                mz, mg = st.mean(r["zusammen"]["cost"] for r in rows), st.mean(r["getrennt"]["cost"] for r in rows)
                less = sum(r["zusammen"]["cost"] < r["getrennt"]["cost"] for r in rows)
                more = sum(r["zusammen"]["cost"] > r["getrennt"]["cost"] for r in rows)
                cell.update({
                    "cost": {"zusammen": round(mz, 4), "getrennt": round(mg, 4), "reparatur": round(st.mean(r["reparatur"]["cost"] for r in rows), 4),
                             "bericht": round(st.mean(r["bericht"]["cost"] for r in rows), 4), "zusammenOverGetrennt": round(mz / mg, 3)},
                    "seconds": {"zusammen": round(st.mean(r["zusammen"]["seconds"] for r in rows), 1), "getrennt": round(st.mean(r["getrennt"]["seconds"] for r in rows), 1)},
                    "turns": {"zusammen": round(st.mean(r["zusammen"]["turns"] for r in rows), 1), "getrennt": round(st.mean(r["getrennt"]["turns"] for r in rows), 1)},
                    "tokens": {arm: {k: round(st.mean(r[arm]["tokens"][k] for r in rows)) for k, _, _ in KINDS} for arm in ("zusammen", "getrennt")},
                    "differenceByKind": {k: round(st.mean(r["difference"][k] for r in rows), 5) for k, _, _ in KINDS},
                    "pairsZusammenCheaper": less, "pairsZusammenDearer": more,
                })
            cell["rows"] = [{"run": r["run"], "zusammen": round(r["zusammen"]["cost"], 4), "getrennt": round(r["getrennt"]["cost"], 4)} for r in rows]
            cells.append(cell)
    by = []
    for bidder in BIDDERS:
        mine = [c for c in cells if c["bidder"] == bidder and c["pairs"]]
        if not mine:
            continue
        pairs = sum(c["pairs"] for c in mine)
        less, more = sum(c["pairsZusammenCheaper"] for c in mine), sum(c["pairsZusammenDearer"] for c in mine)
        assert less + more <= pairs
        mz = sum(c["cost"]["zusammen"] * c["pairs"] for c in mine) / pairs
        mg = sum(c["cost"]["getrennt"] * c["pairs"] for c in mine) / pairs
        p = two_sided(less, more)
        by.append({"bidder": bidder, "pairs": pairs, "zusammenCheaper": less, "zusammenDearer": more, "signTestTwoSided": round(p, 4),
                   "zusammenOverGetrennt": round(mz / mg, 3), "saving": round(1 - mz / mg, 3),
                   "reading": "economy of scope" if p < 0.05 and less > more else "diseconomy of scope" if p < 0.05 else "none shown"})
    result = {"trial": 56, "cells": cells, "byBidder": by, "sum": {"sessions": sessions, "cli": round(total_cli, 4)}}
    Path(out).write_text(json.dumps(result, indent=1) + "\n")
    for c in cells:
        print(c["task"], c["bidder"], "started", c["started"], "accepted", c["accepted"], "pairs", c["pairs"],
              *(("cost", c["cost"], "cheaper/dearer", c["pairsZusammenCheaper"], c["pairsZusammenDearer"], "difference by kind", c["differenceByKind"]) if c["pairs"] else ()))
    for b in by:
        print(b)
    print("sum", result["sum"])
    return 0


if __name__ == "__main__":
    if len(sys.argv) == 4 and sys.argv[1] == "ziel":
        print(goal(sys.argv[2], sys.argv[3]))
    elif len(sys.argv) == 5 and sys.argv[1] == "auswerten":
        sys.exit(auswerten(*sys.argv[2:]))
    else:
        print(__doc__, file=sys.stderr)
        sys.exit(2)
