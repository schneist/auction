#!/usr/bin/env python3
"""A small case without a resting point when suppliers are paid their bids. A calculation by enumeration.

    python3 agents/theorie/ruhepunkt.py

Two suppliers, each can do two reports and has no cost. Three orders of one report, each worth 10. A supplier
names one price per report, a whole number from 1 to 10, and is paid it for every report it gets. The exchange
takes the cheaper supplier first (two reports), the other gets the third.

A resting point is a pair of prices where neither supplier earns more with another price while the other keeps
its own. The script tries all 100 pairs under three rules for equal prices (the first supplier is preferred, the
second is, each gets two reports with probability one half) and finds none. This is the cycle of Edgeworth for
sellers with limited capacity, here in the terms of the exchange: above a price of 5 it pays to undercut by one,
below it pays to go back to 10 and serve the one order the other cannot.

Check by another way: for every pair of different prices the payments are those of auction/exchange.clear on the
same round.
"""

from __future__ import annotations

import sys
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT))

from auction import exchange, winner  # noqa: E402
from auction.canonical import bid_hash  # noqa: E402
from auction.model import parse_auction, parse_bid  # noqa: E402
from auction.order import parse_order  # noqa: E402

WORTH, PLACES, ORDERS = 10, 2, 3
PRICES = list(range(1, WORTH + 1))
TIES = ["first", "second", "half"]


def earnings(p1: int, p2: int, tie: str) -> tuple[Fraction, Fraction]:
    rest = ORDERS - PLACES
    if p1 < p2 or (p1 == p2 and tie == "first"):
        return Fraction(PLACES * p1), Fraction(rest * p2)
    if p2 < p1 or tie == "second":
        return Fraction(rest * p1), Fraction(PLACES * p2)
    return Fraction((PLACES + rest) * p1, 2), Fraction((PLACES + rest) * p2, 2)


def resting_points(tie: str) -> list[tuple[int, int]]:
    out = []
    for p1 in PRICES:
        for p2 in PRICES:
            e1, e2 = earnings(p1, p2, tie)
            if all(earnings(q, p2, tie)[0] <= e1 for q in PRICES) and all(earnings(p1, q, tie)[1] <= e2 for q in PRICES):
                out.append((p1, p2))
    return out


def by_the_exchange(p1: int, p2: int) -> tuple[int, int]:
    auction_data = {"id": "ruhepunkt", "title": "t", "currency": "USD", "minorUnits": 2,
                    "items": [{"id": "bericht", "name": "b", "unit": "runs", "quantity": ORDERS}],
                    "rules": {"maxRules": 8, "maxConditions": 3}, "workflows": [{"id": "w", "stages": ["bericht"]}]}
    auction, issues = parse_auction(auction_data)
    assert not issues, issues
    bids = []
    for name, p in (("a", p1), ("b", p2)):
        d = {"auction": "ruhepunkt", "bidder": name, "rules": [], "exclusive": [],
             "items": {"bericht": {"price": p, "max": PLACES, "attributes": {"millis": 1000, "success-ppm": 1000000}}}}
        bid, issues = parse_bid(d, auction)
        assert not issues, issues
        bids.append((winner.Entry(name, bid_hash(d), d), bid))
    d = {"auction": "ruhepunkt", "buyer": "k", "orders": [{"id": f"o{n}", "workflow": "w", "value": WORTH} for n in range(ORDERS)]}
    order, issues = parse_order(d, auction)
    assert not issues, issues
    award = exchange.clear(auction, bids, [(exchange.OrderEntry("k", bid_hash(d), d), order)], "r", "o")
    paid = {w["bidder"]: w["payment"] for w in award["winners"]}
    return paid.get("a", 0), paid.get("b", 0)


def main() -> int:
    for p1 in PRICES:
        for p2 in PRICES:
            if p1 != p2 and max(p1, p2) < WORTH:        # at a price of 10 the third order is worth nothing more and may stay undone
                assert by_the_exchange(p1, p2) == tuple(int(e) for e in earnings(p1, p2, "half")), (p1, p2)
    for tie in TIES:
        points = resting_points(tie)
        print(f"equal prices: {tie:6}  resting points among {len(PRICES) ** 2} pairs: {points if points else 'none'}")
    for p in (10, 9, 8, 7, 6, 5):
        best = max(PRICES, key=lambda q: (earnings(q, p, "half")[0], -q))
        print(f"  the other asks {p:2}: best answer {best:2}, earns {earnings(best, p, 'half')[0]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
