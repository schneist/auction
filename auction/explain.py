"""Render a validated bid back into plain sentences for the bidder to confirm."""

from __future__ import annotations

from .model import Atomic, Auction, Bid, Expr, Or, Xor, count_atoms, max_value


def money(amount: int, auction: Auction) -> str:
    units, minor = divmod(amount, 10 ** auction.minor_units)
    text = f"{units:,}"
    if auction.minor_units:
        text += f".{minor:0{auction.minor_units}d}"
    return f"{text} {auction.currency}"


def _bundle(atom: Atomic, auction: Auction) -> str:
    parts = []
    for item_id, qty in atom.bundle:
        item = auction.item(item_id)
        parts.append(f"{qty} {item.unit} {item.name} [{item_id}]")
    return ", ".join(parts)


def _verb(auction: Auction) -> str:
    return "supply" if auction.kind == "procurement" else "buy"


def _lines(expr: Expr, auction: Auction, label: str, indent: str) -> list[str]:
    head = f"{indent}{label} " if label else indent
    if isinstance(expr, Atomic):
        return [f"{head}{_verb(auction)} {_bundle(expr, auction)} for {money(expr.price, auction)} in total"]
    if isinstance(expr, Xor):
        out = [f"{head}at most ONE of the following {len(expr.bids)} options (XOR):"]
    else:
        out = [f"{head}ANY combination of the following {len(expr.bids)} options, each at its own price (OR):"]
    for i, child in enumerate(expr.bids, start=1):
        sub = f"{label}.{i}" if label else str(i)
        out += _lines(child, auction, sub, indent + "   ")
    return out


def explain(bid: Bid, auction: Auction, digest: str) -> str:
    role = "supplier" if auction.kind == "procurement" else "buyer"
    bound = "receive" if auction.kind == "procurement" else "pay"
    lines = [
        f"auction   {auction.id} · {auction.title} ({auction.kind}, {auction.currency})",
        f"bidder    {bid.bidder} ({role})",
        f"hash      {digest}",
        "",
        "You commit to:",
    ]
    lines += _lines(bid.expr, auction, "", "  ")
    lines += [
        "",
        f"atomic bids  {count_atoms(bid.expr)}",
        f"at most      you {bound} {money(max_value(bid.expr), auction)} in total if you win everything this bid allows",
        "",
        "To confirm, commit exactly this hash. Any change to the bid changes the hash.",
    ]
    return "\n".join(lines) + "\n"
