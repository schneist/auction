"""Tables for a multi-item pilot report from run_multi.py results (P5).

  python3 pilot/report_multi.py RESULTS.json [RESULTS.json ...]

Prints, as Markdown: per configuration (variant, backend, start) and size the count of instances
solved to proven optimality (or within a set relative gap, status gap-limit), the MIP gap, spend relative to the split award and to the true cost of
the split allocation, and for variant B a per-instance comparison of the solver configurations.

The split award (multi.split_award) quotes each item with A/n of the overhead, so it is cheaper than
the true cost of the same allocation when a supplier serves only a few items; "split true" is that
true cost (multi.cost per supplier, overhead counted once), recomputed here from the seeds.
"""
from __future__ import annotations

import json
import statistics as st
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from pilot import cop, multi  # noqa: E402

SIZES = [(10, 10), (10, 30), (10, 50), (30, 10), (30, 30), (30, 50)]


def pct(v: float) -> str:
    return f"{100 * v:.0f}"


def split_true(seed: int, n_items: int, n_sup: int, overhead: float, cache: dict) -> int:
    k = (seed, n_items, n_sup, overhead)
    if k not in cache:
        ss = multi.suppliers(seed, n_items, n_sup, overhead)
        by = {f"s{i:02d}": s for i, s in enumerate(ss)}
        cache[k] = cop.cents(sum(multi.cost(by[b], q) for b, q in multi.split_allocation(ss).items()))
    return cache[k]


def main(paths: list[str]) -> int:
    runs = [r for p in paths for r in json.loads(Path(p).read_text())["runs"]]
    errors = [r for r in runs if "error" in r]
    runs = [r for r in runs if "error" not in r]
    cache: dict = {}
    for r in runs:
        r["splitTrue"] = split_true(r["seed"], r["items"], r["suppliers"], r["overhead"], cache)
        r["config"] = f"{r['backend']}:{r['start']}:{r.get('formulation', 'basic')}"

    print(f"{len(runs)} runs, {len(errors)} errors\n")
    print("| variant | solver | bids | suppliers × items | optimal (or within the set gap) | MIP gap, median | spend / split | spend / split true | split / split true | spend / winners' true cost |")
    print("|---|---|---|---|---|---|---|---|---|---|")
    g = defaultdict(list)
    for r in runs:
        g[(r["variant"], r["config"], r["policy"], r["suppliers"], r["items"])].append(r)
    configs = sorted({r["config"] for r in runs})
    for v in ("A", "B"):
        for c in configs:
            for p in ("total", "incremental"):
                cells = [g[(v, c, p, s, i)] for s, i in SIZES]
                if not all(cells):
                    continue

                def col(f, cells=cells):
                    return " / ".join(pct(st.median(f(r) for r in rs if "spend" in r)) for rs in cells)
                opt = " / ".join(str(sum(r["status"] in ("optimal", "gap-limit") for r in rs))
                                 + (f" ({sum('spend' not in r for r in rs)} none)" if any("spend" not in r for r in rs) else "")
                                 for rs in cells)
                gap = " / ".join(f"{100 * st.median(min(r['gap'], 9.99) for r in rs):.0f}" for rs in cells)
                print(f"| {v} | {c} | {p} | 10×10 / 10×30 / 10×50 / 30×10 / 30×30 / 30×50 | {opt} of {len(cells[0])} | {gap} % "
                      f"| {col(lambda r: r['spend'] / r['split'])} % | {col(lambda r: r['spend'] / r['splitTrue'])} % "
                      f"| {col(lambda r: r['split'] / r['splitTrue'])} % | {col(lambda r: r['spend'] / r['trueCost'])} % |")

    trace_tables(runs)

    inst = defaultdict(dict)
    for r in runs:
        if r["variant"] == "B" and "spend" in r:
            inst[(r["seed"], r["suppliers"], r["items"], r["policy"])][r["config"]] = r
    CONFIGS = sorted({c for d in inst.values() for c in d})
    inst = {k: d for k, d in inst.items() if all(c in d for c in CONFIGS)}
    if len(CONFIGS) < 2 or not inst:
        return 0
    print(f"\nVariant B, {len(inst)} instances solved by all {len(CONFIGS)} configurations; spend relative to the "
          "best of them, median / max, and the gap of that best spend to the best lower bound of them:\n")
    print("| bids | suppliers × items | " + " | ".join(CONFIGS) + " | best vs best bound, median / max |")
    print("|---|---|" + "---|" * len(CONFIGS) + "---|")
    rows = defaultdict(lambda: defaultdict(list))
    best_count = defaultdict(int)
    for (seed, s, i, p), d in inst.items():
        best = min(d[c]["spend"] for c in CONFIGS)
        bound = max([0.0] + [d[c]["spend"] * (1 - d[c]["gap"]) for c in CONFIGS
                             if d[c]["gap"] is not None and d[c]["gap"] < 1])
        for c in CONFIGS:
            rows[(p, s, i)][c].append(d[c]["spend"] / best)
            best_count[c] += d[c]["spend"] == best
        rows[(p, s, i)]["gap"].append(1 - bound / best)
    for p in ("total", "incremental"):
        for s, i in SIZES:
            r = rows[(p, s, i)]
            if not r:
                continue
            cells = " | ".join(f"{pct(st.median(r[c]))} / {pct(max(r[c]))} %" for c in CONFIGS)
            print(f"| {p} | {s}×{i} | {cells} | {pct(st.median(r['gap']))} / {pct(max(r['gap']))} % |")
    print(f"\nbest (ties count for each): {dict(best_count)}")
    return 0


def trace_tables(runs: list[dict]) -> None:
    """With --trace: per variant, bids and size, the median gap after t seconds (incumbent vs own
    bound; 100 % without an incumbent) and the incumbent relative to the best final spend of all
    configurations on that instance (thesis Table 6.5 style)."""
    traced = [r for r in runs if r.get("trace")]
    if not traced:
        return
    best = defaultdict(lambda: float("inf"))
    for r in runs:
        if "spend" in r:
            k = (r["variant"], r["seed"], r["suppliers"], r["items"], r["policy"])
            best[k] = min(best[k], r["spend"])
    marks = sorted({t["seconds"] for r in traced for t in r["trace"]})
    configs = sorted({r["config"] for r in traced})
    print("\nOver time (trace): median gap to the run's own bound, and median incumbent / best final spend "
          "of all configurations (no incumbent: gap 100 %, incumbent '-'), at " + " / ".join(f"{m:g}" for m in marks) + " s:\n")
    print("| variant | bids | suppliers × items | configuration | gap % | incumbent / best % |")
    print("|---|---|---|---|---|---|")
    g = defaultdict(list)
    for r in traced:
        g[(r["variant"], r["policy"], r["suppliers"], r["items"], r["config"])].append(r)
    for v in ("A", "B"):
        for p in ("total", "incremental"):
            for s, i in SIZES:
                for c in configs:
                    rs = g.get((v, p, s, i, c))
                    if not rs:
                        continue
                    gaps, qual = [], []
                    for m in marks:
                        gm, qm = [], []
                        for r in rs:
                            t = next((t for t in r["trace"] if t["seconds"] == m), None)
                            pr = t and t["primal"]
                            if not pr:
                                gm.append(1.0)
                                continue
                            du = t["dual"] if t["dual"] is not None else 0.0
                            gm.append(max(0.0, (pr - du) / abs(pr)))
                            qm.append(pr / best[(v, r["seed"], s, i, p)])
                        gaps.append(f"{100 * st.median(gm):.1f}")
                        qual.append(f"{100 * st.median(qm):.0f}" if len(qm) * 2 > len(rs) else "-")
                    print(f"| {v} | {p} | {s}×{i} | {c} | {' / '.join(gaps)} | {' / '.join(qual)} |")


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
