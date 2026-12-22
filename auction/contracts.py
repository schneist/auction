"""The order of a buyer worked out from its contracts, without a model (docs/bid-language.md, "Contracts of a buyer").

The contracts say, for each order, what comes in when it is done and what time costs. The worth is the sum of the
incomes, the cost of waiting the sum of its costs, the cost of being late the sum of its costs; every other field is
taken over as it stands. The result is the buyer's true statement. Under the pivot payment (settle.py) no other
statement leaves the buyer better off; under pay-as-bid that does not hold.
"""

from __future__ import annotations

from .model import Auction, Issue, _fields, _int, _list, _string
from .order import MAX_ORDERS, parse_order

MAX_PARTS = 32
TIMES = {"waiting": ("per", "amount"), "deadline": ("max", "lateCost")}  # field: (when it counts, what the order calls the sum)


def _total(obj: dict, key: str, label: str, path: str, issues: list[Issue]) -> int | None:
    total = 0
    parts = _list(obj, key, path, issues, 1, MAX_PARTS)
    if parts is None:
        return None
    for i, raw in enumerate(parts):
        p = f"{path}.{key}[{i}]"
        part = _fields(raw, p, (label, "amount"), issues)
        if part is not None:
            _string(part, label, p, issues)
            total += _int(part, "amount", p, issues, 1) or 0
    return total


def derive_order(data: object, auction: Auction) -> tuple[dict | None, list[Issue]]:
    """The data of order.json for these contracts, already checked by parse_order; or the issues, never both."""
    issues: list[Issue] = []
    obj = _fields(data, "$", ("auction", "buyer", "orders"), issues)
    if obj is None:
        return None, issues
    orders = []
    for i, raw in enumerate(_list(obj, "orders", "$", issues, 1, MAX_ORDERS) or []):
        p = f"$.orders[{i}]"
        c = _fields(raw, p, ("id", "workflow", "income"), issues, ("waiting", "deadline", "minSuccess", "untilAccepted"))
        if c is None:
            continue
        order = {"id": c["id"], "workflow": c["workflow"], "value": _total(c, "income", "from", p, issues)}
        for field, (when, name) in TIMES.items():
            if field in c:
                t = _fields(c[field], f"{p}.{field}", (when, "costs"), issues)
                if t is not None:
                    order[field] = {when: t[when], name: _total(t, "costs", "for", f"{p}.{field}", issues)}
        order |= {k: c[k] for k in ("minSuccess", "untilAccepted") if k in c}
        orders.append(order)
    if issues:
        return None, issues
    result = {"auction": obj["auction"], "buyer": obj["buyer"], "orders": orders}
    _, issues = parse_order(result, auction)  # ids, workflow, times and quantities: the checks of the order itself
    return (None, issues) if issues else (result, [])
