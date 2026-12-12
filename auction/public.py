"""What of a round may be published, and how a supplier checks it against their own bid.

round.json holds every bid in full; until sealed submission settles what bids may become public,
it stays with the auctioneer. public.json carries only:
  the announcement (and its hash), the round hash, the hash of every bid that was considered,
  the award (winners with quantities, the ids of the rules applied, payments, bid hash), the
  solver, and that the independent check passed when it was published.
Winners are named; a bid that did not win appears only as its hash. No prices, rules or
quantities of a losing bid, and no rule text of a winning one.

Anyone can check that totals add up and demand is covered. A supplier can check with their own
bid.json that it was considered, and if it won, that the payment is what their bid asks for the
awarded quantities with the rules applied (verify_own).
"""

from __future__ import annotations

import copy

from .canonical import bid_hash
from .less import consistency_issues, payment
from .model import Auction, Issue, parse_auction, parse_bid
from . import winner

FORMAT = 1


def publish(auction: Auction, announcement: dict, round_data: dict, award: dict,
            log: dict | None = None) -> tuple[dict | None, list[Issue]]:
    """log: the sealed receipt log of a sealed round (auction/sealed.py), required for one, published
    as "commitments" (hashes only) so that every bidder can check their receipt."""
    if isinstance(award, dict) and "scenario" in award:
        return None, [Issue("ScenarioAward", "award.json", "this is a what-if award of a scenario; only the round's award is published")]
    bids, issues = winner.load_bids(round_data, auction, "round.json")
    if issues:
        return None, issues
    rh = winner.round_hash(round_data)
    issues = winner.check_award(auction, bids, rh, award, "award.json")
    if issues:
        return None, issues  # never publish an award that does not pass the check
    if ("log" in round_data) != (log is not None):
        return None, [Issue("LogMismatch", "log.json", "a sealed round is published with its log, and only it")]
    if log is not None:
        from . import sealed
        issues = sealed.log_issues(log, auction.id, "log.json")
        if issues:
            return None, issues
        if not log["sealed"] or sealed.head(log) != round_data["log"]:
            return None, [Issue("LogMismatch", "log.json", "not the sealed log the round was closed with")]
    winners = {w["bidder"] for w in award["winners"]}
    considered = sorted(({"hash": e.hash, "bidder": e.bidder if e.bidder in winners else None} for e, _ in bids),
                        key=lambda c: c["hash"])
    doc = {
        "format": FORMAT,
        "announcement": copy.deepcopy(announcement),
        "announcementHash": bid_hash(announcement),
        "round": rh,
        "considered": considered,
        "rejected": len(round_data.get("rejected", [])),
        "award": {"status": award["status"], "total": award["total"], "solver": award["solver"],
                  "winners": [{k: w[k] for k in ("bidder", "hash", "quantities", "rules", "payment")}
                              for w in award["winners"]]},
        "checked": True,
    }
    if log is not None:
        doc["commitments"] = log
    if "bound" in award:  # not proven optimal within the time budget: the proven lower bound of the optimum
        doc["award"]["bound"] = award["bound"]
    if "ties" in award:  # the order names every bidder; publish only the places of the winners in it
        order = award["ties"]["order"]
        doc["award"]["ties"] = {"rule": award["ties"]["rule"], "of": len(order),
                                "places": {b: k + 1 for k, b in enumerate(order) if b in winners}}
    return copy.deepcopy(doc), []  # nothing in the result shares state with the inputs


def verify_own(auction_data: dict, public: dict, bid_data: dict) -> tuple[list[str], list[Issue]]:
    """Lines to show the supplier, or issues. Checks only what this supplier can know."""
    issues: list[Issue] = []
    if not isinstance(public, dict) or public.get("format") != FORMAT:
        return [], [Issue("InvalidPublic", "public.json", f"expected format {FORMAT}")]
    if bid_hash(auction_data) != public.get("announcementHash") or bid_hash(public.get("announcement")) != public.get("announcementHash"):
        issues.append(Issue("AnnouncementMismatch", "public.json", "the published announcement is not the one you bid on"))
    auction, a_issues = parse_auction(auction_data)
    if a_issues:
        return [], issues + a_issues
    bid, b_issues = parse_bid(bid_data, auction)
    if b_issues:
        return [], issues + b_issues
    digest = bid_hash(bid_data)
    considered = {c.get("hash"): c.get("bidder") for c in public.get("considered", [])}
    if digest not in considered:
        return [], issues + [Issue("NotConsidered", "public.json", f"your bid {digest} is not among the bids of this round")]
    award = public.get("award", {})
    mine = [w for w in award.get("winners", []) if w.get("hash") == digest]
    if considered[digest] not in (None, bid.bidder):
        issues.append(Issue("WrongBidder", "public.json", f"your bid is listed for {considered[digest]!r}"))
    if not mine:
        if considered[digest] is not None:
            issues.append(Issue("InvalidPublic", "public.json", "your bid is named as a winner but has no award"))
        return ([f"ok: your bid {digest} was considered and did not win"] if not issues else []), issues
    w = mine[0]
    if w.get("bidder") != bid.bidder:
        issues.append(Issue("WrongBidder", "public.json", f"your award is listed for {w.get('bidder')!r}"))
    x = w.get("quantities", {})
    fired = set(w.get("rules", []))
    for problem in consistency_issues(bid, x, fired):
        issues.append(Issue("RuleViolated", "public.json", problem))
    expected = payment(bid, x, fired)
    if w.get("payment") != expected:
        issues.append(Issue("WrongPayment", "public.json", f"published payment {w.get('payment')}, your bid asks {expected}"))
    if issues:
        return [], issues
    what = ", ".join(f"{q} {i}" for i, q in sorted(x.items()))
    return [f"ok: your bid {digest} was considered and wins {what}",
            f"ok: the payment {expected} is what your bid asks for these quantities with rules {sorted(fired) or 'none'}"], []
