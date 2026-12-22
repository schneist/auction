#!/usr/bin/env python3
"""One bid, asked and submitted: a model in Bedrock is asked directly, ase submits its answer (ase/order-answer.flow.json).

    ASE_KOSTEN=<USD> ASE=<path>/bin/ase <ase>/tools/lauf.sh <name> <dir> env [AWSCLI_DIR=...] \\
        python3 agents/bieten.py MODEL AUCTION BUYER OUT [WORKSPACE]

MODEL: a file of configs/bedrock without .json. WORKSPACE (default: this repository) holds auctions/AUCTION with
auction.json, contracts/BUYER.json and the question, answers/BUYER/question.txt; OUT, new and outside of it, takes the
model's answers and the record of ase. In this order:

1. Before anything is paid: no order there yet, announcement and contracts valid, and the most two calls can cost (a token a
   byte of the question, the configured output limit) not above ASE_KOSTEN.
2. The question, one Converse call. If check-answer finds fault with the form, the model is asked once more, with its answer
   and what the check said; the check names no figure of the contracts. Whether the figures fit the contracts is not checked.
3. An answer of the right form goes into answers/BUYER/answer.json, and the flow builds, confirms and submits the order.

If answer.json is already there, step 2 is left out: it was paid for, and a flow that broke off is taken up again.
Exit 0 submitted, 3 no order (one is there already, wrong form twice, or the flow stopped), 1 the call failed, 2 usage.
"""
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "agents")]
import bedrock_melden  # noqa: E402
import gebotsflow  # noqa: E402

TRIES = 2
NAME = re.compile(r"[a-z0-9][a-z0-9-]{0,39}")  # as in the parameters of the flow


def most(cfg, question):
    """USD that TRIES calls can cost at most. The second question holds the first, the answer to it and the issues."""
    size, limit = len(question.encode()), cfg["maxTokens"]
    tokens_in = sum(size + i * (limit + 4000) for i in range(TRIES))
    return (tokens_in * cfg["preisIn"] + TRIES * limit * cfg["preisOut"]) / 1e6


def command(*args):
    r = subprocess.run([sys.executable, str(ROOT / "bin/auction.py"), *map(str, args)], capture_output=True, text=True)
    return r.returncode, r.stdout.strip()


def again(question, answer, issues):
    return (f"{question.rstrip()}\n\nYou have answered this question before:\n\n{answer.strip()[:4000]}\n\n"
            f"A program could not take that answer over. It checks only the form, not whether your figures are good:\n\n{issues[:2000]}\n\n"
            "Answer the question again, with one JSON object of exactly the shape asked for and nothing else.\n")


def ask(client, cfg, question, check, out):
    """Up to TRIES calls: (the answer of the right form or None, USD, calls, whether a call failed)."""
    text, usd = question, 0.0
    for n in range(1, TRIES + 1):
        folder = out / f"call-{n}"
        folder.mkdir(parents=True)
        (folder / "question.txt").write_text(text)
        ok = bedrock_melden.ein_aufruf(client, cfg, folder / "question.txt", folder)
        kept = json.loads((folder / ("result.json" if ok else "fehler.json")).read_text())
        usd += kept.get("total_cost_usd", 0.0)
        if not ok:
            print(f"call {n}: no answer, see {folder / 'fehler.json'}", file=sys.stderr)
            return None, usd, n, True
        reply = kept["result"]
        answer = folder / "answer.json"
        answer.write_text(reply[reply.find("{"):reply.rfind("}") + 1] or reply)
        code, issues = check(answer)
        if code == 0:
            return answer.read_text(), usd, n, False
        issues = issues.replace(str(answer), "answer")
        print(f"call {n}: wrong form: {issues.splitlines()[0] if issues else code}")
        text = again(question, reply, issues)
    return None, usd, TRIES, False


def main(argv, submit=gebotsflow.flow):
    if len(argv) not in (4, 5) or not NAME.fullmatch(argv[1]) or not NAME.fullmatch(argv[2]):
        print(__doc__, file=sys.stderr)
        return 2
    model, rnd, buyer, out = argv[0], argv[1], argv[2], Path(argv[3]).resolve()
    ws = Path(argv[4]).resolve() if len(argv) == 5 else ROOT
    config, base = ROOT / f"agents/configs/bedrock/{model}.json", ws / "auctions" / rnd
    auction, contracts = base / "auction.json", base / "contracts" / f"{buyer}.json"
    question, answer = base / "answers" / buyer / "question.txt", base / "answers" / buyer / "answer.json"
    missing = [str(p) for p in (config, auction, contracts, question) if not p.exists()]
    if missing or out.exists() or out.is_relative_to(ws):
        print(f"missing: {', '.join(missing)}" if missing else f"OUT must be new and outside of {ws}", file=sys.stderr)
        return 2
    orders = base / "orders" / buyer
    if (orders / "order.json").exists() or (orders / "confirm.txt").exists():
        print(f"an order of {buyer} is already in {orders}; nothing asked, nothing submitted")
        return 3
    with tempfile.TemporaryDirectory() as t:
        (Path(t) / buyer).mkdir()
        code, text = command("derive-order", auction, contracts, Path(t) / buyer / "order.json")
    if code:
        print(f"announcement or contracts not valid; nothing asked\n{text}")
        return 3
    usd, calls = 0.0, 0
    if answer.exists():
        print("answer.json is already there; no model asked")
    else:
        cfg = json.loads(config.read_text())
        text, limit = question.read_text(), float(os.environ.get("ASE_KOSTEN") or 0)
        if not os.environ.get("ASE_LAUF") or most(cfg, text) > limit:
            print(f"start it with ase tools/lauf.sh and ASE_KOSTEN; {TRIES} calls can cost up to {most(cfg, text):.4f} USD, ASE_KOSTEN is {limit}", file=sys.stderr)
            return 2
        found, usd, calls, failed = ask(bedrock_melden.client(cfg), cfg, text, lambda a: command("check-answer", auction, contracts, a), out)
        if found is None:
            print(f"no order: calls {calls}, USD {usd:.6f}")
            return 1 if failed else 3
        answer.write_text(found)
    record = out / "record"
    record.mkdir(parents=True)
    r = submit(ws, record, rnd, buyer, "order-answer")
    if "error" in r:
        print(f"no order: {r['error']}, see {record}; calls {calls}, USD {usd:.6f}")
        return 3
    print(f"submitted: {orders}; calls {calls}, USD {usd:.6f}, seconds in ase {r['plan'] + r['run']:.1f}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
