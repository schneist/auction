"""Command line: arguments are plain positional paths, no shell, no flags.

  validate AUCTION              check an auction announcement
  validate AUCTION BID          check a bid against it; prints the bid hash
  explain  AUCTION BID [OUT]    plain-language rendering of a valid bid

Exit codes: 0 valid, 1 invalid input (issues on stdout), 2 wrong usage.
"""

from __future__ import annotations

import sys
from pathlib import Path

from .canonical import bid_hash
from .explain import explain
from .model import Issue, load_json, parse_auction, parse_bid

USAGE = __doc__.split("\n\n")[1]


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


def main(argv: list[str], out=sys.stdout, err=sys.stderr) -> int:
    if len(argv) >= 2 and argv[0] == "validate" and len(argv) <= 3:
        auction, bid, digest, issues = _load(argv[1], argv[2] if len(argv) == 3 else None)
        if issues:
            return _fail(issues, out)
        print(f"ok {digest}" if bid is not None else f"ok auction {auction.id}", file=out)
        return 0
    if len(argv) in (3, 4) and argv[0] == "explain":
        auction, bid, digest, issues = _load(argv[1], argv[2])
        if issues:
            return _fail(issues, out)
        text = explain(bid, auction, digest)
        if len(argv) == 4:
            try:
                Path(argv[3]).write_text(text, encoding="utf-8")
            except OSError as e:
                return _fail([Issue("FileUnwritable", argv[3], str(e))], out)
            print(f"ok {digest} -> {argv[3]}", file=out)
        else:
            out.write(text)
        return 0
    print("usage:\n" + USAGE, file=err)
    return 2
