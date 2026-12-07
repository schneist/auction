"""Render a validated LESS bid back into plain sentences, with example prices, for the bidder to confirm."""

from __future__ import annotations

from .less import best_price
from .model import Auction, Bid, Condition, Effect


def money(amount: int, auction: Auction) -> str:
    sign = "-" if amount < 0 else ""
    units, minor = divmod(abs(amount), 10 ** auction.minor_units)
    text = f"{units:,}"
    if auction.minor_units:
        text += f".{minor:0{auction.minor_units}d}"
    return f"{sign}{text} {auction.currency}"


def _items(items, auction: Auction) -> str:
    return " + ".join(f"{auction.item(i).name} [{i}]" for i in items)


def _unit(items, auction: Auction) -> str:
    units = {auction.item(i).unit for i in items}
    return units.pop() if len(units) == 1 else "units"


def _condition(c: Condition, auction: Auction) -> str:
    if c.kind == "MinQuantity":
        return f"at least {c.at_least} {_unit(c.items, auction)} of {_items(c.items, auction)}"
    return f"spend on {_items(c.items, auction)} at least {money(c.at_least, auction)}"


def _effect(e: Effect, auction: Auction) -> str:
    if e.kind == "TotalQuantityDiscount":
        return f"{money(e.per_unit, auction)} off EVERY unit of {_items(e.items, auction)} (total quantity discount)"
    if e.kind == "IncrementalDiscount":
        return f"{money(e.per_unit, auction)} off each unit of {_items(e.items, auction)} ABOVE {e.above} (incremental discount)"
    if e.kind == "Markup":
        where = "every unit" if e.above == 0 else f"each unit above {e.above}"
        return f"{money(e.per_unit, auction)} MORE for {where} of {_items(e.items, auction)} (markup, always applies)"
    if e.kind == "LumpSumDiscount":
        return f"{money(e.amount, auction)} off the total (lump-sum discount)"
    return f"{money(e.amount, auction)} added to the total (lump-sum markup, always applies)"


def example_points(bid: Bid, auction: Auction, limit: int = 14) -> list[dict]:
    """Quantities where the price changes shape: 1, each threshold and its neighbours, the maximum."""
    points: list[dict] = []
    offers = dict(bid.offers)
    for item_id, offer in bid.offers:
        qs = {1, offer.max}
        for r in bid.rules:
            if item_id in r.effect.items and r.effect.above:
                qs |= {r.effect.above, r.effect.above + 1}
            for c in r.conditions:
                if c.kind == "MinQuantity" and c.items == (item_id,):
                    qs |= {c.at_least - 1, c.at_least}
        for q in sorted(q for q in qs if 1 <= q <= offer.max):
            points.append({item_id: q})
    if len(offers) > 1:
        points.append({i: o.max for i, o in bid.offers})
    return points[:limit]


def explain(bid: Bid, auction: Auction, digest: str) -> str:
    lines = [
        f"auction   {auction.id} · {auction.title} ({auction.kind}, {auction.currency})",
        f"bidder    {bid.bidder} (supplier)",
        f"hash      {digest}",
        "",
        "Base prices (you can be awarded any quantity from 0 up to the maximum):",
    ]
    for item_id, o in bid.offers:
        it = auction.item(item_id)
        lines.append(f"  {it.name} [{item_id}]: {money(o.price, auction)} per {it.unit}, at most {o.max} {it.unit}")
        if o.attributes:  # what the bid states besides the price; the buyer's requirements are checked against it
            lines.append("    you state: " + ", ".join(f"{n} {v}" for n, v in o.attributes))
    for c in bid.capacity:
        lines.append(f"  Capacity {c.id}: at most {c.max} units over {', '.join(c.items)} together"
                     + ("" if c.places is None else f", on {c.places} place(s), one after the other on each")
                     + ("" if not c.busy_until else "; busy from the start of the round for " + ", ".join(f"{t / 1000:g} s" for t in c.busy_until) + " (place by place)"))
    lines.append("")
    if bid.rules:
        lines.append("Rules:")
        for r in bid.rules:
            cond = " and ".join(_condition(c, auction) for c in r.conditions)
            lines.append(f"  {r.id}: if {cond}: {_effect(r.effect, auction)}")
    else:
        lines.append("Rules: none, the base prices apply to every quantity.")
    for g in bid.exclusive:
        lines.append(f"  At most one of {', '.join(g)} applies; the buyer picks the one that is cheaper for them.")
    lines += ["", "What you would receive, for example:"]
    for x in example_points(bid, auction):
        price, fired = best_price(bid, x)
        what = ", ".join(f"{q} {auction.item(i).unit} {i}" for i, q in sorted(x.items()))
        rules = f"  (rules: {', '.join(sorted(fired))})" if fired else ""
        lines.append(f"  {what:<34} {money(price, auction):>18}{rules}")
    lines += [
        "",
        "To confirm, commit exactly this hash. Any change to the bid changes the hash.",
    ]
    return "\n".join(lines) + "\n"
