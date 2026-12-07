"""A starting allocation for large rounds: which suppliers to use, then per item the cheapest split.

Fixed charges that apply once per supplier (a lump-sum markup whose only condition is "at least 1
unit of any of these items") make the winner determination a facility-location problem. The MIP
proves good bounds on such rounds but can be slow to find good solutions. This heuristic does the
classic drop/add local search over the set of suppliers used:

- per item and supplier, the exact price of the item's local rules for every quantity
  (winner.item_segments; the base price where there are none);
- for a set of suppliers, per item the cheapest split of the demand among them, by dynamic
  programming over suppliers (min-plus convolution of their price arrays);
- start with every supplier, drop the one whose removal saves most, until no drop saves; then
  try adding one back; repeat while anything improves.

It returns quantities only. winner.solve(..., start_quantities=...) finds the rule indicators for
them with the quantities fixed, so the start is priced exactly by the bids; the heuristic's own
estimate is never used for an award. Rules it does not model (conditions across items other than
the per-supplier charge, spend conditions, exclusive groups) only make the estimate less accurate.
"""
from __future__ import annotations

import numpy as np

from .model import Auction, Bid
from .winner import item_segments

INF = float("inf")


def _supplier_charge(bid: Bid) -> int:
    """Lump-sum markups due as soon as anything is bought: one MinQuantity condition, at least 1."""
    total = 0
    for r in bid.rules:
        if r.effect.kind == "LumpSumMarkup" and len(r.conditions) == 1:
            k = r.conditions[0]
            if k.kind == "MinQuantity" and k.at_least == 1 and len(k.items) > 1:
                total += r.effect.amount
    return total


def _price_array(bid: Bid, item: str, demand: int) -> np.ndarray:
    """p[q] for q = 0..demand: the item's price under its local rules, INF above the offer's maximum."""
    o = bid.offer(item)
    p = np.full(demand + 1, INF)
    p[0] = 0.0
    if o is None:
        return p
    top = min(o.max, demand)
    pieces = item_segments(bid, item)
    if pieces is None:
        p[1:top + 1] = o.price * np.arange(1, top + 1)
    else:
        for lo, hi, a, b in pieces:
            q = np.arange(lo, min(hi, top) + 1)
            if len(q):
                p[q] = a + b * q
    return p


def _conv(f: np.ndarray, g: np.ndarray) -> np.ndarray:
    """(f ⊕ g)[w] = min over q of f[w - q] + g[q], for w = 0..len-1."""
    n = len(f)
    w = np.arange(n)[:, None]
    q = np.arange(n)[None, :]
    idx = w - q
    vals = np.where(idx >= 0, f[np.clip(idx, 0, n - 1)] + g[None, :], INF)
    return vals.min(axis=1)


def _item_cost(arrays: list[np.ndarray], demand: int) -> float:
    acc = np.full(demand + 1, INF)
    acc[0] = 0.0
    for p in arrays:
        acc = _conv(acc, p)
    return float(acc[demand])


def _split(arrays: list[tuple[str, np.ndarray]], demand: int) -> dict[str, int]:
    """The cheapest split of `demand` among the given suppliers, {bidder: quantity > 0}."""
    accs = [np.full(demand + 1, INF)]
    accs[0][0] = 0.0
    for _, p in arrays:
        accs.append(_conv(accs[-1], p))
    out, w = {}, demand
    for k in range(len(arrays) - 1, -1, -1):
        b, p = arrays[k]
        prev = accs[k]
        q = np.arange(w + 1)
        tot = prev[w - q] + p[q]
        best = int(np.argmin(tot))
        if best > 0:
            out[b] = best
        w -= best
    return out


def _charge_and_prices(auction: Auction, bids: list[tuple[str, Bid]]) -> tuple[dict, dict]:
    charge = {b: float(_supplier_charge(bid)) for b, bid in bids}
    price = {(b, it.id): _price_array(bid, it.id, it.quantity) for b, bid in bids for it in auction.items}
    return charge, price


def _at(acc: np.ndarray, p: np.ndarray, w: int) -> float:
    """(acc ⊕ p)[w]: one entry of the min-plus convolution."""
    return float(np.min(acc[w::-1] + p[:w + 1]))


def greedy_start(auction: Auction, bids: list[tuple[str, Bid]]) -> dict[str, dict[str, int]] | None:
    """{bidder: {item: quantity}} covering every item's demand exactly, or None if the heuristic finds
    no cover. bids: (bidder id, parsed bid).

    Each pass computes, per item, the convolution of the open suppliers' price arrays before and
    after every position (prefix and suffix); dropping supplier k then costs one convolution entry
    of prefix k and suffix k+1, adding one costs one entry of the full convolution with its array.
    Prices are integers, so every sum is exact and the order of the minima does not change them."""
    names = [b for b, _ in bids]
    charge, price = _charge_and_prices(auction, bids)

    def unit(w: int) -> np.ndarray:
        e = np.full(w + 1, INF)
        e[0] = 0.0
        return e

    def scores(open_: set[str]) -> tuple[float, list[tuple[float, str]], list[tuple[float, str]]]:
        """The cost of open_, and the cost after dropping each open / adding each closed supplier."""
        members = [b for b in names if b in open_]
        others = [b for b in names if b not in open_]
        base = sum(charge[b] for b in members)
        cost = base
        drop = [base - charge[b] for b in members]
        add = [base + charge[b] for b in others]
        for it in auction.items:
            w = it.quantity
            arrays = [price[(b, it.id)] for b in members]
            pre = [unit(w)]
            for p in arrays:
                pre.append(_conv(pre[-1], p))
            suf = [unit(w)]
            for p in reversed(arrays):
                suf.append(_conv(suf[-1], p))
            suf.reverse()
            cost += float(pre[-1][w])
            for k in range(len(members)):
                drop[k] += _at(pre[k], suf[k + 1], w)
            for k, b in enumerate(others):
                add[k] += _at(pre[-1], price[(b, it.id)], w)
        return (cost, [(drop[k], b) for k, b in enumerate(members) if len(members) > 1],
                [(add[k], b) for k, b in enumerate(others)])

    open_ = set(names)
    best, drops, adds = scores(open_)
    if best == INF:
        return None
    improved = True
    while improved:
        improved = False
        for move, scored in (("drop", drops), ("add", adds)):
            if scored:
                cost, b = min(scored)
                if cost < best - 0.5:
                    open_ = open_ - {b} if move == "drop" else open_ | {b}
                    best, drops, adds = scores(open_)
                    improved = True
                    break
    out: dict[str, dict[str, int]] = {}
    for it in auction.items:
        for b, q in _split([(b, price[(b, it.id)]) for b in names if b in open_], it.quantity).items():
            out.setdefault(b, {})[it.id] = q
    return out
