"""Auction announcement and LESS bids: strict parsing into typed values.

LESS is the bidding language of S. Schneider, "Compact Bidding Languages and Supplier Selection
for Markets with Economies of Scale and Scope" (TUM 2011), ch. 3: base unit prices and maximum
quantities per item, discount rules (conjunctions of spend or quantity conditions that unlock a
discount or markup), and groups of rules that exclude each other.

Parsing never guesses. Every deviation from docs/bid-language.md is reported as an Issue with a
stable code; nothing is coerced or defaulted.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass

ID_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,39}$")
CURRENCY_RE = re.compile(r"^[A-Z]{3}$")
MAX_RULES_LIMIT = 16          # explain and check enumerate subsets of discounts
MAX_CONDITIONS_LIMIT = 8
COMBINE = ("sum", "product")   # how a requirement combines an attribute over the awarded units
PPM = 1_000_000               # a rate is an integer in parts per million; the language has no floats
TIME_ATTRIBUTE = "millis"          # what an offer on a stage of a workflow states: milliseconds per attempt
SUCCESS_ATTRIBUTE = "success-ppm"  # and the rate at which an attempt is accepted

PER_UNIT_DISCOUNTS = ("TotalQuantityDiscount", "IncrementalDiscount")
EFFECTS = PER_UNIT_DISCOUNTS + ("Markup", "LumpSumDiscount", "LumpSumMarkup")
CONDITIONS = ("MinQuantity", "MinSpend")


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
    quantity: int  # demand W_i


@dataclass(frozen=True)
class Requirement:
    """A condition of the buyer on what is awarded, over an attribute the bids state per item.

    sum:     Σ attribute x quantity over the items must not exceed `bound`
    product: Π (attribute / PPM) ^ quantity over the items must be at least `bound` / PPM"""
    id: str
    attribute: str
    combine: str              # sum | product
    bound: int
    items: tuple[str, ...]
    miss_cost: int | None = None  # what the buyer counts for an award that misses it; None: it must hold
    over: tuple[int, int] | None = None  # (per, amount), sum only: the buyer counts `amount` for every started `per` above the bound
    repeat: str | None = None  # sum only: a rate attribute; an item counts with its value x PPM / rate, rounded up:
    #                            what it takes on average when the item is repeated until it is accepted


@dataclass(frozen=True)
class Capacity:
    """A limit of the bidder: at most `max` units over these items together. With `places` (exchange only) the
    units run on that many places, one after the other on each; the clearing decides in which order. With
    `busy_until` a place is free only from that many milliseconds after the start of the round (it still runs
    what an earlier clearing put on it)."""
    id: str
    items: tuple[str, ...]
    max: int
    places: int | None = None
    busy_until: tuple[int, ...] | None = None


@dataclass(frozen=True)
class Workflow:
    """A course of work a buyer can order: the stages, one after the other; a stage is an item of the auction."""
    id: str
    stages: tuple[str, ...]


@dataclass(frozen=True)
class Rules:
    max_rules: int
    max_conditions: int


@dataclass(frozen=True)
class Auction:
    id: str
    title: str
    currency: str
    minor_units: int
    items: tuple[Item, ...]
    rules: Rules
    kind: str = "procurement"
    requirements: tuple[Requirement, ...] = ()
    workflows: tuple[Workflow, ...] = ()  # only an exchange has them; a procurement auction is unchanged without

    def workflow(self, workflow_id: str) -> Workflow | None:
        for w in self.workflows:
            if w.id == workflow_id:
                return w
        return None

    def item(self, item_id: str) -> Item | None:
        for it in self.items:
            if it.id == item_id:
                return it
        return None


@dataclass(frozen=True)
class Offer:
    price: int  # base unit price P_i,s in minor units
    max: int    # maximum quantity E_i,s
    attributes: tuple[tuple[str, int], ...] = ()  # per unit, sorted by name; only what the auction requires

    def attribute(self, name: str) -> int | None:
        return dict(self.attributes).get(name)


@dataclass(frozen=True)
class Condition:
    kind: str                 # MinQuantity | MinSpend
    items: tuple[str, ...]
    at_least: int


@dataclass(frozen=True)
class Effect:
    kind: str                 # one of EFFECTS
    items: tuple[str, ...]    # empty for lump sums
    per_unit: int             # 0 for lump sums
    above: int                # threshold of the volume; 0 for total quantity discounts and lump sums
    amount: int               # lump sum; 0 for per-unit effects

    @property
    def is_discount(self) -> bool:
        return self.kind in PER_UNIT_DISCOUNTS or self.kind == "LumpSumDiscount"

    @property
    def per_unit_kind(self) -> bool:
        return self.kind in PER_UNIT_DISCOUNTS or self.kind == "Markup"


@dataclass(frozen=True)
class Rule:
    id: str
    conditions: tuple[Condition, ...]
    effect: Effect


@dataclass(frozen=True)
class Bid:
    auction: str
    bidder: str
    offers: tuple[tuple[str, Offer], ...]          # sorted by item id
    rules: tuple[Rule, ...]
    exclusive: tuple[tuple[str, ...], ...]
    capacity: tuple[Capacity, ...] = ()

    def offer(self, item_id: str) -> Offer | None:
        return dict(self.offers).get(item_id)


# ---------------------------------------------------------------- JSON loading


class _Reject(Exception):
    def __init__(self, issue: Issue):
        self.issue = issue


def _no_float(text: str):
    raise _Reject(Issue("FloatNotAllowed", "$", f"number {text} is not an integer; amounts are integers in minor units"))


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


def _fields(obj: object, path: str, required: tuple[str, ...], issues: list[Issue], optional: tuple[str, ...] = ()) -> dict | None:
    if not isinstance(obj, dict):
        issues.append(Issue("WrongType", path, "expected an object"))
        return None
    ok = True
    for key in sorted(obj):
        if key not in required and key not in optional:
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
    if pattern is not None and not pattern.fullmatch(v):  # match() would let "$" accept a trailing newline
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


def _list(obj: dict, key: str, path: str, issues: list[Issue], low: int, high: int | None = None) -> list | None:
    v = obj[key]
    p = f"{path}.{key}"
    if not isinstance(v, list):
        issues.append(Issue("WrongType", p, "expected a list"))
        return None
    if len(v) < low or (high is not None and len(v) > high):
        bound = f"at least {low}" if high is None else f"between {low} and {high}"
        issues.append(Issue("EmptyList" if len(v) < low else "TooMany", p, f"{len(v)} entries, must be {bound}"))
        return None
    return v


# ---------------------------------------------------------------- auction


def parse_auction(data: object) -> tuple[Auction | None, list[Issue]]:
    issues: list[Issue] = []
    obj = _fields(data, "$", ("id", "title", "currency", "minorUnits", "items", "rules"), issues, ("requirements", "workflows"))
    if obj is None:
        return None, issues
    aid = _string(obj, "id", "$", issues, ID_RE)
    title = _string(obj, "title", "$", issues)
    currency = _string(obj, "currency", "$", issues, CURRENCY_RE)
    minor = _int(obj, "minorUnits", "$", issues, 0, 4)

    items: list[Item] = []
    raw_items = _list(obj, "items", "$", issues, 1)
    if raw_items is not None:
        seen: set[str] = set()
        for i, raw in enumerate(raw_items):
            p = f"$.items[{i}]"
            it = _fields(raw, p, ("id", "name", "unit", "quantity"), issues)
            if it is None:
                continue
            iid = _string(it, "id", p, issues, ID_RE)
            name = _string(it, "name", p, issues)
            unit = _string(it, "unit", p, issues)
            qty = _int(it, "quantity", p, issues, 1)
            if iid is not None and iid in seen:
                issues.append(Issue("DuplicateItem", f"{p}.id", f"item {iid!r} is defined twice"))
                continue
            if None not in (iid, name, unit, qty):
                seen.add(iid)
                items.append(Item(iid, name, unit, qty))

    rules = None
    r = _fields(obj["rules"], "$.rules", ("maxRules", "maxConditions"), issues)
    if r is not None:
        mr = _int(r, "maxRules", "$.rules", issues, 0, MAX_RULES_LIMIT)
        mc = _int(r, "maxConditions", "$.rules", issues, 1, MAX_CONDITIONS_LIMIT)
        if None not in (mr, mc):
            rules = Rules(mr, mc)

    requirements = _requirements(obj, {it.id for it in items}, issues) if "requirements" in obj else ()

    workflows = _workflows(obj, {it.id for it in items}, issues) if "workflows" in obj else ()
    if "workflows" in obj and "requirements" in obj:  # in an exchange the conditions come with the orders of the buyers
        issues.append(Issue("NotTogether", "$.requirements", "an auction with workflows takes the conditions from the orders, not from requirements"))

    if issues:
        return None, issues
    return Auction(aid, title, currency, minor, tuple(items), rules, requirements=requirements, workflows=workflows), []


MAX_STAGES = 8
MAX_PLACES = 16     # places of one capacity; the clearing orders the stages on each
MAX_BUSY = 10**10   # milliseconds a place may be stated busy (about 115 days)


def _workflows(obj: dict, item_ids: set[str], issues: list[Issue]) -> tuple[Workflow, ...]:
    out: list[Workflow] = []
    raw = _list(obj, "workflows", "$", issues, 1)
    if raw is None:
        return ()
    seen: set[str] = set()
    for i, entry in enumerate(raw):
        p = f"$.workflows[{i}]"
        w = _fields(entry, p, ("id", "stages"), issues)
        if w is None:
            continue
        wid = _string(w, "id", p, issues, ID_RE)
        stages = _list(w, "stages", p, issues, 1, MAX_STAGES)
        if wid is not None and wid in seen:
            issues.append(Issue("DuplicateWorkflow", f"{p}.id", f"workflow {wid!r} is defined twice"))
            continue
        if wid is None or stages is None:
            continue
        ok = True
        for k, st in enumerate(stages):
            if not isinstance(st, str) or st not in item_ids:
                issues.append(Issue("UnknownItem", f"{p}.stages[{k}]", f"{st!r} is not an item of this auction"))
                ok = False
        if ok and len(set(stages)) != len(stages):
            issues.append(Issue("DuplicateStage", f"{p}.stages", "a stage appears twice in one workflow"))
            ok = False
        if ok:
            seen.add(wid)
            out.append(Workflow(wid, tuple(stages)))
    return tuple(out)


def _requirements(obj: dict, item_ids: set[str], issues: list[Issue]) -> tuple[Requirement, ...]:
    out: list[Requirement] = []
    raw = _list(obj, "requirements", "$", issues, 1)
    seen: set[str] = set()
    kinds: dict[str, str] = {}
    for i, r in enumerate(raw or []):
        p = f"$.requirements[{i}]"
        combine = r.get("combine") if isinstance(r, dict) else None
        bound_key = "min" if combine == "product" else "max"
        f = _fields(r, p, ("id", "attribute", "combine", bound_key, "items"), issues, ("missCost", "overCost", "repeat"))
        if f is None:
            continue
        rid = _string(f, "id", p, issues, ID_RE)
        attr = _string(f, "attribute", p, issues, ID_RE)
        if combine not in COMBINE:
            issues.append(Issue("InvalidValue", f"{p}.combine", f"expected one of {', '.join(COMBINE)}"))
            continue
        bound = _int(f, bound_key, p, issues, 1, PPM) if combine == "product" else _int(f, bound_key, p, issues, 0)
        its = _list(f, "items", p, issues, 1)
        miss = _int(f, "missCost", p, issues, 1) if "missCost" in f else None
        if None in (rid, attr, bound, its) or ("missCost" in f and miss is None):
            continue
        over = None
        if "overCost" in f:
            oc = _fields(f["overCost"], f"{p}.overCost", ("per", "amount"), issues)
            per = _int(oc, "per", f"{p}.overCost", issues, 1) if oc is not None else None
            amount = _int(oc, "amount", f"{p}.overCost", issues, 1) if oc is not None else None
            if None in (per, amount):
                continue
            if combine != "sum" or miss is not None:
                issues.append(Issue("InvalidValue", f"{p}.overCost", "only for a sum, and not together with missCost"))
                continue
            over = (per, amount)
        if not all(isinstance(x, str) and x in item_ids for x in its) or len(set(its)) != len(its):
            issues.append(Issue("UnknownItem", f"{p}.items", "expected different items of this auction"))
            continue
        repeat = None
        if "repeat" in f:
            repeat = _string(f, "repeat", p, issues, ID_RE)
            if repeat is None:
                continue
            if combine != "sum" or repeat == attr or kinds.setdefault(repeat, "product") != "product":
                issues.append(Issue("InvalidValue", f"{p}.repeat", "only for a sum, and it names another attribute that is a rate"))
                continue
        if rid in seen:
            issues.append(Issue("DuplicateRequirement", f"{p}.id", f"requirement {rid!r} is defined twice"))
            continue
        if kinds.setdefault(attr, combine) != combine:
            issues.append(Issue("InvalidValue", f"{p}.combine", f"attribute {attr!r} is combined differently elsewhere"))
            continue
        seen.add(rid)
        out.append(Requirement(rid, attr, combine, bound, tuple(sorted(its)), miss, over, repeat))
    return tuple(out)


# ---------------------------------------------------------------- bid


def parse_bid(data: object, auction: Auction) -> tuple[Bid | None, list[Issue]]:
    issues: list[Issue] = []
    obj = _fields(data, "$", ("auction", "bidder", "items", "rules", "exclusive"), issues, ("capacity",))
    if obj is None:
        return None, issues
    aid = _string(obj, "auction", "$", issues, ID_RE)
    if aid is not None and aid != auction.id:
        issues.append(Issue("AuctionMismatch", "$.auction", f"bid is for {aid!r}, this auction is {auction.id!r}"))
    bidder = _string(obj, "bidder", "$", issues, ID_RE)

    offers = _offers(obj["items"], "$.items", auction, issues)
    rules: list[Rule] = []
    raw_rules = _list(obj, "rules", "$", issues, 0, auction.rules.max_rules)
    if raw_rules is not None and offers is not None:
        ids: set[str] = set()
        for i, raw in enumerate(raw_rules):
            rule = _rule(raw, f"$.rules[{i}]", auction, dict(offers), issues)
            if rule is None:
                continue
            if rule.id in ids:
                issues.append(Issue("DuplicateRule", f"$.rules[{i}].id", f"rule {rule.id!r} is defined twice"))
                continue
            ids.add(rule.id)
            rules.append(rule)

    exclusive: list[tuple[str, ...]] = []
    groups = _list(obj, "exclusive", "$", issues, 0)
    if groups is not None and raw_rules is not None:
        by_id = {r.id: r for r in rules}
        for g, group in enumerate(groups):
            p = f"$.exclusive[{g}]"
            if not isinstance(group, list) or not all(isinstance(x, str) for x in group):
                issues.append(Issue("WrongType", p, "expected a list of rule ids"))
                continue
            if len(group) < 2 or len(set(group)) != len(group):
                issues.append(Issue("InvalidValue", p, "a group names at least two different rules"))
                continue
            for rid in group:
                if rid not in by_id:
                    issues.append(Issue("UnknownRule", p, f"{rid!r} is not a rule of this bid"))
                elif not by_id[rid].effect.is_discount:
                    issues.append(Issue("InvalidValue", p, f"{rid!r} is a markup; only discounts can exclude each other"))
            exclusive.append(tuple(sorted(group)))

    capacity: list[Capacity] = []
    if "capacity" in obj and offers is not None:
        seen_caps: set[str] = set()
        for i, raw in enumerate(_list(obj, "capacity", "$", issues, 1) or []):
            p = f"$.capacity[{i}]"
            f = _fields(raw, p, ("id", "items", "max"), issues, ("places", "busyUntil"))
            if f is None:
                continue
            cid = _string(f, "id", p, issues, ID_RE)
            its = _item_set(f, p, dict(offers), issues)
            mx = _int(f, "max", p, issues, 0)
            places = _int(f, "places", p, issues, 1, MAX_PLACES) if "places" in f else None
            if None in (cid, its, mx) or ("places" in f and places is None):
                continue
            if cid in seen_caps:
                issues.append(Issue("DuplicateCapacity", f"{p}.id", f"capacity {cid!r} is defined twice"))
                continue
            if places is not None and not auction.workflows:
                issues.append(Issue("NoWorkflows", f"{p}.places", "places need an auction with workflows: only there stages have a time"))
                continue
            if places is not None and any(c.places is not None and set(c.items) & set(its) for c in capacity):
                issues.append(Issue("TwoPlaces", f"{p}.items", "an item runs on the places of one capacity only"))
                continue
            busy = None
            if "busyUntil" in f:
                raw_busy = f["busyUntil"]
                if places is None:
                    issues.append(Issue("NoPlaces", f"{p}.busyUntil", "busyUntil needs places: it says from when each place is free"))
                    continue
                if not isinstance(raw_busy, list) or any(not _is_int(t) for t in raw_busy):
                    issues.append(Issue("WrongType", f"{p}.busyUntil", "expected a list of integers (milliseconds from the start of the round)"))
                    continue
                if len(raw_busy) != places:
                    issues.append(Issue("InvalidValue", f"{p}.busyUntil", f"{len(raw_busy)} times for {places} place(s): state one for every place"))
                    continue
                if any(t < 0 or t > MAX_BUSY for t in raw_busy):
                    issues.append(Issue("OutOfRange", f"{p}.busyUntil", f"every time must be between 0 and {MAX_BUSY}"))
                    continue
                busy = tuple(raw_busy)
            seen_caps.add(cid)
            capacity.append(Capacity(cid, its, mx, places, busy))

    if offers is not None and not issues:
        _check_amounts(offers, rules, issues)
    if issues:
        return None, issues
    return Bid(aid, bidder, offers, tuple(rules), tuple(sorted(exclusive)), tuple(capacity)), []


def _offers(data: object, path: str, auction: Auction, issues: list[Issue]) -> tuple[tuple[str, Offer], ...] | None:
    if not isinstance(data, dict):
        issues.append(Issue("WrongType", path, "expected an object of item id to {price, max}"))
        return None
    if not data:
        issues.append(Issue("EmptyList", path, "a bid offers at least one item"))
        return None
    out, ok = [], True
    for item_id in sorted(data):
        p = f"{path}.{item_id}"
        item = auction.item(item_id)
        if item is None:
            issues.append(Issue("UnknownItem", p, f"{item_id!r} is not an item of this auction"))
            ok = False
            continue
        o = _fields(data[item_id], p, ("price", "max"), issues, ("attributes",))
        if o is None:
            ok = False
            continue
        price = _int(o, "price", p, issues, 1)
        mx = _int(o, "max", p, issues, 1, item.quantity)
        attrs = _attributes(o.get("attributes", {}), f"{p}.attributes", item_id, auction, issues)
        if price is None or mx is None or attrs is None:
            ok = False
            continue
        out.append((item_id, Offer(price, mx, attrs)))
    return tuple(out) if ok else None


def attribute_kinds(auction: Auction, item_id: str | None = None) -> dict[str, str]:
    """The attributes the requirements read (for one item, or for any) and how each is combined; a `repeat` rate is a product."""
    kinds: dict[str, str] = {}
    if any(item_id is None or item_id in w.stages for w in auction.workflows):  # an exchange: every stage states both
        kinds[TIME_ATTRIBUTE] = "sum"
        kinds[SUCCESS_ATTRIBUTE] = "product"
    for r in auction.requirements:
        if item_id is None or item_id in r.items:
            kinds[r.attribute] = r.combine
            if r.repeat is not None:
                kinds[r.repeat] = "product"
    return kinds


def _attributes(data: object, path: str, item_id: str, auction: Auction, issues: list[Issue]) -> tuple[tuple[str, int], ...] | None:
    """Exactly the attributes the auction requires for this item: none missing, none besides."""
    needed = attribute_kinds(auction, item_id)
    if not isinstance(data, dict):
        issues.append(Issue("WrongType", path, "expected an object of attribute to integer"))
        return None
    ok = True
    for name in sorted(data):
        if name not in needed:
            issues.append(Issue("UnknownAttribute", f"{path}.{name}", "the auction requires no such attribute for this item"))
            ok = False
    for name, combine in sorted(needed.items()):
        if name not in data:
            issues.append(Issue("MissingAttribute", f"{path}.{name}", "the auction requires this attribute for this item"))
            ok = False
        elif _int(data, name, path, issues, 1, PPM) is None if combine == "product" else _int(data, name, path, issues, 0) is None:
            ok = False
    return tuple(sorted((n, data[n]) for n in needed)) if ok else None


def _item_set(obj: dict, path: str, offers: dict, issues: list[Issue]) -> tuple[str, ...] | None:
    raw = _list(obj, "items", path, issues, 1)
    if raw is None:
        return None
    if not all(isinstance(x, str) for x in raw) or len(set(raw)) != len(raw):
        issues.append(Issue("InvalidValue", f"{path}.items", "expected different item ids"))
        return None
    for x in raw:
        if x not in offers:
            issues.append(Issue("UnknownItem", f"{path}.items", f"{x!r} is not offered in this bid"))
            return None
    return tuple(sorted(raw))


def _rule(data: object, path: str, auction: Auction, offers: dict, issues: list[Issue]) -> Rule | None:
    obj = _fields(data, path, ("id", "if", "then"), issues)
    if obj is None:
        return None
    rid = _string(obj, "id", path, issues, ID_RE)
    conds: list[Condition] = []
    raw = _list(obj, "if", path, issues, 1, auction.rules.max_conditions)
    ok = raw is not None
    for i, c in enumerate(raw or []):
        p = f"{path}.if[{i}]"
        if not isinstance(c, dict) or c.get("type") not in CONDITIONS:
            issues.append(Issue("InvalidValue", f"{p}.type", f"expected one of {', '.join(CONDITIONS)}"))
            ok = False
            continue
        co = _fields(c, p, ("type", "items", "atLeast"), issues)
        if co is None:
            ok = False
            continue
        items = _item_set(co, p, offers, issues)
        at_least = _int(co, "atLeast", p, issues, 1)
        if items is None or at_least is None:
            ok = False
            continue
        conds.append(Condition(co["type"], items, at_least))
    effect = _effect(obj["then"], f"{path}.then", offers, issues)
    if not ok or effect is None or rid is None:
        return None
    if not effect.is_discount and any(c.kind == "MinSpend" for c in conds):
        issues.append(Issue("InvalidValue", f"{path}.if", "markups take quantity conditions only (thesis, constraint 8m)"))
        return None
    return Rule(rid, tuple(conds), effect)


def _effect(data: object, path: str, offers: dict, issues: list[Issue]) -> Effect | None:
    if not isinstance(data, dict) or data.get("type") not in EFFECTS:
        issues.append(Issue("InvalidValue", f"{path}.type", f"expected one of {', '.join(EFFECTS)}"))
        return None
    kind = data["type"]
    if kind in ("LumpSumDiscount", "LumpSumMarkup"):
        o = _fields(data, path, ("type", "amount"), issues)
        if o is None:
            return None
        amount = _int(o, "amount", path, issues, 1)
        return None if amount is None else Effect(kind, (), 0, 0, amount)
    fields = ("type", "items", "perUnit") if kind == "TotalQuantityDiscount" else ("type", "items", "perUnit", "above")
    o = _fields(data, path, fields, issues)
    if o is None:
        return None
    items = _item_set(o, path, offers, issues)
    per_unit = _int(o, "perUnit", path, issues, 1)
    above = 0 if kind == "TotalQuantityDiscount" else _int(o, "above", path, issues, 1 if kind == "IncrementalDiscount" else 0)
    if None in (items, per_unit, above):
        return None
    return Effect(kind, items, per_unit, above, 0)


EXACT_CHECK_LIMIT = 200_000  # quantity combinations evaluated exactly; above, the conservative rule applies


def _check_amounts(offers, rules: list[Rule], issues: list[Issue]) -> None:
    """A bid may never ask nothing or less. Exact where the quantity combinations are few enough:
    at every combination, even with every discount applied whose conditions can hold there
    (exclusions ignored) and the markups that must apply, the price stays positive. Otherwise conservative:
    per-unit discounts on an item stay below its base price, lump-sum discounts are covered by a
    MinSpend condition."""
    from itertools import product
    from math import prod

    # Every amount a bid can produce must stay exact in a solver that computes in floating point:
    # below 2**53 minor units even with everything bought and every markup applied.
    top = (sum(o.price * o.max for _, o in offers)
           + sum(r.effect.per_unit * sum(dict(offers)[i].max for i in r.effect.items) + r.effect.amount
                 for r in rules if not r.effect.is_discount))
    if top >= 2 ** 53:
        issues.append(Issue("AmountTooLarge", "$.items",
                            f"the bid can ask up to {top} minor units; amounts must stay below 2**53 to be exact"))
        return

    from .less import lowest_possible_price  # local import: less imports this module

    # Items tied together by a discount (its effect or conditions) form a group; each group is
    # checked on its own. A markup across groups is left out: it only raises the price, and no spend
    # condition counts it (a condition counts per-unit effects within its own items, which lie in
    # one group). So the sum of the groups' lower bounds is a lower bound of the whole price.
    parent = {i: i for i, _ in offers}

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for r in rules:
        if r.effect.is_discount:
            tied = list(r.effect.items) + [i for c in r.conditions for i in c.items]
            for i in tied[1:]:
                parent[find(i)] = find(tied[0])
    groups: dict[str, list[str]] = {}
    for i, _ in offers:
        groups.setdefault(find(i), []).append(i)
    offer_of = dict(offers)
    plans = []
    for items in groups.values():
        sizes = [offer_of[i].max + 1 for i in items]
        if prod(sizes) > EXACT_CHECK_LIMIT:
            plans = None
            break
        mine = set(items)
        within = [r for r in rules if set(r.effect.items) | {i for c in r.conditions for i in c.items} <= mine]
        plans.append((items, sizes, within))
    if plans is not None:
        for items, sizes, within in plans:
            probe = Bid("", "", tuple((i, offer_of[i]) for i in items), tuple(within), ())
            for qs in product(*(range(n) for n in sizes)):
                x = {i: q for i, q in zip(items, qs) if q}
                if x and lowest_possible_price(probe, x) <= 0:
                    issues.append(Issue("DiscountTooHigh", "$.rules",
                                        f"with every discount applied the bid asks {lowest_possible_price(probe, x)} at {x}"))
                    return
        return
    prices = dict(offers)
    for i, r in enumerate(rules):
        e = r.effect
        if e.kind in PER_UNIT_DISCOUNTS:
            cheapest = min(prices[x].price for x in e.items)
            stacked = sum(q.effect.per_unit for q in rules
                          if q.effect.kind in PER_UNIT_DISCOUNTS and set(q.effect.items) & set(e.items))
            if stacked >= cheapest:
                issues.append(Issue("DiscountTooHigh", f"$.rules[{i}].then.perUnit",
                                    f"per-unit discounts on these items add up to {stacked}, not below the base price {cheapest}"))
    lumps = [(i, r) for i, r in enumerate(rules) if r.effect.kind == "LumpSumDiscount"]
    if lumps:
        total = sum(r.effect.amount for _, r in lumps)
        for i, r in lumps:
            spend = [c.at_least for c in r.conditions if c.kind == "MinSpend"]
            if not spend or max(spend) <= total:
                issues.append(Issue("DiscountTooHigh", f"$.rules[{i}].then.amount",
                                    f"a lump-sum discount needs a MinSpend condition above all lump-sum discounts together ({total})"))


def offered_items(bid: Bid) -> list[str]:
    return [i for i, _ in bid.offers]
