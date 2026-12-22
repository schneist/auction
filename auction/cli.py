"""Command line: arguments are plain positional paths, no shell, no flags.

  validate      AUCTION                 check an auction announcement
  validate      AUCTION BID             check a bid against it; prints the bid hash
  explain       AUCTION BID [OUT]       plain-language rendering of a valid bid
  check-draft   AUCTION DIR             a translation result in DIR is acceptable:
                                        either DIR/questions.md (and no bid.json)
                                        or a valid DIR/bid.json
  confirm       AUCTION BID OUT         write the confirmation (auction, bidder, hash)
  check-confirm AUCTION BID CONFIRM     the confirmation matches this valid bid
  commit        AUCTION BID DIR         sealed submission: write DIR/commit.json (send it) and
                                        DIR/nonce.txt (keep it until the reveal)
  receive       AUCTION LOG COMMIT RECEIPT  append a commitment to the receipt log (created if
                                        missing), write the receipt for the bidder
  seal-log      AUCTION LOG             the deadline: no commitment is received after
  verify-receipt PUBLIC RECEIPT         as a supplier: your commitment's position in the published log
  close         AUCTION BIDS OUT [LOG]  collect confirmed bids from BIDS/<bidder>/ into OUT; with the
                                        sealed LOG only bids whose commitment (nonce.txt) is in it,
                                        and the order of submission for ties
  solve         AUCTION ROUND OUT [MEASURED]  winner determination (HiGHS) into OUT; with MEASURED the
                                        requirements count the worse of claim and measurement
  check-award   AUCTION ROUND AWARD     the award is feasible and adds up (independent of the solver)
  report        AUCTION ROUND AWARD [OUT]  the result in plain language
  publish       AUCTION ROUND AWARD OUT [LOG]  what of the round may be public (public.json); the
                                        sealed LOG of a sealed round is published with it
  scenario      AUCTION ROUND SCENARIO OUT what-if award under side constraints (thesis §4.2)
  ask-price     AUCTION ROUND BIDDER WANT  price feedback: the lump-sum discount BIDDER would have needed
                                        to win the quantities in WANT ({"item": quantity}, §4.2.1)
  verify-own    AUCTION PUBLIC BID      as a supplier: your bid was considered, and if it won,
                                        the published payment is what it asks
  validate-order AUCTION ORDER          check the order of a buyer against the workflows of the auction; prints its hash
  explain-order  AUCTION ORDER [OUT]    plain-language rendering of a valid order
  confirm-order  AUCTION ORDER OUT      write the confirmation (auction, buyer, hash)
  check-confirm-order AUCTION ORDER CONFIRM  the confirmation matches this valid order
  derive-order   AUCTION CONTRACTS OUT  work the order out from the contracts of a buyer (sums, no model); OUT is
                                        <buyer>/order.json, the folder close-orders reads
  check-answer   AUCTION CONTRACTS ANSWER  the figures an agent states for these contracts have the right form
  state-order    AUCTION CONTRACTS ANSWER OUT  the order with these figures into OUT, <buyer>/order.json
  close-orders   AUCTION ORDERS OUT     collect confirmed orders from ORDERS/<buyer>/ into OUT
  clear          AUCTION ROUND ORDERSROUND OUT    clear the exchange: which orders are done, which supplier does which stage
  check-clearing AUCTION ROUND ORDERSROUND AWARD  the clearing is feasible and adds up (independent of the solver)
  settle         AUCTION ROUND ORDERSROUND AWARD OUT [RULE]  RULE pivot (default), pay-as-bid or pivot-covered; what each buyer pays for a clearing (its cost to the others) and what is left to the exchange
  check-settlement AUCTION ROUND ORDERSROUND AWARD SETTLEMENT  the settlement follows from the clearing and adds up

Exit codes: 0 valid, 1 invalid input (issues on stdout), 2 wrong usage.
"""

from __future__ import annotations

import sys
from pathlib import Path

from .canonical import bid_hash
from .explain import explain
from .model import ID_RE, Issue, load_json, parse_auction, parse_bid
from . import winner
from .canonical import canonical
from .explain import money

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


def _load_order(auction_path: str, order_path: str):
    from .order import parse_order
    auction, _, _, issues = _load(auction_path, None)
    if issues:
        return None, None, None, issues
    data, issues = _read(order_path)
    if issues:
        return auction, None, None, issues
    order, issues = parse_order(data, auction)
    if issues:
        return auction, None, None, [Issue(i.code, f"{order_path}:{i.path}", i.message) for i in issues]
    return auction, order, bid_hash(data), []


def order_confirmation(auction_id: str, buyer: str, digest: str) -> str:
    return f"auction {auction_id}\nbuyer {buyer}\nhash {digest}\n"


def _order_command(cmd: str, args: list[str], out) -> int:
    auction, order, digest, issues = _load_order(args[0], args[1])
    if issues:
        return _fail(issues, out)
    if cmd == "validate-order":
        print(f"ok {digest}", file=out)
        return 0
    if cmd == "explain-order":
        from .order import explain_order
        text = explain_order(order, auction, digest)
        if len(args) == 3:
            failed = _write(args[2], text, out)
            if failed is not None:
                return failed
            print(f"ok {digest} -> {args[2]}", file=out)
        else:
            out.write(text)
        return 0
    expected = order_confirmation(auction.id, order.buyer, digest)
    if cmd == "confirm-order":
        failed = _write(args[2], expected, out)
        if failed is not None:
            return failed
        print(f"ok confirmed {digest} -> {args[2]}", file=out)
        return 0
    try:
        text = Path(args[2]).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as e:
        return _fail([Issue("FileUnreadable", args[2], str(e))], out)
    if text != expected:
        return _fail([Issue("ConfirmationMismatch", args[2], "the confirmation is not that of this order (auction, buyer and hash, three lines)")], out)
    print(f"ok sealed {digest}", file=out)
    return 0


def _contracts_command(cmd: str, args: list[str], out) -> int:
    """derive-order, check-answer and state-order: the order from the contracts, with the sums or with stated figures."""
    from .contracts import derive_order, state_order
    auction, _, _, issues = _load(args[0], None)
    if issues:
        return _fail(issues, out)
    data, issues = _read(args[1])
    if issues:
        return _fail(issues, out)
    order, issues = derive_order(data, auction)
    if issues:
        return _fail([Issue(i.code, f"{args[1]}:{i.path}", i.message) for i in issues], out)
    if cmd != "derive-order":
        answer, issues = _read(args[2])
        if issues:
            return _fail(issues, out)
        order, issues = state_order(data, answer, auction)
        if issues:
            return _fail([Issue(i.code, f"{args[2]}:{i.path}", i.message) for i in issues], out)
        if cmd == "check-answer":
            print(f"ok answer for {len(data['orders'])} orders", file=out)
            return 0
    target = Path(args[-1])
    if target.name != "order.json" or target.parent.name != order["buyer"]:  # close-orders would reject it later
        return _fail([Issue("WrongFolder", args[-1], f"the order of {order['buyer']!r} belongs into {order['buyer']}/order.json")], out)
    failed = _write(args[-1], _json(order), out)
    if failed is not None:
        return failed
    print(f"ok {'derived' if cmd == 'derive-order' else 'stated'} {len(order['orders'])} orders {bid_hash(order)} -> {args[-1]}", file=out)
    return 0


def _exchange_command(cmd: str, args: list[str], out) -> int:
    from . import exchange
    auction, _, _, issues = _load(args[0], None)
    if issues:
        return _fail(issues, out)
    if cmd == "close-orders":
        data, issues = exchange.close_orders(auction, args[1])
        if issues:
            return _fail(issues, out)
        failed = _write(args[2], _json(data), out)
        if failed is not None:
            return failed
        for r in data["rejected"]:
            print(f"rejected {r['folder']}: {r['reason']}", file=out)
        print(f"ok closed {len(data['orders'])} buyers, {len(data['rejected'])} rejected, orders {exchange.orders_hash(data)} -> {args[2]}", file=out)
        return 0
    data, issues = _read(args[1])
    if issues:
        return _fail(issues, out)
    bids, issues = winner.load_bids(data, auction, args[1])
    if issues:
        return _fail(issues, out)
    odata, issues = _read(args[2])
    if issues:
        return _fail(issues, out)
    orders, issues = exchange.load_orders(odata, auction, args[2])
    if issues:
        return _fail(issues, out)
    rh, oh = winner.round_hash(data), exchange.orders_hash(odata)
    if cmd == "clear":
        award = exchange.clear(auction, bids, orders, rh, oh)
        issues = exchange.check_clearing(auction, bids, orders, rh, oh, award, args[3])
        if issues:  # never write a clearing that does not pass the independent check
            return _fail(issues, out)
        failed = _write(args[3], _json(award), out)
        if failed is not None:
            return failed
        done = sum(1 for r in award["orders"] if r["accepted"])
        print(f"ok cleared {done} of {len(award['orders'])} orders, surplus {money(award['surplus'], auction)} -> {args[3]}", file=out)
        return 0
    award, issues = _read(args[3])
    if issues:
        return _fail(issues, out)
    issues = exchange.check_clearing(auction, bids, orders, rh, oh, award, args[3])
    if issues:
        return _fail(issues, out)
    if cmd == "check-clearing":
        print(f"ok clearing, surplus {money(award['surplus'], auction)}", file=out)
        return 0
    from . import settle
    if cmd == "settle":
        result = settle.settle(auction, bids, orders, award, args[5] if len(args) == 6 else settle.RULE)
    else:
        result, issues = _read(args[4])
        if issues:
            return _fail(issues, out)
    issues = settle.check_settlement(auction, orders, award, result, args[4])
    if issues:
        return _fail(issues, out)
    if cmd == "settle":
        failed = _write(args[4], _json(result), out)
        if failed is not None:
            return failed
    print(f"ok settlement, buyers pay {money(result['buyersPay'], auction)}, suppliers get {money(result['suppliers'], auction)}, "
          f"left to the exchange {money(result['balance'], auction)}" + (f" -> {args[4]}" if cmd == "settle" else ""), file=out)
    return 0


def _write(path: str, text: str, out) -> int | None:
    try:
        Path(path).parent.mkdir(parents=True, exist_ok=True)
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
    if (cmd, len(args)) in (("validate-order", 2), ("explain-order", 2), ("explain-order", 3), ("confirm-order", 3), ("check-confirm-order", 3)):
        return _order_command(cmd, args, out)
    if (cmd, len(args)) in (("derive-order", 3), ("check-answer", 3), ("state-order", 4)):
        return _contracts_command(cmd, args, out)
    if (cmd, len(args)) in (("close-orders", 3), ("clear", 4), ("check-clearing", 4), ("settle", 5), ("check-settlement", 5)) or (
            cmd == "settle" and len(args) == 6 and args[5] in ("pivot", "pay-as-bid", "pivot-covered")):
        return _exchange_command(cmd, args, out)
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
    if cmd == "commit" and len(args) == 3:
        from . import sealed
        auction, bid, digest, issues = _load(args[0], args[1])
        if issues:
            return _fail(issues, out)
        d = Path(args[2])
        if (d / "nonce.txt").exists():
            return _fail([Issue("NonceExists", str(d / "nonce.txt"), "a nonce is already there; it is never overwritten")], out)
        bid_data, _ = _read(args[1])
        nonce = sealed.new_nonce()
        d.mkdir(parents=True, exist_ok=True)
        for name, text in (("nonce.txt", nonce + "\n"), ("commit.json", _json(sealed.commit_file(auction.id, bid_data, nonce)))):
            failed = _write(str(d / name), text, out)
            if failed is not None:
                return failed
        print(f"ok committed {digest} -> {d / 'commit.json'} (send it); keep {d / 'nonce.txt'} until the reveal", file=out)
        return 0
    if cmd in ("receive", "seal-log") and len(args) == (4 if cmd == "receive" else 2):
        from . import sealed
        auction, _, _, issues = _load(args[0], None)
        if issues:
            return _fail(issues, out)
        if cmd == "receive" and not Path(args[1]).exists():
            log = sealed.new_log(auction.id)
        else:
            log, issues = _read(args[1])
            if issues:
                return _fail(issues, out)
            issues = sealed.log_issues(log, auction.id, args[1])
            if issues:
                return _fail(issues, out)
        if cmd == "seal-log":
            if log["sealed"]:
                return _fail([Issue("LogSealed", args[1], "the log is already sealed")], out)
            log["sealed"] = True
            failed = _write(args[1], _json(log), out)
            if failed is not None:
                return failed
            print(f"ok sealed {len(log['entries'])} commitments, head {sealed.head(log)}", file=out)
            return 0
        commit, issues = _read(args[2])
        if issues:
            return _fail(issues, out)
        receipt, issues = sealed.receive(log, commit, args[2])
        if issues:
            return _fail(issues, out)
        for path, data in ((args[1], log), (args[3], receipt)):
            failed = _write(path, _json(data), out)
            if failed is not None:
                return failed
        print(f"ok received entry {receipt['n']} {receipt['hash']} -> {args[3]}", file=out)
        return 0
    if cmd == "verify-receipt" and len(args) == 2:
        from . import sealed
        doc, issues = _read(args[0])
        if not issues:
            receipt, issues = _read(args[1])
        if issues:
            return _fail(issues, out)
        log = doc.get("commitments", doc) if isinstance(doc, dict) else doc
        lines, issues = sealed.verify_receipt(log, receipt, args[1])
        if issues:
            return _fail(issues, out)
        for line in lines:
            print(line, file=out)
        return 0
    if cmd == "close" and len(args) in (3, 4):
        auction, _, _, issues = _load(args[0], None)
        if issues:
            return _fail(issues, out)
        log = None
        if len(args) == 4:
            log, issues = _read(args[3])
            if issues:
                return _fail(issues, out)
        data, issues = winner.close(auction, args[1], log, args[3] if len(args) == 4 else "log.json")
        if issues:
            return _fail(issues, out)
        failed = _write(args[2], _json(data), out)
        if failed is not None:
            return failed
        for r in data["rejected"]:
            print(f"rejected {r['folder']}: {r['reason']}", file=out)
        print(f"ok closed {len(data['bids'])} bids, {len(data['rejected'])} rejected, round {winner.round_hash(data)} -> {args[2]}", file=out)
        return 0
    if cmd in ("solve", "check-award", "report") and len(args) in ((3,) if cmd == "check-award" else (3, 4)):
        auction, _, _, issues = _load(args[0], None)
        if issues:
            return _fail(issues, out)
        data, issues = _read(args[1])
        if issues:
            return _fail(issues, out)
        bids, issues = winner.load_bids(data, auction, args[1])
        if issues:
            return _fail(issues, out)
        rh = winner.round_hash(data)
        if cmd == "solve":
            measured = None
            if len(args) == 4:
                from .admit import parse_measured
                measured, issues = _read(args[3])
                if not issues:
                    issues = [Issue(i.code, f"{args[3]}:{i.path}", i.message) for i in parse_measured(measured, auction, {e.bidder: b for e, b in bids})]
                if issues:
                    return _fail(issues, out)
            award = winner.award(auction, bids, rh, measured=measured, order=winner.round_order(data))
            issues = winner.check_award(auction, bids, rh, award, args[2])
            if issues:  # never write an award that does not pass the independent check
                return _fail(issues, out)
            failed = _write(args[2], _json(award), out)
            if failed is not None:
                return failed
            print(f"ok {award['status']} total {money(award['total'], auction)}, {len(award['winners'])} winners -> {args[2]}"
                  + (f"; not proven optimal within the time budget: {gap_text(award, auction)}" if "bound" in award else ""), file=out)
            return 0
        award, issues = _read(args[2])
        if issues:
            return _fail(issues, out)
        issues = winner.check_award(auction, bids, rh, award, args[2])
        if issues:
            return _fail(issues, out)
        if cmd == "check-award":
            print(f"ok award {award['status']} total {money(award['total'], auction)}", file=out)
            return 0
        text = report(auction, award, rh, bids)
        if len(args) == 4:
            failed = _write(args[3], text, out)
            if failed is not None:
                return failed
            print(f"ok report -> {args[3]}", file=out)
        else:
            out.write(text)
        return 0
    if cmd == "publish" and len(args) in (4, 5):
        from . import public
        datas = []
        for path in args[:3] + args[4:]:
            data, issues = _read(path)
            if issues:
                return _fail(issues, out)
            datas.append(data)
        auction, issues = parse_auction(datas[0])
        if issues:
            return _fail(issues, out)
        doc, issues = public.publish(auction, datas[0], datas[1], datas[2], datas[3] if len(datas) == 4 else None)
        if issues:
            return _fail(issues, out)
        failed = _write(args[3], _json(doc), out)
        if failed is not None:
            return failed
        print(f"ok published {len(doc['considered'])} bids, {len(doc['award']['winners'])} winners -> {args[3]}", file=out)
        return 0
    if cmd == "verify-own" and len(args) == 3:
        from . import public
        datas = []
        for path in args:
            data, issues = _read(path)
            if issues:
                return _fail(issues, out)
            datas.append(data)
        lines, issues = public.verify_own(datas[0], datas[1], datas[2])
        if issues:
            return _fail(issues, out)
        for line in lines:
            print(line, file=out)
        return 0
    if cmd in ("scenario", "ask-price") and len(args) == 4:
        auction, _, _, issues = _load(args[0], None)
        if issues:
            return _fail(issues, out)
        data, issues = _read(args[1])
        if issues:
            return _fail(issues, out)
        bids, issues = winner.load_bids(data, auction, args[1])
        if issues:
            return _fail(issues, out)
        rh = winner.round_hash(data)
        if cmd == "scenario":
            sc, issues = _read(args[2])
            if issues:
                return _fail(issues, out)
            from .scenario import parse_scenario
            _, issues = parse_scenario(sc, {e.bidder: b for e, b in bids})
            if issues:
                return _fail([Issue(i.code, f"{args[2]}:{i.path}", i.message) for i in issues], out)
            award = winner.solve(auction, bids, rh, scenario_data=sc)
            issues = winner.check_award(auction, bids, rh, award, args[3])
            if issues:
                return _fail(issues, out)
            failed = _write(args[3], _json(award), out)
            if failed is not None:
                return failed
            print(f"ok {award['status']} total {money(award['total'], auction)}, {len(award['winners'])} winners -> {args[3]}", file=out)
            return 0
        want, issues = _read(args[3])
        if issues:
            return _fail(issues, out)
        bidder = args[2]
        by = {e.bidder: b for e, b in bids}
        if bidder not in by:
            return _fail([Issue("UnknownBidder", args[2], f"{bidder!r} has no bid in this round")], out)
        bad = [i for i, q in (want.items() if isinstance(want, dict) else [])
               if by[bidder].offer(i) is None or not isinstance(q, int) or isinstance(q, bool) or not 0 <= q <= by[bidder].offer(i).max]
        if not isinstance(want, dict) or bad:
            return _fail([Issue("InvalidValue", args[3], f"expected {{item: quantity}} within {bidder}'s offer; wrong: {bad}")], out)
        r = winner.ask_price(auction, bids, rh, bidder, want)
        if r["status"] != "optimal":
            print(f"no award possible with {bidder} winning exactly {r['want']} ({r['status']})", file=out)
            return 0
        print(f"ok {bidder} winning {r['want']}: total {money(r['totalWithWant'], auction)} instead of "
              f"{money(r['baseTotal'], auction)}; needed lump-sum discount {money(r['ask'], auction)}", file=out)
        return 0
    print("usage:\n" + USAGE, file=err)
    return 2


def _json(data: object) -> str:
    import json
    return json.dumps(data, indent=2, ensure_ascii=False, sort_keys=True) + "\n"


def gap_text(award: dict, auction) -> str:
    """For an award with a bound: how far above the optimum it can be at most."""
    t, b = award["total"], award["bound"]
    return f"at most {100 * (t - b) / t:.2f} % above the optimum, which is at least {money(b, auction)}"


def report(auction, award: dict, rh: str, bids: list | None = None) -> str:
    lines = [
        f"auction   {auction.id} · {auction.title} ({auction.kind}, {auction.currency})",
        f"round     {rh}",
        f"solver    {award['solver']['name']} {award['solver']['version']}, threads {award['solver']['threads']}, seed {award['solver']['seed']}",
        f"status    {award['status']}",
        "",
    ]
    if award["status"] == "infeasible":
        lines += ["The submitted bids cannot cover the demand" + (" within the requirements" if auction.requirements else "") + ". Nobody wins this round."]
        return "\n".join(lines) + "\n"
    for w in award["winners"]:
        lines.append(f"{w['bidder']} receives {money(w['payment'], auction)} (bid {w['hash'][:15]}…)")
        for i, q in sorted(w["quantities"].items()):
            lines.append(f"   {q} {auction.item(i).unit} {auction.item(i).name} [{i}]")
        lines.append(f"   rules applied: {', '.join(w['rules']) if w['rules'] else 'none'}")
    lines += ["", f"total     {money(award['total'], auction)} (pay-as-bid)"]
    if "bound" in award:
        lines.append(f"          the best award found within the time budget, not proven optimal: {gap_text(award, auction)}")
    lines.append("")
    for item in auction.items:
        got = sum(w["quantities"].get(item.id, 0) for w in award["winners"])
        lines.append(f"{item.id:<10}{got} of {item.quantity} {item.unit} needed")
    missed = award.get("missed", [])
    for r in auction.requirements:
        limit = f"at most {r.bound}" if r.combine == "sum" else f"at least {r.bound} of 1000000"
        state = f"missed, counted at {money(r.miss_cost, auction)}" if r.id in missed else "met"
        if r.id in award.get("over", {}):
            k = award["over"][r.id]
            state = f"exceeded by {k} x {r.over[0]} (started), counted at {money(k * r.over[1], auction)}"
        until = f", counted until accepted by {r.repeat}" if r.repeat is not None else ""
        lines.append(f"requirement {r.id}: {r.attribute} ({r.combine} over {', '.join(r.items)}{until}) {limit}, {state}")
    if "measured" in award and bids is not None:
        from .admit import differences
        for bidder, item, name, claimed, meas, adm in differences(auction, bids, award["measured"]):
            lines.append(f"measured  {bidder} [{item}] {name}: stated {claimed}, measured {meas}, counted {adm}")
    if missed or award.get("over"):
        cost = winner.miss_cost(auction, missed) + winner.over_cost(auction, award.get("over", {}))
        what = "missed requirements count" if not award.get("over") else "missed and exceeded requirements count"
        lines += ["", f"{what} {money(cost, auction)} for the buyer; with the payments {money(award['total'] + cost, auction)}"]
    return "\n".join(lines) + "\n"


__all__ = ["main", "confirmation", "parse_confirmation", "ID_RE"]
