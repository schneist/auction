"""What the auctioneer measured, and what an award may count on: the worse of claim and measurement.

A bid states its attributes (docs/bid-language.md); that is a claim of the bidder. Where the auctioneer
has measured an attribute of a bidder's item, the requirements are checked against the worse of the two:

  sum      (at most `max`):  the larger value
  product  (at least `min`): the smaller rate

A claim better than the measurement gains nothing, a claim worse than it binds the bidder. Without a
measurement the claim stands. The bid, its hash and the payment are untouched; the measurements go
into the award, so `check-award` decides on the same values.

measured.json:  { "<bidder>": { "<item>": { "<attribute>": <integer> } } }
"""

from __future__ import annotations

from dataclasses import replace

from .model import PPM, Auction, Bid, Issue


def parse_measured(data: object, auction: Auction, bids: dict[str, Bid]) -> list[Issue]:
    issues: list[Issue] = []
    if not isinstance(data, dict):
        return [Issue("WrongType", "$", "expected an object of bidder to {item: {attribute: integer}}")]
    combine = {r.attribute: r.combine for r in auction.requirements}
    required = {(i, r.attribute) for r in auction.requirements for i in r.items}
    for bidder, items in data.items():
        p = f"$.{bidder}"
        if bidder not in bids:
            issues.append(Issue("UnknownBidder", p, f"{bidder!r} has no bid in this round"))
            continue
        if not isinstance(items, dict):
            issues.append(Issue("WrongType", p, "expected an object of item to {attribute: integer}"))
            continue
        for item, attrs in items.items():
            if bids[bidder].offer(item) is None:
                issues.append(Issue("UnknownItem", f"{p}.{item}", f"{bidder} does not offer {item!r}"))
                continue
            if not isinstance(attrs, dict):
                issues.append(Issue("WrongType", f"{p}.{item}", "expected an object of attribute to integer"))
                continue
            for name, v in attrs.items():
                q = f"{p}.{item}.{name}"
                if (item, name) not in required:
                    issues.append(Issue("UnknownAttribute", q, f"the auction requires no {name!r} for {item!r}"))
                elif not isinstance(v, int) or isinstance(v, bool) or v < 0:
                    issues.append(Issue("WrongType", q, "expected a non-negative integer"))
                elif combine[name] == "product" and not 1 <= v <= PPM:
                    issues.append(Issue("OutOfRange", q, f"a rate is between 1 and {PPM}"))
    return issues


def admitted(auction: Auction, bids: list, measured: dict) -> list:
    """The same (entry, bid) pairs with every measured attribute replaced by the worse of claim and measurement."""
    combine = {r.attribute: r.combine for r in auction.requirements}
    out = []
    for entry, bid in bids:
        mine = measured.get(entry.bidder, {})
        offers = []
        for item, o in bid.offers:
            m = mine.get(item, {})
            attrs = tuple((n, (max if combine[n] == "sum" else min)(v, m[n]) if n in m else v) for n, v in o.attributes)
            offers.append((item, replace(o, attributes=attrs)))
        out.append((entry, replace(bid, offers=tuple(offers))))
    return out


def differences(auction: Auction, bids: list, measured: dict) -> list[tuple[str, str, str, int, int, int]]:
    """(bidder, item, attribute, claimed, measured, admitted) wherever a measurement exists."""
    rows = []
    for (entry, bid), (_, adm) in zip(bids, admitted(auction, bids, measured)):
        for item, o in bid.offers:
            for name, v in o.attributes:
                if name in measured.get(entry.bidder, {}).get(item, {}):
                    rows.append((entry.bidder, item, name, v, measured[entry.bidder][item][name], adm.offer(item).attribute(name)))
    return rows
