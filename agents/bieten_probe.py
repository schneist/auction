#!/usr/bin/env python3
"""bieten.py for buyers of one small round and several models, one model after the other, each in a workspace of its own.

    ASE_KOSTEN=<USD for all> ASE=<path>/bin/ase <ase>/tools/lauf.sh <name> <dir> env [AWSCLI_DIR=...] \\
        python3 agents/bieten_probe.py OUT ROUND BUYERS MODEL...        e.g. kein-rabatt-0 @all, or kunde-0,kunde-2
    python3 agents/bieten_probe.py auswerten OUT

The question is that of arm B of trial 67 (contracts in parts, pivot). Every call of bieten.py gets what is left of ASE_KOSTEN
as its limit, so all together stay below it. Afterwards the round is closed, cleared and settled with the orders submitted.
Exit 0 if every model submitted an order for every buyer and every round was settled, 1 if not, 2 usage.
"""
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "agents")]
import gebotsflow  # noqa: E402
import melden  # noqa: E402
import regeln  # noqa: E402
from bieten import spent  # noqa: E402
from gebotsflow_modell import write_question  # noqa: E402


def lost(ws, name, true):
    """What the exchange loses, in true worth, by clearing on the orders submitted and not on the true ones; None without all."""
    base = ws / "auctions" / name
    given = [base / "orders" / b / "order.json" for b in true]
    if not all((p.parent / "confirm.txt").exists() for p in given):
        return None
    bids = [json.loads(p.read_text()) for p in sorted(base.glob("bids/*/bid.json"))]
    said = [json.loads(p.read_text()) for p in given]
    _, _, orders, best = regeln.cleared(bids, [{**o, "orders": t} for o, t in zip(said, true.values())])
    award = regeln.cleared(bids, said)[3]
    kept = json.loads((base / "award.json").read_text())
    assert (award["surplus"], award["orders"]) == (kept["surplus"], kept["orders"]), "the round cleared again gives the award kept"
    worth = sum(regeln.own_gain(e.buyer, t, award, 0) for e, t in orders) - award["total"]
    assert worth <= best["surplus"], "no award is worth more than the best one"
    return best["surplus"] - worth, best["surplus"]


def evaluate(out):
    spec = json.loads((out / "spec.json").read_text())
    print("| model | buyer | calls | input tokens | output tokens | USD | order | orders with the true figures |\n|---|---|---|---|---|---|---|---|")
    total = submitted = 0
    rounds, again = [], []
    for m in spec["models"]:
        end = out / m / "end.json"
        if not end.exists():
            rounds.append(f"| {m} | not started | | | | | | |")
            continue
        e, given, exact, right, of = json.loads(end.read_text()), 0, 0, 0, 0
        for buyer, true in spec["true"].items():
            usd, calls, tin, tout = spent(out / m / "run" / buyer)
            order = out / m / "ws/auctions" / spec["round"] / "orders" / buyer
            stated = json.loads((order / "order.json").read_text())["orders"] if (order / "confirm.txt").exists() else None
            same = sum(x == y for x, y in zip(stated, true)) if stated else 0
            print(f"| {m} | {buyer} | {calls} | {tin} | {tout} | {usd:.5f} | {'submitted' if stated else 'none'} | {f'{same} of {len(true)}' if stated else '-'} |")
            again += [f"{m} {buyer}"] if calls > 1 else []
            given, exact, right, of = given + (stated is not None), exact + (stated == true), right + same, of + len(true)
        usd = spent(out / m / "run")[0]
        total, submitted, loss = total + usd, submitted + given, lost(out / m / "ws", spec["round"], spec["true"])
        rounds.append(f"| {m} | {given} of {len(spec['true'])} | {exact} | {right} of {of} | {e['exchange']} | {'{} of {}'.format(*loss) if loss else '-'} | {e['seconds']:.1f} | {usd:.5f} |")
    print("\n| model | bids submitted | bids all true | orders true | round | surplus lost | seconds | USD |\n|---|---|---|---|---|---|---|---|\n" + "\n".join(rounds))
    want = len(spec["models"]) * len(spec["true"])
    settled = sum(json.loads(p.read_text())["exchange"] == "settled" for p in out.glob("*/end.json"))
    print(f"\nsubmitted {submitted} of {want}; rounds settled {settled} of {len(spec['models'])}; asked again: {', '.join(again) or 'none'}; USD together {total:.5f}")
    return 0 if submitted == want and settled == len(spec["models"]) else 1


def main(argv):
    if len(argv) == 2 and argv[0] == "auswerten":
        return evaluate(Path(argv[1]).resolve())
    limit = float(os.environ.get("ASE_KOSTEN") or 0)
    if len(argv) < 4 or not os.environ.get("ASE_LAUF") or limit <= 0:
        print(__doc__, file=sys.stderr)
        return 2
    out, name, models = Path(argv[0]).resolve(), argv[1], argv[3:]
    gebotsflow.prepare(out / "vorlage")
    spec67 = json.loads((ROOT / "agents/round67/zusammen.json").read_text())
    rnd = next(r for r in melden.lage_teile(melden.draw(spec67), spec67["lageSeed"]) if r["id"] == name)
    names = [o["buyer"] for o in rnd["orders"]]
    buyers = names if argv[2] == "@all" else argv[2].split(",")
    (out / "spec.json").write_text(json.dumps({"round": name, "models": models, "true": {b: rnd["orders"][names.index(b)]["orders"] for b in buyers}}) + "\n")
    used = 0.0
    for m in models:
        ws = out / m / "ws"
        shutil.copytree(out / "vorlage/ws", ws)
        for b in buyers:
            write_question(ws, name, b, melden.lage_prompt(rnd, names.index(b), "pivot", "zusammen"))
        begin = time.monotonic()
        r = subprocess.run([sys.executable, str(ROOT / "agents/bieten.py"), m, name, ",".join(buyers), str(out / m / "run"), str(ws)],
                           env={**os.environ, "ASE_KOSTEN": f"{limit - used:.6f}"}, capture_output=True, text=True)
        seconds = time.monotonic() - begin
        exchange = gebotsflow.exchange(ws, name) or "settled" if list(ws.glob(f"auctions/{name}/orders/*/confirm.txt")) else "no orders"
        (out / m / "end.json").write_text(json.dumps({"exit": r.returncode, "seconds": seconds, "exchange": exchange}) + "\n")
        (out / m / "output.txt").write_text(r.stdout + r.stderr)
        print(f"{m}: exit {r.returncode}\n  " + "\n  ".join((r.stdout + r.stderr).strip().splitlines()[-6:]).replace(str(out), "OUT"), flush=True)
        used += spent(out / m / "run")[0]
    return evaluate(out)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
