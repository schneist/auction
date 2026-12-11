#!/usr/bin/env python3
"""Figure 1 of the article: true surplus as a share of the optimum on the 80 large rounds, by rule and model, with
95 % intervals over rounds. No runs; reads the result files of trials 40, 42, 44 and 45.

    python3 agents/abbildung1.py OUT.json OUT.svg

A share is the sum of the surplus over the rounds a model has an answer in for every buyer, over the sum of the
optimum of those rounds. An interval is the 2.5 % and 97.5 % point of 10 000 draws of the rounds with replacement
(one generator a row, seeded with the row's name). Under pivot every round is at the optimum, so there is no
interval to draw.

Checks before anything is written (CLAUDE.md of ase, L#27): the shares are those the trials wrote in their
summaries; the queue is the 96.24 % of trial 40, from the exact means of its rounds; the intervals of trial 45
and of the series of trial 44, drawn there with another generator, are met within 0.1 points.
"""

from __future__ import annotations

import json
import random
import sys
from fractions import Fraction
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROWS = [("pivot", "haiku", "round42"), ("pivot", "sonnet", "round42"), ("pivot", "opus", "round42"), ("pivot", "gemini-hydrogen-low", "round44"),
        ("pay-as-bid", "haiku", "round42"), ("pay-as-bid", "sonnet", "round42"), ("pay-as-bid", "opus", "round42"), ("pay-as-bid", "gemini-hydrogen-low", "round44"),
        ("list-price", "haiku", "round45"), ("list-price", "sonnet", "round45"), ("list-price", "opus", "round45")]
GROUP = {"pivot": "pivotal", "pay-as-bid": "charged (pay-as-bid)", "list-price": "free (list prices)"}
NAME = {"haiku": "haiku", "sonnet": "sonnet", "opus": "opus", "gemini-hydrogen-low": "second provider, smallest"}
EARLIER = {("list-price", "haiku"): (99.85, 100.00), ("list-price", "sonnet"): (96.27, 98.68), ("list-price", "opus"): (97.95, 99.48),
           ("pay-as-bid", "gemini-hydrogen-low"): (98.49, 99.63)}          # README, trials 45 and 44
DRAWS = 10000


def share(pairs):
    return float(Fraction(100 * sum(a for a, _ in pairs), sum(b for _, b in pairs)))


def interval(pairs, seed):
    rng = random.Random(seed)
    n = len(pairs)
    drawn = sorted(share([pairs[rng.randrange(n)] for _ in range(n)]) for _ in range(DRAWS))
    return drawn[DRAWS * 25 // 1000], drawn[DRAWS * 975 // 1000 - 1]


def rows():
    files = {t: json.loads((HERE / t / "serie.json").read_text()) for t in {r[2] for r in ROWS}}
    out = []
    for rule, bidder, trial in ROWS:
        joint = [j for j in files[trial]["joint"] if j["rule"] == rule and j["bidder"] == bidder]
        assert len({j["round"] for j in joint}) == len(joint) and len(joint) in (79, 80), (rule, bidder, len(joint))
        pairs = [(j["surplus"], j["honestSurplus"]) for j in sorted(joint, key=lambda j: j["round"])]
        s = share(pairs)
        written = [x for x in files[trial]["summary"] if x["rule"] == rule and x["bidder"] == bidder and x["group"] == "alle"]
        assert len(written) == 1 and abs(written[0]["jointSurplusPct"] - s) < 0.005, ("probe: the share the trial wrote", rule, bidder, s, written)
        low, high = (s, s) if all(a == b for a, b in pairs) else interval(pairs, f"{rule}-{bidder}")
        if (rule, bidder) in EARLIER:
            e = EARLIER[(rule, bidder)]
            assert abs(low - e[0]) <= 0.1 and abs(high - e[1]) <= 0.1, ("probe: the interval of the earlier trial", rule, bidder, low, high, e)
        out.append({"rule": rule, "bidder": bidder, "rounds": len(pairs), "pct": round(s, 2), "low": round(low, 2), "high": round(high, 2)})
    return out


def queue():
    rounds = json.loads((HERE / "round40" / "vergleich.json").read_text())["rounds"]
    q = float(100 * sum(Fraction(r["queue"]["mean"]) for r in rounds) / sum(r["exchange"] for r in rounds))
    assert round(q, 2) == 96.24, ("probe: the queue of trial 40", q)
    return round(q, 2)


def svg(data, q):
    left, right, top, row_h, group_gap = 250, 560, 54, 24, 30
    lo, hi = 88.0, 100.0
    x = lambda v: left + (v - lo) * (right - left) / (hi - lo)                # noqa: E731
    ink, ink2, grid, axis, blue = "#191919", "#666666", "#e7e7e7", "#c2c2c2", "#257de0"
    parts, y, last = [], top, None
    ys = []
    for r in data:
        if r["rule"] != last:
            y += group_gap if last else 0
            parts.append(f'<text x="16" y="{y + 4}" font-weight="600" fill="{ink}">{GROUP[r["rule"]]}</text>')
            last = r["rule"]
            y += row_h
        ys.append(y)
        y += row_h
    bottom = y - row_h + 16
    head = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 760 {bottom + 44}" width="760" height="{bottom + 44}" '
            f'font-family="system-ui, -apple-system, \'Segoe UI\', sans-serif" font-size="13" role="img" '
            f'aria-label="True surplus as a share of the optimum by rule and model, with 95 % intervals over rounds">',
            f'<rect width="760" height="{bottom + 44}" fill="#ffffff"/>']
    for t in range(88, 101, 2):
        head.append(f'<line x1="{x(t):.1f}" y1="{top}" x2="{x(t):.1f}" y2="{bottom}" stroke="{grid}" stroke-width="1"/>')
        head.append(f'<text x="{x(t):.1f}" y="{bottom + 18}" text-anchor="middle" fill="{ink2}" font-size="12">{t}</text>')
    head.append(f'<line x1="{left}" y1="{bottom}" x2="{right}" y2="{bottom}" stroke="{axis}" stroke-width="1"/>')
    head.append(f'<text x="{(left + right) / 2}" y="{bottom + 36}" text-anchor="middle" fill="{ink2}" font-size="12">true surplus, % of the optimum</text>')
    head.append(f'<line x1="{x(q):.1f}" y1="{top - 8}" x2="{x(q):.1f}" y2="{bottom}" stroke="{ink2}" stroke-width="1.5" stroke-dasharray="4 3"/>')
    head.append(f'<text x="{x(q) - 6:.1f}" y="{top - 14}" text-anchor="end" fill="{ink2}" font-size="12">queue {q:.2f}</text>')
    head.append(f'<text x="{right + 20}" y="{top - 14}" fill="{ink2}" font-size="12">share [95 % interval]</text>')
    body = []
    for r, yy in zip(data, ys):
        label = f'{r["pct"]:.2f}' + ("" if r["low"] == r["high"] else f' [{r["low"]:.2f}; {r["high"]:.2f}]')
        body.append(f'<g><title>{GROUP[r["rule"]]}, {NAME[r["bidder"]]}: {label} % of the optimum, {r["rounds"]} rounds</title>')
        body.append(f'<text x="32" y="{yy + 4}" fill="{ink}">{NAME[r["bidder"]]}</text>')
        if r["low"] != r["high"]:
            body.append(f'<line x1="{x(max(lo, r["low"])):.1f}" y1="{yy}" x2="{x(r["high"]):.1f}" y2="{yy}" stroke="{blue}" stroke-width="2" stroke-linecap="round"/>')
        body.append(f'<circle cx="{x(r["pct"]):.1f}" cy="{yy}" r="4.5" fill="{blue}" stroke="#ffffff" stroke-width="2"/>')
        body.append(f'<text x="{right + 20}" y="{yy + 4}" fill="{ink}" style="font-variant-numeric: tabular-nums">{label}</text></g>')
    return "\n".join(head + parts + body + ["</svg>"]) + "\n"


def main(argv):
    data, q = rows(), queue()
    assert all(88.0 <= r["low"] for r in data), "an interval leaves the axis"
    Path(argv[1]).write_text(json.dumps({"queue": q, "draws": DRAWS, "rows": data}, indent=1, sort_keys=True) + "\n")
    Path(argv[2]).write_text(svg(data, q))
    for r in data:
        print(r)
    print("queue", q)


if __name__ == "__main__":
    main(sys.argv)
