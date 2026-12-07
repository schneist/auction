"""Compare the configurations of P7 (500 s), P8 and P9 (60 s) per instance.

  python3 pilot/compare_bounds.py p7.json p8.json p9.json

Per variant, bids and size: proven optimal (or within the set gap) of 10, median / max MIP gap at the
end, and spend relative to the best spend of all configurations on that instance (median / max).
Also checks that no award called optimal costs more than another award for the same instance.
"""
import json
import statistics as st
import sys
from collections import defaultdict

SIZES = [(10, 10), (10, 30), (10, 50), (30, 10), (30, 30), (30, 50)]


def main(paths):
    runs = []
    for p in paths:
        tag = p.split("/")[-1][:2].upper()
        for r in json.load(open(p))["runs"]:
            if "spend" in r:
                limit = r["settings"]["trace"][-1] if r.get("settings") and r["settings"].get("trace") else None
                r["config"] = f"{tag} {r['backend']}:{r['start']}:{r.get('formulation', 'basic')} {limit:g} s"
                runs.append(r)
    key = lambda r: (r["variant"], r["seed"], r["suppliers"], r["items"], r["policy"])
    best = defaultdict(lambda: float("inf"))
    for r in runs:
        best[key(r)] = min(best[key(r)], r["spend"])
    wrong = [r for r in runs if r["status"] == "optimal" and r["spend"] > best[key(r)]]
    print(f"{len(runs)} runs; awards called optimal that cost more than another award: {len(wrong)}")
    for r in wrong:
        print("  ", r["config"], key(r), r["spend"], best[key(r)])
    configs = sorted({r["config"] for r in runs})
    g = defaultdict(list)
    for r in runs:
        g[(r["variant"], r["policy"], r["suppliers"], r["items"], r["config"])].append(r)
    print("\n| variant | bids | suppliers × items | configuration | optimal or within gap | gap median / max | spend / best, median / max |")
    print("|---|---|---|---|---|---|---|")
    for v in ("A", "B"):
        for pol in ("total", "incremental"):
            for s, i in SIZES:
                for c in configs:
                    rs = g.get((v, pol, s, i, c))
                    if not rs:
                        continue
                    ok = sum(r["status"] in ("optimal", "gap-limit") for r in rs)
                    gaps = [r["gap"] if r["gap"] is not None else 1.0 for r in rs]
                    rel = [r["spend"] / best[key(r)] for r in rs]
                    print(f"| {v} | {pol} | {s}×{i} | {c} | {ok} | {100 * st.median(gaps):.1f} / {100 * max(gaps):.1f} % "
                          f"| {100 * st.median(rel):.1f} / {100 * max(rel):.1f} % |")


if __name__ == "__main__":
    main(sys.argv[1:])
