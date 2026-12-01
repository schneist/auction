"""The LESS price function p_s(x), evaluated exactly in integers (thesis §3.1.2).

A *fired set* names the rules in effect for a quantity vector x. It is consistent when
  - every fired rule's conditions hold (spend counted with the fired per-unit effects),
  - every markup and lump-sum markup whose conditions hold is fired (markups are not optional),
  - at most one rule of each exclusive group is fired.
Discounts are optional: the buyer chooses which consistent set to use. best_price picks the
cheapest one by enumeration, which is why the number of rules per bid is bounded.
"""

from __future__ import annotations

from itertools import combinations

from .model import PER_UNIT_DISCOUNTS, Bid, Condition, Effect, Rule

Quantities = dict  # item id -> int


def volume(effect: Effect, x: Quantities) -> int:
    return max(0, sum(x.get(i, 0) for i in effect.items) - effect.above)


def effect_amount(effect: Effect, x: Quantities) -> int:
    """Signed change of the payment: negative for discounts, positive for markups."""
    if effect.kind in PER_UNIT_DISCOUNTS:
        return -effect.per_unit * volume(effect, x)
    if effect.kind == "Markup":
        return effect.per_unit * volume(effect, x)
    return -effect.amount if effect.kind == "LumpSumDiscount" else effect.amount


def base(bid: Bid, x: Quantities, items=None) -> int:
    return sum(o.price * x.get(i, 0) for i, o in bid.offers if items is None or i in items)


def spend(bid: Bid, items: tuple[str, ...], x: Quantities, fired: set[str]) -> int:
    """Spend on items: base prices plus the fired per-unit discounts and markups that lie within them."""
    s = base(bid, x, set(items))
    for r in bid.rules:
        if r.id in fired and r.effect.per_unit_kind and set(r.effect.items) <= set(items):
            s += effect_amount(r.effect, x)
    return s


def holds(bid: Bid, c: Condition, x: Quantities, fired: set[str]) -> bool:
    if c.kind == "MinQuantity":
        return sum(x.get(i, 0) for i in c.items) >= c.at_least
    return spend(bid, c.items, x, fired) >= c.at_least


def rule_holds(bid: Bid, r: Rule, x: Quantities, fired: set[str]) -> bool:
    return all(holds(bid, c, x, fired) for c in r.conditions)


def payment(bid: Bid, x: Quantities, fired: set[str]) -> int:
    return base(bid, x) + sum(effect_amount(r.effect, x) for r in bid.rules if r.id in fired)


def forced_markups(bid: Bid, x: Quantities) -> set[str]:
    """Markups depend on quantities only, so they follow from x directly."""
    return {r.id for r in bid.rules if not r.effect.is_discount and rule_holds(bid, r, x, set())}


def consistency_issues(bid: Bid, x: Quantities, fired: set[str]) -> list[str]:
    out = []
    known = {r.id for r in bid.rules}
    for rid in sorted(fired - known):
        out.append(f"rule {rid!r} does not exist")
    for r in bid.rules:
        if r.id in fired and not rule_holds(bid, r, x, fired):
            out.append(f"rule {r.id!r} is applied but its conditions do not hold")
        if not r.effect.is_discount and r.id not in fired and rule_holds(bid, r, x, fired):
            out.append(f"markup {r.id!r} applies but is missing")
    for g in bid.exclusive:
        if len(fired & set(g)) > 1:
            out.append(f"rules {sorted(fired & set(g))} exclude each other")
    return out


def best_price(bid: Bid, x: Quantities) -> tuple[int, set[str]]:
    """The price the bid asks for x: cheapest consistent choice of discounts (ties: fewer rules, then ids)."""
    markups = forced_markups(bid, x)
    discounts = [r.id for r in bid.rules if r.effect.is_discount]
    best: tuple[int, int, tuple[str, ...]] | None = None
    for k in range(len(discounts) + 1):
        for chosen in combinations(discounts, k):
            fired = markups | set(chosen)
            if consistency_issues(bid, x, fired):
                continue
            key = (payment(bid, x, fired), k, tuple(sorted(chosen)))
            if best is None or key < best:
                best = key
    # the empty choice is always consistent: markups follow from x, no discount is fired
    return best[0], markups | set(best[2])


def lowest_possible_price(bid: Bid, x: Quantities) -> int:
    """A lower bound of p(x): every discount whose conditions can hold at x applied at once
    (exclusions ignored), plus the markups that must apply (they depend on quantities only).
    A spend condition can hold only if the spend without any discount reaches it."""
    markups = forced_markups(bid, x)

    def can_hold(r: Rule) -> bool:
        for c in r.conditions:
            if c.kind == "MinQuantity" and sum(x.get(i, 0) for i in c.items) < c.at_least:
                return False
            if c.kind == "MinSpend" and spend(bid, c.items, x, markups) < c.at_least:
                return False
        return True

    return base(bid, x) + sum(effect_amount(r.effect, x) for r in bid.rules
                              if (r.effect.is_discount and can_hold(r)) or r.id in markups)
