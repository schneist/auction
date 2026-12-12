#!/usr/bin/env python3
"""Trial 59: what the exchange gains over a queue, split in two. A calculation, no clearing, no model call.

    python3 agents/preisfindung.py rechnen agents/round40/spec.json agents/round59/nach-wert.json
    python3 agents/preisfindung.py [--readme README.md] OUT.json

Reads, for the 80 rounds of trial 40, the queue (`round40/vergleich.json`: first come, first served at list prices,
the mean of 200 drawn orders of arrival) and the clearing at list prices at the true orders
(`round43/listenpreis.json`: all orders cleared at once as if no supplier gave a discount). `rechnen` adds a third
way, the queue served in the order of the true worth of the orders, highest first (ties in the order of the
round's file): the same queue, each order for itself at list prices, but the order of service comes from what the
orders are worth. Every surplus is the true worth of the orders done less their waiting less what the suppliers'
bids really ask, so the four are on one scale. For a group of rounds, in points of the optimum:

    optimum less queue = (optimum less clearing at list prices)
                       + (clearing at list prices less queue by worth)
                       + (queue by worth less queue)

- the first part is what the clearing gains by seeing the discount;
- the second part compares two ways that both know the worth and decide at list prices: the clearing decides on
  all orders at once, the queue by worth one order after the other, each for itself;
- the third part compares two queues that differ in the order of service alone: by worth, or as the orders arrive.

Checks of `rechnen`: the rounds are those of trial 40 (the number of orders of every round; for the first round of
every setting the queue by arrival, drawn again with the same generator, is the mean trial 40 wrote); by hand one
supplier with room for one report at 40, two buyers with a report worth 90 and 50: by worth 50, by arrival
(50 + 10) / 2 = 30; no round by worth is above its optimum.

An interval is the 2.5 % and 97.5 % point of 10 000 draws of the rounds of the group with replacement (one
generator a row, seeded with the row's name), as in `abbildung1.py`.

Checks before anything is written (CLAUDE.md of ase, L#27; a second way to every share): the queue of every setting
and of all rounds is what trial 40 wrote (96.24 % over all), the clearing at list prices what trial 43 wrote
(99.56 % over all, 99.07 % on the rounds with a discount); the optimum of every round is the same in both files;
without a discount the clearing at list prices is the optimum in every round, so the first part is nothing there;
the three parts sum to the whole exactly (fractions).
"""

from __future__ import annotations

import json
import random
import sys
from fractions import Fraction
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
DRAWS = 10000
# name, what it holds, the settings of trial 40 in it
GROUPS = [("without a discount", lambda c: c.endswith("kein-rabatt")),
          ("with a discount", lambda c: c.endswith("grosser-rabatt")),
          ("8 to 12 buyers, one place, no discount", lambda c: c == "gross-1p-kein-rabatt"),
          ("8 to 12 buyers, one place, discount", lambda c: c == "gross-1p-grosser-rabatt"),
          ("all", lambda c: True)]
# typed from the README of trials 40 and 43, a second way: queue by setting and over all; clearing at list prices over all and with a discount
QUEUE_40 = {"klein-1p-kein-rabatt": 95.4, "klein-1p-grosser-rabatt": 98.3, "klein-3p-kein-rabatt": 96.8, "klein-3p-grosser-rabatt": 97.6,
            "gross-1p-kein-rabatt": 94.0, "gross-1p-grosser-rabatt": 95.4, "gross-3p-kein-rabatt": 97.5, "gross-3p-grosser-rabatt": 97.2}
QUEUE_ALL, LIST_ALL, LIST_DISCOUNT = 96.24, 99.56, 99.07


def load():
    queue = json.loads((HERE / "round40" / "vergleich.json").read_text())["rounds"]
    lists = json.loads((HERE / "round43" / "listenpreis.json").read_text())["rounds"]
    by = {r["round"]: r for r in lists}
    worth = {r["round"]: r for r in json.loads((HERE / "round59" / "nach-wert.json").read_text())["rounds"]}
    rows = []
    for q in queue:
        name = f"{q['config']}-{q['round']}"
        at_list = by[name]
        assert at_list["optimum"] == q["exchange"], ("probe: the optimum of the round in both files", name)
        mean = Fraction(q["queue"]["mean"])
        assert mean <= q["exchange"] and at_list["listSurplus"] <= q["exchange"], ("probe: nothing above the optimum", name)
        if q["config"].endswith("kein-rabatt"):
            assert at_list["listSurplus"] == q["exchange"], ("probe: without a discount the clearing at list prices is the optimum", name)
        assert worth[name]["orders"] == q["orders"] and worth[name]["surplus"] <= q["exchange"], ("probe: the queue by worth", name)
        rows.append({"round": name, "config": q["config"], "optimum": q["exchange"], "list": at_list["listSurplus"], "queue": mean, "byWorth": worth[name]["surplus"],
                     "atOptimum": q["queue"]["atOptimum"], "arrivals": q["queue"]["orders of arrival"]})
    assert len(rows) == 80 and len({r["round"] for r in rows}) == 80, len(rows)
    return rows


def points(rows, key):
    """key(row) as points of the optimum of the rows."""
    return float(Fraction(100) * sum(key(r) for r in rows) / sum(r["optimum"] for r in rows))


def interval(rows, key, seed):
    rng, n = random.Random(seed), len(rows)
    drawn = sorted(points([rows[rng.randrange(n)] for _ in range(n)], key) for _ in range(DRAWS))
    return drawn[DRAWS * 25 // 1000], drawn[DRAWS * 975 // 1000 - 1]


def split(name, rows):
    whole, seen = (lambda r: r["optimum"] - r["queue"]), (lambda r: r["optimum"] - r["list"])
    joint, order = (lambda r: r["list"] - r["byWorth"]), (lambda r: r["byWorth"] - r["queue"])
    total = sum(whole(r) for r in rows)
    assert total == sum(seen(r) for r in rows) + sum(joint(r) for r in rows) + sum(order(r) for r in rows), "the three parts do not sum to the whole"
    out = {"group": name, "rounds": len(rows), "queuePct": round(points(rows, lambda r: r["queue"]), 2), "byWorthPct": round(points(rows, lambda r: r["byWorth"]), 2),
           "listPct": round(points(rows, lambda r: r["list"]), 2)}
    worth = lambda r: r["list"] - r["queue"]
    for key, f in (("whole", whole), ("discountSeen", seen), ("joint", joint), ("order", order), ("worth", worth)):
        lo, hi = interval(rows, f, f"{name}-{key}")
        out.update({key: round(points(rows, f), 2), key + "Low": round(lo, 2), key + "High": round(hi, 2), key + "Share": round(float(100 * sum(f(r) for r in rows) / total), 1)})
    out.update({"roundsByWorthAboveQueue": sum(r["byWorth"] > r["queue"] for r in rows), "roundsByWorthAtQueue": sum(r["byWorth"] == r["queue"] for r in rows),
                "roundsByWorthBelowQueue": sum(r["byWorth"] < r["queue"] for r in rows),
                "roundsByWorthBelowList": sum(r["byWorth"] < r["list"] for r in rows), "roundsByWorthAtList": sum(r["byWorth"] == r["list"] for r in rows),
                "roundsByWorthAboveList": sum(r["byWorth"] > r["list"] for r in rows),
                "arrivalsAtOptimum": sum(r["atOptimum"] for r in rows), "arrivals": sum(r["arrivals"] for r in rows)})
    return out


def rechnen(spec_path, out):
    """The queue served in the order of the true worth, highest first, on the rounds of trial 40."""
    import regeln
    import vergleich
    import copy
    spec = json.loads(Path(spec_path).read_text())
    # by hand: room for one report at 40, worth 90 and 50
    bid = copy.deepcopy(regeln.BIDS[1])
    bid["items"]["bericht"]["price"], bid["items"]["bericht"]["max"], bid["rules"] = 40, 1, []
    data = [{"auction": regeln.AUCTION["id"], "buyer": f"kunde-{k}", "orders": [{"id": "o", "workflow": "nur-bericht", "value": v}]} for k, v in (("a", 50), ("b", 90))]
    auction, bids, orders = regeln.load([bid], data)
    flat = [o for _, bo in orders for o in bo.orders]
    hand = (vergleich.serve(auction, bids, [bid], sorted(flat, key=lambda o: -o.value), "queue")[0], [vergleich.serve(auction, bids, [bid], p, "queue")[0] for p in (flat, flat[::-1])])
    assert hand == (50, [10, 50]), ("probe by hand", hand)
    for item in regeln.AUCTION["items"]:
        item["quantity"] = spec["quantity"]
    earlier = {f"{r['config']}-{r['round']}": r for r in json.loads((HERE / "round40" / "vergleich.json").read_text())["rounds"]}
    rows = []
    for config in spec["configs"]:
        rng = random.Random(config["seed"])
        for k in range(config["rounds"]):
            bid_data, order_data = regeln.random_round(rng, config["discount"], tuple(config["buyers"]))
            bid_data[0]["capacity"][0]["max"] = config["capMax"]
            bid_data[0]["capacity"][0]["places"] = config["places"]
            draws = random.Random(rng.random())
            auction, bids, orders = regeln.load(bid_data, order_data)
            flat = [o for _, bo in orders for o in bo.orders]
            name, was = f"{config['id']}-{k}", earlier[f"{config['id']}-{k}"]
            assert len(flat) == was["orders"], ("probe: the round of trial 40", name)
            if k == 0:
                again = [vergleich.serve(auction, bids, bid_data, draws.sample(flat, len(flat)), "queue")[0] for _ in range(spec["samples"])]
                assert Fraction(sum(again), len(again)) == Fraction(was["queue"]["mean"]), ("probe: the queue of trial 40 drawn again", name)
            surplus, done = vergleich.serve(auction, bids, bid_data, sorted(flat, key=lambda o: -o.value), "queue")
            assert surplus <= was["exchange"], ("probe: not above the optimum", name)
            rows.append({"round": name, "orders": len(flat), "surplus": surplus, "done": done})
            print(f"{name}: {len(flat)} orders, by worth {surplus}, by arrival {float(Fraction(was['queue']['mean'])):.1f}, optimum {was['exchange']}", flush=True)
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    Path(out).write_text(json.dumps({"spec": spec_path, "rounds": rows}, indent=1) + "\n")
    return 0


def tables(result):
    """The rows of the README's tables on trial 59."""
    cell = lambda g, key: f"{g[key]:.2f} ({g[key + 'Share']:.1f} %) [{g[key + 'Low']:.2f}; {g[key + 'High']:.2f}]"
    lines = ["| rounds | number | queue by arrival, share of the optimum | queue by worth | clearing at list prices | optimum less queue by arrival, points [95 % interval over rounds] | "
             "of it: the order of service (queue by worth less queue by arrival) | all orders at once (clearing at list prices less queue by worth) | "
             "the clearing sees the discount (optimum less clearing at list prices) |", "|---|---|---|---|---|---|---|---|---|"]
    for g in result["groups"]:
        lines.append(f"| {g['group']} | {g['rounds']} | {g['queuePct']:.2f} % | {g['byWorthPct']:.2f} % | {g['listPct']:.2f} % | {g['whole']:.2f} [{g['wholeLow']:.2f}; {g['wholeHigh']:.2f}] | "
                     f"{cell(g, 'order')} | {cell(g, 'joint')} | {cell(g, 'discountSeen')} |")
    lines += ["| rounds | number | rounds with the queue by worth above the queue by arrival (the mean of the drawn orders) | level | below | rounds with the queue by worth below the clearing at "
              "list prices | level | above | drawn orders of arrival in which the queue reaches the optimum | the two parts that use the worth together (clearing at list prices less "
              "queue by arrival), points |", "|---|---|---|---|---|---|---|---|---|---|"]
    for g in result["groups"]:
        lines.append(f"| {g['group']} | {g['rounds']} | {g['roundsByWorthAboveQueue']} | {g['roundsByWorthAtQueue']} | {g['roundsByWorthBelowQueue']} | {g['roundsByWorthBelowList']} | "
                     f"{g['roundsByWorthAtList']} | {g['roundsByWorthAboveList']} | {g['arrivalsAtOptimum']} of {g['arrivals']} | {cell(g, 'worth')} |")
    return lines


def main(argv):
    readme = None
    if len(argv) == 3 and argv[0] == "rechnen":
        return rechnen(argv[1], argv[2])
    if len(argv) == 3 and argv[0] == "--readme":
        readme, argv = argv[1], argv[2:]
    if len(argv) != 1:
        print(__doc__, file=sys.stderr)
        return 2
    rows = load()
    for config, said in QUEUE_40.items():
        mine = [r for r in rows if r["config"] == config]
        assert len(mine) == 10 and round(points(mine, lambda r: r["queue"]), 1) == said, ("probe: the queue of trial 40", config)
    groups = [split(name, [r for r in rows if holds(r["config"])]) for name, holds in GROUPS]
    by = {g["group"]: g for g in groups}
    assert by["all"]["queuePct"] == QUEUE_ALL and by["all"]["listPct"] == LIST_ALL and by["with a discount"]["listPct"] == LIST_DISCOUNT, "probe: trials 40 and 43"
    assert by["without a discount"]["discountSeen"] == 0 and by["without a discount"]["listPct"] == 100, "probe: nothing to see without a discount"
    result = {"trial": 59, "draws": DRAWS, "groups": groups}
    Path(argv[0]).write_text(json.dumps(result, indent=1) + "\n")
    lines = tables(result)
    print("\n".join(lines))
    if readme:
        text = Path(readme).read_text().split("\n")
        missing = [x for x in lines if x not in text]
        assert not missing, f"not in {readme}: {missing}"
        print(f"the {len(lines)} rows of the tables stand in {readme}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
