"""Cost of Production value model and bid generation (Schneider 2011, ch. 5), single item.

c(x) = A + B * ceil(x / z) + alpha * x + beta * (x / gamma) ** rho      (§5.1.2.1; A for x > 0)

A is the fixed overhead of the multi-item function (§5.1.2.2, A_s * ceil(sum x / W), which is A for
0 < x <= W). Figure 5.6 shows it as 5,000 in the base case; Table 5.4 gives it no spread, so it is the
same for every supplier. P1 ran without it (overhead=0), P2 with it.

Parameters (Table 5.3/5.4): drawn per item from N(mu, sigma_item), then per supplier from
N(item value, sigma_supplier); implausible draws are drawn again (§5.1.2.4).
Assumptions not stated in the thesis text: demand W = 100 units (z is 33 % of W, gamma = 60
delays the non-linear part to the upper part of the demand); every supplier can supply W.

Bids (§5.2.1, fixed interval bidding, truthful without underbidding the cost):
  incremental: the price per unit within each interval is the smallest slope that keeps the
    bid at or above the cost everywhere in the interval, starting from the bid at the
    previous boundary;
  total quantity: the price per unit for all units, valid when the quantity falls in the
    interval, is the largest average cost within the interval.
Both are written as LESS bids: a base price for the first interval, then one rule per later
interval that changes the unit price (discount if cheaper, markup if dearer).
"""

from __future__ import annotations

import math
import random

W = 100
# mu, sigma_item, sigma_supplier (Table 5.4); z as a share of W
PARAMS = {
    "B": (5000.0, 2500.0, 500.0),
    "z": (0.33, 0.25, 0.15),
    "alpha": (20.0, 10.0, 5.0),
    "beta": (20.0, 10.0, 5.0),
    "gamma": (60.0, 20.0, 10.0),
    "rho": (15.0, 2.0, 0.5),
}
PLAUSIBLE = {
    "B": lambda v: v >= 0,
    "z": lambda v: 0.05 <= v <= 1.0,
    "alpha": lambda v: v >= 1,
    "beta": lambda v: v >= 0,
    "gamma": lambda v: 10 <= v <= 2 * W,
    "rho": lambda v: v >= 1,
}


def _draw(rng: random.Random, mean: float, sigma: float, ok) -> float:
    for _ in range(1000):
        v = rng.gauss(mean, sigma)
        if ok(v):
            return v
    raise ValueError("no plausible draw")


BASE = {"B": 5000.0, "z_units": round(0.33 * W), "alpha": 20.0, "beta": 20.0, "gamma": 60.0, "rho": 15.0}
MAX_COST_FACTOR = 100  # plausibility (§5.1.2.4): cost at W at most 100 times the base case's


def plausible_cost(p: dict) -> bool:
    """§5.1.2.4 rejects implausible draws without saying which. Here: the cost of W units stays within
    MAX_COST_FACTOR times the base case (about 6.5 million $). Without such a bound a small gamma with a
    high rho reaches 10**20 $ and more, which no supplier would bid and no solver can price exactly."""
    q = dict(p, z_units=p.get("z_units", max(1, round(p["z"] * W))), A=0.0)
    return cost(q, W) <= MAX_COST_FACTOR * cost(dict(BASE, A=0.0), W)


def draw_item(rng: random.Random) -> dict:
    for _ in range(1000):
        item = {k: _draw(rng, mu, s_item, PLAUSIBLE[k]) for k, (mu, s_item, _) in PARAMS.items()}
        if plausible_cost(item):
            return item
    raise ValueError("no plausible item draw")


def draw_supplier(rng: random.Random, item: dict, overhead: float) -> dict:
    for _ in range(1000):
        p = {k: _draw(rng, item[k], PARAMS[k][2], PLAUSIBLE[k]) for k in PARAMS}
        p["z_units"] = max(1, round(p["z"] * W))
        p["A"] = overhead
        if plausible_cost(p):
            return p
    raise ValueError("no plausible supplier draw")


def suppliers(seed: int, n: int, overhead: float = 0.0) -> list[dict]:
    rng = random.Random(seed)
    item = draw_item(rng)
    return [draw_supplier(rng, item, overhead) for _ in range(n)]


def cost(p: dict, x: int) -> float:
    """Cost in dollars of producing x units."""
    if x <= 0:
        return 0.0
    return p.get("A", 0.0) + p["B"] * math.ceil(x / p["z_units"]) + p["alpha"] * x + p["beta"] * (x / p["gamma"]) ** p["rho"]


def cents(c: float) -> int:
    return int(math.ceil(round(c * 100, 6)))


def boundaries(k: int) -> list[int]:
    return [round(j * W / k) for j in range(k + 1)]


def incremental_prices(p: dict, k: int, lump: int = 0) -> list[int]:
    """Unit price in cents per interval; the bid (with an optional lump sum) never lies below the cost."""
    b = boundaries(k)
    prices, total = [], lump
    for j in range(1, k + 1):
        lo, hi = b[j - 1], b[j]
        slope = max(math.ceil((cents(cost(p, x)) - total) / (x - lo)) for x in range(lo + 1, hi + 1))
        slope = max(slope, 1)
        prices.append(slope)
        total += slope * (hi - lo)
    return prices


def total_prices(p: dict, k: int, lump: int = 0) -> list[int]:
    """Unit price in cents for all units, by interval; with the lump sum at least the cost within it."""
    b = boundaries(k)
    return [max(1, max(math.ceil((cents(cost(p, x)) - lump) / x) for x in range(b[j - 1] + 1, b[j] + 1))) for j in range(1, k + 1)]


def first_step_lump(p: dict) -> int:
    """Variant B: the fixed cost due at the first unit (overhead and first production step) as a
    lump-sum markup (§5.2.2.1)."""
    return int((p.get("A", 0.0) + p["B"]) * 100)


def less_bid(auction_id: str, bidder: str, item: str, policy: str, prices: list[int], k: int, lump: int = 0) -> dict:
    b = boundaries(k)
    rules = []
    if lump:
        rules.append({"id": "fixed-cost", "if": [{"type": "MinQuantity", "items": [item], "atLeast": 1}],
                      "then": {"type": "LumpSumMarkup", "amount": lump}})
    for j in range(1, k):
        delta = prices[j] - prices[j - 1]
        if delta == 0:
            continue
        cond = [{"type": "MinQuantity", "items": [item], "atLeast": b[j] + 1}]
        if policy == "incremental":
            then = ({"type": "IncrementalDiscount", "items": [item], "perUnit": -delta, "above": b[j]} if delta < 0
                    else {"type": "Markup", "items": [item], "perUnit": delta, "above": b[j]})
        else:
            then = ({"type": "TotalQuantityDiscount", "items": [item], "perUnit": -delta} if delta < 0
                    else {"type": "Markup", "items": [item], "perUnit": delta, "above": 0})
        rules.append({"id": f"from-{b[j] + 1}", "if": cond, "then": then})
    return {"auction": auction_id, "bidder": bidder, "items": {item: {"price": prices[0], "max": W}},
            "rules": rules, "exclusive": []}


def efficient_cost(ps: list[dict]) -> float:
    """Least true cost to cover W with any split among suppliers (dynamic programming)."""
    best = [0.0] + [math.inf] * W
    for p in ps:
        new = best[:]
        for have in range(W + 1):
            if best[have] == math.inf:
                continue
            for x in range(1, W - have + 1):
                v = best[have] + cost(p, x)
                if v < new[have + x]:
                    new[have + x] = v
        best = new
    return best[W]


def split_award(ps: list[dict]) -> float:
    """Reference of §6.2.1.3: quotes at 30 % and 70 % of the volume, best pair of two suppliers."""
    lo, hi = round(0.3 * W), W - round(0.3 * W)
    return min(cost(a, hi) + cost(b, lo) for i, a in enumerate(ps) for j, b in enumerate(ps) if i != j)
