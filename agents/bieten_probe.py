#!/usr/bin/env python3
"""bieten.py for one buyer of the small rounds and several models, one after the other, each in a workspace of its own.

    ASE_KOSTEN=<USD for all> ASE=<path>/bin/ase <ase>/tools/lauf.sh <name> <dir> env [AWSCLI_DIR=...] \\
        python3 agents/bieten_probe.py OUT ROUND BUYER MODEL...        e.g. kein-rabatt-0 kunde-0
    python3 agents/bieten_probe.py auswerten OUT

The question is that of arm B of trial 67 (contracts in parts, pivot). Every call of bieten.py gets what is left of ASE_KOSTEN
as its limit, so all together stay below it. Exit 0 if every model submitted an order, 1 if not, 2 usage.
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
from gebotsflow_modell import write_question  # noqa: E402


def spent(folder):
    """USD and tokens of the calls kept in one OUT of bieten.py."""
    kept = [json.loads(p.read_text()) for d in sorted(folder.glob("call-*")) for p in (d / "result.json", d / "fehler.json") if p.exists()]
    use = [k.get("usage", {}) for k in kept]
    return sum(k.get("total_cost_usd", 0.0) for k in kept), len(list(folder.glob("call-*"))), sum(u.get("input_tokens", 0) for u in use), sum(u.get("output_tokens", 0) for u in use)


def evaluate(out):
    spec = json.loads((out / "spec.json").read_text())
    print("| model | exit | calls | input tokens | output tokens | seconds | USD | order | true figures |\n|---|---|---|---|---|---|---|---|---|")
    total = submitted = 0
    for m in spec["models"]:
        end = out / m / "end.json"
        if not end.exists():
            print(f"| {m} | not started | | | | | | | |")
            continue
        e, (usd, calls, tin, tout) = json.loads(end.read_text()), spent(out / m / "run")
        order = out / m / "ws/auctions" / spec["round"] / "orders" / spec["buyer"]
        stated = json.loads((order / "order.json").read_text())["orders"] if (order / "confirm.txt").exists() else None
        total, submitted = total + usd, submitted + (stated is not None)
        print(f"| {m} | {e['exit']} | {calls} | {tin} | {tout} | {e['seconds']:.1f} | {usd:.5f} | {'submitted' if stated else 'none'} | {'yes' if stated == spec['true'] else 'no' if stated else '-'} |")
    again = [m for m in spec["models"] if len(list((out / m / "run").glob("call-*"))) > 1]
    print(f"\nsubmitted {submitted} of {len(spec['models'])}; asked again: {', '.join(again) or 'none'}; USD together {total:.5f}")
    return 0 if submitted == len(spec["models"]) else 1


def main(argv):
    if len(argv) == 2 and argv[0] == "auswerten":
        return evaluate(Path(argv[1]).resolve())
    limit = float(os.environ.get("ASE_KOSTEN") or 0)
    if len(argv) < 4 or not os.environ.get("ASE_LAUF") or limit <= 0:
        print(__doc__, file=sys.stderr)
        return 2
    out, name, buyer, models = Path(argv[0]).resolve(), argv[1], argv[2], argv[3:]
    gebotsflow.prepare(out / "vorlage")
    spec67 = json.loads((ROOT / "agents/round67/zusammen.json").read_text())
    rnd = next(r for r in melden.lage_teile(melden.draw(spec67), spec67["lageSeed"]) if r["id"] == name)
    n = [o["buyer"] for o in rnd["orders"]].index(buyer)
    (out / "spec.json").write_text(json.dumps({"round": name, "buyer": buyer, "models": models, "true": rnd["orders"][n]["orders"]}) + "\n")
    used = 0.0
    for m in models:
        ws = out / m / "ws"
        shutil.copytree(out / "vorlage/ws", ws)
        write_question(ws, name, buyer, melden.lage_prompt(rnd, n, "pivot", "zusammen"))
        begin = time.monotonic()
        r = subprocess.run([sys.executable, str(ROOT / "agents/bieten.py"), m, name, buyer, str(out / m / "run"), str(ws)],
                           env={**os.environ, "ASE_KOSTEN": f"{limit - used:.6f}"}, capture_output=True, text=True)
        (out / m / "end.json").write_text(json.dumps({"exit": r.returncode, "seconds": time.monotonic() - begin}) + "\n")
        (out / m / "output.txt").write_text(r.stdout + r.stderr)
        print(f"{m}: exit {r.returncode}\n  " + "\n  ".join((r.stdout + r.stderr).strip().splitlines()[-4:]).replace(str(out), "OUT"), flush=True)
        used += spent(out / m / "run")[0]
    return evaluate(out)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
