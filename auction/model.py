"""Auction announcement and bid language: strict parsing into typed values.

Parsing never guesses. Every deviation from the language in docs/bid-language.md
is reported as an Issue with a stable code; nothing is coerced or defaulted.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Union

ID_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,39}$")
CURRENCY_RE = re.compile(r"^[A-Z]{3}$")
OPERATORS = ("Xor", "Or")
KINDS = ("procurement", "sale")


@dataclass(frozen=True)
class Issue:
    code: str
    path: str
    message: str

    def render(self) -> str:
        return f"error {self.code} at {self.path}: {self.message}"


@dataclass(frozen=True)
class Item:
    id: str
    name: str
    unit: str
    quantity: int


@dataclass(frozen=True)
class Rules:
    max_depth: int
    max_atoms: int
    operators: tuple[str, ...]


@dataclass(frozen=True)
class Auction:
    id: str
    title: str
    kind: str
    currency: str
    minor_units: int
    items: tuple[Item, ...]
    rules: Rules

    def item(self, item_id: str) -> Item | None:
        for it in self.items:
            if it.id == item_id:
                return it
        return None


@dataclass(frozen=True)
class Atomic:
    bundle: tuple[tuple[str, int], ...]  # sorted by item id
    price: int


@dataclass(frozen=True)
class Xor:
    bids: tuple["Expr", ...]


@dataclass(frozen=True)
class Or:
    bids: tuple["Expr", ...]


Expr = Union[Atomic, Xor, Or]


@dataclass(frozen=True)
class Bid:
    auction: str
    bidder: str
    expr: Expr


# ---------------------------------------------------------------- JSON loading


class _Reject(Exception):
    def __init__(self, issue: Issue):
        self.issue = issue


def _no_float(text: str):
    raise _Reject(Issue("FloatNotAllowed", "$", f"number {text} is not an integer; prices are integers in minor units"))


def _no_constant(text: str):
    raise _Reject(Issue("InvalidJson", "$", f"{text} is not valid JSON"))


def _pairs(pairs):
    seen = {}
    for key, value in pairs:
        if key in seen:
            raise _Reject(Issue("DuplicateKey", "$", f"key {key!r} appears more than once in one object"))
        seen[key] = value
    return seen


def load_json(text: str) -> tuple[object | None, list[Issue]]:
    """Parse JSON text strictly: no floats, no NaN/Infinity, no duplicate keys."""
    try:
        return json.loads(text, object_pairs_hook=_pairs, parse_float=_no_float, parse_constant=_no_constant), []
    except _Reject as r:
        return None, [r.issue]
    except json.JSONDecodeError as e:
        return None, [Issue("InvalidJson", "$", f"line {e.lineno} column {e.colno}: {e.msg}")]


# ---------------------------------------------------------------- helpers


def _is_int(v: object) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def _fields(obj: object, path: str, required: tuple[str, ...], issues: list[Issue]) -> dict | None:
    """Object with exactly the required fields; reports unknown and missing ones."""
    if not isinstance(obj, dict):
        issues.append(Issue("WrongType", path, "expected an object"))
        return None
    ok = True
    for key in sorted(obj):
        if key not in required:
            issues.append(Issue("UnknownField", f"{path}.{key}", "field is not part of the language"))
            ok = False
    for key in required:
        if key not in obj:
            issues.append(Issue("MissingField", f"{path}.{key}", "field is required"))
            ok = False
    return obj if ok else None


def _string(obj: dict, key: str, path: str, issues: list[Issue], pattern: re.Pattern | None = None) -> str | None:
    v = obj[key]
    p = f"{path}.{key}"
    if not isinstance(v, str):
        issues.append(Issue("WrongType", p, "expected a string"))
        return None
    if pattern is not None and not pattern.match(v):
        issues.append(Issue("InvalidValue", p, f"{v!r} does not match {pattern.pattern}"))
        return None
    if pattern is None and not v.strip():
        issues.append(Issue("InvalidValue", p, "must not be empty"))
        return None
    return v


def _int(obj: dict, key: str, path: str, issues: list[Issue], low: int, high: int | None = None) -> int | None:
    v = obj[key]
    p = f"{path}.{key}"
    if not _is_int(v):
        issues.append(Issue("WrongType", p, "expected an integer"))
        return None
    if v < low or (high is not None and v > high):
        bound = f"at least {low}" if high is None else f"between {low} and {high}"
        issues.append(Issue("OutOfRange", p, f"{v} must be {bound}"))
        return None
    return v


# ---------------------------------------------------------------- auction


def parse_auction(data: object) -> tuple[Auction | None, list[Issue]]:
    issues: list[Issue] = []
    obj = _fields(data, "$", ("id", "title", "kind", "currency", "minorUnits", "items", "rules"), issues)
    if obj is None:
        return None, issues
    aid = _string(obj, "id", "$", issues, ID_RE)
    title = _string(obj, "title", "$", issues)
    kind = _string(obj, "kind", "$", issues)
    if kind is not None and kind not in KINDS:
        issues.append(Issue("InvalidValue", "$.kind", f"{kind!r} is not one of {', '.join(KINDS)}"))
        kind = None
    currency = _string(obj, "currency", "$", issues, CURRENCY_RE)
    minor = _int(obj, "minorUnits", "$", issues, 0, 4)

    items: list[Item] = []
    raw_items = obj["items"]
    if not isinstance(raw_items, list):
        issues.append(Issue("WrongType", "$.items", "expected a list"))
    elif not raw_items:
        issues.append(Issue("EmptyList", "$.items", "an auction needs at least one item"))
    else:
        seen: set[str] = set()
        for i, raw in enumerate(raw_items):
            p = f"$.items[{i}]"
            it = _fields(raw, p, ("id", "name", "unit", "quantity"), issues)
            if it is None:
                continue
            iid = _string(it, "id", p, issues, ID_RE)
            name = _string(it, "name", p, issues)
            unit = _string(it, "unit", p, issues)
            mx = _int(it, "quantity", p, issues, 1)
            if iid is not None and iid in seen:
                issues.append(Issue("DuplicateItem", f"{p}.id", f"item {iid!r} is defined twice"))
                continue
            if None not in (iid, name, unit, mx):
                seen.add(iid)
                items.append(Item(iid, name, unit, mx))

    rules = None
    r = _fields(obj["rules"], "$.rules", ("maxDepth", "maxAtoms", "operators"), issues)
    if r is not None:
        depth = _int(r, "maxDepth", "$.rules", issues, 0, 8)
        atoms = _int(r, "maxAtoms", "$.rules", issues, 1, 10000)
        ops = r["operators"]
        if not isinstance(ops, list) or not all(isinstance(o, str) for o in ops):
            issues.append(Issue("WrongType", "$.rules.operators", "expected a list of strings"))
            ops = None
        else:
            for o in ops:
                if o not in OPERATORS:
                    issues.append(Issue("InvalidValue", "$.rules.operators", f"{o!r} is not one of {', '.join(OPERATORS)}"))
                    ops = None
                    break
        if None not in (depth, atoms, ops):
            rules = Rules(depth, atoms, tuple(sorted(set(ops))))

    if issues:
        return None, issues
    return Auction(aid, title, kind, currency, minor, tuple(items), rules), []


# ---------------------------------------------------------------- bid


def parse_bid(data: object, auction: Auction) -> tuple[Bid | None, list[Issue]]:
    issues: list[Issue] = []
    obj = _fields(data, "$", ("auction", "bidder", "bid"), issues)
    if obj is None:
        return None, issues
    aid = _string(obj, "auction", "$", issues, ID_RE)
    if aid is not None and aid != auction.id:
        issues.append(Issue("AuctionMismatch", "$.auction", f"bid is for {aid!r}, this auction is {auction.id!r}"))
    bidder = _string(obj, "bidder", "$", issues, ID_RE)
    expr = _expr(obj["bid"], "$.bid", auction, 0, issues)
    if expr is not None:
        n = count_atoms(expr)
        if n > auction.rules.max_atoms:
            issues.append(Issue("TooManyAtoms", "$.bid", f"{n} atomic bids, the auction allows at most {auction.rules.max_atoms}"))
    if issues:
        return None, issues
    return Bid(aid, bidder, expr), []


def _expr(data: object, path: str, auction: Auction, depth: int, issues: list[Issue]) -> Expr | None:
    if not isinstance(data, dict):
        issues.append(Issue("WrongType", path, "expected an object"))
        return None
    kind = data.get("type")
    if kind == "Atomic":
        obj = _fields(data, path, ("type", "bundle", "price"), issues)
        if obj is None:
            return None
        price = _int(obj, "price", path, issues, 1)
        bundle = _bundle(obj["bundle"], f"{path}.bundle", auction, issues)
        if price is None or bundle is None:
            return None
        return Atomic(bundle, price)
    if kind in OPERATORS:
        obj = _fields(data, path, ("type", "bids"), issues)
        if obj is None:
            return None
        if kind not in auction.rules.operators:
            issues.append(Issue("OperatorNotAllowed", f"{path}.type", f"this auction does not allow {kind}"))
            return None
        if depth + 1 > auction.rules.max_depth:
            issues.append(Issue("TooDeep", path, f"operators nest deeper than the auction allows ({auction.rules.max_depth})"))
            return None
        raw = obj["bids"]
        if not isinstance(raw, list):
            issues.append(Issue("WrongType", f"{path}.bids", "expected a list"))
            return None
        if len(raw) < 2:
            issues.append(Issue("EmptyList", f"{path}.bids", f"{kind} needs at least two bids"))
            return None
        children = [_expr(c, f"{path}.bids[{i}]", auction, depth + 1, issues) for i, c in enumerate(raw)]
        if any(c is None for c in children):
            return None
        return Xor(tuple(children)) if kind == "Xor" else Or(tuple(children))
    if "type" not in data:
        issues.append(Issue("MissingField", f"{path}.type", "field is required"))
    else:
        issues.append(Issue("InvalidValue", f"{path}.type", f"{kind!r} is not one of Atomic, {', '.join(OPERATORS)}"))
    return None


def _bundle(data: object, path: str, auction: Auction, issues: list[Issue]) -> tuple[tuple[str, int], ...] | None:
    if not isinstance(data, dict):
        issues.append(Issue("WrongType", path, "expected an object of item id to quantity"))
        return None
    if not data:
        issues.append(Issue("EmptyList", path, "a bundle needs at least one item"))
        return None
    ok = True
    for item_id in sorted(data):
        q = data[item_id]
        p = f"{path}.{item_id}"
        item = auction.item(item_id)
        if item is None:
            issues.append(Issue("UnknownItem", p, f"{item_id!r} is not an item of this auction"))
            ok = False
        elif not _is_int(q):
            issues.append(Issue("WrongType", p, "quantity must be an integer"))
            ok = False
        elif q < 1 or q > item.quantity:
            issues.append(Issue("OutOfRange", p, f"quantity {q} must be between 1 and {item.quantity} {item.unit}"))
            ok = False
    if not ok:
        return None
    return tuple((k, data[k]) for k in sorted(data))


def count_atoms(expr: Expr) -> int:
    if isinstance(expr, Atomic):
        return 1
    return sum(count_atoms(c) for c in expr.bids)


def max_value(expr: Expr) -> int:
    """Upper bound of the total price of everything this bid can win."""
    if isinstance(expr, Atomic):
        return expr.price
    if isinstance(expr, Xor):
        return max(max_value(c) for c in expr.bids)
    return sum(max_value(c) for c in expr.bids)
