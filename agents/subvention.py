#!/usr/bin/env python3
"""Trial 48, the figures around it: who can pay the shortfall of the pivot rule, and what it costs. No runs.

    python3 agents/subvention.py

First the hand example, checked at the solver (asserted): n buyers, one order each, one supplier whose every further
run costs the list price less a fixed part f. By hand every buyer pays p - f under pivot, the supplier gets
n*p - (n-1)*f, and the exchange is short by f. With a discount on all units from n runs every buyer pays p - n*f.
Then figures read from the result files of trials 28, 32, 42 and 43; they are printed, not written.
"""
import copy
import json
import math
import sys
from fractions import Fraction as F
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import regeln  # noqa: E402
from auction import settle  # noqa: E402

A = str(HERE) + "/"


def case(n, p, f, value, kind):
    bids = copy.deepcopy(regeln.BIDS)
    for d in bids:
        for o in d["items"].values():
            o["price"] = 5000
        d["rules"] = []
    bids[1]["items"]["bericht"]["price"] = p
    if kind == "incremental":
        bids[1]["rules"] = [{"id": "sitzung", "if": [{"type": "MinQuantity", "items": ["bericht"], "atLeast": 2}],
                             "then": {"type": "IncrementalDiscount", "items": ["bericht"], "perUnit": f, "above": 1}}]
    elif kind == "total":
        bids[1]["rules"] = [{"id": "menge", "if": [{"type": "MinQuantity", "items": ["bericht"], "atLeast": n}],
                             "then": {"type": "TotalQuantityDiscount", "items": ["bericht"], "perUnit": f}}]
    orders = [{"auction": regeln.AUCTION["id"], "buyer": f"kunde-{b}", "orders": [{"id": "o0", "workflow": "nur-bericht", "value": value}]} for b in range(n)]
    auction, b, o, award = regeln.cleared(bids, orders)
    out = {}
    for rule in ("pivot", "pivot-covered"):
        s = settle.settle(auction, b, o, award, rule)
        out[rule] = (s["suppliers"], [x["payment"] for x in s["buyers"]], s["balance"])
    return award["surplus"], out

for n in (2, 3, 5):
    p, f, v = 100, 40, 1000
    surplus, out = case(n, p, f, v, "incremental")
    sup, pay, bal = out["pivot"]
    assert sup == n * p - (n - 1) * f and pay == [p - f] * n and bal == -f, (n, out)
    assert out["pivot-covered"][2] == 0
    print("incremental", n, "surplus", surplus, out)
    surplus, out = case(n, p, f, v, "total")
    sup, pay, bal = out["pivot"]
    # by hand: all n needed for the discount; without one buyer the others pay p each, so it pays p - n*f (not below 0 here)
    assert sup == n * (p - f) and pay == [p - n * f] * n and bal == -n * (n - 1) * f, (n, out)
    print("total      ", n, "surplus", surplus, out)
surplus, out = case(3, 100, 0, 1000, "none")
assert out["pivot"][2] == 0, out
print("no discount", out)

def pct(a, b, n=2): return f"{float(F(a, b) * 100):.{n}f}"
R = json.load(open(A + "round43/listenpreis.json"))["rounds"]
opt = sum(r["optimum"] for r in R); bal = sum(r["pivotBalance"] for r in R)
short = [r for r in R if r["pivotBalance"] < 0]; S = -sum(r["pivotBalance"] for r in short)
plus = sum(r["pivotBalance"] for r in R if r["pivotBalance"] > 0)
print("80 rounds: optimum", opt, "pivot balance", bal, "=", plus, "-", S, "; short rounds", len(short))
assert plus - S == bal
print("  subsidy of optimum %", pct(S, opt, 3), "; of suppliers in short rounds %", pct(S, sum(r["pivotSuppliers"] for r in short)), "; of all supplier payments %", pct(S, sum(r["pivotSuppliers"] for r in R), 3))
print("  surplus covers subsidy", f"{plus / S:.1f}", "times; net", bal)
lost = opt - sum(r["listSurplus"] for r in R)
print("  pivot at list prices loses", lost, "; per unit of subsidy", f"{lost / S:.2f}")
for r in short: print("   ", r["round"], r["pivotBalance"], "suppliers", r["pivotSuppliers"], pct(-r["pivotBalance"], r["pivotSuppliers"], 1), "%  list-price loss in this round", r["optimum"] - r["listSurplus"])
print("  list-price loss in the short rounds", sum(r["optimum"] - r["listSurplus"] for r in short), "in the others", sum(r["optimum"] - r["listSurplus"] for r in R if r["pivotBalance"] >= 0))
# queue of trial 40
# per buyer gains under pivot when all state truth
rows = json.load(open(A + "round42/serie.json"))["rows"]
g = {}
for x in rows:
    if x["rule"] == "pivot":
        k = (x["round"], x["case"])
        g.setdefault(k, set()).add(x["honestGain"])
assert all(len(v) == 1 for v in g.values()), "honest gain differs between bidders"
gain = {k: next(iter(v)) for k, v in g.items()}
print("buyers", len(gain), "sum of gains", sum(gain.values()), "check optimum - balance", opt - bal)
zero = sum(v == 0 for v in gain.values())
print("  buyers with gain 0:", zero, "of", len(gain))
by = {}
for (rnd, case), v in gain.items(): by.setdefault(rnd, []).append(v)
print("  short rounds, even fee that covers the round:")
hit = tot = 0
for r in short:
    gs = by[r["round"]]; fee = math.ceil(F(-r["pivotBalance"], len(gs)))
    below = sum(v < fee for v in gs); hit += below; tot += len(gs)
    print("   ", r["round"], "buyers", len(gs), "fee", fee, "gains", sorted(gs), "below fee", below)
print("   buyers whose gain is below the fee:", hit, "of", tot)
fee = math.ceil(F(S, len(gain)))
print("  even fee over all 80 rounds:", fee, "per buyer; gain below it:", sum(v < fee for v in gain.values()), "of", len(gain))
print()
d = json.load(open(A + "round32/anwendung.json"))
print("trial 32, measured line: waiting units | subsidy S | of suppliers % | gain over purchase in turn G | G/S | rounds short | gain without discount")
base = {(c["waiting"], c["places"]): c for c in d["configs"] if c["discountPct"] == 0}
for c in d["configs"]:
    if c["discountPct"] != "measured": continue
    p = c["rules"]["pivot"]; G = c["surplus"] - c["inTurnSurplus"]; Sx = -p["balance"]
    b = base[(c["waiting"], c["places"])]
    print(f"  {c['waiting']:5} {c['places']:2} | {Sx:6} | {pct(Sx, c['suppliers'], 1):>5} | {G:6} ({pct(G, c['inTurnSurplus'], 1)} %) | {G / Sx if Sx > 0 else float('nan'):.2f} | {p['short']} | {b['surplus'] - b['inTurnSurplus']}")
d = json.load(open(A + "round32/plaetze.json"))
print("trial 32 with places: waiting places | S | of suppliers % | gain over queue G | G/S | short of 50")
for c in d["configs"]:
    if c["discountPct"] != "measured": continue
    p = c["rules"]["pivot"]; G = c["surplus"] - c["queueSurplus"]; Sx = -p["balance"]
    print(f"  {c['waiting']:5} {c['places']:2} | {Sx:6} | {pct(Sx, c['suppliers'], 1):>5} | {G:6} ({pct(G, c['queueSurplus'], 1)} %) | {G / Sx if Sx > 0 else float('nan'):.2f} | {p['short']}")
d = json.load(open(A + "round28/regeln.json"))
for c in d["configs"]:
    for r in c["rules"]:
        if r["rule"] in ("pivot", "pivot-covered"): print(c["id"], r["rule"], "short", r["short"], "of", r["rounds"], "balance", r["balance"], "buyersWithGain", r["buyersWithGain"], "of", r["buyers"], "bestGains", r["bestGains"], "lost", r["surplusLostAtBest"], "of", r["surplus"])
