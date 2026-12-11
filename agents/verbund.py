#!/usr/bin/env python3
"""Trial 56: is there an economy of scope between the two stages of an order (repair, then report)?

One session of the model's own loop does both stages (arm zusammen, as eigen.sh in trial 20); against it two fresh
sessions in the same harness, the first with the repair as its goal, the second with the report, in the work
directory the first one left (arm getrennt). The two goals are the two halves of the goal of TASK/ganz.flow.json.

    verbund.py ziel TASK zusammen|reparatur|bericht       prints the goal of a session
    verbund.py auswerten [--readme README.md] RUNS TARIFF OUT.json     RUNS as verbund.sh writes it

Cost is counted by TARIFF (5-minute cache write) as in trials 20 and 31; on every session the cost with the cache
write at twice the input price must be what the CLI reports (a second way; the script stops if not). A pair is a
run number of a task and bidder whose two arms were started at the same moment; pairs count where both arms are
accepted by TASK/check.sh. The difference getrennt less zusammen is split by kind of token, and the parts must
sum to it. Reading, fixed before the series: an economy of scope for a bidder if zusammen costs less than getrennt
in the pairs by the exact sign test (two-sided, p < 0.05); its size is 1 - zusammen / getrennt over the means.

Added after the series (2026-12-11), the counting of pairs and the reading unchanged: the means of a bidder are
taken over its pairs themselves, not over the rounded means of its cells; the exact p; by bidder the acceptance
by arm, the stages alone, the seconds and the shares of the difference by kind of token; the tables of the
README's section on trial 56 (`tables`), which --readme checks against that file (ase L#53).

Added after an independent reader (2026-12-11, `further`): every session wrote to the one-hour cache, so the price
charged is the CLI's count, and the pairs are counted at that price too; the run as the unit (pairs of a run
summed); the calls the harness refused, by arm; run 1 against runs 2 to 10; and the fixed part of a session of
trial 31 (`round31/mehrere.json`) beside the difference here.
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
            "cli": r["total_cost_usd"], "seconds": r["duration_ms"] / 1000, "turns": r["num_turns"],
            "refused": len(r.get("permission_denials", [])), "writeOneHour": u.get("cache_creation", {}).get("ephemeral_1h_input_tokens", 0)}


def accepted(d):
    f = d / "check.txt"
    lines = f.read_text().strip().splitlines() if f.exists() else []
    return bool(lines) and lines[-1].startswith("OK")


def add(a, b):
    return {"parts": {k: a["parts"][k] + b["parts"][k] for k in a["parts"]}, "tokens": {k: a["tokens"][k] + b["tokens"][k] for k in a["tokens"]},
            "cost": a["cost"] + b["cost"], "cli": a["cli"] + b["cli"], "seconds": a["seconds"] + b["seconds"], "turns": a["turns"] + b["turns"],
            "refused": a["refused"] + b["refused"], "writeOneHour": a["writeOneHour"] + b["writeOneHour"]}


def further(full, every):
    """Counts an independent reader asked for after the series; the pairs and the reading are unchanged."""
    out = {}
    lines = {x["bidder"]: x["cost"]["fixed"] for x in json.loads((Path(__file__).resolve().parent / "round31/mehrere.json").read_text())["lines"]}
    for bidder, rows in full.items():
        if not rows:
            continue
        less = sum(r["zusammen"]["cli"] < r["getrennt"]["cli"] for r in rows)
        more = sum(r["zusammen"]["cli"] > r["getrennt"]["cli"] for r in rows)
        runs = sorted({r["run"] for r in rows}, key=lambda x: int(x[4:]))
        by_run = {basis: [(sum(r["zusammen"][basis] for r in rows if r["run"] == x), sum(r["getrennt"][basis] for r in rows if r["run"] == x)) for x in runs] for basis in ("cost", "cli")}
        run_less = {basis: sum(z < g for z, g in v) for basis, v in by_run.items()}
        run_more = {basis: sum(z > g for z, g in v) for basis, v in by_run.items()}
        started = every[bidder]
        ratio = lambda sel: round(sum(z["cli"] for run, z, g1, g2 in started if sel(run)) / sum(g1["cli"] + g2["cli"] for run, z, g1, g2 in started if sel(run)), 3)
        arm = lambda i: [x[i] for x in started]
        not_accepted = [g2 for run, z, g1, g2 in started if not g2["accepted"]]
        cell = {"priceCharged": {"pairs": len(rows), "zusammenCheaper": less, "zusammenDearer": more, "signTestTwoSidedExact": two_sided(less, more),
                                 "saving": round(1 - sum(r["zusammen"]["cli"] for r in rows) / sum(r["getrennt"]["cli"] for r in rows), 3)},
                "byRun": {"runs": len(runs), "zusammenCheaper": run_less, "zusammenDearer": run_more,
                          "signTestTwoSidedExact": {basis: two_sided(run_less[basis], run_more[basis]) for basis in run_less}},
                "refusedCallsASession": {"zusammen": round(st.mean(x["refused"] for x in arm(1)), 2), "reparatur": round(st.mean(x["refused"] for x in arm(2)), 2),
                                         "bericht": round(st.mean(x["refused"] for x in arm(3)), 2),
                                         "sessionsWithARefusedCall": sum(x["refused"] > 0 for i in (1, 2, 3) for x in arm(i)), "sessions": 3 * len(started)},
                "reportSessionsNotAccepted": {"sessions": len(not_accepted), "withARefusedCall": sum(x["refused"] > 0 for x in not_accepted)},
                "allStartedPairsAtThePriceCharged": {"run1": ratio(lambda x: x == "run-1"), "runs2To10": ratio(lambda x: x != "run-1"), "all": ratio(lambda x: True)},
                "writeTokens": {"all": sum(x["tokens"]["cacheWrite"] for i in (1, 2, 3) for x in arm(i)), "oneHour": sum(x["writeOneHour"] for i in (1, 2, 3) for x in arm(i))}}
        if bidder in lines:
            diff = st.mean(r["getrennt"]["cost"] - r["zusammen"]["cost"] for r in rows)
            cell["fixedPartOfTrial31"] = {"fixed": lines[bidder], "difference": round(diff, 4), "share": round(lines[bidder] / diff, 3)}
        out[bidder] = cell
    return out


def pct(x):
    return f"{100 * x:.1f} %"


def tables(result):
    """The rows of the README's tables on trial 56."""
    by = result["byBidder"]
    lines = ["| bidder | pairs | `zusammen` cheaper | dearer | exact sign test, two-sided | `zusammen`, USD | `getrennt`, USD | ratio | saving |", "|---|---|---|---|---|---|---|---|---|"]
    for b in by:
        lines.append(f"| {b['bidder']} | {b['pairs']} | {b['zusammenCheaper']} | {b['zusammenDearer']} | p = {b['signTestTwoSidedExact']:.1e} | {b['cost']['zusammen']:.4f} | "
                     f"{b['cost']['getrennt']:.4f} | {b['zusammenOverGetrennt']:.3f} | {pct(b['saving'])} |")
    lines += ["| task | bidder | pairs | `zusammen`, USD | `getrennt`, USD | ratio |", "|---|---|---|---|---|---|"]
    for c in result["cells"]:
        if c["pairs"]:
            lines.append(f"| {c['task']} | {c['bidder']} | {c['pairs']} | {c['cost']['zusammen']:.4f} | {c['cost']['getrennt']:.4f} | {c['cost']['zusammenOverGetrennt']:.3f} |")
    lines += ["| bidder | repair alone, USD | report alone, USD | both in one session, USD | the report as a second stage (one session less the repair alone), USD | of the report alone |", "|---|---|---|---|---|---|"]
    for b in by:
        c = b["cost"]
        lines.append(f"| {b['bidder']} | {c['reparatur']:.4f} | {c['bericht']:.4f} | {c['zusammen']:.4f} | {c['reportAsSecondStage']:.4f} | {pct(c['reportAsSecondStageOverAlone'])} |")
    lines += ["| bidder | difference `getrennt` less `zusammen`, USD | output | cache write | cache read | cache, both | input |", "|---|---|---|---|---|---|---|"]
    for b in by:
        d = b["differenceShareByKind"]
        lines.append(f"| {b['bidder']} | {b['cost']['difference']:.4f} | {pct(d['output'])} | {pct(d['cacheWrite'])} | {pct(d['cacheRead'])} | {pct(d['cache'])} | {pct(d['input'])} |")
    lines += ["| bidder | `zusammen` accepted | repair session green | `getrennt` accepted (repair and report) | seconds `zusammen` | seconds `getrennt`, both sessions |", "|---|---|---|---|---|---|"]
    for b in by:
        a, n = b["accepted"], b["started"]
        lines.append(f"| {b['bidder']} | {a['zusammen']} of {n['zusammen']} | {a['reparatur']} of {n['getrennt']} | {a['getrennt']} of {n['getrennt']} | {b['seconds']['zusammen']:.1f} | {b['seconds']['getrennt']:.1f} |")
    f = result["further"]
    lines += ["| bidder | pairs | `zusammen` cheaper at the price charged | exact sign test, two-sided | saving at the price charged | runs | runs with `zusammen` cheaper, by the tariff | at the price charged | exact sign test, two-sided |",
              "|---|---|---|---|---|---|---|---|---|"]
    for bidder, c in f.items():
        pc, r = c["priceCharged"], c["byRun"]
        assert r["zusammenCheaper"]["cost"] == r["zusammenCheaper"]["cli"], "one test for the runs by both counts"
        lines.append(f"| {bidder} | {pc['pairs']} | {pc['zusammenCheaper']} | p = {pc['signTestTwoSidedExact']:.1e} | {pct(pc['saving'])} | {r['runs']} | {r['zusammenCheaper']['cost']} | {r['zusammenCheaper']['cli']} | "
                     f"p = {r['signTestTwoSidedExact']['cli']:.4f} |")
    lines += ["| bidder | calls the harness refused, a session: `zusammen` | repair session | report session | sessions with a refused call | report sessions not accepted | of them with a refused call |",
              "|---|---|---|---|---|---|---|"]
    for bidder, c in f.items():
        d, n = c["refusedCallsASession"], c["reportSessionsNotAccepted"]
        lines.append(f"| {bidder} | {d['zusammen']:.2f} | {d['reparatur']:.2f} | {d['bericht']:.2f} | {d['sessionsWithARefusedCall']} of {d['sessions']} | {n['sessions']} | {n['withARefusedCall']} |")
    lines += ["| bidder | all started pairs at the price charged, ratio: run 1 | runs 2 to 10 | all runs | tokens written to the cache | of them for one hour |", "|---|---|---|---|---|---|"]
    for bidder, c in f.items():
        a, w = c["allStartedPairsAtThePriceCharged"], c["writeTokens"]
        lines.append(f"| {bidder} | {a['run1']:.3f} | {a['runs2To10']:.3f} | {a['all']:.3f} | {w['all']} | {w['oneHour']} |")
    lines += ["| bidder | fixed part of a session in trial 31, USD | difference `getrennt` less `zusammen` here, USD | the fixed part over the difference |", "|---|---|---|---|"]
    for bidder, c in f.items():
        if "fixedPartOfTrial31" in c:
            x = c["fixedPartOfTrial31"]
            lines.append(f"| {bidder} | {x['fixed']:.4f} | {x['difference']:.4f} | {pct(x['share'])} |")
    return lines


def auswerten(runs, tariff_path, out, readme=None):
    runs, tariff = Path(runs), json.loads(Path(tariff_path).read_text())["perMillionTokens"]
    cells, total_cli, sessions, full, every = [], 0.0, 0, {b: [] for b in BIDDERS}, {b: [] for b in BIDDERS}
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
                if all(have):
                    every[bidder].append((dz.name, z, g1, dict(g2, accepted=bool(a2))))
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
            full[bidder] += rows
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
        rows = full[bidder]
        assert len(rows) == pairs
        mean = {arm: st.mean(r[arm]["cost"] for r in rows) for arm in ("zusammen", "getrennt", "reparatur", "bericht")}
        mz, mg = mean["zusammen"], mean["getrennt"]
        diff = {k: st.mean(r["difference"][k] for r in rows) for k, _, _ in KINDS}
        assert abs(sum(diff.values()) - (mg - mz)) < 1e-9, "the parts do not sum to the difference"
        second = mz - mean["reparatur"]
        p = two_sided(less, more)
        by.append({"bidder": bidder, "pairs": pairs, "zusammenCheaper": less, "zusammenDearer": more, "signTestTwoSided": round(p, 4),
                   "signTestTwoSidedExact": p,
                   "zusammenOverGetrennt": round(mz / mg, 3), "saving": round(1 - mz / mg, 3),
                   "cost": {**{arm: round(v, 4) for arm, v in mean.items()}, "difference": round(mg - mz, 4), "reportAsSecondStage": round(second, 4),
                            "reportAsSecondStageOverAlone": round(second / mean["bericht"], 3)},
                   "differenceShareByKind": {**{k: round(v / (mg - mz), 3) for k, v in diff.items()}, "cache": round((diff["cacheWrite"] + diff["cacheRead"]) / (mg - mz), 3)},
                   "started": {arm: sum(c["started"][arm] for c in cells if c["bidder"] == bidder) for arm in ("zusammen", "getrennt")},
                   "accepted": {arm: sum(c["accepted"][arm] for c in cells if c["bidder"] == bidder) for arm in ("zusammen", "reparatur", "getrennt")},
                   "seconds": {arm: round(st.mean(r[arm]["seconds"] for r in rows), 1) for arm in ("zusammen", "getrennt")},
                   "reading": "economy of scope" if p < 0.05 and less > more else "diseconomy of scope" if p < 0.05 else "none shown"})
    result = {"trial": 56, "cells": cells, "byBidder": by, "sum": {"sessions": sessions, "cli": round(total_cli, 4)}, "further": further(full, every)}
    Path(out).write_text(json.dumps(result, indent=1) + "\n")
    for c in cells:
        print(c["task"], c["bidder"], "started", c["started"], "accepted", c["accepted"], "pairs", c["pairs"],
              *(("cost", c["cost"], "cheaper/dearer", c["pairsZusammenCheaper"], c["pairsZusammenDearer"], "difference by kind", c["differenceByKind"]) if c["pairs"] else ()))
    for b in by:
        print(b)
    print("sum", result["sum"])
    lines = tables(result)
    print("\n".join(lines))
    if readme:
        text = Path(readme).read_text().split("\n")
        missing = [x for x in lines if x not in text]
        assert not missing, f"not in {readme}: {missing}"
        print(f"the {len(lines)} rows of the tables stand in {readme}")
    return 0


if __name__ == "__main__":
    if len(sys.argv) == 4 and sys.argv[1] == "ziel":
        print(goal(sys.argv[2], sys.argv[3]))
    elif len(sys.argv) == 5 and sys.argv[1] == "auswerten":
        sys.exit(auswerten(*sys.argv[2:]))
    elif len(sys.argv) == 7 and sys.argv[1:3] == ["auswerten", "--readme"]:
        sys.exit(auswerten(*sys.argv[4:], readme=sys.argv[3]))
    else:
        print(__doc__, file=sys.stderr)
        sys.exit(2)
