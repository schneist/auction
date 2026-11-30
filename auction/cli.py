"""Command line: arguments are plain positional paths, no shell, no flags.

  validate      AUCTION                 check an auction announcement
  validate      AUCTION BID             check a bid against it; prints the bid hash
  explain       AUCTION BID [OUT]       plain-language rendering of a valid bid
  check-draft   AUCTION DIR             a translation result in DIR is acceptable:
                                        either DIR/questions.md (and no bid.json)
                                        or a valid DIR/bid.json
  confirm       AUCTION BID OUT         write the confirmation (auction, bidder, hash)
  check-confirm AUCTION BID CONFIRM     the confirmation matches this valid bid

Exit codes: 0 valid, 1 invalid input (issues on stdout), 2 wrong usage.
"""

from __future__ import annotations

import sys
from pathlib import Path

from .canonical import bid_hash
from .explain import explain
from .model import ID_RE, Issue, load_json, parse_auction, parse_bid

USAGE = __doc__.split("\n\nExit")[0].split("\n\n", 1)[1]


def _read(path: str) -> tuple[object | None, list[Issue]]:
    try:
        text = Path(path).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as e:
        return None, [Issue("FileUnreadable", path, str(e))]
    data, issues = load_json(text)
    return data, [Issue(i.code, f"{path}:{i.path}", i.message) for i in issues]


def _fail(issues: list[Issue], out) -> int:
    for issue in issues:
        print(issue.render(), file=out)
    print(f"invalid ({len(issues)} issue{'s' if len(issues) != 1 else ''})", file=out)
    return 1


def _load(auction_path: str, bid_path: str | None):
    data, issues = _read(auction_path)
    if issues:
        return None, None, None, issues
    auction, issues = parse_auction(data)
    if issues:
        return None, None, None, [Issue(i.code, f"{auction_path}:{i.path}", i.message) for i in issues]
    if bid_path is None:
        return auction, None, None, []
    data, issues = _read(bid_path)
    if issues:
        return auction, None, None, issues
    bid, issues = parse_bid(data, auction)
    if issues:
        return auction, None, None, [Issue(i.code, f"{bid_path}:{i.path}", i.message) for i in issues]
    return auction, bid, bid_hash(data), []


def _write(path: str, text: str, out) -> int | None:
    try:
        Path(path).write_text(text, encoding="utf-8")
    except OSError as e:
        return _fail([Issue("FileUnwritable", path, str(e))], out)
    return None


def confirmation(auction_id: str, bidder: str, digest: str) -> str:
    return f"auction {auction_id}\nbidder {bidder}\nhash {digest}\n"


def parse_confirmation(text: str, path: str) -> tuple[dict | None, list[Issue]]:
    lines = text.splitlines()
    keys = ("auction", "bidder", "hash")
    if len(lines) != 3 or [ln.split(" ", 1)[0] for ln in lines] != list(keys) or any(" " not in ln for ln in lines):
        return None, [Issue("InvalidConfirmation", path, "expected exactly three lines: auction <id>, bidder <id>, hash sha256:<hex>")]
    return {k: ln.split(" ", 1)[1] for k, ln in zip(keys, lines)}, []


def _check_draft(auction_path: str, folder: str, out) -> int:
    auction, _, _, issues = _load(auction_path, None)
    if issues:
        return _fail(issues, out)
    d = Path(folder)
    questions, bid = d / "questions.md", d / "bid.json"
    if questions.exists():
        if bid.exists():
            return _fail([Issue("AmbiguousDraft", folder, "both questions.md and bid.json exist; write only one of them")], out)
        if not questions.read_text(encoding="utf-8").strip():
            return _fail([Issue("EmptyQuestions", str(questions), "questions.md is empty")], out)
        print(f"ok questions {questions}", file=out)
        return 0
    if not bid.exists():
        return _fail([Issue("NoDraft", folder, "neither bid.json nor questions.md was written")], out)
    _, _, digest, issues = _load(auction_path, str(bid))
    if issues:
        return _fail(issues, out)
    print(f"ok bid {digest}", file=out)
    return 0


def main(argv: list[str], out=sys.stdout, err=sys.stderr) -> int:
    cmd, args = (argv[0], argv[1:]) if argv else ("", [])
    if cmd == "validate" and len(args) in (1, 2):
        auction, bid, digest, issues = _load(args[0], args[1] if len(args) == 2 else None)
        if issues:
            return _fail(issues, out)
        print(f"ok {digest}" if bid is not None else f"ok auction {auction.id}", file=out)
        return 0
    if cmd == "explain" and len(args) in (2, 3):
        auction, bid, digest, issues = _load(args[0], args[1])
        if issues:
            return _fail(issues, out)
        text = explain(bid, auction, digest)
        if len(args) == 3:
            failed = _write(args[2], text, out)
            if failed is not None:
                return failed
            print(f"ok {digest} -> {args[2]}", file=out)
        else:
            out.write(text)
        return 0
    if cmd == "check-draft" and len(args) == 2:
        return _check_draft(args[0], args[1], out)
    if cmd == "confirm" and len(args) == 3:
        auction, bid, digest, issues = _load(args[0], args[1])
        if issues:
            return _fail(issues, out)
        failed = _write(args[2], confirmation(auction.id, bid.bidder, digest), out)
        if failed is not None:
            return failed
        print(f"ok confirmed {digest} -> {args[2]}", file=out)
        return 0
    if cmd == "check-confirm" and len(args) == 3:
        auction, bid, digest, issues = _load(args[0], args[1])
        if issues:
            return _fail(issues, out)
        try:
            text = Path(args[2]).read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as e:
            return _fail([Issue("FileUnreadable", args[2], str(e))], out)
        conf, issues = parse_confirmation(text, args[2])
        if issues:
            return _fail(issues, out)
        expected = {"auction": auction.id, "bidder": bid.bidder, "hash": digest}
        wrong = [Issue("ConfirmationMismatch", f"{args[2]}:{k}", f"confirmed {conf[k]!r}, the bid has {expected[k]!r}")
                 for k in ("auction", "bidder", "hash") if conf[k] != expected[k]]
        if wrong:
            return _fail(wrong, out)
        print(f"ok sealed {digest}", file=out)
        return 0
    print("usage:\n" + USAGE, file=err)
    return 2


__all__ = ["main", "confirmation", "parse_confirmation", "ID_RE"]
