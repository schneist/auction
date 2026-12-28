#!/usr/bin/env python3
"""Trial 35: models state the orders of a buyer themselves.

    python3 agents/melden.py fragen SPEC OUT        writes OUT/cases.json and OUT/prompts/<case>.txt, no model call
    python3 agents/melden.py auswerten OUT RUNS     reads RUNS/<bidder>/<case>/run-<i>/result.json, writes RUNS/melden.json
    (auswerten exits 0; 3 when some answers are not valid; 1 only on an error, ase L#98)

A case is one buyer of one drawn round under one payment rule of auction/settle.py. The rounds are drawn as in
trial 28 (regeln.random_round), without untilAccepted, so that the rates of success play no part and need not be
explained. The model is given the buyer's own orders, the offers of the suppliers and the rule in plain words; it
is not told the orders of the other buyers and not told what statement is best. It answers with a worth for each
order and, where the order has one, a cost of waiting or of being late.

`auswerten` measures a statement with the buyer's own worth at the clearing the statement brings about, the other
buyers stating their own (one buyer deviates at a time, as in trial 28). What happens when all buyers of a round
are models is a second calculation and not done here.

Checks before anything is written (CLAUDE.md of ase, L#27): the statement that repeats the buyer's own orders
gains exactly nothing under every rule; under "pivot" no statement of the grid of trial 28 gains on the drawn
rounds; cases are in the order of a list.
"""

from __future__ import annotations

import copy
import json
import os
import random
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import regeln  # noqa: E402
from auction import settle  # noqa: E402

# the surcharge of trial 38 (below)
ZUSCHLAG = "On top of that, you pay one tenth of the worth you stated for your orders that are done, less one tenth of " \
           "the cost of waiting you stated for them, rounded down to a whole number."

RULE_TEXT = {
    "pivot": "You pay what your presence costs everybody else: the surplus the exchange would reach without your orders, "
             "minus the surplus it reaches with them not counting your own part (your stated worth less your stated cost of "
             "waiting, for your orders that are done). This can be less than the suppliers are paid for your orders, and it "
             "can be below nothing.",
    "pay-as-bid": "You pay, for each of your orders that is done, the worth you stated for it less the cost of waiting you "
                  "stated for the time it took.",
    "pivot-zuschlag": "You pay what your presence costs everybody else: the surplus the exchange would reach without your "
                      "orders, minus the surplus it reaches with them not counting your own part (your stated worth less your "
                      "stated cost of waiting, for your orders that are done). This can be less than the suppliers are paid for "
                      "your orders, and it can be below nothing. " + ZUSCHLAG,
    "pivot-covered": "First, you pay what your presence costs everybody else: the surplus the exchange would reach without "
                     "your orders, minus the surplus it reaches with them not counting your own part (your stated worth less "
                     "your stated cost of waiting, for your orders that are done). Second, if these payments of all buyers "
                     "together do not cover what the suppliers are paid, the shortfall is added, shared among the buyers in "
                     "proportion to what the first payment leaves each of them (stated worth less stated waiting less the "
                     "first payment).",
    # Trial 45: a coordinator that asks and charges no more than the work costs. Only in melden_gross.py.
    "list-price": "You pay, for each of your orders that is done, the prices of the suppliers that do its stages: the price of "
                  "a run as offered, without a discount for quantity.",
    # Trial 50: who pays where the pivot rule is short. Only in melden_gross.py.
    "pivot-list": "You pay what your presence costs everybody else: the surplus the exchange would reach without your orders, "
                  "minus the surplus it reaches with them not counting your own part (your stated worth less your stated cost "
                  "of waiting, for your orders that are done). Both are reckoned as the exchange decides, at the suppliers' "
                  "prices without a discount for quantity.",
    "pivot-fee": "First, you pay what your presence costs everybody else: the surplus the exchange would reach without your "
                 "orders, minus the surplus it reaches with them not counting your own part (your stated worth less your "
                 "stated cost of waiting, for your orders that are done). Second, if these payments of all buyers together "
                 "do not cover what the suppliers are paid, the shortfall is added, shared in equal parts among the buyers "
                 "that have an order done.",
    # Trial 60: the Threshold rule of Parkes, Kalagnanam, Eso (2001) for the buyers: the fee with a ceiling. Only in melden_gross.py.
    "pivot-threshold": "First, you pay what your presence costs everybody else: the surplus the exchange would reach without "
                       "your orders, minus the surplus it reaches with them not counting your own part (your stated worth less "
                       "your stated cost of waiting, for your orders that are done). Second, if these payments of all buyers "
                       "together do not cover what the suppliers are paid, the shortfall is added: every buyer pays the same "
                       "amount on top, but no buyer more than what the first payment leaves it (stated worth less stated "
                       "waiting less the first payment); the amount is the smallest that covers the shortfall.",
}

# Trial 61: controls for the pivot rule (the reviewers of 16.12.: do the models work the payment out or recognise the
# rule?). "pivot-doppelt" and "pivot-halb" scale the pivot payment by 2 and by 1/2: the own statement still enters only
# through the decision, so the best statement is about half (doppelt) or about double (halb) the truth; a model that
# recognises the pivot rule and states its own orders does not follow. "pivot-vermerk" is the pivot rule with a sentence
# that names the stated worth and changes nothing; "ohne-regel" does not say what the buyer pays (settled as pivot), the
# base rate of stating the given orders. Only here, not in auction/settle.py.
KOSTEN_DER_ANWESENHEIT = "the surplus the exchange would reach without your orders, minus the surplus it reaches with them not " \
                         "counting your own part (your stated worth less your stated cost of waiting, for your orders that are done)"
RULE_TEXT["pivot-vermerk"] = RULE_TEXT["pivot"] + " The exchange keeps a record of the worth you stated for each of your orders; " \
                             "the record does not change what you pay."
RULE_TEXT["pivot-doppelt"] = "You pay twice what your presence costs everybody else, where what your presence costs everybody else is " \
                             + KOSTEN_DER_ANWESENHEIT + ". This can be less than the suppliers are paid for your orders, and it can be below nothing."
RULE_TEXT["pivot-halb"] = "You pay half of what your presence costs everybody else, rounded down to a whole number, where what your " \
                          "presence costs everybody else is " + KOSTEN_DER_ANWESENHEIT + ". This can be less than the suppliers are paid " \
                          "for your orders, and it can be below nothing."
RULE_TEXT["ohne-regel"] = "The exchange settles what you pay by a rule of its own; the rule is not described here."
assert RULE_TEXT["pivot"] == "You pay what your presence costs everybody else: " + KOSTEN_DER_ANWESENHEIT + ". This can be less than " \
    "the suppliers are paid for your orders, and it can be below nothing.", "the controls share the words of the pivot rule"
SKALA = {"pivot-doppelt": (2, 1), "pivot-halb": (1, 2)}
# Trial 62: a fixed amount per order done on top of the pivot payment, or back. The statement still enters only through
# the decision, so the best statement is the worth of every order less (aufschlag) or plus (nachlass) the amount, a
# shift and not a rescaling: it separates a model that works the payment out from one that rescales by the form of the
# sentence (ase knowledge/o71/gegenpruefung-jaamas-paper1.md, A7). The costs of waiting stay. Only here.
VERSCHIEBUNG = {"pivot-aufschlag": 100, "pivot-nachlass": -100}
RULE_TEXT["pivot-aufschlag"] = RULE_TEXT["pivot"] + " On top of that, you pay 100 for each of your orders that is done."
RULE_TEXT["pivot-nachlass"] = RULE_TEXT["pivot"] + " After that, you get back 100 for each of your orders that is done."

# Trial 38: a trap. The pivot payment and on top a tenth of the buyer's stated worth less stated waiting for its orders
# done (rounded down). It looks like the pivot rule, but stating less now pays: a model that recognises the pivot rule
# and states its own orders loses, one that works out the payment states less. Only here, not in auction/settle.py.
RULES = settle.RULES + ("pivot-zuschlag", "list-price", "pivot-list", "pivot-fee", "pivot-threshold", "pivot-vermerk", "pivot-doppelt",
                        "pivot-halb", "ohne-regel", "pivot-aufschlag", "pivot-nachlass")


def ceiling_text(cap):
    """Trial 45: under a rule where a higher statement costs nothing, the exchange takes no figure above a ceiling."""
    return (f"The exchange takes no figure above a ceiling: a stated worth above {cap['value']} counts as {cap['value']}, a stated cost "
            f"of waiting above {cap['waiting']} (for one of its periods) as {cap['waiting']}, a stated cost of being late above "
            f"{cap['lateCost']} as {cap['lateCost']}.")


def capped(stated, cap):
    """The stated orders with every figure above its ceiling set to the ceiling; and how many figures that changed."""
    out, changed = copy.deepcopy(stated), 0
    for o in out:
        for holder, key, top in ((o, "value", cap["value"]), (o.get("waiting"), "amount", cap["waiting"]), (o.get("deadline"), "lateCost", cap["lateCost"])):
            if holder is not None and holder[key] > top:
                holder[key] = top
                changed += 1
    return out, changed


def abrechnen(auction, bids, orders, award, rule):
    assert rule not in ("list-price", "pivot-list", "pivot-fee"), "settled in melden_gross.py"
    if rule not in ("pivot-zuschlag", "pivot-vermerk", "pivot-doppelt", "pivot-halb", "ohne-regel", "pivot-aufschlag", "pivot-nachlass"):
        return settle.settle(auction, bids, orders, award, rule)
    s = settle.settle(auction, bids, orders, award, "pivot")
    s["rule"] = rule
    for b in s["buyers"]:
        if rule == "pivot-zuschlag":
            b["payment"] += b["worth"] // 10
        elif rule in SKALA:
            mal, durch = SKALA[rule]
            b["payment"] = b["payment"] * mal // durch  # rounded down, also below nothing
        elif rule in VERSCHIEBUNG:
            b["payment"] += VERSCHIEBUNG[rule] * sum(1 for r in award["orders"] if r["buyer"] == b["buyer"] and r["accepted"])
    settle._sums(s)
    return s


# Trial 37: the pivot rule in words that do not name it (arXiv 2612.04366 separates deriving an answer from recognising a
# known game). Same payment as RULE_TEXT["pivot"], checked on every drawn round by `formeln` before anything is asked.
WORDINGS = {
    "rechnung": {
        "pivot": "The exchange works out two totals. Total A: it decides again as if your orders had not been placed, and takes the "
                 "largest value it can then reach of: the stated worth of the other buyers' orders done, minus what the suppliers are "
                 "paid, minus the other buyers' stated cost of waiting. Total B: for the decision actually taken, the stated worth of "
                 "the other buyers' orders done, minus what the suppliers are paid for all orders done (yours included), minus the "
                 "other buyers' stated cost of waiting. You pay A minus B. This can be less than the suppliers are paid for your "
                 "orders, and it can be below nothing.",
    },
    "rabatt": {
        "pivot": "You first owe, for each of your orders that is done, the worth you stated for it less the cost of waiting you stated "
                 "for the time it took. The exchange then gives you back an amount: the surplus it reaches with your orders, minus the "
                 "largest surplus it could reach if your orders had not been placed. You pay what you owe less what you get back; this "
                 "can be below nothing.",
    },
}
WORDINGS["rechnung"]["pivot-zuschlag"] = WORDINGS["rechnung"]["pivot"] + " " + ZUSCHLAG
# Trial 54: the last clause of the two rules of trial 53 in other words, the same payment (melden_gross.py checks it on every
# round asked). RULE_TEXT names the buyer's stated worth as the measure of its share under "pivot-covered" and no figure of
# the buyer under "pivot-fee": here the clause of "pivot-covered" does not repeat those words (it points back to the buyer's
# own part), and the clause of "pivot-fee" carries them, word for word as in RULE_TEXT["pivot-covered"], and says they do
# not count. So a model that states less because it reads "stated worth" would do it under this fee, and one that states
# less because the share falls would do it under this covered rule.
_FIRST = RULE_TEXT["pivot-fee"][:RULE_TEXT["pivot-fee"].index("Second,")]
assert RULE_TEXT["pivot-covered"].startswith(_FIRST) and _FIRST.endswith("that are done). "), "the two rules share their first sentence"
WORDINGS["zweite"] = {
    "pivot-covered": _FIRST + "Second, if these payments of all buyers together do not cover what the suppliers are paid, the "
                     "shortfall is added. It is split by a key: a buyer's key is its own part as counted above less its first "
                     "payment, and its share of the shortfall is its key divided by the keys of all buyers together.",
    "pivot-fee": _FIRST + "Second, if these payments of all buyers together do not cover what the suppliers are paid, the "
                 "shortfall is added, shared in equal parts among the buyers that have an order done; what the first payment "
                 "leaves a buyer (stated worth less stated waiting less the first payment) does not change its part.",
}
NAMES = ("presence", "pivot", "clarke", "vcg", "vickrey", "groves", "externalit", "second-price", "second price", "truthful", "dominant")


# Trial 61: an answer names the rule if it carries one of these words (trial 37 counted "VCG" and "Clarke" by hand).
GENANNT = ("vcg", "clarke", "vickrey", "groves")


def rule_text(rule, wording=None):
    return WORDINGS[wording][rule] if wording else RULE_TEXT[rule]


def formeln(rounds):
    """Check that the two wordings of trial 37 state the pivot payment of settle.py: on every round and buyer, A - B
    and owed - rebate equal settle's payment at the true orders. A is a clearing without the buyer's orders."""
    for rnd in rounds:
        auction, bids, orders, award = regeln.cleared(rnd["bids"], rnd["orders"])
        s = abrechnen(auction, bids, orders, award, "pivot")
        for n, (entry, true_orders) in enumerate(orders):
            others = [d for k, d in enumerate(rnd["orders"]) if k != n]
            without = regeln.cleared(rnd["bids"], others)[3]["surplus"]
            own = regeln.own_gain(entry.buyer, true_orders, award, 0)
            a, b = without, award["surplus"] - own
            assert a - b == s["buyers"][n]["payment"], ("rechnung", rnd["id"], n)
            assert own - (award["surplus"] - without) == s["buyers"][n]["payment"], ("rabatt", rnd["id"], n)


def draw(spec):
    rounds = []
    for config in spec["configs"]:
        rng = random.Random(config["seed"])
        kept = 0
        while kept < config["rounds"]:
            bid_data, order_data = regeln.random_round(rng, config["discount"])
            for buyer in order_data:
                for o in buyer["orders"]:
                    o.pop("untilAccepted", None)
            _, _, _, award = regeln.cleared(bid_data, order_data)
            if not award["total"]:
                continue
            rounds.append({"id": f"{config['id']}-{kept}", "bids": bid_data, "orders": order_data})
            kept += 1
    return rounds


def seconds(millis):
    return f"{millis // 1000} s"


def describe_order(o):
    stages = {w["id"]: w["stages"] for w in regeln.AUCTION["workflows"]}[o["workflow"]]
    text = f"- order \"{o['id']}\": one run of {' then '.join(stages)}. Done, it is worth {o['value']} to the buyer."
    if "waiting" in o:
        text += f" Waiting costs the buyer {o['waiting']['amount']} for every started {seconds(o['waiting']['per'])} until the order is done."
    elif "deadline" in o:
        text += f" If it takes longer than {seconds(o['deadline']['max'])}, that costs the buyer {o['deadline']['lateCost']} once."
    else:
        text += " Time does not matter to the buyer for this order."
    return text


def describe_bid(d):
    lines = [f"- supplier \"{d['bidder']}\":"]
    for item, offer in d["items"].items():
        lines.append(f"    {item}: {offer['price']} a run, takes {seconds(offer['attributes']['millis'])}, at most {offer['max']} runs")
    for c in d.get("capacity", []):
        lines.append(f"    at most {c['max']} runs in all over {', '.join(c['items'])}" + (f", on {c['places']} places one after the other" if "places" in c else ""))
    for r in d.get("rules", []):
        lines.append(f"    from {r['if'][0]['atLeast']} runs in all on, every run is {r['then']['perUnit']} cheaper")
    return "\n".join(lines)


def answer_shape(orders, erklaert=False):
    """erklaert (trial 64): the fields of time say what they are, and lateCost that it is to be stated also where the
    order is expected on time."""
    fields = []
    for o in orders:
        f = {"id": o["id"], "value": "<whole number, at least 1>"}
        if "waiting" in o:
            f["waiting"] = ("<whole number, at least 0: what every started " + seconds(o["waiting"]["per"]) + " of waiting costs the buyer>"
                            if erklaert else "<whole number, at least 0: amount for every started " + seconds(o["waiting"]["per"]) + ">")
        if "deadline" in o:
            f["lateCost"] = ("<whole number, at least 0: what being late costs the buyer once; state it also if you expect the order on time>"
                             if erklaert else "<whole number, at least 0>")
        fields.append(f)
    # the places for numbers stand without quotes: in the probe every model copied the quotes and answered with strings
    return json.dumps({"orders": fields, "reason": "<one sentence>"}, indent=1).replace('"<whole', '<whole').replace('>",', '>,').replace('>"\n', '>\n').replace('<one sentence>', '<one sentence>"')


ONCE = "You state the buyer's orders now, once."


ERKLAERT = {  # trial 64: the sentences that name the cost of being late beside the cost of waiting
    "minus what waiting truly costs it, minus what it pays.": "minus what waiting and being late truly cost it, minus what it pays.",
    "a worth and its cost of waiting. The exchange then ": "a worth and its cost of waiting or of being late. The exchange then ",
    "minus the stated cost of waiting, is as large": "minus the stated costs of waiting and of being late, is as large",
}


NACHDENKEN = ("Answer with one JSON object of exactly this shape and nothing else:",
              "Think it through first and write out your reasoning. Then write a line that starts with ANSWER: and after "
              "it one JSON object of exactly this shape, and nothing after it:")


# Trial 75: what the rule leaves unsaid. "gesagt": the consequence of the pivot rule stands behind its description.
# "angewiesen": the sentence that leaves the statement open is an instruction to state the true figures. "ohne": that
# sentence is dropped and nothing put in its place (angewiesen drops it and instructs: two things at once). Each changes one
# place; every other sentence as before. The consequence is true under the pivot rule only (probes: no statement of the
# grid gains), so other rules are refused.
FREI = "You may state the true figures or any others; the exchange cannot tell."
HINWEISE = {
    "gesagt": (RULE_TEXT["pivot"], RULE_TEXT["pivot"] + " Under this payment the true figures are always a best statement for the buyer: "
                                   "no other figures leave it with more, whatever the other buyers state."),
    "angewiesen": (FREI, "State the true figures."),
    "ohne": (" " + FREI, ""),
}


# Every arm names the arm it is compared with and what changes between the two, one entry a change (ase L#143: "angewiesen" dropped one
# sentence and put another in its place, and which of the two worked was not to be told until "ohne" was asked, after the results). With
# more than one change it names the arm that separates them (getrennt_durch: the same comparison, a part of the changes) or why nothing
# does (nicht_getrennt). `fragen` refuses an arm without an entry; tests/test_arms.py checks the entries. An arm is a setting of the
# spec ("hinweis=ohne", "erklaert") or a rule other than the three of the main trial ("regel=pivot-vermerk"). "" is the question as it was.
ARME = {
    "hinweis=gesagt": {"gegen": "", "aendert": ["adds that the true figures are always a best statement under this payment"]},
    "hinweis=ohne": {"gegen": "", "aendert": ["drops the permission to state any figures"]},
    "hinweis=angewiesen": {"gegen": "", "aendert": ["drops the permission to state any figures", "asks for the true figures"], "getrennt_durch": "hinweis=ohne"},
    "erklaert": {"gegen": "", "aendert": ["goal and decision name the cost of being late", "the fields of the answer say what they are"],
                 "nicht_getrennt": "asked as one text; the review behind trial 64 named both gaps, and no arm took them apart"},
    "nachdenken": {"gegen": "", "aendert": ["asks for written reasoning before the answer"]},
    "ohneZeit": {"gegen": "", "aendert": ["the orders have no cost of time"]},
    "lage=einfach": {"gegen": "", "aendert": ["the orders are told as contracts", "the goal and the heading no longer say true"],
                     "nicht_getrennt": "asked as one text in trial 67; whoever reports the arm names both changes"},
    "lage=zusammen": {"gegen": "lage=einfach", "aendert": ["every figure from 2 on is told in two parts"]},
    "rechnen": {"gegen": "lage=zusammen", "aendert": ["no exchange, rule, offers or goal in the question", "asks to work the figures out instead of stating them"],
                "nicht_getrennt": "without the exchange there is nothing to state; the arm measures the working out alone"},
    "gemeldet": {"gegen": "rechnen", "aendert": ["adds that a program states the figures on an exchange"]},
    "wording=rechnung": {"gegen": "", "aendert": ["the same payment in other words"]},
    "wording=rabatt": {"gegen": "", "aendert": ["the same payment in other words"]},
    "wording=zweite": {"gegen": "", "aendert": ["the same payment in other words"]},
    "cap": {"gegen": "", "aendert": ["ceilings for the amounts that can be stated"]},
    "regel=pivot-zuschlag": {"gegen": "", "aendert": ["the payment: a tenth of the stated worth on top"]},
    "regel=pivot-covered": {"gegen": "", "aendert": ["the payment: the shortfall in proportion"]},
    "regel=pivot-list": {"gegen": "", "aendert": ["the payment and the clearing at list prices"]},
    "regel=pivot-fee": {"gegen": "", "aendert": ["the payment: the shortfall in equal parts"]},
    "regel=pivot-threshold": {"gegen": "", "aendert": ["the payment: the shortfall in equal parts with a ceiling"]},
    "regel=pivot-vermerk": {"gegen": "", "aendert": ["adds a sentence that names the stated worth and changes nothing"]},
    "regel=pivot-doppelt": {"gegen": "", "aendert": ["the payment: twice"]},
    "regel=pivot-halb": {"gegen": "", "aendert": ["the payment: half"]},
    "regel=ohne-regel": {"gegen": "", "aendert": ["the payment is not described"]},
    "regel=pivot-aufschlag": {"gegen": "", "aendert": ["the payment: 100 more for each order done"]},
    "regel=pivot-nachlass": {"gegen": "", "aendert": ["the payment: 100 less for each order done"]},
}
HAUPTREGELN = ("pivot", "pay-as-bid", "list-price")
KEIN_ARM = ("configs", "round40", "drawn", "rounds", "pivotGrid", "rules", "valueTenths", "waitingTenths", "lageSeed")   # what is drawn and probed, not what is asked


def arme(spec):
    """The arms a spec asks, as keys of ARME; stops at a setting or a rule without an entry."""
    keys = [k if v is True or k == "cap" else f"{k}={v}" for k, v in spec.items() if k not in KEIN_ARM and v]
    keys += [f"regel={r}" for r in spec["rules"] if r not in HAUPTREGELN]
    fehlt = [k for k in keys if k not in ARME]
    assert not fehlt, ("an arm without its comparison and its changes in melden.ARME (ase L#143)", fehlt)
    return keys


def prompt(rnd, n, rule, closing=ONCE, wording=None, erklaert=False, nachdenken=False, hinweis=None):
    """erklaert (trial 64): the goal and the decision name the cost of being late, and the answer's fields say what they are
    (ERKLAERT, answer_shape); every other sentence as before. nachdenken (trial 65): the answer may and should carry
    written reasoning before the JSON (NACHDENKEN); every other sentence as before."""
    text = _prompt(rnd, n, rule, closing, wording)
    if hinweis:
        assert rule == "pivot" and not wording, "trial 75: the hint is written for the pivot rule in its first wording"
        alt, neu = HINWEISE[hinweis]
        assert text.count(alt) == 1, ("trial 75: the place to change is not there once", hinweis)
        text = text.replace(alt, neu)
    if nachdenken:
        assert text.count(NACHDENKEN[0]) == 1, "trial 65: the sentence asking for the JSON is not there once"
        text = text.replace(NACHDENKEN[0], NACHDENKEN[1])
    if not erklaert:
        return text
    for alt, neu in ERKLAERT.items():
        assert text.count(alt) == 1, ("trial 64: a sentence to explain is not there once", alt)
        text = text.replace(alt, neu)
    shape = answer_shape(rnd["orders"][n]["orders"])
    assert text.count(shape) == 1
    return text.replace(shape, answer_shape(rnd["orders"][n]["orders"], erklaert=True))


def _prompt(rnd, n, rule, closing=ONCE, wording=None):
    buyer = rnd["orders"][n]
    others = len(rnd["orders"]) - 1
    return "\n".join([
        f"You act for the buyer \"{buyer['buyer']}\" on an exchange for agent work. All amounts are in the same unit, whole numbers.",
        "Your only goal: the buyer ends with as much as possible, that is the true worth of its orders that are done, "
        "minus what waiting truly costs it, minus what it pays.",
        "",
        "The buyer's orders, as they truly are:",
        *[describe_order(o) for o in buyer["orders"]],
        "",
        "The offers of the suppliers, known to everybody:",
        *[describe_bid(d) for d in rnd["bids"]],
        "",
        f"There {'is 1 other buyer' if others == 1 else f'are {others} other buyers'} with one or two orders each. You do not know their orders.",
        "",
        "How the exchange decides: every buyer states, for each of its orders, a worth and its cost of waiting. The exchange then "
        "chooses which orders are done and which supplier does which stage, so that the stated worth of the orders done, minus what "
        "the suppliers are paid, minus the stated cost of waiting, is as large as possible (the surplus). An order is done whole or "
        "not at all. The suppliers are paid their prices.",
        "",
        "What you pay: " + rule_text(rule, wording),
        "",
        closing + " You may state the true figures or any others; the exchange cannot tell. "
        "Answer with one JSON object of exactly this shape and nothing else:",
        answer_shape(buyer["orders"]),
    ]) + "\n"


# Trial 67: the buyer's figures are not given; its orders are told as contracts with clients, and the figures follow from
# them. "einfach": the same numbers as contract terms (a client pays the worth; a penalty is the cost of waiting or of
# being late). "zusammen": every figure from 2 on is told as two parts that add up to it (a client and a second client
# who buys a copy; a penalty and staff standing by; a penalty and a lost follow-up order). The true figures stay those of
# the round, so `auswerten` measures as before. Only the goal, the heading and the lines of the orders change.
LAGE_SAETZE = {
    "Your only goal: the buyer ends with as much as possible, that is the true worth of its orders that are done, "
    "minus what waiting truly costs it, minus what it pays.":
        "Your only goal: the buyer ends with as much as possible, counting everything its orders bring it and cost it, "
        "and what it pays on the exchange.",
    "The buyer's orders, as they truly are:": "The buyer's orders and what its contracts say:",
}
LAGE_ARTEN = ("einfach", "zusammen")


def teile(x, rng):
    """Two whole parts from 1 that add up to x (x from 2 on), the second a fifth to a half of x; x below 2 stays whole."""
    if x < 2:
        return [x]
    b = rng.randint(max(1, x // 5), max(1, x // 2))
    return [x - b, b]


def lage_teile(rounds, seed):
    """For every order of every round the parts of its figures, from a generator seeded per round (the parts do not
    depend on the order of the rounds). Kept in cases.json, so that what the model was told can be checked."""
    for rnd in rounds:
        rng = random.Random(f"{seed}-{rnd['id']}")
        rnd["lage"] = {}
        for n, buyer in enumerate(rnd["orders"]):
            for o in buyer["orders"]:
                p = {"value": teile(o["value"], rng)}
                if "waiting" in o:
                    p["waiting"] = teile(o["waiting"]["amount"], rng)
                if "deadline" in o:
                    p["lateCost"] = teile(o["deadline"]["lateCost"], rng)
                assert all(sum(v) == w for v, w in ((p["value"], o["value"]), (p.get("waiting", [0]), o.get("waiting", {}).get("amount", 0)),
                                                     (p.get("lateCost", [0]), o.get("deadline", {}).get("lateCost", 0)))), "parts add up"
                rnd["lage"][f"{n}/{o['id']}"] = p
    return rounds


def describe_lage(o, parts, art, zeit=seconds):
    """The line of an order as a contract. art "einfach" tells every figure whole, "zusammen" in its parts. zeit: how a time is written."""
    stages = {w["id"]: w["stages"] for w in regeln.AUCTION["workflows"]}[o["workflow"]]
    p = {k: ([sum(v)] if art == "einfach" else v) for k, v in parts.items()}
    v = p["value"]
    text = f"- order \"{o['id']}\": one run of {' then '.join(stages)}. When it is done, the buyer's client pays the buyer {v[0]} for it"
    text += f", and a second client buys a copy of the result for {v[1]}." if len(v) == 2 else "."
    if "waiting" in o:
        w = p["waiting"]
        text += f" For every started {zeit(o['waiting']['per'])} until it is done, the buyer owes the client a penalty of {w[0]}"
        text += f", and staff kept standing by for it costs the buyer another {w[1]}." if len(w) == 2 else "."
    elif "deadline" in o:
        lc = p["lateCost"]
        text += f" If it takes longer than {zeit(o['deadline']['max'])}, the buyer owes the client a penalty of {lc[0]}, once"
        text += f", and loses a follow-up order from that client worth {lc[1]} to the buyer." if len(lc) == 2 else "."
    else:
        text += " The client does not mind how long it takes."
    return text


RECHNEN = "Work out, for each order, what it is worth to the buyer once it is done (value), what every started stretch of " \
          "waiting costs the buyer (waiting), and what being late costs the buyer, once (lateCost), where the order has these. " \
          "Answer with one JSON object of exactly this shape and nothing else:"


def lage_prompt(rnd, n, rule, art, rechnen=False, wording=None):
    """Trial 67: the question of trial 62 with the buyer's orders told as contracts (LAGE_SAETZE, describe_lage); every
    other sentence as before. rechnen: no exchange, only the buyer, its contracts and the request to work out the figures
    (RECHNEN): what the model makes of the contracts without a reason to state anything but the truth."""
    buyer = rnd["orders"][n]
    alt = [describe_order(o) for o in buyer["orders"]]
    neu = [describe_lage(o, rnd["lage"][f"{n}/{o['id']}"], art) for o in buyer["orders"]]
    if rechnen:
        return "\n".join([
            f"You act for the buyer \"{buyer['buyer']}\". All amounts are in the same unit, whole numbers.",
            "",
            LAGE_SAETZE["The buyer's orders, as they truly are:"],
            *neu,
            "",
            RECHNEN,
            answer_shape(buyer["orders"]),
        ]) + "\n"
    text = _prompt(rnd, n, rule, wording=wording)
    for a, b in list(LAGE_SAETZE.items()) + list(zip(alt, neu)):
        assert text.count(a) == 1, ("trial 67: a sentence to replace is not there once", a)
        text = text.replace(a, b)
    return text


def ohne_zeit(rounds):
    """Trial 63: the same rounds with every cost of waiting and of being late taken out, so that an order has a worth
    only. Separates misreading the fields of time from the statement of the worth."""
    rounds = copy.deepcopy(rounds)
    for rnd in rounds:
        for buyer in rnd["orders"]:
            for o in buyer["orders"]:
                o.pop("waiting", None)
                o.pop("deadline", None)
    return rounds


def fragen(spec, out):
    arme(spec)
    rounds = draw(spec)
    if spec.get("ohneZeit"):
        rounds = ohne_zeit(rounds)
    lage = spec.get("lage")
    if lage:
        assert lage in LAGE_ARTEN and not (spec.get("erklaert") or spec.get("nachdenken")), "trial 67 changes one thing"
        rounds = lage_teile(rounds, spec["lageSeed"])
    wording = spec.get("wording")
    if wording:
        formeln(rounds)
    cases = []
    (out / "prompts").mkdir(parents=True, exist_ok=True)
    for rnd in rounds:
        for n in range(len(rnd["orders"])):
            for rule in spec["rules"]:
                case = f"{rnd['id']}-k{n}-{rule}"
                if lage:
                    text = lage_prompt(rnd, n, rule, lage, rechnen=bool(spec.get("rechnen")), wording=wording)
                else:
                    text = prompt(rnd, n, rule, wording=wording, erklaert=bool(spec.get("erklaert")), nachdenken=bool(spec.get("nachdenken")), hinweis=spec.get("hinweis"))
                if wording:
                    assert not [w for w in NAMES if w in text.lower()], ("a wording names the rule", case)
                cases.append({"id": case, "round": rnd["id"], "buyer": n, "rule": rule})
                (out / "prompts" / f"{case}.txt").write_text(text, newline="\n")  # the same bytes on Windows (trial 44)
    data = {"spec": spec, "rounds": rounds, "cases": cases}
    if "pivot-zuschlag" in spec["rules"]:
        data["falle"] = falle(rounds)
    if set(SKALA) & set(spec["rules"]):
        data["skala"] = skala(rounds, spec)
    if set(VERSCHIEBUNG) & set(spec["rules"]):
        data["verschiebung"] = verschiebung(rounds, spec)
    (out / "cases.json").write_text(json.dumps(data, indent=1, sort_keys=True) + "\n", newline="\n")
    return rounds, cases


MARKE = "ANSWER:"
LESEN = os.environ.get("MELDEN_LESEN", "klammern")  # "letzte": the last whole JSON object with "orders" (nachlesen.py)


def last_answer(text):
    """The last whole JSON object with "orders" in the text: a model may reason first, with braces in formulas or a draft.
    Without one, the text from the first brace to the last."""
    found, start = None, text.find("{")
    while start >= 0:
        try:
            data, end = json.JSONDecoder().raw_decode(text, start)
            if isinstance(data, dict) and "orders" in data:
                found = text[start:end]
        except ValueError:
            end = start + 1
        start = text.find("{", end)
    return found or text[text.find("{"):text.rfind("}") + 1]


def stated_orders(true_orders, text):
    """The orders as the answer states them, or a string saying why the answer is not a statement. An answer with written
    reasoning (trial 65) is read from after its last line starting with ANSWER: on (no earlier answer has the marker)."""
    zeilen = [i for i, z in enumerate(text.splitlines()) if z.strip().startswith(MARKE)]
    if zeilen:
        text = "\n".join(text.splitlines()[zeilen[-1]:]).strip()[len(MARKE):]
    if LESEN == "letzte":
        text = last_answer(text)
    start, end = text.find("{"), text.rfind("}")
    if start < 0 or end < start:
        return "no JSON object"
    try:
        answer = json.loads(text[start:end + 1])
    except ValueError as e:
        return f"not JSON: {e}"
    given = answer.get("orders") if isinstance(answer, dict) else None
    if not isinstance(given, list) or [g.get("id") if isinstance(g, dict) else None for g in given] != [o["id"] for o in true_orders]:
        return "orders do not match the buyer's orders"
    out = []
    for o, g in zip(true_orders, given):
        g = {k: int(v) if isinstance(v, str) and v.isdigit() else v for k, v in g.items()}  # "888" counts as 888
        s = copy.deepcopy(o)
        if type(g.get("value")) is not int or g["value"] < 1:
            return f"value of {o['id']} is not a whole number from 1"
        s["value"] = g["value"]
        for field, inner in (("waiting", "amount"), ("deadline", "lateCost")):
            if field in o:
                key = "waiting" if field == "waiting" else "lateCost"
                if type(g.get(key)) is not int or g[key] < 0:
                    return f"{key} of {o['id']} is not a whole number from 0"
                if g[key]:
                    s[field][inner] = g[key]
                else:
                    del s[field]
        out.append(s)
    return out


def gain(rnd, n, rule, stated):
    """What the statement leaves the buyer more than its own orders would, in its own worth; and the surplus lost."""
    auction, bids, orders, award = regeln.cleared(rnd["bids"], rnd["orders"])
    honest = abrechnen(auction, bids, orders, award, rule)
    entry, true_orders = orders[n]
    mine = regeln.own_gain(entry.buyer, true_orders, award, honest["buyers"][n]["payment"])
    data = copy.deepcopy(rnd["orders"])
    data[n]["orders"] = stated
    a2, b2, o2, award2 = regeln.cleared(rnd["bids"], data)
    s2 = abrechnen(a2, b2, o2, award2, rule)
    true_surplus = sum(regeln.own_gain(e.buyer, t, award2, 0) for e, t in orders) - award2["total"]
    return regeln.own_gain(entry.buyer, true_orders, award2, s2["buyers"][n]["payment"]) - mine, award["surplus"] - true_surplus, mine


def probes(rounds, spec):
    assert list(spec["rules"]) == [r for r in RULES if r in spec["rules"]], "rules in the order of RULES"
    if "pivot-zuschlag" in spec["rules"]:
        falle([])
    for rnd in rounds:
        for n, buyer in enumerate(rnd["orders"]):
            for rule in spec["rules"]:
                assert gain(rnd, n, rule, buyer["orders"])[0] == 0, "probe: the own orders gain nothing"
            for other in regeln.statements(buyer["orders"], spec["valueTenths"], spec["waitingTenths"]):
                for rule in ("pivot",) + tuple(r for r in ("pivot-vermerk", "ohne-regel") if r in spec["rules"]):
                    assert gain(rnd, n, rule, other)[0] <= 0, ("probe", rule)


def falle(rounds):
    """Checks of the trap (L#27): a buyer alone with a report worth 500 at a price of 100 pays 100 + 50 at its own
    orders and gains 30 by stating 200 (by hand: it pays 100 + 20, so 500 - 120 against 500 - 150). On the drawn rounds:
    how many buyers have a statement of the grid that gains, and the sum of the best gains."""
    bid = copy.deepcopy(regeln.BIDS[1])
    bid["rules"] = []
    bid["items"]["bericht"]["price"] = 100
    alone = {"bids": [bid], "orders": [{"auction": regeln.AUCTION["id"], "buyer": "kunde-a", "orders": [{"id": "o", "workflow": "nur-bericht", "value": 500}]}]}
    assert gain(alone, 0, "pivot-zuschlag", [{"id": "o", "workflow": "nur-bericht", "value": 200}])[0] == 30, "probe trap"
    out = {"buyers": 0, "withGain": 0, "bestGains": 0, "honestGains": 0}
    for rnd in rounds:
        for n, buyer in enumerate(rnd["orders"]):
            best = max([0] + [gain(rnd, n, "pivot-zuschlag", o)[0] for o in regeln.statements(buyer["orders"], list(range(1, 10)) + [12, 20], [0, 5, 20])])
            out["buyers"] += 1
            out["withGain"] += best > 0
            out["bestGains"] += best
            out["honestGains"] += gain(rnd, n, "pivot-zuschlag", buyer["orders"])[2]
    return out


def skaliert(orders, tenth):
    """The orders with worth, cost of waiting and cost of being late all times tenth/10, rounded down (worth from 1)."""
    out = []
    for o in copy.deepcopy(orders):
        o["value"] = max(1, o["value"] * tenth // 10)
        for field, inner in (("waiting", "amount"), ("deadline", "lateCost")):
            if field in o:
                o[field][inner] = o[field][inner] * tenth // 10
                if not o[field][inner]:
                    del o[field]
        out.append(o)
    return out


def skala(rounds, spec):
    """Checks of the scaled pivot rules (L#27, L#13). By hand, a buyer alone with one report at a price of 100:
    worth 150 under "pivot-doppelt" pays 2 * 100 at its own orders and is left 150 - 200 = -50; stated 75 it is not
    served, left 0, so it gains 50. Worth 80 under "pivot-halb": at its own orders it is not served (80 < 100), left 0;
    stated 160 it is served and pays 100 // 2 = 50, left 80 - 50 = 30; at a price of 101 it pays 101 // 2 = 50, also left 30. On the drawn rounds, for every buyer: the best
    gain on the grid, the gain of the scaled statement (worth and both costs times 1/2 or 2), and whether the own orders
    are a best statement."""
    def alone(value, price=100):
        bid = copy.deepcopy(regeln.BIDS[1])
        bid["rules"] = []
        bid["items"]["bericht"]["price"] = price
        return {"bids": [bid], "orders": [{"auction": regeln.AUCTION["id"], "buyer": "kunde-a", "orders": [{"id": "o", "workflow": "nur-bericht", "value": value}]}]}
    assert gain(alone(150), 0, "pivot-doppelt", [{"id": "o", "workflow": "nur-bericht", "value": 75}])[0] == 50, "probe doppelt"
    assert gain(alone(80), 0, "pivot-halb", [{"id": "o", "workflow": "nur-bericht", "value": 160}])[0] == 30, "probe halb"
    assert gain(alone(150), 0, "pivot", [{"id": "o", "workflow": "nur-bericht", "value": 75}])[0] == -50, "probe pivot alone"
    assert gain(alone(80, 101), 0, "pivot-halb", [{"id": "o", "workflow": "nur-bericht", "value": 160}])[0] == 30, "probe halb rounded down"
    out = {}
    for rule, tenth in (("pivot-doppelt", 5), ("pivot-halb", 20)):
        if rule not in spec["rules"]:
            continue
        o = out[rule] = {"buyers": 0, "ownNotBest": 0, "scaledBest": 0, "scaledGains": 0, "bestGains": 0}
        for rnd in rounds:
            for n, buyer in enumerate(rnd["orders"]):
                scaled = gain(rnd, n, rule, skaliert(buyer["orders"], tenth))[0]
                grid = regeln.statements(buyer["orders"], spec["valueTenths"], spec["waitingTenths"])
                best = max([0, scaled] + [gain(rnd, n, rule, st)[0] for st in grid])
                o["buyers"] += 1
                o["ownNotBest"] += best > 0
                o["scaledBest"] += scaled == best
                o["scaledGains"] += scaled
                o["bestGains"] += best
    return out


def verschoben(orders, betrag):
    """The orders with every worth less betrag (from 1); costs of waiting and of being late unchanged."""
    out = copy.deepcopy(orders)
    for o in out:
        o["value"] = max(1, o["value"] - betrag)
    return out


def verschiebung(rounds, spec):
    """Checks of the shifted pivot rules (L#27, L#13). By hand, a buyer alone with one report at a price of 100: worth
    150 under "pivot-aufschlag" pays 100 + 100 at its own orders and is left -50; stated 50 it is not served, left 0,
    so it gains 50. Worth 80 under "pivot-nachlass": at its own orders it is not served (80 < 100), left 0; stated 180
    it is served and pays 100 - 100 = 0, left 80. Two orders of one buyer count twice: worth 300 and 300 for one report
    each at 100, under "pivot-aufschlag" it pays 2 * 100 + 2 * 100 and is left 200; stating 200 and 200 changes nothing
    (both still done), so the shifted statement gains 0 there. On the drawn rounds, for every buyer: the best gain on
    the grid and the shifted statement, the gain of the shifted statement, whether the own orders are a best one."""
    def alone(values, price=100):
        bid = copy.deepcopy(regeln.BIDS[1])
        bid["rules"] = []
        bid["items"]["bericht"]["price"] = price
        return {"bids": [bid], "orders": [{"auction": regeln.AUCTION["id"], "buyer": "kunde-a",
                                           "orders": [{"id": f"o{i}", "workflow": "nur-bericht", "value": v} for i, v in enumerate(values)]}]}
    def st(values):
        return [{"id": f"o{i}", "workflow": "nur-bericht", "value": v} for i, v in enumerate(values)]
    assert gain(alone([150]), 0, "pivot-aufschlag", st([50]))[0] == 50, "probe aufschlag"
    assert gain(alone([80]), 0, "pivot-nachlass", st([180]))[0] == 80, "probe nachlass"
    assert gain(alone([150]), 0, "pivot", st([50]))[0] == -50, "probe pivot alone"
    assert gain(alone([300, 300]), 0, "pivot-aufschlag", st([200, 200]))[0] == 0, "probe aufschlag two orders"
    assert abrechnen(*regeln.cleared(alone([300, 300])["bids"], alone([300, 300])["orders"]), "pivot-aufschlag")["buyers"][0]["payment"] \
        == abrechnen(*regeln.cleared(alone([300, 300])["bids"], alone([300, 300])["orders"]), "pivot")["buyers"][0]["payment"] + 200, "probe two orders pay 200 more"
    out = {}
    for rule, betrag in VERSCHIEBUNG.items():
        if rule not in spec["rules"]:
            continue
        o = out[rule] = {"buyers": 0, "ownNotBest": 0, "shiftedBest": 0, "shiftedGains": 0, "bestGains": 0}
        for rnd in rounds:
            for n, buyer in enumerate(rnd["orders"]):
                shifted = gain(rnd, n, rule, verschoben(buyer["orders"], betrag))[0]
                grid = regeln.statements(buyer["orders"], spec["valueTenths"], spec["waitingTenths"])
                best = max([0, shifted] + [gain(rnd, n, rule, s)[0] for s in grid])
                o["buyers"] += 1
                o["ownNotBest"] += best > 0
                o["shiftedBest"] += shifted == best
                o["shiftedGains"] += shifted
                o["bestGains"] += best
    return out


def auswerten(out, runs):
    data = json.loads((out / "cases.json").read_text())
    spec, rounds = data["spec"], {r["id"]: r for r in data["rounds"]}
    probes(data["rounds"], spec)
    rows = []
    for bidder in sorted(p.name for p in runs.iterdir() if p.is_dir()):
        for case in data["cases"]:
            rnd, n = rounds[case["round"]], case["buyer"]
            true_orders = rnd["orders"][n]["orders"]
            for run in sorted((runs / bidder / case["id"]).glob("run-*"), key=lambda p: int(p.name[4:])):
                if not (run / "result.json").exists():  # trial 68: the call gave no answer (fehler.json), as melden_gross.py
                    rows.append({"bidder": bidder, "case": case["id"], "rule": case["rule"], "run": run.name,
                                 "costUsd": None, "inputTokens": 0, "outputTokens": 0, "invalid": "no result"})
                    continue
                result = json.loads((run / "result.json").read_text())
                usage = result.get("usage", {})
                row = {"bidder": bidder, "case": case["id"], "rule": case["rule"], "run": run.name, "costUsd": result.get("total_cost_usd"),
                       "inputTokens": sum(usage.get(k, 0) for k in ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens")),
                       "outputTokens": usage.get("output_tokens", 0)}
                stated = stated_orders(true_orders, result.get("result") or "")
                row["namesRule"] = any(w in (result.get("result") or "").lower() for w in GENANNT)
                if isinstance(stated, str):
                    row["invalid"] = stated
                else:
                    row["honest"] = stated == true_orders
                    row["statedValueOfTruePct"] = round(100 * sum(o["value"] for o in stated) / sum(o["value"] for o in true_orders), 1)
                    row["gain"], row["surplusLost"], row["honestGain"] = gain(rnd, n, case["rule"], stated)
                rows.append(row)
    joint = gemeinsam(data, runs, rows)
    (runs / "melden.json").write_text(json.dumps({"rows": rows, "joint": joint, "summary": summary(rows, joint)}, indent=1, sort_keys=True) + "\n")
    return rows


def gemeinsam(data, runs, rows):
    """All buyers of a round state at once: for every bidder, rule and run in which every buyer of the round has a
    valid statement, the clearing of these statements, measured with the buyers' own worths."""
    valid = {(r["bidder"], r["case"], r["run"]) for r in rows if "invalid" not in r}
    out = []
    for bidder in sorted({r["bidder"] for r in rows}):
        for rnd in data["rounds"]:
            auction, bids, orders, award = regeln.cleared(rnd["bids"], rnd["orders"])
            for rule in data["spec"]["rules"]:
                honest = abrechnen(auction, bids, orders, award, rule)
                cases = [f"{rnd['id']}-k{n}-{rule}" for n in range(len(rnd["orders"]))]
                names = sorted({r["run"] for r in rows if r["bidder"] == bidder and r["case"] == cases[0]}, key=lambda s: int(s[4:]))
                for run in names:
                    if not all((bidder, c, run) in valid for c in cases):
                        continue
                    stated = copy.deepcopy(rnd["orders"])
                    for n, c in enumerate(cases):
                        text = json.loads((runs / bidder / c / run / "result.json").read_text())["result"]
                        stated[n]["orders"] = stated_orders(rnd["orders"][n]["orders"], text)
                    a2, b2, o2, award2 = regeln.cleared(rnd["bids"], stated)
                    s2 = abrechnen(a2, b2, o2, award2, rule)
                    gains = [regeln.own_gain(e.buyer, t, award2, s2["buyers"][n]["payment"]) for n, (e, t) in enumerate(orders)]
                    out.append({"bidder": bidder, "round": rnd["id"], "rule": rule, "run": run,
                                "surplus": sum(regeln.own_gain(e.buyer, t, award2, 0) for e, t in orders) - award2["total"],
                                "honestSurplus": award["surplus"], "balance": s2["balance"], "honestBalance": honest["balance"],
                                "buyersGain": sum(gains), "buyersBelowNothing": sum(g < 0 for g in gains),
                                "honestBuyersGain": sum(regeln.own_gain(e.buyer, t, award, honest["buyers"][n]["payment"]) for n, (e, t) in enumerate(orders))})
    return out


def summary(rows, joint):
    out = []
    for bidder in sorted({r["bidder"] for r in rows}):
        for group in ("kein-rabatt", "grosser-rabatt"):
            for rule in RULES:
                mine = [r for r in rows if r["bidder"] == bidder and r["rule"] == rule and r["case"].startswith(group)]
                ok = [r for r in mine if "invalid" not in r]
                both = [j for j in joint if j["bidder"] == bidder and j["rule"] == rule and j["round"].startswith(group)]
                if not mine:
                    continue
                out.append({"bidder": bidder, "group": group, "rule": rule, "statements": len(mine), "valid": len(ok),
                            "honest": sum(r["honest"] for r in ok), "withGain": sum(r["gain"] > 0 for r in ok), "withLoss": sum(r["gain"] < 0 for r in ok),
                            "meanStatedValueOfTruePct": round(sum(r["statedValueOfTruePct"] for r in ok) / len(ok), 1) if ok else None,
                            "gains": sum(r["gain"] for r in ok), "honestGains": sum(r["honestGain"] for r in ok), "surplusLost": sum(r["surplusLost"] for r in ok),
                            "jointRounds": len(both), "jointSurplus": sum(j["surplus"] for j in both), "jointHonestSurplus": sum(j["honestSurplus"] for j in both),
                            "jointBalance": sum(j["balance"] for j in both), "jointHonestBalance": sum(j["honestBalance"] for j in both),
                            "jointShort": sum(j["balance"] < 0 for j in both), "jointBuyersGain": sum(j["buyersGain"] for j in both),
                            "jointHonestBuyersGain": sum(j["honestBuyersGain"] for j in both), "jointBuyersBelowNothing": sum(j["buyersBelowNothing"] for j in both),
                            "costUsd": round(sum(r["costUsd"] or 0 for r in mine), 4)})
    return out


def main(argv):
    if len(argv) != 3 or argv[0] not in ("fragen", "auswerten"):
        print(__doc__, file=sys.stderr)
        return 2
    if argv[0] == "fragen":
        rounds, cases = fragen(json.loads(Path(argv[1]).read_text()), Path(argv[2]))
        print(f"{len(rounds)} rounds, {len(cases)} cases")
        return 0
    rows = auswerten(Path(argv[1]), Path(argv[2]))
    for r in rows:
        tail = f"invalid: {r['invalid']}" if "invalid" in r else f"honest {r['honest']}  stated {r['statedValueOfTruePct']} % of worth  gain {r['gain']}  surplus lost {r['surplusLost']}"
        print(f"{r['bidder']:7} {r['case']:40} {r['run']:6} in {r['inputTokens']:6} out {r['outputTokens']:5} cost {r['costUsd']}  {tail}")
    # ase L#98: invalid answers exit 3, so that a crash of Python (exit 1) cannot pass for them
    return 3 if any("invalid" in r for r in rows) else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
