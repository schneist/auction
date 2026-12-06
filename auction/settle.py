"""What the buyers of an exchange pay, on top of a clearing (exchange.py).

Rule "pivot": a buyer pays what its presence costs everybody else. With W the surplus of the clearing (worth of
the accepted orders - payments to the suppliers - waiting), u_b the part of it that is the buyer's own worth
(worth - waiting of its accepted orders) and W_-b the surplus of the clearing without the buyer's orders:

    payment_b = W_-b - (W - u_b)

That is the payment of Vickrey, Clarke and Groves on the side of the buyers, with the suppliers paid their bids.
A buyer then gains nothing by stating another worth or another cost of waiting than its own, whatever the others
state (searched on small rounds in tests/test_settle.py; the suppliers are not covered by this, they are paid
their bid). A buyer never pays more than its orders are worth to it, and a buyer none of whose orders is done
pays nothing.

The payment can be below nothing. A buyer whose stages bring a supplier over the threshold of a discount makes
the stages of the others cheaper: its presence costs the others less than nothing, and the rule pays it for that.
Two buyers with one report each, a supplier at 100 a report and 60 off each from two on: the two reports cost 80,
one alone 100, each buyer "pays" 100 - 20 - 100 = -20 (tests/test_settle.py). Cutting the payment off at nothing
would give up the property above, so the rule is left as it is and the result says what it costs.

The exchange takes in the payments of the buyers and pays the suppliers: `balance` is what is left to it, and it
may be negative, with discounts far so: every buyer pays only what the last units cost. `payAsBidBalance` is, for
comparison, what the exchange would keep if every buyer paid all its orders are worth to it (worth - waiting):
the whole surplus.

Two more rules, to compare on the same clearing (which of them a market uses is its own decision):

- "pay-as-bid": every buyer pays all its orders are worth to it as stated (worth - waiting). The exchange keeps
  the whole surplus; a buyer gains by stating less.
- "pivot-covered": the pivot payments, and where they do not cover the suppliers, the shortfall on top, shared
  among the buyers in proportion to what the pivot rule leaves each (worth - pivot payment), in whole minor
  units, the remainder to the largest fractions and then by name. The exchange then ends at exactly nothing;
  nobody pays more than its worth, because together the buyers are left the surplus plus the shortfall. The
  share depends on the own statement, so stating less can gain.

Every W_-b is a clearing of its own (status optimal, gap 0); check_settlement checks that the payments follow
from the stated surpluses and that the sums add up, not the surpluses themselves.
"""

from __future__ import annotations

from .exchange import clear
from .model import Auction, Issue

RULE = "pivot"
RULES = ("pivot", "pay-as-bid", "pivot-covered")


def own_worth(award: dict, buyer: str) -> int:
    return sum(r["value"] - r["waiting"] for r in award["orders"] if r["buyer"] == buyer and r["accepted"])


def settle(auction: Auction, bids: list, orders: list, award: dict, rule: str = RULE) -> dict:
    """award: a clearing of exactly these bids and orders that passed check_clearing."""
    assert rule in RULES, rule
    buyers = []
    status = "optimal"
    for entry, _ in orders:
        worth = own_worth(award, entry.buyer)
        row = {"buyer": entry.buyer, "hash": entry.hash, "worth": worth, "surplusWithout": award["surplus"] - worth, "payment": 0}
        if any(r["buyer"] == entry.buyer and r["accepted"] for r in award["orders"]):
            without = clear(auction, bids, [(e, o) for e, o in orders if e.buyer != entry.buyer], award["round"], award["ordersRound"])
            if without["status"] != "optimal":
                status = without["status"]
            row["surplusWithout"] = without["surplus"]
            row["payment"] = payment(award["surplus"], worth, without["surplus"])
        buyers.append(row)
    result = {"auction": auction.id, "round": award["round"], "ordersRound": award["ordersRound"], "rule": rule, "status": status,
              "surplus": award["surplus"], "suppliers": award["total"], "buyers": sorted(buyers, key=lambda b: b["buyer"])}
    _apply(result)
    _sums(result)
    return result


def _apply(result: dict) -> None:
    """Turns the pivot payments of the rows into those of the rule of the result."""
    rows = result["buyers"]
    if result["rule"] == "pay-as-bid":
        for b in rows:
            b["payment"] = b["worth"]
    elif result["rule"] == "pivot-covered":
        for b, extra in zip(rows, shares(result["suppliers"] - sum(b["payment"] for b in rows), [b["worth"] - b["payment"] for b in rows])):
            b["payment"] += extra


def shares(shortfall: int, left: list[int]) -> list[int]:
    """shortfall in proportion to left, whole units; the remainder to the largest fractions, then to the first."""
    total = sum(left)
    if shortfall <= 0 or total <= 0:
        return [0] * len(left)
    parts = [shortfall * x // total for x in left]
    order = sorted(range(len(left)), key=lambda n: (-(shortfall * left[n] % total), n))
    for n in order[:shortfall - sum(parts)]:
        parts[n] += 1
    return parts


def payment(surplus: int, worth: int, surplus_without: int) -> int:
    return surplus_without - (surplus - worth)


def _sums(result: dict) -> None:
    result["buyersPay"] = sum(b["payment"] for b in result["buyers"])
    result["balance"] = result["buyersPay"] - result["suppliers"]
    result["payAsBidBalance"] = sum(b["worth"] for b in result["buyers"]) - result["suppliers"]


KEYS = {"auction", "round", "ordersRound", "rule", "status", "surplus", "suppliers", "buyers", "buyersPay", "balance", "payAsBidBalance"}


def check_settlement(auction: Auction, orders: list, award: dict, settlement: object, path: str) -> list[Issue]:
    """Against a checked clearing: one row per buyer of the round with its own worth from the clearing, payments
    that follow from the stated surpluses, nobody pays more than its worth, sums add up."""
    if not isinstance(settlement, dict) or set(settlement) != KEYS:
        return [Issue("InvalidSettlement", path, f"expected exactly the fields {sorted(KEYS)}")]
    s = settlement
    issues: list[Issue] = []
    if (s["auction"], s["round"], s["ordersRound"]) != (auction.id, award["round"], award["ordersRound"]) or s["rule"] not in RULES:
        issues.append(Issue("AwardMismatch", path, "settlement is for another auction, round, set of orders or rule"))
    if s["status"] != "optimal":
        return issues + [Issue("NotSolved", path, f"status {s['status']!r}")]
    if (s["surplus"], s["suppliers"]) != (award["surplus"], award["total"]):
        issues.append(Issue("WrongTotal", path, "surplus and payments to the suppliers are not those of the clearing"))
    expected = {e.buyer: e.hash for e, _ in orders}
    rows = s["buyers"] if isinstance(s["buyers"], list) else []
    if [r.get("buyer") if isinstance(r, dict) else None for r in rows] != sorted(expected):
        return issues + [Issue("InvalidSettlement", path, "expected one row per buyer of the round, sorted by buyer")]
    pivot = []
    for n, r in enumerate(rows):
        p = f"{path}:$.buyers[{n}]"
        if set(r) != {"buyer", "hash", "worth", "surplusWithout", "payment"} or r["hash"] != expected[r["buyer"]]:
            issues.append(Issue("InvalidSettlement", p, "expected {buyer, hash, worth, surplusWithout, payment} of this round"))
            continue
        worth = own_worth(award, r["buyer"])
        if r["worth"] != worth:
            issues.append(Issue("WrongTotal", p, f"worth {r['worth']} but the clearing gives {worth}"))
        pivot.append(dict(r, worth=worth, payment=payment(award["surplus"], worth, r["surplusWithout"])))
    if issues:
        return issues
    due = {"rule": s["rule"], "suppliers": award["total"], "buyers": pivot}
    _apply(due)
    for n, (r, d) in enumerate(zip(rows, due["buyers"])):
        p = f"{path}:$.buyers[{n}]"
        if r["payment"] != d["payment"]:
            issues.append(Issue("WrongTotal", p, f"payment {r['payment']} does not follow from the surpluses under rule {s['rule']!r}"))
        if r["payment"] > r["worth"]:
            issues.append(Issue("InvalidSettlement", p, f"payment {r['payment']} is above the worth {r['worth']}"))
    if not issues:
        probe = {k: s[k] for k in ("buyers", "suppliers")}
        _sums(probe)
        for k in ("buyersPay", "balance", "payAsBidBalance"):
            if s[k] != probe[k]:
                issues.append(Issue("WrongTotal", path, f"{k} is {s[k]} but the rows add up to {probe[k]}"))
    return issues
