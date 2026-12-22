#!/usr/bin/env python3
"""Bids of one round, asked and submitted: a model in Bedrock is asked directly for each buyer, ase submits the answers
(ase/order-answer.flow.json).

    ASE_KOSTEN=<USD for all> ASE=<path>/bin/ase <ase>/tools/lauf.sh <name> <dir> env [AWSCLI_DIR=...] [WORKERS=8] \\
        python3 agents/bieten.py MODEL AUCTION BUYERS OUT [WORKSPACE]

MODEL: a file of configs/bedrock without .json. BUYERS: one buyer, several with commas between them, or @all for every buyer
with contracts. WORKSPACE (default: this repository) holds auctions/AUCTION with auction.json, contracts/BUYER.json and the
question, answers/BUYER/question.txt; OUT, new and outside of it, takes for each buyer in OUT/BUYER the model's answers and
the record of ase. In this order:

1. Before anything is paid, for all buyers: no order there yet, announcement and contracts valid. A buyer that fails here is
   left out, the others go on. Two calls for each buyer to be asked (a token a byte of the question, the configured output
   limit) together must not be able to cost more than ASE_KOSTEN; otherwise nobody is asked.
2. For each buyer, WORKERS at a time: the question, one Converse call. If check-answer finds fault with the form, the model is
   asked once more, with its answer and what the check said; the check names no figure of the contracts. Whether the figures
   fit the contracts is not checked. No question holds anything of another buyer.
3. An answer of the right form goes into answers/BUYER/answer.json, and the flow builds, confirms and submits the order,
   FLOWS at a time. What happens to one buyer stops no other.

If answer.json is already there, step 2 is left out: it was paid for, and a round that broke off is taken up again.
Exit 0 every buyer submitted, 3 a buyer has no new order (one is there already, wrong form twice, or the flow stopped), 1 a
call or a buyer's run failed, 2 usage; nothing is asked or submitted then.
"""
import json
import os
import re
import subprocess
import sys
import tempfile
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "agents")]
import bedrock_melden  # noqa: E402
import gebotsflow  # noqa: E402

TRIES = 2
FLOWS = 3  # runs of ase at a time, each a Java machine; as many as in gebotsflow.py
NAME = re.compile(r"[a-z0-9][a-z0-9-]{0,39}")  # as in the parameters of the flow


def most(cfg, question):
    """USD that TRIES calls can cost at most. The second question holds the first, the answer to it and the issues."""
    size, limit = len(question.encode()), cfg["maxTokens"]
    tokens_in = sum(size + i * (limit + 4000) for i in range(TRIES))
    return (tokens_in * cfg["preisIn"] + TRIES * limit * cfg["preisOut"]) / 1e6


def command(*args):
    r = subprocess.run([sys.executable, str(ROOT / "bin/auction.py"), *map(str, args)], capture_output=True, text=True)
    return r.returncode, r.stdout.strip()


def stated(reply):
    """The last whole JSON object with "orders" in the reply: a model may reason first, with braces in formulas or a draft.
    Without one, the text from the first brace to the last, for the check to say what is wrong with it."""
    found, start = None, reply.find("{")
    while start >= 0:
        try:
            data, end = json.JSONDecoder().raw_decode(reply, start)
            if isinstance(data, dict) and "orders" in data:
                found = reply[start:end]
        except ValueError:
            end = start + 1
        start = reply.find("{", end)
    return found or reply[reply.find("{"):reply.rfind("}") + 1] or reply


def again(question, answer, issues):
    return (f"{question.rstrip()}\n\nYou have answered this question before:\n\n{answer.strip()[:4000]}\n\n"
            f"A program could not take that answer over. It checks only the form, not whether your figures are good:\n\n{issues[:2000]}\n\n"
            "Answer the question again, with one JSON object of exactly the shape asked for and nothing else.\n")


def spent(folder):
    """USD, calls, input and output tokens of the calls kept below a folder."""
    calls = sorted(folder.rglob("call-*"))
    kept = [json.loads(p.read_text()) for d in calls for p in (d / "result.json", d / "fehler.json") if p.exists()]
    use = [k.get("usage", {}) for k in kept]
    return sum(k.get("total_cost_usd", 0.0) for k in kept), len(calls), sum(u.get("input_tokens", 0) for u in use), sum(u.get("output_tokens", 0) for u in use)


def ask(client, cfg, question, check, out):
    """Up to TRIES calls: (the answer of the right form or None, what was wrong, whether a call failed)."""
    text, wrong = question, []
    for n in range(1, TRIES + 1):
        folder = out / f"call-{n}"
        folder.mkdir(parents=True)
        (folder / "question.txt").write_text(text)
        if not bedrock_melden.ein_aufruf(client, cfg, folder / "question.txt", folder):
            return None, [*wrong, f"call {n}: no answer, see {folder / 'fehler.json'}"], True
        reply = json.loads((folder / "result.json").read_text())["result"]
        answer = folder / "answer.json"
        answer.write_text(stated(reply))
        code, issues = check(answer)
        if code == 0:
            return answer.read_text(), wrong, False
        issues = issues.replace(str(answer), "answer")
        wrong.append(f"call {n}: wrong form: {issues.splitlines()[0] if issues else code}")
        text = again(question, reply, issues)
    return None, wrong, False


def ready(base, buyer):
    """Why no order of this buyer could be submitted, or None."""
    orders = base / "orders" / buyer
    if (orders / "order.json").exists() or (orders / "confirm.txt").exists():
        return f"an order is already in {orders}; nothing asked, nothing submitted"
    with tempfile.TemporaryDirectory() as t:
        (Path(t) / buyer).mkdir()
        code, text = command("derive-order", base / "auction.json", base / "contracts" / f"{buyer}.json", Path(t) / buyer / "order.json")
    return f"announcement or contracts not valid; nothing asked\n{text}" if code else None


def bid(client, cfg, ws, rnd, buyer, out, submit, flows):
    """One buyer from the question to the order: (exit code, what to say)."""
    base = ws / "auctions" / rnd
    answer, said = base / "answers" / buyer / "answer.json", ["answer.json is already there; no model asked"]
    if not answer.exists():
        found, said, failed = ask(client, cfg, (answer.parent / "question.txt").read_text(),
                                  lambda a: command("check-answer", base / "auction.json", base / "contracts" / f"{buyer}.json", a), out)
        if found is None:
            return 1 if failed else 3, [*said, "no order"]
        answer.write_text(found)
    record = out / "record"
    record.mkdir(parents=True)
    with flows:
        r = submit(ws, record, rnd, buyer, "order-answer")
    if "error" in r:
        return 3, [*said, f"no order: {r['error']}, see {record}"]
    return 0, [*said, f"submitted: {base / 'orders' / buyer}; seconds in ase {r['plan'] + r['run']:.1f}"]


def main(argv, submit=gebotsflow.flow):
    if len(argv) not in (4, 5) or not NAME.fullmatch(argv[1]):
        print(__doc__, file=sys.stderr)
        return 2
    model, rnd, out = argv[0], argv[1], Path(argv[3]).resolve()
    ws = Path(argv[4]).resolve() if len(argv) == 5 else ROOT
    config, base = ROOT / f"agents/configs/bedrock/{model}.json", ws / "auctions" / rnd
    buyers = sorted(p.stem for p in (base / "contracts").glob("*.json")) if argv[2] == "@all" else argv[2].split(",")
    if not buyers or len(set(buyers)) < len(buyers) or not all(NAME.fullmatch(b) for b in buyers):
        print(f"no buyers, a buyer twice, or a name that the flow does not take: {argv[2]}", file=sys.stderr)
        return 2
    needed = [config, base / "auction.json"] + [p for b in buyers for p in (base / "contracts" / f"{b}.json", base / "answers" / b / "question.txt")]
    missing = [str(p) for p in needed if not p.exists()]
    if missing or out.exists() or out.is_relative_to(ws):
        print(f"missing: {', '.join(missing)}" if missing else f"OUT must be new and outside of {ws}", file=sys.stderr)
        return 2
    cfg = json.loads(config.read_text())
    stopped = {b: why for b in buyers if (why := ready(base, b))}
    asked = [b for b in buyers if b not in stopped and not (base / "answers" / b / "answer.json").exists()]
    top, limit = sum(most(cfg, (base / "answers" / b / "question.txt").read_text()) for b in asked), float(os.environ.get("ASE_KOSTEN") or 0)
    if asked and (not os.environ.get("ASE_LAUF") or top > limit):
        print(f"start it with ase tools/lauf.sh and ASE_KOSTEN; {TRIES} calls for each of {len(asked)} buyers can cost up to {top:.4f} USD, ASE_KOSTEN is {limit}", file=sys.stderr)
        return 2
    client, flows, codes = bedrock_melden.client(cfg) if asked else None, threading.Semaphore(FLOWS), {}

    def one(buyer):
        try:
            code, said = (3, [stopped[buyer]]) if buyer in stopped else bid(client, cfg, ws, rnd, buyer, out / buyer, submit, flows)
        except Exception as e:  # noqa: BLE001 - the calls of the other buyers are paid for and go on
            code, said = 1, [f"no order: {type(e).__name__}: {e}"]
        usd, calls, _, _ = spent(out / buyer)
        codes[buyer] = code
        print(f"{buyer}: " + f"\n{buyer}: ".join("\n".join(said).splitlines()) + f"; calls {calls}, USD {usd:.6f}", flush=True)

    with ThreadPoolExecutor(int(os.environ.get("WORKERS", "8"))) as pool:
        list(pool.map(one, buyers))
    usd, calls, _, _ = spent(out)
    without = [b for b in buyers if codes[b]]
    print(f"submitted {len(buyers) - len(without)} of {len(buyers)}; without a new order: {', '.join(without) or 'none'}; calls {calls}, USD {usd:.6f}")
    return 1 if 1 in codes.values() else 3 if without else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
