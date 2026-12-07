"""Sealed submission (commit-reveal) with a receipt log, and the order of submission it fixes.

1. Commit (bidder): `commit AUCTION BID OUT` writes OUT/commit.json and OUT/nonce.txt. The
   commitment is sha256 of the canonical {auction, bidder, hash of the bid, nonce}; the nonce is
   32 random bytes, so the commitment says nothing about the bid. The bidder sends only
   commit.json and keeps bid.json, confirm.txt and nonce.txt.
2. Receipt (auctioneer): `receive AUCTION LOG COMMIT RECEIPT` appends the commitment to the log, a
   hash chain: entry n holds {n, commitment, prev}, its hash covers all three, prev is the hash of
   entry n−1 (of the auction's genesis for n = 1). The receipt {auction, n, commitment, hash} goes
   back to the bidder. Moving, dropping or inserting an entry changes every later hash, so no
   receipt held by a bidder would match any more.
3. Deadline (auctioneer): `seal-log AUCTION LOG` closes the log; no commitment is received after.
4. Reveal: the bidder sends bid.json, confirm.txt and nonce.txt. `close AUCTION BIDS OUT LOG`
   accepts a bid only if its commitment is in the sealed log. The round file records the log's
   head and the order: bidders by the position of their commitment (D: earliest submission).
5. The log is published with the result (commitments only: no bidder names, no bids);
   `verify-receipt PUBLIC RECEIPT` lets a bidder check their position and the whole chain.

The order is the order in which the auctioneer received the commitments. The log makes it
tamper-evident afterwards, not trustworthy at the moment of receipt: an auctioneer could delay a
commitment before writing it. A bidder who wants proof of time sends the commitment also to a
time stamp of their own choice (not part of this program).
"""

from __future__ import annotations

import hashlib
import re
import secrets

from .canonical import bid_hash, canonical
from .model import Issue

HASH = re.compile(r"^sha256:[0-9a-f]{64}$")


def _sha(data: object) -> str:
    return "sha256:" + hashlib.sha256(canonical(data)).hexdigest()


def new_nonce() -> str:
    return secrets.token_hex(32)


def commitment(auction_id: str, bidder: str, bid_digest: str, nonce: str) -> str:
    return _sha({"auction": auction_id, "bidder": bidder, "hash": bid_digest, "nonce": nonce})


def commit_file(auction_id: str, bid_data: dict, nonce: str) -> dict:
    return {"auction": auction_id, "commitment": commitment(auction_id, bid_data["bidder"], bid_hash(bid_data), nonce)}


def genesis(auction_id: str) -> str:
    return _sha({"auction": auction_id, "log": "commitments"})


def entry_hash(n: int, commitment_: str, prev: str) -> str:
    return _sha({"n": n, "commitment": commitment_, "prev": prev})


def new_log(auction_id: str) -> dict:
    return {"auction": auction_id, "sealed": False, "entries": []}


def log_issues(log: object, auction_id: str, path: str) -> list[Issue]:
    """The log is well formed and its chain intact."""
    if not isinstance(log, dict) or set(log) != {"auction", "sealed", "entries"} \
            or not isinstance(log["entries"], list) or not isinstance(log["sealed"], bool):
        return [Issue("InvalidLog", path, "expected {auction, sealed, entries}")]
    if log["auction"] != auction_id:
        return [Issue("InvalidLog", path, f"log of auction {log['auction']!r}, not {auction_id!r}")]
    prev, seen = genesis(auction_id), set()
    for k, e in enumerate(log["entries"]):
        p = f"{path}:$.entries[{k}]"
        if not isinstance(e, dict) or set(e) != {"n", "commitment", "prev", "hash"}:
            return [Issue("InvalidLog", p, "expected {n, commitment, prev, hash}")]
        if e["n"] != k + 1 or e["prev"] != prev or not isinstance(e["commitment"], str) \
                or not HASH.match(e["commitment"]) or e["hash"] != entry_hash(e["n"], e["commitment"], prev):
            return [Issue("BrokenLog", p, "position, link or hash does not match the chain")]
        if e["commitment"] in seen:
            return [Issue("BrokenLog", p, "commitment received twice")]
        seen.add(e["commitment"])
        prev = e["hash"]
    return []


def head(log: dict) -> str:
    return log["entries"][-1]["hash"] if log["entries"] else genesis(log["auction"])


def receive(log: dict, commit: object, path: str) -> tuple[dict | None, list[Issue]]:
    """Append a commitment; (receipt, []) or (None, issues). Changes log in place."""
    if log["sealed"]:
        return None, [Issue("LogSealed", path, "the deadline has passed: the log is sealed")]
    if not isinstance(commit, dict) or set(commit) != {"auction", "commitment"} \
            or not isinstance(commit["commitment"], str) or not HASH.match(commit["commitment"]):
        return None, [Issue("InvalidCommit", path, "expected {auction, commitment: sha256:<hex>}")]
    if commit["auction"] != log["auction"]:
        return None, [Issue("InvalidCommit", path, f"commitment for auction {commit['auction']!r}")]
    if any(e["commitment"] == commit["commitment"] for e in log["entries"]):
        return None, [Issue("DuplicateCommit", path, "this commitment is already in the log")]
    n = len(log["entries"]) + 1
    e = {"n": n, "commitment": commit["commitment"], "prev": head(log)}
    e["hash"] = entry_hash(n, e["commitment"], e["prev"])
    log["entries"].append(e)
    return {"auction": log["auction"], "n": n, "commitment": e["commitment"], "hash": e["hash"]}, []


def position(log: dict, auction_id: str, bidder: str, bid_digest: str, nonce: str) -> int | None:
    """Position of this bid's commitment in the log, None if it is not there."""
    c = commitment(auction_id, bidder, bid_digest, nonce)
    return next((e["n"] for e in log["entries"] if e["commitment"] == c), None)


def verify_receipt(log: object, receipt: object, path: str) -> tuple[list[str], list[Issue]]:
    if not isinstance(receipt, dict) or set(receipt) != {"auction", "n", "commitment", "hash"}:
        return [], [Issue("InvalidReceipt", path, "expected {auction, n, commitment, hash}")]
    issues = log_issues(log, receipt["auction"], "log")
    if issues:
        return [], issues
    if not log["sealed"]:
        return [], [Issue("LogNotSealed", "log", "the log is not sealed yet")]
    n = receipt["n"]
    if not isinstance(n, int) or not 1 <= n <= len(log["entries"]):
        return [], [Issue("ReceiptMismatch", path, f"position {n!r} is not in the log")]
    e = log["entries"][n - 1]
    if e["commitment"] != receipt["commitment"] or e["hash"] != receipt["hash"]:
        return [], [Issue("ReceiptMismatch", path, f"entry {n} of the log is not the one on your receipt")]
    return [f"ok: your commitment is entry {n} of {len(log['entries'])}, chain intact, head {head(log)}"], []
