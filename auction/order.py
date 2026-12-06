"""The order of a buyer: the second kind of bid of an exchange (docs/bid-language.md, "Order of a buyer").

A supplier offers items in LESS (model.py). A buyer orders runs of a workflow of the announcement and states what a
run is worth to it and what waiting costs it. Like a bid an order is checked here, explained in plain sentences and
confirmed by its hash. Nothing in this module awards anything; the winner determination does not read orders yet.

  value      what the finished run is worth to the buyer, in minor units. The buyer never bears more than this
             in payments and waiting together; above it the order stays undone.
  waiting    { "per": milliseconds, "amount": minor units }: what every started `per` until acceptance costs it.
  deadline   { "max": milliseconds, "lateCost": minor units }: what being later than `max` costs it, once.
             At most one of waiting and deadline; without either the buyer does not mind when.
  minSuccess the least rate (parts per million) at which a run of the workflow may be expected to be accepted.
  untilAccepted  true: a stage is paid when it is accepted and is repeated by its supplier until then.
"""

from __future__ import annotations

from dataclasses import dataclass

from .explain import money
from .model import ID_RE, PPM, Auction, Issue, _fields, _int, _list, _string

MAX_ORDERS = 64


@dataclass(frozen=True)
class Order:
    id: str
    workflow: str
    value: int
    waiting: tuple[int, int] | None = None   # (per milliseconds, amount)
    deadline: tuple[int, int] | None = None  # (max milliseconds, late cost)
    min_success: int | None = None
    until_accepted: bool = False


@dataclass(frozen=True)
class BuyerOrder:
    auction: str
    buyer: str
    orders: tuple[Order, ...]


def waiting_cost(order: Order, millis: int) -> int:
    """What `millis` until acceptance cost the buyer of this order, in minor units (exact, integers)."""
    if order.waiting is not None:
        per, amount = order.waiting
        return -(-millis // per) * amount  # every started `per`
    if order.deadline is not None:
        limit, late = order.deadline
        return late if millis > limit else 0
    return 0


def most_for_payments(order: Order, millis: int) -> int:
    """The most the buyer bears in payments when the run is accepted after `millis`; below 0 the order stays undone."""
    return order.value - waiting_cost(order, millis)


def parse_order(data: object, auction: Auction) -> tuple[BuyerOrder | None, list[Issue]]:
    issues: list[Issue] = []
    obj = _fields(data, "$", ("auction", "buyer", "orders"), issues)
    if obj is None:
        return None, issues
    aid = _string(obj, "auction", "$", issues, ID_RE)
    buyer = _string(obj, "buyer", "$", issues, ID_RE)
    if aid is not None and aid != auction.id:
        issues.append(Issue("WrongAuction", "$.auction", f"the order names auction {aid!r}, this is {auction.id!r}"))
    if not auction.workflows:
        issues.append(Issue("NoWorkflows", "$", "this auction announces no workflows; it takes no orders of buyers"))
        return None, issues
    orders: list[Order] = []
    raw = _list(obj, "orders", "$", issues, 1, MAX_ORDERS)
    seen: set[str] = set()
    for i, entry in enumerate(raw or []):
        p = f"$.orders[{i}]"
        o = _fields(entry, p, ("id", "workflow", "value"), issues, ("waiting", "deadline", "minSuccess", "untilAccepted"))
        if o is None:
            continue
        before = len(issues)
        oid = _string(o, "id", p, issues, ID_RE)
        wid = _string(o, "workflow", p, issues, ID_RE)
        value = _int(o, "value", p, issues, 1)
        if oid is not None and oid in seen:
            issues.append(Issue("DuplicateOrder", f"{p}.id", f"order {oid!r} is defined twice"))
        if wid is not None and auction.workflow(wid) is None:
            issues.append(Issue("UnknownWorkflow", f"{p}.workflow", f"{wid!r} is not a workflow of this auction"))
        waiting = deadline = None
        if "waiting" in o and "deadline" in o:
            issues.append(Issue("TwoTimeValues", p, "state waiting or deadline, not both"))
        elif "waiting" in o:
            w = _fields(o["waiting"], f"{p}.waiting", ("per", "amount"), issues)
            if w is not None:
                per, amount = _int(w, "per", f"{p}.waiting", issues, 1), _int(w, "amount", f"{p}.waiting", issues, 1)
                waiting = None if None in (per, amount) else (per, amount)
        elif "deadline" in o:
            d = _fields(o["deadline"], f"{p}.deadline", ("max", "lateCost"), issues)
            if d is not None:
                limit, late = _int(d, "max", f"{p}.deadline", issues, 1), _int(d, "lateCost", f"{p}.deadline", issues, 1)
                deadline = None if None in (limit, late) else (limit, late)
        min_success = _int(o, "minSuccess", p, issues, 1, PPM) if "minSuccess" in o else None
        until = False
        if "untilAccepted" in o:
            if o["untilAccepted"] is not True:
                issues.append(Issue("InvalidValue", f"{p}.untilAccepted", "state true or leave the field out"))
            until = True
        if len(issues) == before:
            seen.add(oid)
            orders.append(Order(oid, wid, value, waiting, deadline, min_success, until))
    if not issues:  # what the buyer orders of a stage in all may not exceed what the auction announces of it
        for item in auction.items:
            wanted = sum(1 for o in orders if item.id in auction.workflow(o.workflow).stages)
            if wanted > item.quantity:
                issues.append(Issue("TooMany", "$.orders", f"{wanted} orders need {item.id!r}, the auction announces {item.quantity}"))
    if issues:
        return None, issues
    return BuyerOrder(aid, buyer, tuple(orders)), []


def _seconds(millis: int) -> str:
    whole, rest = divmod(millis, 1000)
    return f"{whole} s" if rest == 0 else f"{whole}.{rest:03d} s"


EXAMPLES = (30_000, 120_000, 600_000)  # until acceptance, in milliseconds


def explain_order(order: BuyerOrder, auction: Auction, digest: str) -> str:
    lines = [
        f"auction   {auction.id} · {auction.title} ({auction.currency})",
        f"buyer     {order.buyer}",
        f"hash      {digest}",
        "",
        "You order (each order is one run; it is taken whole or not at all):",
    ]
    for o in order.orders:
        w = auction.workflow(o.workflow)
        lines.append(f"  {o.id}: one run of {o.workflow} ({', then '.join(auction.item(s).name for s in w.stages)})")
        lines.append(f"    worth to you: {money(o.value, auction)}. Payments and waiting together never exceed this; above it the order stays undone.")
        if o.waiting is not None:
            lines.append(f"    waiting costs you {money(o.waiting[1], auction)} for every started {_seconds(o.waiting[0])} until the run is accepted")
        elif o.deadline is not None:
            lines.append(f"    later than {_seconds(o.deadline[0])} costs you {money(o.deadline[1], auction)}, once")
        else:
            lines.append("    you do not mind when it is done")
        if o.min_success is not None:
            lines.append(f"    a run must be expected to be accepted at a rate of at least {o.min_success} in {PPM}")
        if o.until_accepted:
            lines.append("    a stage is paid when it is accepted; its supplier repeats it until then at its own cost")
        lines.append("    the most you would pay, for example:")
        for millis in EXAMPLES:
            most = most_for_payments(o, millis)
            what = money(most, auction) if most >= 0 else "nothing, the order stays undone"
            lines.append(f"      accepted after {_seconds(millis):>7}: {what}")
    lines += ["", "To confirm, commit exactly this hash. Any change to the order changes the hash."]
    return "\n".join(lines) + "\n"
