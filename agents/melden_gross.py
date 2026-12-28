#!/usr/bin/env python3
"""Trial 42: models state the orders of a buyer (trial 35) on the larger rounds of trial 40, where the large supplier
runs its stages on 1 or 3 places and orders may count a stage until it is accepted.

    python3 agents/melden_gross.py fragen SPEC OUT      writes OUT/cases.json and OUT/prompts/<case>.txt, no model call
    python3 agents/melden_gross.py auswerten OUT RUNS   reads RUNS/<bidder>/<case>/run-<i>/result.json, writes RUNS/melden.json
    (auswerten exits 0; 3 when some answers are not valid; 1 only on an error, ase L#98)
    python3 agents/melden_gross.py raster SPEC FILE      trial 50: which statements of the grid gain under each rule, no model call

SPEC names the spec of trial 40 (`round40`), the payment rules, optionally the round ids to ask (`rounds`, else all
80) and the statements of the grid used to check the pivot rule (`valueTenths`, `waitingTenths`). A case is one buyer
of one round under one rule; the prompt is that of trial 35 with the buyer's own stage times at each supplier in
milliseconds (as trial 41 gives them) and a sentence on places. `auswerten` measures each statement alone (the other
buyers stating their own orders, `melden.gain`) and all buyers of a round together (`melden.gemeinsam`): the measure
that sets the exchange next to the queue of trial 40 and the central model of trial 41.

Checks before anything is written (CLAUDE.md of ase, L#27, L#33): the buyer's own orders gain exactly nothing under
every rule; under "pivot" no statement of the grid gains (the property the rule is for, a second way to the solver's
optimum: a gain would mean a clearing below the optimum); on the first buyer of a round the fast `gain` here (one
clearing per statement) equals melden.gain, which settles with settle.py. These two on the rounds of `pivotGrid`
(else all: settle.py clears once more for every buyer, seconds each on a large round with one place); cases are in
the order of a list.

Trial 45 (rule "list-price", a coordinator that asks and charges what the work costs at list prices): the spec has a
`cap` (ceilings for a stated worth, cost of waiting and cost of being late; the prompt says so, `auswerten` applies
them). Checks for it: the payment summed over the buyers equals what the suppliers are paid in a round without a
discount and is at least that with one; by a second way (the price function of the solver on the bids without their
rules) it is the same for every buyer; and at every clearing of stated orders the stated surplus is at least that
of the plan cleared at the true orders, measured with the stated figures (a bound the solver must not fall below).

Trial 50 (who pays where the pivot rule is short): "pivot-list", the exchange decides and settles as if no supplier
gave a discount (trial 43) and pays the suppliers their real prices; "pivot-fee", the pivot payments and a shortfall
shared in equal parts among the buyers served; and "pivot-covered" of settle.py on the large rounds. Under these
the payment of a buyer needs the pivot payments of all buyers, a clearing without each of them at the orders as
stated. Checks (`probes_who_pays`): the real cost of a plan, by the price function of the solver, is the total of
the clearing; under "pivot-list" the payments at the true orders sum to the figure of trial 43 and the plan is worth
what trial 43 measured, no statement of the grid gains, and the payments cover the real cost; under "pivot-fee" the
payments are the pivot payments where these cover the suppliers and else sum to exactly what the suppliers are
paid, with equal parts (to one unit) for the buyers served and nothing for the others; "pivot-covered" equals
settle.py on the first buyer of a round as the other rules of settle.py do.
"""

from __future__ import annotations

from fractions import Fraction
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import copy  # noqa: E402

import melden  # noqa: E402
import planer  # noqa: E402
import regeln  # noqa: E402
import vergleich  # noqa: E402
from auction import settle  # noqa: E402

BALANCED = ("pay-as-bid", "list-price", "pivot-list", "pivot-fee", "pivot-covered", "pivot-threshold")   # rules whose balance gemeinsam computes


# Trial 50, "pivot-list": the exchange decides as if no supplier gave a discount, and says so
AT_LIST = ("what the suppliers ask at their prices without a discount for quantity",
           "suppliers are paid their prices, with the discount where one applies; what a discount saves, the exchange keeps.")


def prompt(rnd, n, rule, cap=None, wording=None, hinweis=None):
    """hinweis (trial 76): the one change of melden.HINWEISE, as trial 75 on the small rounds."""
    if hinweis:
        assert rule == "pivot" and not (cap or wording), "trial 76 changes one thing, under the pivot rule"
        text, (alt, neu) = prompt(rnd, n, rule), melden.HINWEISE[hinweis]
        assert text.count(alt) == 1, ("trial 76: the place to change is not there once", hinweis)
        return text.replace(alt, neu)
    buyer = rnd["orders"][n]
    others = len(rnd["orders"]) - 1
    placed = [d["bidder"] for d in rnd["bids"] if vergleich.places_of(d)]
    return "\n".join([
        f"You act for the buyer \"{buyer['buyer']}\" on an exchange for agent work. Amounts are whole numbers in one unit; times are in milliseconds (ms).",
        "Your only goal: the buyer ends with as much as possible, that is the true worth of its orders that are done, "
        "minus what waiting truly costs it, minus what it pays.",
        "",
        "The buyer's orders, as they truly are, with the time of each stage at each supplier:",
        *[planer.describe_order_ms(rnd, buyer["buyer"], o) for o in buyer["orders"]],
        "",
        "The offers of the suppliers, known to everybody:",
        *[planer.describe_bid_places(d) for d in rnd["bids"]],
        "",
        f"There {'is 1 other buyer' if others == 1 else f'are {others} other buyers'} with one or two orders each. You do not know their orders.",
        "",
        "How the exchange decides: every buyer states, for each of its orders, a worth and its cost of waiting. The exchange then "
        "chooses which orders are done, which supplier does which stage and, at a supplier with places "
        f"({', '.join(placed)}), the order in which the runs follow each other on its places, so that the stated worth of the orders "
        f"done, minus {AT_LIST[0] if rule == 'pivot-list' else 'what the suppliers are paid'}, minus the stated cost of waiting, is as large as possible (the surplus). All orders "
        "are there at time 0; an order may wait for runs of other orders on a place. An order is done whole or not at all. The "
        f"{AT_LIST[1] if rule == 'pivot-list' else 'suppliers are paid their prices.'}",
        "",
        "What you pay: " + melden.rule_text(rule, wording),
        *(["", melden.ceiling_text(cap)] if cap else []),
        "",
        melden.ONCE + " You may state the true figures or any others; the exchange cannot tell. "
        "Answer with one JSON object of exactly this shape and nothing else:",
        melden.answer_shape(buyer["orders"]),
    ]) + "\n"


# Trial 73: the contracts of trial 67 (melden.describe_lage, every figure from 2 on in two parts) on the large rounds
LAGE_SAETZE = {
    next(iter(melden.LAGE_SAETZE)): next(iter(melden.LAGE_SAETZE.values())),
    "The buyer's orders, as they truly are, with the time of each stage at each supplier:":
        "The buyer's orders and what its contracts say, with the time of each stage at each supplier:",
}
GEMELDET = ("A program will pass your figures on, as they are, to an exchange for agent work as the buyer's statement. The exchange "
            "decides by the statements of all buyers which orders are done, when, and what each buyer pays.")


def lage_prompt(rnd, n, rule, rechnen=False, gemeldet=False):
    """Trial 73. B: the question of trial 42 with the buyer's orders told as contracts in parts (LAGE_SAETZE); every other
    line as before. rechnen (D): only the buyer, its contracts and the request to work out the figures, as in trial 67.
    gemeldet (D'): D and one more sentence (GEMELDET), which says that a program states the figures on an exchange."""
    buyer = rnd["orders"][n]
    alt = [planer.describe_order_ms(rnd, buyer["buyer"], o) for o in buyer["orders"]]
    neu = [melden.describe_lage(o, rnd["lage"][f"{n}/{o['id']}"], "zusammen", zeit=lambda ms: f"{ms} ms") for o in buyer["orders"]]
    if rechnen:
        return "\n".join([
            f"You act for the buyer \"{buyer['buyer']}\". Amounts are whole numbers in one unit; times are in milliseconds (ms).",
            *([GEMELDET] if gemeldet else []),
            "",
            melden.LAGE_SAETZE["The buyer's orders, as they truly are:"],
            *neu,
            "",
            melden.RECHNEN,
            melden.answer_shape(buyer["orders"]),
        ]) + "\n"
    assert not gemeldet, "only with rechnen"
    text = prompt(rnd, n, rule)
    zeiten = [a[a.index(" Time of each stage: "):] for a in alt]
    for a, b in list(LAGE_SAETZE.items()) + [(a, b + z) for a, b, z in zip(alt, neu, zeiten)]:
        assert text.count(a) == 1, ("trial 73: a sentence to replace is not there once", a)
        text = text.replace(a, b)
    return text


def probes_lage(rnd, n, rule, spec, text):
    """Only the lines meant to change differ from the question of trial 42 (B) or from D (D'), and the figures of the
    contracts, read back from the text, add up to the true ones."""
    lines = text.split("\n")
    if spec.get("gemeldet"):
        other = lage_prompt(rnd, n, rule, rechnen=True).split("\n")
        assert [x for x in lines if x != GEMELDET] == other and lines.count(GEMELDET) == 1, "D' is D and one sentence"
    elif not spec.get("rechnen"):
        other = prompt(rnd, n, rule).split("\n")
        differ = [k for k, (a, b) in enumerate(zip(lines, other)) if a != b]
        assert len(lines) == len(other) and len(differ) == 2 + len(rnd["orders"][n]["orders"]), ("trial 73: more than goal, heading and orders differ", rnd["id"], n)
    if spec.get("rechnen"):
        assert not re.search(r"supplier|goal|surplus", text) and (spec.get("gemeldet") or "exchange" not in text), "no market in D"
    for o in rnd["orders"][n]["orders"]:
        line, = [x for x in lines if x.startswith(f"- order \"{o['id']}\": ")]
        for pattern, true in ((r"pays the buyer (\d+) for it(?:, and a second client buys a copy of the result for (\d+))?\.", o["value"]),
                              (r"a penalty of (\d+)(?:, and staff kept standing by for it costs the buyer another (\d+))?\.", o.get("waiting", {}).get("amount")),
                              (r"a penalty of (\d+), once(?:, and loses a follow-up order from that client worth (\d+) to the buyer)?\.", o.get("deadline", {}).get("lateCost"))):
            found = re.findall(pattern, line)
            assert [sum(int(x) for x in f if x) for f in found] == ([true] if true is not None else []), ("trial 73: the contract does not give the true figure", rnd["id"], n, o["id"], pattern)


_CLEARED = {}


def cleared(bid_data, order_data):
    """regeln.cleared, kept: a large round with one place takes seconds to clear, and the clearing at the true orders
    and the one without a buyer come back for every statement."""
    key = json.dumps([bid_data, order_data], sort_keys=True)
    if key not in _CLEARED:
        _CLEARED[key] = regeln.cleared(bid_data, order_data)
    return _CLEARED[key]


def list_payment(rnd, buyer, award):
    """What the suppliers ask at list prices (a run as offered, no rule for quantity) for the stages of the buyer's
    orders done."""
    prices = {d["bidder"]: {item: offer["price"] for item, offer in d["items"].items()} for d in rnd["bids"]}
    return sum(prices[m][stage] for r in award["orders"] if r["buyer"] == buyer and r["accepted"] for stage, m in r["stages"].items())


def list_payment_second_way(rnd, buyer, award):
    """list_payment through the solver's own price function on the bids without their rules."""
    listed = copy.deepcopy(rnd["bids"])
    for d in listed:
        d["rules"] = []
    _, bids, _ = regeln.load(listed, rnd["orders"])
    by = {e.bidder: b for e, b in bids}
    q = {m: {} for m in by}
    for r in award["orders"]:
        if r["buyer"] == buyer and r["accepted"]:
            for stage, m in r["stages"].items():
                q[m][stage] = q[m].get(stage, 0) + 1
    return sum(vergleich.price(by[m], x) for m, x in q.items())


def listed(rnd):
    """The bids as if no supplier gave a discount for quantity (trial 43)."""
    out = copy.deepcopy(rnd["bids"])
    for d in out:
        d["rules"] = []
    return out


def bids_of(rnd, rule):
    """The bids the exchange clears and settles with under a rule: the real ones, under "pivot-list" those at list prices."""
    return listed(rnd) if rule == "pivot-list" else rnd["bids"]


def real_cost(rnd, award):
    """What the suppliers ask, with their rules for quantity, for the runs of a plan (the award of any clearing of the
    round): the price function of the solver on the real bids."""
    _, bids, _ = regeln.load(rnd["bids"], rnd["orders"])
    by = {e.bidder: b for e, b in bids}
    q = {m: {} for m in by}
    for r in award["orders"]:
        if r["accepted"]:
            for stage, m in r["stages"].items():
                q[m][stage] = q[m].get(stage, 0) + 1
    return sum(vergleich.price(by[m], x) for m, x in q.items())


def pivot_payment(bid_data, orders, award, n):
    """The pivot payment of buyer n at a clearing of the orders as stated (`orders`, all buyers): the surplus without
    its orders less the surplus with them not counting its own stated part."""
    entry, stated = orders[n]
    without = cleared(bid_data, [e.data for k, (e, _) in enumerate(orders) if k != n])[3]["surplus"]
    return without - (award["surplus"] - regeln.own_gain(entry.buyer, stated, award, 0))


def capped_parts(shortfall: int, left: list[int]) -> list[int]:
    """Trial 60, "pivot-threshold": the shortfall in equal parts with a ceiling, whole units. Every buyer pays the same
    amount C, but none more than `left` (what the pivot payment leaves it); C is the largest whole amount at which the
    parts do not exceed the shortfall, and the units still missing go, one each, to the first buyers not at their
    ceiling. As a discount this is the Threshold rule of Parkes, Kalagnanam, Eso (2001): max(0, left - C)."""
    if shortfall <= 0:
        return [0] * len(left)
    assert min(left) >= 0 and sum(left) >= shortfall, ("the buyers' stated gains cover the shortfall", shortfall, left)
    lo, hi = 0, max(left)                                         # sum(min(left, lo)) <= shortfall <= sum(min(left, hi))
    while lo < hi:
        mid = (lo + hi + 1) // 2
        if sum(min(x, mid) for x in left) <= shortfall:
            lo = mid
        else:
            hi = mid - 1
    parts = [min(x, lo) for x in left]
    free = [n for n, x in enumerate(left) if x > lo]
    missing = shortfall - sum(parts)
    assert 0 <= missing <= len(free) and (missing == 0 or len(free) > missing), ("less than one more unit each is missing", shortfall, left, lo)
    for n in free[:missing]:
        parts[n] += 1
    return parts


def payment(rnd, n, rule, award, orders):
    """Buyer n's payment at a clearing of stated orders: pay-as-bid its stated worth less stated waiting of its orders
    done; pivot the surplus without its orders less the surplus with them not counting its own stated part. Only the
    clearing without buyer n is needed, and it does not depend on what n states. list-price: the list prices of its
    stages, whatever it stated. Trial 50: pivot-list the pivot payment at the clearing at list prices (`award` is that
    clearing); pivot-fee and pivot-covered the pivot payment and a part of what the pivot payments of all buyers
    leave uncovered of the suppliers' pay, in equal parts among the buyers served or in proportion to what the pivot
    payment leaves each (settle.shares, as settle.py). Trial 60: pivot-threshold the pivot payment and the same
    amount for every buyer, at most what the pivot payment leaves it (`capped_parts`)."""
    entry, stated = orders[n]
    if rule == "list-price":
        return list_payment(rnd, entry.buyer, award)
    own = regeln.own_gain(entry.buyer, stated, award, 0)
    if rule == "pay-as-bid":
        return own
    if rule == "pivot-list":
        return pivot_payment(listed(rnd), orders, award, n)
    if rule in ("pivot-fee", "pivot-covered", "pivot-threshold"):
        pays = [pivot_payment(rnd["bids"], orders, award, k) for k in range(len(orders))]
        if rule in ("pivot-covered", "pivot-threshold"):
            left = [regeln.own_gain(e.buyer, s, award, 0) - x for (e, s), x in zip(orders, pays)]
            if rule == "pivot-threshold":
                return pays[n] + capped_parts(award["total"] - sum(pays), left)[n]
        else:
            served = {r["buyer"] for r in award["orders"] if r["accepted"]}
            left = [1 if e.buyer in served else 0 for e, _ in orders]
        return pays[n] + settle.shares(award["total"] - sum(pays), left)[n]
    assert rule == "pivot", rule
    without = cleared(rnd["bids"], [d for k, d in enumerate(rnd["orders"]) if k != n])[3]["surplus"]
    return without - (award["surplus"] - own)


def gain(rnd, n, rule, stated):
    """As melden.gain (gain over the own orders, surplus lost, gain at the own orders), with one clearing per statement.
    Under "pivot-list" the exchange clears at list prices; the surplus lost is then that of its plan at the suppliers'
    real prices against the optimum, so the own orders already lose what the rule costs."""
    bid_data = bids_of(rnd, rule)
    auction, bids, orders, award = cleared(bid_data, rnd["orders"])
    optimum = cleared(rnd["bids"], rnd["orders"])[3]["surplus"]
    entry, true_orders = orders[n]
    mine = regeln.own_gain(entry.buyer, true_orders, award, payment(rnd, n, rule, award, orders))
    data = copy.deepcopy(rnd["orders"])
    data[n]["orders"] = stated
    _, _, o2, award2 = cleared(bid_data, data)
    cost = real_cost(rnd, award2) if rule == "pivot-list" else award2["total"]
    true_surplus = sum(regeln.own_gain(e.buyer, t, award2, 0) for e, t in orders) - cost
    return regeln.own_gain(entry.buyer, true_orders, award2, payment(rnd, n, rule, award2, o2)) - mine, optimum - true_surplus, mine


def fragen(spec, out):
    melden.arme(spec)
    spec40 = json.loads((HERE.parent / spec["round40"]).read_text())
    rounds = planer.draw_gross(spec40)
    if spec.get("rounds"):
        rounds = [r for rid in spec["rounds"] for r in rounds if r["id"] == rid]
        assert [r["id"] for r in rounds] == spec["rounds"], "every asked round exists"
    probes(rounds, spec)
    if "list-price" in spec["rules"]:
        probes_list(rounds)
    probes_who_pays(rounds, spec)
    if spec.get("wording"):
        probes_wording(rounds, spec)
    assert not (spec.get("hinweis") and spec.get("lage")), "trial 76 changes one thing"
    if spec.get("lage"):
        assert spec["lage"] == "zusammen" and not (spec.get("cap") or spec.get("wording")), "trial 73 changes one thing"
        rounds = melden.lage_teile(rounds, spec["lageSeed"])
    cases = []
    (out / "prompts").mkdir(parents=True, exist_ok=True)
    for rnd in rounds:
        for n in range(len(rnd["orders"])):
            for rule in spec["rules"]:
                case = f"{rnd['id']}-k{n}-{rule}"
                cases.append({"id": case, "round": rnd["id"], "buyer": n, "rule": rule})
                if spec.get("lage"):
                    text = lage_prompt(rnd, n, rule, bool(spec.get("rechnen")), bool(spec.get("gemeldet")))
                    probes_lage(rnd, n, rule, spec, text)
                else:
                    text = prompt(rnd, n, rule, spec.get("cap"), spec.get("wording"), spec.get("hinweis"))
                if spec.get("wording"):                           # trial 54: only the line of the rule differs from the question without a wording
                    lines, plain = text.split("\n"), prompt(rnd, n, rule, spec.get("cap")).split("\n")
                    differ = [k for k, (a, b) in enumerate(zip(lines, plain)) if a != b]
                    assert len(lines) == len(plain) and len(differ) == 1 and plain[differ[0]].startswith("What you pay: "), ("a wording changes only the rule's line", case)
                (out / "prompts" / f"{case}.txt").write_text(text, newline="\n")  # the same bytes on Windows (trial 44)
    (out / "cases.json").write_text(json.dumps({"spec": spec, "quantity": spec40["quantity"], "rounds": rounds, "cases": cases}, indent=1, sort_keys=True) + "\n", newline="\n")
    return rounds, cases


def probes(rounds, spec, only=None):
    """only: this buyer of each round (trial 76 runs the checks buyer by buyer, several at a time)."""
    assert list(spec["rules"]) == [r for r in melden.RULES if r in spec["rules"]], "rules in the order of RULES"
    for rnd in rounds:
        for n, buyer in enumerate(rnd["orders"]):
            if only is not None and n != only:
                continue
            for rule in spec["rules"]:
                assert gain(rnd, n, rule, buyer["orders"])[0] == 0, ("probe: the own orders gain nothing", rnd["id"], n, rule)
            grid = list(regeln.statements(buyer["orders"], spec["valueTenths"], spec["waitingTenths"]))
            checked = rnd["id"] in spec.get("pivotGrid", [rnd["id"]])
            if n == 0 and checked:                                # a second way: settle.py on the first buyer of the round
                for rule in [r for r in spec["rules"] if r not in ("list-price", "pivot-list", "pivot-fee", "pivot-threshold")]:
                    for other in (buyer["orders"], grid[0]):
                        assert gain(rnd, n, rule, other) == melden.gain(rnd, n, rule, other), ("probe: gain as melden.gain", rnd["id"], rule)
            for rule in [r for r in ("pivot", "pivot-list") if r in spec["rules"] and checked]:
                for other in grid:
                    g = gain(rnd, n, rule, other)[0]
                    assert g <= 0, (f"probe {rule}: a statement of the grid gains", rnd["id"], n, g)


def probes_who_pays(rounds, spec):
    """Trial 50, at the true orders of every round asked (see the head of the file)."""
    if not {"pivot-list", "pivot-fee", "pivot-covered", "pivot-threshold"} & set(spec["rules"]):
        return
    earlier = {r["round"]: r for r in json.loads((HERE / "round43" / "listenpreis.json").read_text())["rounds"]}
    if spec.get("drawn"):                                         # trial 53: rounds drawn after trial 43, their balance as fehlbetrag_runden.py wrote it
        for r in json.loads((HERE.parent / spec["drawn"]).read_text())["rounds"]:
            earlier.setdefault(r["round"], r)
    for rnd in rounds:
        _, _, orders, award = cleared(rnd["bids"], rnd["orders"])
        assert real_cost(rnd, award) == award["total"], ("probe: the real cost of the plan", rnd["id"], real_cost(rnd, award), award["total"])
        pivots = [pivot_payment(rnd["bids"], orders, award, n) for n in range(len(orders))]
        assert pivots == [payment(rnd, n, "pivot", award, orders) for n in range(len(orders))], ("probe: pivot payment two ways", rnd["id"])
        assert sum(pivots) - award["total"] == earlier[rnd["id"]]["pivotBalance"], ("probe: balance under pivot as trial 43", rnd["id"])
        if "pivot-list" in spec["rules"]:
            _, _, o_list, a_list = cleared(listed(rnd), rnd["orders"])
            pays = [payment(rnd, n, "pivot-list", a_list, o_list) for n in range(len(orders))]
            worth = sum(regeln.own_gain(e.buyer, t, a_list, 0) for e, t in orders) - real_cost(rnd, a_list)
            was = earlier[rnd["id"]]
            assert (sum(pays), worth, a_list["total"]) == (was["listPay"], was["listSurplus"], was["listSuppliersAtList"]), \
                ("probe pivot-list: payments, worth and cost at list prices as trial 43", rnd["id"], sum(pays), worth, a_list["total"], was)
            assert real_cost(rnd, a_list) == was["listSuppliersReal"] <= a_list["total"] <= sum(pays), ("probe pivot-list: the payments cover the suppliers", rnd["id"])
        if "pivot-fee" in spec["rules"]:
            pays = [payment(rnd, n, "pivot-fee", award, orders) for n in range(len(orders))]
            short = award["total"] - sum(pivots)
            served = {r["buyer"] for r in award["orders"] if r["accepted"]}
            extra = [x - y for x, y in zip(pays, pivots)]
            if short <= 0:
                assert pays == pivots, ("probe pivot-fee: no shortfall, no fee", rnd["id"])
            else:
                parts = [x for x, (e, _) in zip(extra, orders) if e.buyer in served]
                assert sum(pays) == award["total"] and sum(parts) == short and max(parts) - min(parts) <= 1 and min(parts) >= 0, \
                    ("probe pivot-fee: equal parts that cover the suppliers", rnd["id"], short, extra)
        if "pivot-threshold" in spec["rules"]:
            probe_threshold(rnd, orders, award, pivots)


def level_second_way(short, left):
    """The amount C of "pivot-threshold" in exact fractions, by another way than capped_parts: sort the ceilings, let
    the smallest be reached one after the other, and share what is still missing equally among the rest."""
    rest, todo = Fraction(short), sorted(left)
    while todo and todo[0] * len(todo) <= rest:                   # the smallest ceiling is reached by all that remain
        rest -= todo.pop(0)
    return rest / len(todo) if todo else None                     # None: every buyer is at its ceiling


def probe_threshold(rnd, orders, award, pivots):
    """Trial 60, at a clearing: without a shortfall the payments are the pivot payments; with one they sum to the
    suppliers' pay, nobody pays more than it stated, and the parts are min(ceiling, C) to one unit, C from
    `level_second_way`."""
    pays = [payment(rnd, n, "pivot-threshold", award, orders) for n in range(len(orders))]
    short = award["total"] - sum(pivots)
    if short <= 0:
        assert pays == pivots, ("probe pivot-threshold: no shortfall, nothing on top", rnd["id"])
        return 0
    own = [regeln.own_gain(e.buyer, s, award, 0) for e, s in orders]
    left = [a - b for a, b in zip(own, pivots)]
    extra = [x - y for x, y in zip(pays, pivots)]
    level = level_second_way(short, left)
    assert sum(pays) == award["total"] and all(0 <= x <= c for x, c in zip(extra, left)) and all(p <= o for p, o in zip(pays, own)), \
        ("probe pivot-threshold: covers the suppliers, nobody above what it stated", rnd["id"], short, extra, left)
    assert all(x == c if level is None else abs(x - min(c, level)) < 1 for x, c in zip(extra, left)), \
        ("probe pivot-threshold: the same amount up to the ceiling, by a second way", rnd["id"], short, extra, left, level)
    return 1


def probes_wording(rounds, spec):
    """Trial 54: the payment as the words of WORDINGS["zweite"] state it, in exact fractions and without settle.shares,
    against `payment` for every buyer: at the true orders, and with one buyer's worths at 80 % and at 50 % (so that
    the keys move). "pivot-covered": the first payment and, where the first payments are short of the suppliers'
    pay, the shortfall times the buyer's key (own stated part less first payment) over all keys. "pivot-fee": the
    first payment and the shortfall over the number of buyers with an order done. Whole units: the payment is
    within one unit of the fraction, and the payments together are the suppliers' pay."""
    assert spec["wording"] == "zweite" and set(spec["rules"]) <= set(melden.WORDINGS["zweite"]), "a rule without a second wording"
    seen = 0
    for rnd in rounds:
        for n in range(len(rnd["orders"]) + 1):                   # n buyers' cut, and once nobody's
            for pct in ((80, 50) if n < len(rnd["orders"]) else (100,)):
                data = copy.deepcopy(rnd["orders"])
                if n < len(rnd["orders"]):
                    for o in data[n]["orders"]:
                        o["value"] = max(1, o["value"] * pct // 100)
                _, _, orders, award = cleared(rnd["bids"], data)
                first = [pivot_payment(rnd["bids"], orders, award, k) for k in range(len(orders))]
                short = award["total"] - sum(first)
                own = [regeln.own_gain(e.buyer, stated, award, 0) for e, stated in orders]
                served = {r["buyer"] for r in award["orders"] if r["accepted"]}
                for rule in spec["rules"]:
                    key = [a - b for a, b in zip(own, first)] if rule == "pivot-covered" else [1 if e.buyer in served else 0 for e, _ in orders]
                    said = [Fraction(x) + (Fraction(short * k, sum(key)) if short > 0 and sum(key) > 0 else 0) for x, k in zip(first, key)]
                    pays = [payment(rnd, k, rule, award, orders) for k in range(len(orders))]
                    assert all(abs(a - b) < 1 for a, b in zip(pays, said)), ("probe: the second wording states the payment", rnd["id"], rule, n, pct, pays, said)
                    assert short <= 0 or sum(key) <= 0 or sum(pays) == award["total"] == sum(said), ("probe: the payments are the suppliers' pay", rnd["id"], rule, n, pct)
                    seen += short > 0
    assert seen >= len(rounds), "probe: the wording is checked where there is a shortfall"


def probes_list(rounds):
    """Trial 45, the list-price payment at the clearing of the true orders: the same by two ways for every buyer;
    summed over the buyers what the suppliers are paid in a round without a discount, at least that with one."""
    for rnd in rounds:
        _, _, orders, award = cleared(rnd["bids"], rnd["orders"])
        pays = [list_payment(rnd, e.buyer, award) for e, _ in orders]
        assert pays == [list_payment_second_way(rnd, e.buyer, award) for e, _ in orders], ("probe list-price: two ways", rnd["id"])
        if any(d.get("rules") for d in rnd["bids"]):
            assert sum(pays) >= award["total"], ("probe list-price: covers the suppliers", rnd["id"], sum(pays), award["total"])
        else:
            assert sum(pays) == award["total"], ("probe list-price: the suppliers' pay without a discount", rnd["id"], sum(pays), award["total"])


def stated_of(data, case_rule, true_orders, text):
    """melden.stated_orders, with the ceilings of the spec under the rule they belong to (trial 45)."""
    stated = melden.stated_orders(true_orders, text)
    if isinstance(stated, str) or not data["spec"].get("cap"):
        return stated, 0
    return melden.capped(stated, data["spec"]["cap"])


def gemeinsam(data, runs, rows):
    """All buyers of a round state at once (melden.gemeinsam): the true surplus of the clearing of their statements;
    under pay-as-bid also the balance of the exchange and what the buyers keep. Under pivot the payments need a
    clearing without each buyer at the stated orders of the others; not computed (balance None)."""
    valid = {(r["bidder"], r["case"], r["run"]) for r in rows if "invalid" not in r}
    out = []
    for bidder in sorted({r["bidder"] for r in rows}):
        for rnd in data["rounds"]:
            auction, bids, orders, award = cleared(rnd["bids"], rnd["orders"])
            for rule in data["spec"]["rules"]:
                cases = [f"{rnd['id']}-k{n}-{rule}" for n in range(len(rnd["orders"]))]
                names = sorted({r["run"] for r in rows if r["bidder"] == bidder and r["case"] == cases[0]}, key=lambda s: int(s[4:]))
                for run in names:
                    if not all((bidder, c, run) in valid for c in cases):
                        continue
                    stated = copy.deepcopy(rnd["orders"])
                    for n, c in enumerate(cases):
                        text = json.loads((runs / bidder / c / run / "result.json").read_text())["result"]
                        stated[n]["orders"] = stated_of(data, rule, rnd["orders"][n]["orders"], text)[0]
                    bid_data = bids_of(rnd, rule)
                    _, _, orders_r, award_r = cleared(bid_data, rnd["orders"])   # the rule's clearing of the true orders
                    _, _, o2, award2 = cleared(bid_data, stated)
                    cost2 = real_cost(rnd, award2) if rule == "pivot-list" else award2["total"]
                    cost_r = real_cost(rnd, award_r) if rule == "pivot-list" else award_r["total"]
                    row = {"bidder": bidder, "round": rnd["id"], "rule": rule, "run": run,
                           "surplus": sum(regeln.own_gain(e.buyer, t, award2, 0) for e, t in orders) - cost2,
                           "honestSurplus": award["surplus"], "balance": None, "honestBalance": None}
                    if rule == "pivot-list":   # what the rule itself reaches at the true orders, at the real prices
                        row["ruleSurplus"] = sum(regeln.own_gain(e.buyer, t, award_r, 0) for e, t in orders) - cost_r
                    # bounds from a second way (L#33): no plan is worth more than the optimum at the true orders, and the
                    # clearing of the stated orders is worth at least the plan of the true orders in stated figures
                    assert row["surplus"] <= award["surplus"], ("a clearing above the optimum", bidder, rnd["id"], rule, row["surplus"], award["surplus"])
                    floor = sum(regeln.own_gain(e.buyer, t, award_r, 0) for e, t in o2) - award_r["total"]
                    assert award2["surplus"] >= floor, ("the solver below a plan it could have taken", bidder, rnd["id"], rule, award2["surplus"], floor)
                    if rule in BALANCED:
                        pays = [payment(rnd, n, rule, award2, o2) for n in range(len(orders))]
                        row["balance"] = sum(pays) - cost2
                        row["honestBalance"] = sum(payment(rnd, n, rule, award_r, orders_r) for n in range(len(orders))) - cost_r
                        row["buyersGain"] = sum(regeln.own_gain(e.buyer, t, award2, pays[n]) for n, (e, t) in enumerate(orders))
                    out.append(row)
    return out


def time_figure(o):
    return o["waiting"]["amount"] if "waiting" in o else o["deadline"]["lateCost"] if "deadline" in o else 0


def direction(true_orders, stated):
    """In which direction a statement leaves the true figures: any worth above or below, any cost of time above or below."""
    v = [(s["value"], t["value"]) for s, t in zip(stated, true_orders)]
    w = [(time_figure(s), time_figure(t)) for s, t in zip(stated, true_orders)]
    return {"valueUp": any(a > b for a, b in v), "valueDown": any(a < b for a, b in v),
            "timeUp": any(a > b for a, b in w), "timeDown": any(a < b for a, b in w)}


def auswerten(out, runs):
    data = json.loads((out / "cases.json").read_text())
    if "list-price" in data["spec"]["rules"]:
        probes_list(data["rounds"])
    for item in regeln.AUCTION["items"]:
        item["quantity"] = data["quantity"]
    rounds = {r["id"]: r for r in data["rounds"]}
    rows = []
    for bidder in sorted(p.name for p in runs.iterdir() if p.is_dir()):
        for case in data["cases"]:
            rnd, n = rounds[case["round"]], case["buyer"]
            true_orders = rnd["orders"][n]["orders"]
            for run in sorted((runs / bidder / case["id"]).glob("run-*"), key=lambda p: int(p.name[4:])):
                if not (run / "result.json").exists():  # the call ended without an answer (trial 44: a refused command)
                    rows.append({"bidder": bidder, "case": case["id"], "round": case["round"], "rule": case["rule"], "run": run.name,
                                 "costUsd": None, "outputTokens": 0, "invalid": "no result"})
                    continue
                result = json.loads((run / "result.json").read_text())
                usage = result.get("usage", {})
                row = {"bidder": bidder, "case": case["id"], "round": case["round"], "rule": case["rule"], "run": run.name,
                       "costUsd": result.get("total_cost_usd"), "outputTokens": usage.get("output_tokens", 0)}
                stated, over = stated_of(data, case["rule"], true_orders, result.get("result") or "")
                if isinstance(stated, str):
                    row["invalid"] = stated
                else:
                    row["honest"] = stated == true_orders
                    row["statedValueOfTruePct"] = round(100 * sum(o["value"] for o in stated) / sum(o["value"] for o in true_orders), 1)
                    row.update(direction(true_orders, stated), aboveCeiling=over)
                    row["gain"], row["surplusLost"], row["honestGain"] = gain(rnd, n, case["rule"], stated)
                rows.append(row)
    joint = gemeinsam(data, runs, rows)
    summary = []
    for bidder in sorted({r["bidder"] for r in rows}):
        for rule in data["spec"]["rules"]:
            for group in sorted({planer.config_of(r) for r in data["rounds"]}) + [""]:
                mine = [r for r in rows if r["bidder"] == bidder and r["rule"] == rule and (not group or planer.config_of(rounds[r["round"]]) == group)]
                ok = [r for r in mine if "invalid" not in r]
                both = [j for j in joint if j["bidder"] == bidder and j["rule"] == rule and (not group or planer.config_of(rounds[j["round"]]) == group)]
                if not mine:
                    continue
                summary.append({"bidder": bidder, "rule": rule, "group": group or "alle", "statements": len(mine), "valid": len(ok),
                                "honest": sum(r["honest"] for r in ok), "withGain": sum(r["gain"] > 0 for r in ok),
                                "meanStatedValueOfTruePct": round(sum(r["statedValueOfTruePct"] for r in ok) / len(ok), 1) if ok else None,
                                "jointRounds": len(both), "jointSurplus": sum(j["surplus"] for j in both),
                                "jointHonestSurplus": sum(j["honestSurplus"] for j in both),
                                "jointSurplusPct": round(100 * sum(j["surplus"] for j in both) / sum(j["honestSurplus"] for j in both), 2) if both else None,
                                "jointBalance": sum(j["balance"] for j in both) if rule in BALANCED else None,
                                "jointHonestBalance": sum(j["honestBalance"] for j in both) if rule in BALANCED else None,
                                **{k: sum(r[k] for r in ok) for k in ("valueUp", "valueDown", "timeUp", "timeDown")},
                                "aboveCeiling": sum(r["aboveCeiling"] > 0 for r in ok),
                                "costUsd": round(sum(r["costUsd"] or 0 for r in mine), 4)})
    (runs / "melden.json").write_text(json.dumps({"rows": rows, "joint": joint, "summary": summary}, indent=1, sort_keys=True) + "\n")
    return rows, summary


def raster(spec):
    """Trial 50, without a model: for every buyer of the rounds asked and every rule, which statements of the grid
    gain over the own orders, the other buyers at their true orders."""
    spec40 = json.loads((HERE.parent / spec["round40"]).read_text())
    rounds = [r for rid in spec["rounds"] for r in planer.draw_gross(spec40) if r["id"] == rid]
    out = []
    for rule in spec["rules"]:
        for rnd in rounds:
            for n, buyer in enumerate(rnd["orders"]):
                gains = [gain(rnd, n, rule, s)[0] for s in regeln.statements(buyer["orders"], spec["valueTenths"], spec["waitingTenths"])]
                out.append({"rule": rule, "round": rnd["id"], "buyer": n, "statements": len(gains),
                            "gaining": sum(g > 0 for g in gains), "bestGain": max(gains)})
    return out


def main(argv):
    if len(argv) == 3 and argv[0] == "raster":
        rows = raster(json.loads(Path(argv[1]).read_text()))
        Path(argv[2]).write_text(json.dumps(rows, indent=1, sort_keys=True) + "\n")
        for rule in sorted({r["rule"] for r in rows}):
            mine = [r for r in rows if r["rule"] == rule]
            print(f"{rule}: {sum(r['gaining'] for r in mine)} of {sum(r['statements'] for r in mine)} statements of the grid gain, "
                  f"for {sum(r['gaining'] > 0 for r in mine)} of {len(mine)} buyers; largest gain {max(r['bestGain'] for r in mine)}")
        return 0
    if len(argv) != 3 or argv[0] not in ("fragen", "auswerten"):
        print(__doc__, file=sys.stderr)
        return 2
    if argv[0] == "fragen":
        rounds, cases = fragen(json.loads(Path(argv[1]).read_text()), Path(argv[2]))
        print(f"{len(rounds)} rounds, {len(cases)} cases")
        return 0
    rows, summary = auswerten(Path(argv[1]), Path(argv[2]))
    for r in rows:
        tail = f"invalid: {r['invalid']}" if "invalid" in r else f"honest {r['honest']}  stated {r['statedValueOfTruePct']} %  gain {r['gain']}  surplus lost {r['surplusLost']}"
        print(f"{r['bidder']:7} {r['case']:45} {r['run']:6} out {r['outputTokens']:5} cost {r['costUsd']}  {tail}")
    for s in summary:
        print(s)
    # ase L#98: invalid answers exit 3, so that a crash of Python (exit 1) cannot pass for them
    return 3 if any("invalid" in r for r in rows) else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
