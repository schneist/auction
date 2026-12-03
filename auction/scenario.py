"""Scenarios for the auctioneer's analysis (thesis §4.2, side constraints 9-13), and price feedback
(§4.2.1). A scenario never changes the official award; it is solved next to it.

  { "maxWinners": 2,                                   (12, 13) at most this many suppliers win
    "suppliers": {
      "acme": { "minQuantity": 5, "maxQuantity": 25,    (9)  all items of this supplier together
                "minSpend": 100000, "maxSpend": 2000000, (11) spend with this supplier (base prices with
                                                              the per-unit discounts and markups applied,
                                                              lump sums not counted), minor units
                "items": { "muc-vie": { "min": 0, "max": 10 } } } } }   (10) one item

Every field is optional; unknown fields are errors, as everywhere. maxQuantity 0 excludes a
supplier. Price feedback fixes one supplier's quantities (min = max per item, 0 for the others).
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .less import spend
from .model import Bid, Issue, _fields, _int

SUPPLIER_FIELDS = ("minQuantity", "maxQuantity", "minSpend", "maxSpend", "items")


@dataclass(frozen=True)
class SupplierLimits:
    min_quantity: int | None = None
    max_quantity: int | None = None
    min_spend: int | None = None
    max_spend: int | None = None
    items: dict = field(default_factory=dict)  # item id -> (min, max)


@dataclass(frozen=True)
class Scenario:
    max_winners: int | None
    suppliers: dict  # bidder -> SupplierLimits


def parse_scenario(data: object, bids: dict[str, Bid]) -> tuple[Scenario | None, list[Issue]]:
    issues: list[Issue] = []
    if not isinstance(data, dict):
        return None, [Issue("WrongType", "$", "expected an object")]
    for key in sorted(data):
        if key not in ("maxWinners", "suppliers"):
            issues.append(Issue("UnknownField", f"$.{key}", "field is not part of a scenario"))
    max_winners = _int(data, "maxWinners", "$", issues, 1) if "maxWinners" in data else None
    suppliers = {}
    raw = data.get("suppliers", {})
    if not isinstance(raw, dict):
        issues.append(Issue("WrongType", "$.suppliers", "expected an object of bidder to limits"))
        raw = {}
    for bidder in sorted(raw):
        p = f"$.suppliers.{bidder}"
        bid = bids.get(bidder)
        if bid is None:
            issues.append(Issue("UnknownBidder", p, f"{bidder!r} has no bid in this round"))
            continue
        lim = raw[bidder]
        if not isinstance(lim, dict):
            issues.append(Issue("WrongType", p, "expected an object"))
            continue
        for key in sorted(lim):
            if key not in SUPPLIER_FIELDS:
                issues.append(Issue("UnknownField", f"{p}.{key}", "field is not part of a scenario"))
        vals = {k: (_int(lim, k, p, issues, 0) if k in lim else None)
                for k in ("minQuantity", "maxQuantity", "minSpend", "maxSpend")}
        for lo, hi in (("minQuantity", "maxQuantity"), ("minSpend", "maxSpend")):
            if vals[lo] is not None and vals[hi] is not None and vals[lo] > vals[hi]:
                issues.append(Issue("OutOfRange", f"{p}.{lo}", f"{lo} is above {hi}"))
        items = {}
        raw_items = lim.get("items", {})
        if not isinstance(raw_items, dict):
            issues.append(Issue("WrongType", f"{p}.items", "expected an object of item to {min, max}"))
            raw_items = {}
        for item in sorted(raw_items):
            ip = f"{p}.items.{item}"
            offer = bid.offer(item)
            if offer is None:
                issues.append(Issue("UnknownItem", ip, f"{bidder!r} does not offer {item!r}"))
                continue
            o = _fields(raw_items[item], ip, ("min", "max"), issues)
            if o is None:
                continue
            lo = _int(o, "min", ip, issues, 0, offer.max)
            hi = _int(o, "max", ip, issues, 0, offer.max)
            if lo is not None and hi is not None:
                if lo > hi:
                    issues.append(Issue("OutOfRange", f"{ip}.min", "min is above max"))
                items[item] = (lo, hi)
        suppliers[bidder] = SupplierLimits(vals["minQuantity"], vals["maxQuantity"], vals["minSpend"],
                                           vals["maxSpend"], items)
    if issues:
        return None, issues
    return Scenario(max_winners, suppliers), []


def scenario_issues(scenario: Scenario, bids: dict[str, Bid], award: dict, path: str) -> list[Issue]:
    """Exact check of an award against the scenario's side constraints."""
    issues = []
    won = {w["bidder"]: w for w in award.get("winners", [])}
    if scenario.max_winners is not None and len(won) > scenario.max_winners:
        issues.append(Issue("ScenarioViolated", path, f"{len(won)} winners, the scenario allows {scenario.max_winners}"))
    for bidder, lim in scenario.suppliers.items():
        w = won.get(bidder)
        x = w["quantities"] if w else {}
        fired = set(w["rules"]) if w else set()
        q = sum(x.values())
        s = spend(bids[bidder], tuple(i for i, _ in bids[bidder].offers), x, fired)
        checks = [("minQuantity", lim.min_quantity, q, q >= (lim.min_quantity or 0)),
                  ("maxQuantity", lim.max_quantity, q, lim.max_quantity is None or q <= lim.max_quantity),
                  ("minSpend", lim.min_spend, s, s >= (lim.min_spend or 0)),
                  ("maxSpend", lim.max_spend, s, lim.max_spend is None or s <= lim.max_spend)]
        for name, limit, value, ok in checks:
            if limit is not None and not ok:
                issues.append(Issue("ScenarioViolated", path, f"{bidder}: {name} {limit}, the award gives {value}"))
        for item, (lo, hi) in lim.items.items():
            v = x.get(item, 0)
            if not lo <= v <= hi:
                issues.append(Issue("ScenarioViolated", path, f"{bidder}: {item} must be {lo} to {hi}, the award gives {v}"))
    return issues


def fixing(bid: Bid, want: dict) -> dict:
    """The scenario that makes a supplier win exactly `want` (0 of the items not named)."""
    return {"suppliers": {bid.bidder: {"items": {i: {"min": want.get(i, 0), "max": want.get(i, 0)} for i, _ in bid.offers}}}}
