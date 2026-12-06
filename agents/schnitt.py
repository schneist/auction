"""What a cut into stages has to earn (trial 22): whole orders against stage lots, one auction with a timetable.

  schnitt.py SPEC OUT    SPEC (json, see round22/spec.json), OUT (json)

Run from the repository root. Positional paths only. Exit codes: 0 ok, 1 invalid input, 2 wrong usage.

A calculation, no solver and no runs. Measured: cost and seconds of a whole order by each bidder's own
loop (SPEC.whole, trial 20, every run accepted) and, per task, the share of the first stage in the cost
and in the seconds of opus' stage flow (SPEC.shares, trial 15), taken as the share h of the hard part.
Parameters: rates, the rates at which haiku and sonnet get the hard part accepted (opus 1; a rate of 0
means never: that bidder is offered neither the hard part nor the whole order), and cut, the share of work a cut adds to both stages (context built twice).

  whole lot by b     cost and seconds of b's whole order, divided by b's rate (until accepted: a failed
                     order is done again as a whole).
  stage lots b1, b2  hard part by b1: h x whole(b1) x (1 + cut) / rate(b1); easy part by b2:
                     (1 - h) x whole(b2) x (1 + cut). Only the hard part can fail.

Three auctions with a timetable as in zeitplan.py (bidder per lot and the order of the scarce bidder's
lots, smallest sum of payments and waiting): whole lots only, stage lots only, both. Means over every
way of giving the counts of a profile to the orders and over the profiles.
"""

from __future__ import annotations

import itertools
import math
import json
import sys
from pathlib import Path


def best(options, rates, at_once, scarce):
    """options: per order a list of plans (tuples of (bidder, price, seconds)). Returns (sum, scarce lots, cut orders)."""
    top = None
    for combo in itertools.product(*options):
        base = sum(x[1] for plan in combo for x in plan)
        fixed = sum(r * sum(x[2] for x in plan) for r, plan in zip(rates, combo))
        if top is not None and base + fixed >= top[0] - 1e-12:
            continue  # waiting for the scarce bidder only adds to this
        jobs = [(i, k) for i, plan in enumerate(combo) for k, x in enumerate(plan) if x[0] == scarce]
        for seq in itertools.permutations(jobs):
            free = [0.0] * at_once
            done = [0.0] * len(combo)
            nxt = [0] * len(combo)
            ok = True

            def advance(i):
                while nxt[i] < len(combo[i]) and combo[i][nxt[i]][0] != scarce:
                    done[i] += combo[i][nxt[i]][2]
                    nxt[i] += 1
            for i in range(len(combo)):
                advance(i)
            for i, k in seq:
                if nxt[i] != k:
                    ok = False
                    break
                done[i] = max(done[i], free[0]) + combo[i][k][2]
                free[0] = done[i]
                free.sort()
                nxt[i] += 1
                advance(i)
            if not ok:
                continue
            s = base + sum(r * d for r, d in zip(rates, done))
            if top is None or s < top[0] - 1e-12:
                top = (s, len(jobs), sum(1 for plan in combo if len(plan) > 1))
    return top


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print(__doc__, file=sys.stderr)
        return 2
    path = Path(argv[0])
    spec = json.loads(path.read_text(encoding="utf-8"))
    scarce, per_hour = spec["scarce"]["bidder"], spec["waiting"]["usdPerHour"]
    cells = json.loads((path.parent / spec["whole"]).read_text(encoding="utf-8"))["cells"]
    tasks = list(spec["shares"])
    whole = {t: {c["bidder"]: (c["cost"]["mean"], c["seconds"]["mean"]) for c in cells if c["task"] == t} for t in tasks}
    if any(c["accepted"] != c["runs"] for c in cells) or any(len(whole[t]) < 2 for t in tasks):
        print("error: SPEC.whole needs every task with every run accepted", file=sys.stderr)
        return 1
    share = {}
    for t in tasks:
        a = json.loads((path.parent / spec["shares"][t] / "attributes.json").read_text(encoding="utf-8"))[scarce]
        st = list(a)
        # the stage with the larger cost is the hard part
        hard = max(st, key=lambda s: a[s]["costPerAttempt"])
        share[t] = (a[hard]["costPerAttempt"] / sum(a[s]["costPerAttempt"] for s in st),
                    a[hard]["secondsPerAttempt"] / sum(a[s]["secondsPerAttempt"] for s in st))
    bidders = sorted(whole[tasks[0]])

    def rate_of(b, q):
        return 1.0 if b == scarce else q[0] if b == "haiku" else q[1]

    def lots(t, q, cut):
        w, s = [], []
        hc, hs = share[t]
        for b in bidders:
            c, sec = whole[t][b]
            if rate_of(b, q) > 0:
                w.append(((b, c / rate_of(b, q), sec / rate_of(b, q)),))
        for b1, b2 in itertools.product(bidders, repeat=2):
            c1, s1 = whole[t][b1]
            c2, s2 = whole[t][b2]
            if rate_of(b1, q) > 0:
                s.append(((b1, hc * c1 * (1 + cut) / rate_of(b1, q), hs * s1 * (1 + cut) / rate_of(b1, q)),
                      (b2, (1 - hc) * c2 * (1 + cut), (1 - hs) * s2 * (1 + cut))))
        return w, s

    rows = []
    for at_once, q, cut in itertools.product(spec["scarce"]["atOnce"], spec["rates"], spec["cut"]):
        per_task = {t: lots(t, q, cut) for t in tasks}
        acc = {"whole": 0.0, "stages": 0.0, "both": 0.0, "cutOrders": 0.0, "scarceLots": 0.0}
        n = 0
        for counts in spec["waiting"]["profiles"]:
            ways = list(itertools.permutations(counts))
            if len(ways) != math.factorial(len(counts)):
                print("error: a profile of waiting machines does not count with all its orders (weights of the profiles differ)", file=sys.stderr)
                return 1
            for way in ways:
                rates = [c * per_hour / 3600 for c in way]
                w = best([per_task[t][0] for t in tasks], rates, at_once, scarce)
                s = best([per_task[t][1] for t in tasks], rates, at_once, scarce)
                b = best([per_task[t][0] + per_task[t][1] for t in tasks], rates, at_once, scarce)
                if b[0] > min(w[0], s[0]) + 1e-9:
                    print("error: the auction over both kinds of lots is worse than over one", file=sys.stderr)
                    return 1
                acc["whole"] += w[0]
                acc["stages"] += s[0]
                acc["both"] += b[0]
                acc["cutOrders"] += b[2]
                acc["scarceLots"] += b[1]
                n += 1
        rows.append({"atOnce": at_once, "haiku": q[0], "sonnet": q[1], "cut": cut, **{k: round(v / n, 6) for k, v in acc.items()},
                     "gainOfCut": round(acc["whole"] / acc["both"] - 1, 4), "stagesOverWhole": round(acc["stages"] / acc["whole"] - 1, 4)})
    out = Path(argv[1])
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({"hardShare": {t: [round(x, 4) for x in share[t]] for t in tasks}, "rows": rows}, indent=2) + "\n", encoding="utf-8")
    print("hard share (cost, seconds):", {t: [round(x, 2) for x in share[t]] for t in tasks})
    print("at once haiku sonnet   cut    whole   stages (over whole)     both  gain of cut  orders cut  scarce lots")
    for r in rows:
        print(f"{r['atOnce']:7} {r['haiku']:5} {r['sonnet']:6} {r['cut']:5}  {r['whole']:.4f}  {r['stages']:.4f} {r['stagesOverWhole'] * 100:+7.1f}%  {r['both']:.4f} {r['gainOfCut'] * 100:10.1f}%  "
              f"{r['cutOrders']:10.2f} {r['scarceLots']:12.2f}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
