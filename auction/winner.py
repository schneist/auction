"""Winner determination: closing a round, solving it with HiGHS, checking the award independently.

Model (procurement): choose atomic bids to cover every item's quantity at minimum total price.
Model (sale): choose atomic bids within every item's quantity at maximum total price.
In both, a bid tree is respected: under Xor at most one child wins, under Or any combination.

Pay-as-bid: every winner is paid (procurement) or pays (sale) the price of its winning atoms.
All amounts are integers; the solver works in floating point, so its result is re-derived and
checked in exact integer arithmetic before it is written.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from .canonical import bid_hash, canonical
from .model import Atomic, Auction, Expr, Issue, Or, Xor, load_json, parse_bid

SOLVER_THREADS = 1
SOLVER_SEED = 0


# ---------------------------------------------------------------- atoms


def atoms(expr: Expr, label: str = "") -> list[tuple[str, Atomic]]:
    """Atomic bids with their labels as explain numbers them ("1", "1.2", …; a lone atom is "1")."""
    if isinstance(expr, Atomic):
        return [(label or "1", expr)]
    out = []
    for i, child in enumerate(expr.bids, start=1):
        out += atoms(child, f"{label}.{i}" if label else str(i))
    return out


def respects_tree(expr: Expr, chosen: set[str], label: str = "") -> bool:
    """The chosen atom labels are a combination this bid allows."""
    return _active(expr, chosen, label)[1]


def _active(expr: Expr, chosen: set[str], label: str) -> tuple[bool, bool]:
    if isinstance(expr, Atomic):
        return (label or "1") in chosen, True
    results = [_active(c, chosen, f"{label}.{i}" if label else str(i)) for i, c in enumerate(expr.bids, start=1)]
    ok = all(r[1] for r in results)
    n = sum(1 for r in results if r[0])
    if isinstance(expr, Xor) and n > 1:
        ok = False
    return n > 0, ok


# ---------------------------------------------------------------- close


@dataclass(frozen=True)
class Entry:
    bidder: str
    hash: str
    data: dict  # the bid file as submitted


def close(auction: Auction, folder: str) -> tuple[dict, list[Issue]]:
    """Collect every bids/<bidder>/ with a valid bid.json and a matching confirm.txt."""
    from .cli import parse_confirmation  # local import: cli imports this module

    accepted, rejected = [], []
    root = Path(folder)
    if not root.is_dir():
        return {}, [Issue("FileUnreadable", folder, "not a directory")]
    for d in sorted(p for p in root.iterdir() if p.is_dir()):
        reason = None
        bid_path, conf_path = d / "bid.json", d / "confirm.txt"
        if not bid_path.exists() or not conf_path.exists():
            reason = "bid.json or confirm.txt missing"
        else:
            data, issues = load_json(bid_path.read_text(encoding="utf-8"))
            bid = None
            if not issues:
                bid, issues = parse_bid(data, auction)
            conf, conf_issues = parse_confirmation(conf_path.read_text(encoding="utf-8"), str(conf_path))
            if issues:
                reason = "invalid bid: " + "; ".join(f"{i.code} at {i.path}" for i in issues)
            elif conf_issues:
                reason = "invalid confirm.txt"
            elif bid.bidder != d.name:
                reason = f"bidder {bid.bidder!r} submitted in folder {d.name!r}"
            elif conf != {"auction": auction.id, "bidder": bid.bidder, "hash": bid_hash(data)}:
                reason = "confirm.txt does not match the bid (changed after confirmation?)"
        if reason is None:
            accepted.append({"bidder": d.name, "hash": bid_hash(data), "bid": data})
        else:
            rejected.append({"folder": d.name, "reason": reason})
    return {"auction": auction.id, "bids": accepted, "rejected": rejected}, []


def load_bids(data: object, auction: Auction, path: str) -> tuple[list[tuple[Entry, Expr]] | None, list[Issue]]:
    """Re-check a closed round file: every bid valid, hashes right, one bid per bidder."""
    if not isinstance(data, dict) or set(data) != {"auction", "bids", "rejected"} or data["auction"] != auction.id:
        return None, [Issue("InvalidRound", path, "expected {auction, bids, rejected} for this auction")]
    out, seen, issues = [], set(), []
    for i, e in enumerate(data["bids"] if isinstance(data["bids"], list) else []):
        p = f"{path}:$.bids[{i}]"
        if not isinstance(e, dict) or set(e) != {"bidder", "hash", "bid"}:
            issues.append(Issue("InvalidRound", p, "expected {bidder, hash, bid}"))
            continue
        bid, bid_issues = parse_bid(e["bid"], auction)
        if bid_issues:
            issues += [Issue(x.code, f"{p}.bid{x.path[1:]}", x.message) for x in bid_issues]
        elif bid.bidder != e["bidder"] or bid_hash(e["bid"]) != e["hash"]:
            issues.append(Issue("InvalidRound", p, "bidder or hash does not match the bid"))
        elif e["bidder"] in seen:
            issues.append(Issue("InvalidRound", p, f"second bid of {e['bidder']!r}"))
        else:
            seen.add(e["bidder"])
            out.append((Entry(e["bidder"], e["hash"], e["bid"]), bid.expr))
    return (None, issues) if issues else (out, [])


# ---------------------------------------------------------------- solve


def _highs():
    """A HiGHS instance; its banner goes to the C-level stdout, so it is silenced at the descriptor."""
    import os
    import sys

    import highspy

    sys.stdout.flush()
    saved = os.dup(1)
    devnull = os.open(os.devnull, os.O_WRONLY)
    try:
        os.dup2(devnull, 1)
        h = highspy.Highs()
    finally:
        os.dup2(saved, 1)
        os.close(devnull)
        os.close(saved)
    return h, highspy


def solve(auction: Auction, bids: list[tuple[Entry, Expr]], round_hash: str) -> dict:
    h, highspy = _highs()
    for name, value in (("output_flag", False), ("threads", SOLVER_THREADS), ("random_seed", SOLVER_SEED),
                        ("mip_rel_gap", 0.0), ("mip_abs_gap", 0.0)):
        h.setOptionValue(name, value)
    inf = highspy.kHighsInf

    cols: list[tuple[str, str, Atomic | None]] = []  # (bidder, label, atom or None for operator nodes)
    rows: list[tuple[float, float, list[int], list[float]]] = []

    def var(bidder: str, label: str, atom: Atomic | None) -> int:
        cols.append((bidder, label, atom))
        return len(cols) - 1

    def build(bidder: str, expr: Expr, label: str) -> int:
        if isinstance(expr, Atomic):
            return var(bidder, label or "1", expr)
        me = var(bidder, label or "root", None)
        kids = [build(bidder, c, f"{label}.{i}" if label else str(i)) for i, c in enumerate(expr.bids, start=1)]
        if isinstance(expr, Xor):            # sum(children) <= me
            rows.append((-inf, 0.0, kids + [me], [1.0] * len(kids) + [-1.0]))
        else:                                 # child <= me, for each child
            for k in kids:
                rows.append((-inf, 0.0, [k, me], [1.0, -1.0]))
        return me

    for entry, expr in bids:
        build(entry.bidder, expr, "")

    procurement = auction.kind == "procurement"
    for item in auction.items:
        idx, val = [], []
        for j, (_, _, atom) in enumerate(cols):
            if atom is not None:
                q = dict(atom.bundle).get(item.id, 0)
                if q:
                    idx.append(j)
                    val.append(float(q))
        if procurement:
            rows.append((float(item.quantity), inf, idx, val))
        elif idx:
            rows.append((-inf, float(item.quantity), idx, val))

    for j, (_, _, atom) in enumerate(cols):
        h.addVar(0.0, 1.0)
        h.changeColIntegrality(j, highspy.HighsVarType.kInteger)
        h.changeColCost(j, float(atom.price) if atom is not None else 0.0)
    for lo, hi, idx, val in rows:
        h.addRow(lo, hi, len(idx), idx, val)
    h.changeObjectiveSense(highspy.ObjSense.kMinimize if procurement else highspy.ObjSense.kMaximize)
    h.run()

    status = h.getModelStatus()
    result = {
        "auction": auction.id,
        "round": round_hash,
        "status": "",
        "total": 0,
        "winners": [],
        "solver": {"name": "HiGHS", "version": h.version(), "threads": SOLVER_THREADS, "seed": SOLVER_SEED},
    }
    if status == highspy.HighsModelStatus.kInfeasible:
        result["status"] = "infeasible"
        return result
    if status != highspy.HighsModelStatus.kOptimal:
        result["status"] = "failed: " + h.modelStatusToString(status)
        return result

    values = h.getSolution().col_value
    hashes = {e.bidder: e.hash for e, _ in bids}
    winners: dict[str, list] = {}
    for j, (bidder, label, atom) in enumerate(cols):
        if atom is not None and values[j] > 0.5:
            winners.setdefault(bidder, []).append(
                {"atom": label, "bundle": dict(atom.bundle), "price": atom.price})
    result["status"] = "optimal"
    result["winners"] = [
        {"bidder": b, "hash": hashes[b], "atoms": a, "total": sum(x["price"] for x in a)}
        for b, a in sorted(winners.items())
    ]
    result["total"] = sum(w["total"] for w in result["winners"])
    return result


# ---------------------------------------------------------------- check


def check_award(auction: Auction, bids: list[tuple[Entry, Expr]], round_hash: str, award: object, path: str) -> list[Issue]:
    """Independent of the solver: the award uses only submitted atoms, respects every bid tree,
    covers (procurement) or stays within (sale) every quantity, and its totals add up."""
    issues: list[Issue] = []
    keys = {"auction", "round", "status", "total", "winners", "solver"}
    if not isinstance(award, dict) or set(award) != keys:
        return [Issue("InvalidAward", path, f"expected exactly the fields {sorted(keys)}")]
    if award["auction"] != auction.id or award["round"] != round_hash:
        issues.append(Issue("AwardMismatch", path, "award is for another auction or another set of bids"))
    if award["status"] == "infeasible":
        if award["winners"] or award["total"] != 0:
            issues.append(Issue("InvalidAward", path, "an infeasible round has no winners"))
        return issues
    if award["status"] != "optimal":
        return issues + [Issue("NotSolved", path, f"status {award['status']!r}")]

    by_bidder = {e.bidder: (e, expr) for e, expr in bids}
    used = {item.id: 0 for item in auction.items}
    total = 0
    seen = set()
    for i, w in enumerate(award["winners"]):
        p = f"{path}:$.winners[{i}]"
        if w.get("bidder") not in by_bidder or w["bidder"] in seen:
            issues.append(Issue("UnknownWinner", p, f"{w.get('bidder')!r} has no bid in this round or appears twice"))
            continue
        seen.add(w["bidder"])
        entry, expr = by_bidder[w["bidder"]]
        if w.get("hash") != entry.hash:
            issues.append(Issue("AwardMismatch", p, "hash differs from the submitted bid"))
        offered = {label: a for label, a in atoms(expr)}
        chosen = set()
        subtotal = 0
        for a in w.get("atoms", []):
            label = a.get("atom")
            atom = offered.get(label)
            if atom is None or dict(atom.bundle) != a.get("bundle") or atom.price != a.get("price"):
                issues.append(Issue("UnknownAtom", p, f"atom {label!r} is not in the bid as submitted"))
                continue
            chosen.add(label)
            subtotal += atom.price
            for item_id, q in atom.bundle:
                used[item_id] += q
        if not chosen:
            issues.append(Issue("InvalidAward", p, "a winner without atoms"))
        if not respects_tree(expr, chosen):
            issues.append(Issue("TreeViolated", p, f"atoms {sorted(chosen)} are not a combination the bid allows"))
        if w.get("total") != subtotal:
            issues.append(Issue("WrongTotal", p, f"total {w.get('total')} but the atoms add up to {subtotal}"))
        total += subtotal
    if award["total"] != total:
        issues.append(Issue("WrongTotal", path, f"total {award['total']} but the winners add up to {total}"))
    for item in auction.items:
        if auction.kind == "procurement" and used[item.id] < item.quantity:
            issues.append(Issue("NotCovered", path, f"{item.id}: {used[item.id]} of {item.quantity} {item.unit} covered"))
        if auction.kind == "sale" and used[item.id] > item.quantity:
            issues.append(Issue("OverAllocated", path, f"{item.id}: {used[item.id]} awarded, {item.quantity} {item.unit} on offer"))
    return issues


def round_hash(round_data: object) -> str:
    return bid_hash(round_data)


__all__ = ["atoms", "respects_tree", "close", "load_bids", "solve", "check_award", "round_hash", "canonical"]
