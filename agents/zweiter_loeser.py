#!/usr/bin/env python3
"""A second solver for the optimum of the large rounds (open since trial 40: the optimum rested on agreeing runs of
one solver, HiGHS).

    python3 agents/zweiter_loeser.py SPEC OUT.json [FIRST LAST]

For every round of SPEC["round40"] (or the rounds FIRST..LAST-1 of the list) the clearing at the true orders is
solved once more by CBC (COIN-OR branch and cut, the package coinor-cbc of the distribution; another code base
than HiGHS): the model exchange.clear builds is written to a file in LP format by this script, CBC solves it with
both gaps at 0, and exchange.clear turns CBC's solution into an award as it does with its own solver's: exact
times, exact integer surplus, status "inexact" if that surplus is not the one the solver counted. The award is
then checked by exchange.check_clearing, which calls no solver.

Asserted on every round: CBC ends with "Optimal"; its award passes check_clearing; its surplus is the surplus of
the exchange's own clearing (HiGHS, solved here again) and the optimum trial 43 wrote for the round
(SPEC["optima"]). With SPEC["without"] the same for the clearing without each buyer, whose surplus the pivot
payments are made of.
"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import planer  # noqa: E402
import regeln  # noqa: E402
from auction import exchange  # noqa: E402

HIGHS = exchange._run_twice
LAST = {}


def lp_text(m):
    """The model in LP format: minimise cost, rows as they stand (a row with two different finite sides twice)."""
    def side(terms):
        return " ".join(f"{'+' if c >= 0 else '-'} {abs(c)!r} x{j}" for j, c in sorted(terms.items())) or "0 x0"
    out = ["Minimize", " obj: " + side({j: c for j, c in enumerate(m.cost) if c}), "Subject To"]
    for n, (lo, hi, terms) in enumerate(m.rows):
        if lo == hi:
            out.append(f" r{n}: {side(terms)} = {lo!r}")
            continue
        if lo > -m.inf:
            out.append(f" r{n}a: {side(terms)} >= {lo!r}")
        if hi < m.inf:
            out.append(f" r{n}b: {side(terms)} <= {hi!r}")
    out.append("Bounds")
    for j, (lo, hi) in enumerate(zip(m.lb, m.ub)):
        assert lo > -m.inf, "every variable has a lower bound"
        out.append(f" {lo!r} <= x{j} <= {hi!r}" if hi < m.inf else f" x{j} >= {lo!r}")
    whole = [j for j in range(len(m.lb)) if j not in getattr(m, "continuous", ())]
    out += ["General"] + [" " + " ".join(f"x{j}" for j in whole[k:k + 20]) for k in range(0, len(whole), 20)] + ["End", ""]
    return "\n".join(out)


def cbc(m, time_limit):
    """exchange._run_twice with CBC in place of HiGHS: (status, values, None, solver)."""
    with tempfile.TemporaryDirectory() as tmp:
        lp, sol = Path(tmp) / "m.lp", Path(tmp) / "m.sol"
        lp.write_text(lp_text(m))
        start = time.time()
        run = subprocess.run(["cbc", str(lp), "-threads", "1", "-ratioGap", "0", "-allowableGap", "0", "-integerTolerance", "1e-9",
                              "-primalTolerance", "1e-9", "-seconds", str(int(time_limit or 3600)), "-solve", "-solution", str(sol)],
                             capture_output=True, text=True)
        assert run.returncode == 0 and sol.exists(), run.stdout[-2000:] + run.stderr[-2000:]
        lines = sol.read_text().splitlines()
    head = lines[0]
    values = [0.0] * len(m.lb)
    for line in lines[1:]:
        parts = line.split()
        if parts[0] == "**":                                         # CBC marks a value outside its bounds
            parts = parts[1:]
        assert parts[1].startswith("x"), line
        values[int(parts[1][1:])] = float(parts[2])
    LAST.update(head=head, seconds=round(time.time() - start, 2), columns=len(m.lb), rows=len(m.rows))
    status = "optimal" if head.startswith("Optimal - objective value") else "inexact"
    return status, values, None, {"name": "cbc", "head": head}


def clear(bid_data, order_data, second):
    auction, bids, orders = regeln.load(bid_data, order_data)
    exchange._run_twice = cbc if second else HIGHS
    try:
        award = exchange.clear(auction, bids, orders, "r", "o")
    finally:
        exchange._run_twice = HIGHS
    return auction, bids, orders, award


def compare(rnd, order_data, label):
    """One clearing by both solvers; the row of the result."""
    auction, bids, orders, first = clear(rnd["bids"], order_data, False)
    _, _, _, second = clear(rnd["bids"], order_data, True)
    row = {"round": rnd["id"], "clearing": label, "highs": first["surplus"], "cbc": second["surplus"], "cbcStatus": second["status"],
           "cbcSeconds": LAST["seconds"], "columns": LAST["columns"], "rows": LAST["rows"],
           "sameAward": [(r["buyer"], r["order"], r["accepted"]) for r in first["orders"]] == [(r["buyer"], r["order"], r["accepted"]) for r in second["orders"]]}
    assert first["status"] == "optimal", (row, first["status"])
    assert second["status"] == "optimal", ("CBC ends optimal and its exact surplus is the one it counted", row, LAST["head"])
    issues = exchange.check_clearing(auction, bids, orders, "r", "o", second, "award")
    assert not issues, ("the award of the second solver passes the check without a solver", row, issues)
    assert second["surplus"] == first["surplus"], ("both solvers reach the same surplus", row)
    return row


def main(argv):
    if len(argv) not in (2, 4):
        print(__doc__, file=sys.stderr)
        return 2
    spec = json.loads(Path(argv[0]).read_text())
    spec40 = json.loads((HERE.parent / spec["round40"]).read_text())
    optima = {r["round"]: r["optimum"] for r in json.loads((HERE.parent / spec["optima"]).read_text())["rounds"]}
    rounds = planer.draw_gross(spec40)
    assert [r["id"] for r in rounds] == list(optima), "the rounds of trial 43, in its order"
    first, last = (int(argv[2]), int(argv[3])) if len(argv) == 4 else (0, len(rounds))
    rows = []
    for rnd in rounds[first:last]:
        row = compare(rnd, rnd["orders"], "all buyers")
        assert row["cbc"] == optima[rnd["id"]], ("the optimum trial 43 wrote", row, optima[rnd["id"]])
        rows.append(row)
        print(f"{rnd['id']:28} optimum {row['cbc']:6} by both, CBC {row['cbcSeconds']:7.2f} s, {row['columns']} columns, {row['rows']} rows", flush=True)
        if spec.get("without"):
            for n in range(len(rnd["orders"])):
                rows.append(compare(rnd, rnd["orders"][:n] + rnd["orders"][n + 1:], f"without buyer {n}"))
            print(f"{'':28} and without each of {len(rnd['orders'])} buyers", flush=True)
    Path(argv[1]).write_text(json.dumps({"spec": spec, "rows": rows, "summary": {
        "rounds": last - first, "clearings": len(rows), "allEqual": all(r["highs"] == r["cbc"] for r in rows),
        "sameAward": sum(r["sameAward"] for r in rows), "optimum": sum(r["cbc"] for r in rows if r["clearing"] == "all buyers"),
        "cbcSeconds": round(sum(r["cbcSeconds"] for r in rows), 1), "cbcSecondsMax": max(r["cbcSeconds"] for r in rows)}}, indent=1, sort_keys=True) + "\n")
    print(f"{len(rows)} clearings of {last - first} rounds: both solvers at the same surplus in every one; CBC {sum(r['cbcSeconds'] for r in rows):.0f} s in all")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
