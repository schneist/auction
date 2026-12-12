#!/usr/bin/env python3
"""Trial 59: what the exchange gains over a queue, split in two. A calculation, no clearing, no model call.

    python3 agents/preisfindung.py rechnen agents/round40/spec.json agents/round59/nach-wert.json
    python3 agents/preisfindung.py [--readme README.md] [--artikel ENTWURF.md] OUT.json

(`--artikel` also checks the derived figures of the paragraph under the short table, computed from unrounded sums.)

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

Checks of `rechnen`: the rounds are those of trial 40 (the number of orders of every round; for every round the
queue by arrival, drawn again with the same generator, has the mean, the best and the worst trial 40 wrote); by hand one
supplier with room for one report at 40, two buyers with a report worth 90 and 50: by worth 50, by arrival
(50 + 10) / 2 = 30; no round by worth is above its optimum.

An interval is the 2.5 % and 97.5 % point of 10 000 draws of the rounds of the group with replacement (one
generator a row, seeded with the row's name), as in `abbildung1.py`.

Checks before anything is written (CLAUDE.md of ase, L#27; a second way to every share): the queue of every setting
and of all rounds is what trial 40 wrote (96.24 % over all), the clearing at list prices what trial 43 wrote
(99.56 % over all, 99.07 % on the rounds with a discount); the optimum of every round is the same in both files;
without a discount the clearing at list prices is the optimum in every round, so the first part is nothing there;
the three parts sum to the whole exactly (fractions).

After its reader (Teil 20 of the cross-check in ase, 2026-12-12) `rechnen` also serves the queue by ten further
rules of thumb (RULES; all tried after the result of the first, by the reader), draws the 200 orders
of arrival of every round again (mean, best and worst are those trial 40 wrote; their variance gives the standard
error of the mean) and serves the contract net by worth. Three further tables: the rules of thumb and the best of
the 200 drawn orders of each round (chosen after the fact: a lower bound on what the best order of the same queue
reaches); a second path over the contract net; counts. Checks: every rule's share over the 80 rounds is the one
the reader computed with scripts of their own (RULES, typed from their output: a second way); the three parts of
the second path sum to the whole; the best drawn order is never below the mean.

After the review of the article (2026-12-12, `durchsicht-2026-12-12.md` in ase) two more rules: the cost of waiting
per second over the order's shortest run time (for every stage the quickest supplier, the queue empty), with a
deadline counted and not counted. Their shares are asserted against a helper's script that serves the queue with a
routine of its own. `--artikel` checks that the short table of the article (five rows, `table_article`) stands in
the draft as printed here.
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
# key, the order of service, the share of the optimum over the 80 rounds as a reader computed it with a script of their own (a second
# way): the first eleven by the reader of Teil 19, the last two (the cost of waiting over the run time, the rule of Smith for one
# machine, asked for by the review of 2026-12-12) by a helper that did not see this file. The first rule was fixed before its result;
# the others were tried after it.
RULES = [("byWorth", "worth, highest first (fixed before the result)", 96.71),
         ("lessList", "worth less the cheapest list price of its stages, highest first", 97.03),
         ("alone", "what the order leaves alone in the empty queue at list prices, highest first", 96.56),
         ("perStage", "worth per stage, highest first", 97.14),
         ("alonePerStage", "what the order leaves alone, per stage, highest first", 96.69),
         ("short", "fewest stages first", 96.67),
         ("deadlineFirst", "orders with a deadline first, the earliest deadline first", 96.71),
         ("waiting", "cost of waiting per second, highest first (a deadline counts as its late cost over its time)", 97.68),
         ("waitingThenWorth", "the same, ties by worth", 97.77),
         ("running", "running cost of waiting per second, highest first (a deadline counts nothing), ties by worth", 98.13),
         ("lowest", "worth, lowest first (the counter-rule)", 95.73),
         ("smith", "cost of waiting per second over the order's shortest run time, highest first (a deadline counts as its late cost over its time), ties by worth", 97.97),
         ("smithRunning", "running cost of waiting per second over the order's shortest run time, highest first (a deadline counts nothing), ties by worth", 98.15)]
BEST_ALL, NET_ALL, NET_BY_WORTH_ALL = 99.26, 96.42, 96.98  # the best drawn order and the contract net by worth from the reader, the contract net from trial 40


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
        mine = worth[name]
        assert mine["rules"]["byWorth"] == mine["surplus"] and q["queue"]["worst"] <= mean <= q["queue"]["best"] <= q["exchange"], ("probe: the drawn orders", name)
        rows.append({"round": name, "config": q["config"], "optimum": q["exchange"], "list": at_list["listSurplus"], "queue": mean, "byWorth": mine["surplus"],
                     "atOptimum": q["queue"]["atOptimum"], "arrivals": q["queue"]["orders of arrival"], "rules": mine["rules"], "best": q["queue"]["best"],
                     "worst": q["queue"]["worst"], "net": Fraction(q["contract-net"]["mean"]), "netByWorth": mine["netByWorth"], "variance": Fraction(mine["arrivalVariance"])})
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


def further(rows):
    """After the reader: the rules of thumb and the best drawn order, a second path over the contract net, counts. All 80 rounds."""
    from verbund57 import two_sided
    total, optimum = sum(r["optimum"] - r["queue"] for r in rows), sum(r["optimum"] for r in rows)

    def part(f, seed):
        lo, hi = interval(rows, f, seed)
        return {"points": round(points(rows, f), 2), "low": round(lo, 2), "high": round(hi, 2), "share": round(float(100 * sum(f(r) for r in rows) / total), 1)}

    ways = [(key, text, said, (lambda r, key=key: r["rules"][key])) for key, text, said in RULES]
    ways.append(("best", "the best of the 200 drawn orders of each round (chosen after the fact: a lower bound on the best order)", BEST_ALL, lambda r: r["best"]))
    rules = []
    for key, text, said, f in ways:
        pct = round(points(rows, f), 2)
        assert pct == said, ("probe: the reader's share", key, pct, said)
        rules.append({"key": key, "order": text, "pct": pct, "gain": part(lambda r: f(r) - r["queue"], "all-order" if key == "byWorth" else f"rule-{key}-gain"),
                      "left": part(lambda r: r["list"] - f(r), "all-joint" if key == "byWorth" else f"rule-{key}-left"),
                      "above": sum(f(r) > r["queue"] for r in rows), "level": sum(f(r) == r["queue"] for r in rows), "below": sum(f(r) < r["queue"] for r in rows),
                      "atList": sum(f(r) >= r["list"] for r in rows), "atOptimum": sum(f(r) == r["optimum"] for r in rows)})
    paths = []
    for name, mine in (("all", rows), ("with a discount", [r for r in rows if r["config"].endswith("grosser-rabatt")])):
        whole = sum(r["optimum"] - r["queue"] for r in mine)
        seen, order, joint = (lambda r: r["net"] - r["queue"]), (lambda r: r["netByWorth"] - r["net"]), (lambda r: r["optimum"] - r["netByWorth"])
        assert whole == sum(seen(r) + order(r) + joint(r) for r in mine), "the three parts of the second path do not sum to the whole"
        row = {"group": name, "rounds": len(mine), "netPct": round(points(mine, lambda r: r["net"]), 2), "netByWorthPct": round(points(mine, lambda r: r["netByWorth"]), 2)}
        for key, f in (("seen", seen), ("order", order), ("joint", joint), ("needsWorth", lambda r: r["optimum"] - r["net"])):
            lo, hi = interval(mine, f, f"path-{name}-{key}")
            row[key] = {"points": round(points(mine, f), 2), "low": round(lo, 2), "high": round(hi, 2), "share": round(float(100 * sum(f(r) for r in mine) / whole), 1)}
        paths.append(row)
    assert (rules[0]["gain"], rules[0]["left"]) == (part(lambda r: r["byWorth"] - r["queue"], "all-order"), part(lambda r: r["list"] - r["byWorth"], "all-joint")), "the first rule is the first table's"
    assert paths[0]["netPct"] == NET_ALL and paths[0]["netByWorthPct"] == NET_BY_WORTH_ALL, ("probe: the contract net", paths[0])
    same = [r for r in rows if r["best"] == r["worst"]]
    moves = [r for r in rows if r["best"] != r["worst"]]
    above, below = sum(r["byWorth"] > r["queue"] for r in moves), sum(r["byWorth"] < r["queue"] for r in moves)
    error = 100 * float(sum(r["variance"] / r["arrivals"] for r in rows)) ** 0.5 / float(optimum)
    counts = {"sameInEveryDrawnOrder": len(same), "ofThemEveryRuleTheSame": sum(all(r["rules"][key] == r["queue"] for key, _, _ in RULES) for r in same),
              "ofThemAtList": sum(r["queue"] == r["list"] for r in same), "orderMoves": len(moves), "byWorthAbove": above, "byWorthLevel": len(moves) - above - below,
              "byWorthBelow": below, "signTestTwoSidedExact": two_sided(below, above), "standardErrorOfArrival": round(error, 3)}
    return {"rules": rules, "paths": paths, "counts": counts}


def rate(o):
    """What waiting costs the order per second; a deadline counts as its late cost over its time."""
    if o.waiting:
        return Fraction(o.waiting[1] * 1000, o.waiting[0])
    if o.deadline:
        return Fraction(o.deadline[1] * 1000, o.deadline[0])
    return Fraction(0)


def shortest(by, stages, o):
    """The shortest run time of the order in milliseconds: for every stage the quickest supplier, the queue empty."""
    from auction import exchange
    return sum(min(exchange.stage_millis(o, by[m].offer(s)) for m in sorted(by)) for s in stages)


def alone(by, stages, o):
    """What the order leaves alone in the empty queue at list prices, at its best choice of suppliers (may be below nothing)."""
    import itertools
    from auction import exchange
    from auction.order import waiting_cost
    best = None
    for who in itertools.product(sorted(by), repeat=len(stages)):
        millis = sum(exchange.stage_millis(o, by[m].offer(s)) for s, m in zip(stages, who))
        net = o.value - sum(by[m].offer(s).price for s, m in zip(stages, who)) - waiting_cost(o, millis)
        best = net if best is None or net > best else best
    return best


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
            arrivals = [draws.sample(flat, len(flat)) for _ in range(spec["samples"])]
            surplus, done = vergleich.serve(auction, bids, bid_data, sorted(flat, key=lambda o: -o.value), "queue")
            assert surplus <= was["exchange"], ("probe: not above the optimum", name)
            again = [vergleich.serve(auction, bids, bid_data, p, "queue")[0] for p in arrivals]
            mean = Fraction(sum(again), len(again))
            assert (mean, max(again), min(again)) == (Fraction(was["queue"]["mean"]), was["queue"]["best"], was["queue"]["worst"]), ("probe: the queue of trial 40 drawn again", name)
            variance = sum((s - mean) ** 2 for s in again) / (len(again) - 1)
            by = {e.bidder: b for e, b in bids}
            stages = {id(o): next(w.stages for w in auction.workflows if w.id == o.workflow) for o in flat}
            cheapest = lambda o: sum(min(by[m].offer(s).price for m in by) for s in stages[id(o)])
            left = {id(o): alone(by, stages[id(o)], o) for o in flat}
            keys = {"byWorth": lambda o: -o.value, "lessList": lambda o: -(o.value - cheapest(o)), "alone": lambda o: -left[id(o)],
                    "perStage": lambda o: -Fraction(o.value, len(stages[id(o)])), "alonePerStage": lambda o: -Fraction(left[id(o)], len(stages[id(o)])),
                    "short": lambda o: len(stages[id(o)]),
                    "deadlineFirst": lambda o: (0 if o.deadline else 1, o.deadline[0] if o.deadline else 0, -rate(o), -o.value),
                    "waiting": lambda o: -rate(o), "waitingThenWorth": lambda o: (-rate(o), -o.value),
                    "running": lambda o: (-(rate(o) if o.waiting else 0), -o.value), "lowest": lambda o: o.value,
                    "smith": lambda o: (-rate(o) / shortest(by, stages[id(o)], o), -o.value),
                    "smithRunning": lambda o: (-(rate(o) if o.waiting else 0) / shortest(by, stages[id(o)], o), -o.value)}
            assert set(keys) == {key for key, _, _ in RULES}, "a rule without a key"
            rules = {key: vergleich.serve(auction, bids, bid_data, sorted(flat, key=keys[key]), "queue")[0] for key, _, _ in RULES}
            assert rules["byWorth"] == surplus and all(s <= was["exchange"] for s in rules.values()), ("probe: the rules", name)
            net = vergleich.serve(auction, bids, bid_data, sorted(flat, key=lambda o: -o.value), "contract-net")[0]
            rows.append({"round": name, "orders": len(flat), "surplus": surplus, "done": done, "rules": rules, "netByWorth": net, "arrivalVariance": str(variance)})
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
    if "further" not in result:
        return lines
    f = result["further"]
    span = lambda x: f"{x['points']:.2f} ({x['share']:.1f} %) [{x['low']:.2f}; {x['high']:.2f}]"
    lines += ["| the queue, each order for itself at list prices, served in the order of … | share of the optimum | above the queue by arrival, points (share of the gain) [95 % interval "
              "over rounds] | left to the clearing at list prices | rounds above the queue by arrival | level | below | rounds at or above the clearing at list prices | at the optimum |",
              "|---|---|---|---|---|---|---|---|---|"]
    for r in f["rules"]:
        lines.append(f"| {r['order']} | {r['pct']:.2f} % | {span(r['gain'])} | {span(r['left'])} | {r['above']} | {r['level']} | {r['below']} | {r['atList']} | {r['atOptimum']} |")
    lines += ["| rounds | number | contract net by arrival, share of the optimum | contract net by worth | the second path: seeing the discount (contract net less queue, both by arrival) | "
              "the order of service (contract net by worth less contract net by arrival) | all orders at once (optimum less contract net by worth) | "
              "what needs the worth (optimum less contract net by arrival) |", "|---|---|---|---|---|---|---|---|"]
    for r in f["paths"]:
        lines.append(f"| {r['group']} | {r['rounds']} | {r['netPct']:.2f} % | {r['netByWorthPct']:.2f} % | {span(r['seen'])} | {span(r['order'])} | {span(r['joint'])} | {span(r['needsWorth'])} |")
    c = f["counts"]
    lines += ["| rounds in which all 200 drawn orders give the same surplus | of them: every rule of thumb gives it too | of them: it is that of the clearing at list prices | "
              "rounds in which the order of service moves the surplus | of them: queue by worth above the queue by arrival | level | below | exact sign test, two-sided "
              "(not planned before) | standard error of the queue by arrival from its 200 drawn orders, points |", "|---|---|---|---|---|---|---|---|---|",
              f"| {c['sameInEveryDrawnOrder']} | {c['ofThemEveryRuleTheSame']} | {c['ofThemAtList']} | {c['orderMoves']} | {c['byWorthAbove']} | {c['byWorthLevel']} | {c['byWorthBelow']} | "
              f"p = {c['signTestTwoSidedExact']:.4f} | {c['standardErrorOfArrival']:.3f} |"]
    return lines


ARTICLE = [("byWorth", "worth, highest first (fixed before the result)"), ("running", "running cost of waiting per second, highest first"),
           ("smithRunning", "the same over the order's shortest run time"), ("lowest", "worth, lowest first (the counter-rule)"),
           ("best", "the best of the 200 drawn sequences of each round (chosen after the fact)")]


def table_article(result):
    """The short table of the article: five of the rows of the rules, the minus as the article writes it."""
    by = {r["key"]: r for r in result["further"]["rules"]}
    span = lambda x: f"{x['points']:.2f} [{x['low']:.2f}; {x['high']:.2f}]".replace("-", "−")
    lines = ["| the queue, each order for itself at list prices, served in the sequence of … | share of the optimum | gain over the queue by arrival, points [95 % interval over rounds] | "
             "left to the clearing at list prices | rounds above the queue by arrival | level | below |", "|---|---|---|---|---|---|---|"]
    for key, text in ARTICLE:
        r = by[key]
        lines.append(f"| {text} | {r['pct']:.2f} % | {span(r['gain'])} | {span(r['left'])} | {r['above']} | {r['level']} | {r['below']} |")
    return lines


def sentence(rows):
    """The derived figures of the paragraph under the short table, each from the unrounded sums (a difference of two rounded
    figures can be off by 0.01: 3.76 - 1.92 = 1.84, the rest is 1.848). Returns the line to print and the phrases of the article."""
    rule = lambda r: r["rules"]["smithRunning"]
    gain, whole = points(rows, lambda r: rule(r) - r["queue"]), points(rows, lambda r: r["optimum"] - r["queue"])
    rest, seen = points(rows, lambda r: r["optimum"] - rule(r)), points(rows, lambda r: r["optimum"] - r["list"])
    at_list, more = points(rows, lambda r: r["list"] - rule(r)), points(rows, lambda r: r["best"] - rule(r))
    assert abs(gain + rest - whole) < 1e-9 and abs(seen + at_list - rest) < 1e-9 and more <= at_list, "probe: the parts add up"
    line = (f"the best rule {gain:.2f} of {whole:.2f} points; the rest {rest:.2f} = {seen:.2f} by seeing the discount + {at_list:.2f} at list prices "
            f"(unrounded {rest:.3f} = {seen:.3f} + {at_list:.3f}); the best drawn sequence above the rule {more:.3f}")
    floor = int(more * 10) / 10
    return line, [f"({gain:.2f} of {whole:.2f} points); the rest, {rest:.2f} points", f"{seen:.2f} by seeing the discount and {at_list:.2f} at list prices",
                  f"at least {floor:.1f} is sequence"]


def main(argv):
    readme = article = None
    if len(argv) == 3 and argv[0] == "rechnen":
        return rechnen(argv[1], argv[2])
    while len(argv) >= 3 and argv[0] in ("--readme", "--artikel"):
        if argv[0] == "--readme":
            readme = argv[1]
        else:
            article = argv[1]
        argv = argv[2:]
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
    result = {"trial": 59, "draws": DRAWS, "groups": groups, "further": further(rows)}
    Path(argv[0]).write_text(json.dumps(result, indent=1) + "\n")
    lines = tables(result)
    print("\n".join(lines))
    if readme:
        text = Path(readme).read_text().split("\n")
        missing = [x for x in lines if x not in text]
        assert not missing, f"not in {readme}: {missing}"
        print(f"the {len(lines)} rows of the tables stand in {readme}")
    short = table_article(result)
    print("\n".join(short))
    if article:
        text = Path(article).read_text().split("\n")
        missing = [x for x in short if x not in text]
        assert not missing, f"not in {article}: {missing}"
        print(f"the {len(short)} rows of the short table stand in {article}")
    line, phrases = sentence(rows)
    print(line)
    if readme:
        assert line in Path(readme).read_text(), f"not in {readme}: {line}"
        print(f"the line of derived figures stands in {readme}")
    if article:
        whole_text = Path(article).read_text()
        missing = [x for x in phrases if x not in whole_text]
        assert not missing, f"not in {article}: {missing}"
        print(f"the {len(phrases)} phrases with derived figures stand in {article}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
