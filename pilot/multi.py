"""Multi-item Cost of Production instances (thesis §5.1.2.2, Table 6.4), fixed intervals.

Cost of supplier s for quantities x (one per item):
  c_s(x) = A * [sum x > 0] + sum_i ( B_i ceil(x_i/z_i) + alpha_i x_i + beta_i (x_i/gamma_i)^rho_i )
Choices where the thesis leaves the details open (stated in the report):
  - item parameters drawn per item and per supplier as in the single-item case (Table 5.4), W = 100
    per item, every supplier offers every item up to W;
  - the overhead A (5,000) is due once when a supplier delivers anything; the synergy term
    chi is 0 (no values are given, and per-item interval bids could not state it);
  - variant A spreads the overhead over the items as a fixed cost at the first unit of each item
    (A / number of items), so no bid lies below cost; variant B states it as a lump-sum markup over
    all items, and each item's first production step as a lump-sum markup on that item.
Split award (reference, §6.2.1.3 per item): for every item the cheapest pair of different suppliers
at 70 % / 30 % of W, each quote that item's cost alone plus its share of the overhead (A / items).
"""

from __future__ import annotations

import math
import random

from pilot import cop

W = cop.W


def suppliers(seed: int, n_items: int, n_suppliers: int, overhead: float) -> list[dict]:
    rng = random.Random(seed * 1000 + n_items)
    per_item = []
    for _ in range(n_items):
        item = {k: cop._draw(rng, mu, s_item, cop.PLAUSIBLE[k]) for k, (mu, s_item, _) in cop.PARAMS.items()}
        per_item.append(item)
    out = []
    for _ in range(n_suppliers):
        items = []
        for item in per_item:
            p = {k: cop._draw(rng, item[k], cop.PARAMS[k][2], cop.PLAUSIBLE[k]) for k in cop.PARAMS}
            p["z_units"] = max(1, round(p["z"] * W))
            p["A"] = 0.0
            items.append(p)
        out.append({"A": overhead, "items": items})
    return out


def cost(s: dict, x: dict) -> float:
    total = sum(cop.cost(p, x.get(f"i{k:02d}", 0)) for k, p in enumerate(s["items"]))
    return total + (s["A"] if any(x.values()) else 0.0)


def bid(s: dict, bidder: str, policy: str, k: int, variant: str) -> dict:
    n = len(s["items"])
    items, rules = {}, []
    names = [f"i{j:02d}" for j in range(n)]
    if variant == "B" and s["A"]:
        rules.append({"id": "overhead", "if": [{"type": "MinQuantity", "items": names, "atLeast": 1}],
                      "then": {"type": "LumpSumMarkup", "amount": int(s["A"] * 100)}})
    for j, p in enumerate(s["items"]):
        q = dict(p, A=(s["A"] / n if variant == "A" else 0.0))
        lump = cop.first_step_lump(dict(q, A=0.0)) if variant == "B" else 0
        prices = (cop.incremental_prices if policy == "incremental" else cop.total_prices)(q, k, lump)
        one = cop.less_bid("multi", bidder, names[j], policy, prices, k, lump)
        items.update(one["items"])
        for r in one["rules"]:
            rules.append(dict(r, id=f"{names[j]}-{r['id']}"))
    return {"auction": "multi", "bidder": bidder, "items": items, "rules": rules, "exclusive": []}


def split_award(ss: list[dict]) -> float:
    n = len(ss[0]["items"])
    lo, hi = round(0.3 * W), W - round(0.3 * W)
    total = 0.0
    for j in range(n):
        quote = lambda s, q: cop.cost(s["items"][j], q) + s["A"] / n  # noqa: E731
        total += min(quote(a, hi) + quote(b, lo) for ia, a in enumerate(ss) for ib, b in enumerate(ss) if ia != ib)
    return total


def split_allocation(ss: list[dict]) -> dict:
    """The split award's allocation, {bidder: {item: quantity}}: per item the cheapest pair of
    different suppliers at 70 % / 30 % of W (as in split_award); a start for the solver."""
    n = len(ss[0]["items"])
    lo, hi = round(0.3 * W), W - round(0.3 * W)
    out: dict = {}
    for j in range(n):
        quote = lambda s, q: cop.cost(s["items"][j], q) + s["A"] / n  # noqa: E731
        _, a, b = min((quote(sa, hi) + quote(sb, lo), ia, ib)
                      for ia, sa in enumerate(ss) for ib, sb in enumerate(ss) if ia != ib)
        out.setdefault(f"s{a:02d}", {})[f"i{j:02d}"] = hi
        out.setdefault(f"s{b:02d}", {})[f"i{j:02d}"] = lo
    return out
