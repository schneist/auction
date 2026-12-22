#!/usr/bin/env python3
"""Bid flow, stage 2 without an agent step: answers a model gave directly go through ase (ase/order-answer.flow.json).

    ASE=<path>/bin/ase python3 agents/gebotsflow_antworten.py OUT RUN      RUN: the folder of a gebotsflow_modell.py run

For every direct answer in RUN/direct the JSON object in it (from the first { to the last }, as melden.stated_orders reads
it; an answer without one goes as it is) becomes answer.json, and the flow checks, builds, confirms and submits the order.
An order must come out exactly where the direct way counted a valid answer, with the same figures; otherwise the flow must
stop (Exit 3) and leave no order. Then faults put into one answer must stop it too, and one order is closed as
close-orders reads it. No call to a model, no costs. OUT must not exist. Exit 1 if anything ends otherwise.
"""
import json
import shutil
import statistics
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "agents")]
import gebotsflow  # noqa: E402

GOOD = '{"orders": [{"id": "o0", "value": 1300}], "reason": "x"}'
FAULTS = {"no answer": None, "an amount of 0": GOOD.replace("1300", "0"), "an amount as text": GOOD.replace("1300", '"1300"'), "prose": "I would state 1300.",
          "another order": GOOD.replace("o0", "o9"), "a field nobody asked for": GOOD.replace('"value"', '"waiting": 1, "value"')}


def main(argv):
    if len(argv) != 2:
        print(__doc__, file=sys.stderr)
        return 2
    out, run = Path(argv[0]).resolve(), Path(argv[1]).resolve()
    out.mkdir(parents=True)
    gebotsflow.prepare(out / "vorlage")

    def through(tag, rnd, buyer, text, given=None):
        """One answer through the flow in a workspace of its own: (exit as expected, the order or None, result of the flow)."""
        ws, rec = out / tag / "ws", out / tag / "record"
        shutil.copytree(out / "vorlage/ws", ws)
        rec.mkdir()
        folder = ws / "auctions" / rnd
        if text is not None:
            (folder / "answers" / buyer).mkdir(parents=True)
            (folder / "answers" / buyer / "answer.json").write_text(text)
        r = gebotsflow.flow(ws, rec, rnd, buyer, "order-answer")
        order, done = folder / "orders" / buyer / "order.json", folder / "orders" / buyer / "confirm.txt"
        stated = json.loads(order.read_text())["orders"] if order.exists() and done.exists() else None
        ended = "Lauf abgebrochen: Schritt" in (rec / f"{rnd}-{buyer}.run.txt").read_text()
        return stated == given and (("error" not in r) if given else (ended and not order.exists())), stated, r

    def answer(folder):
        model, rnd, buyer = folder.name.rsplit(".", 2)
        text = json.loads((folder / "result.json").read_text())["result"]
        cut = text[text.find("{"):text.rfind("}") + 1] or text
        given = json.loads((run / "results" / f"{folder.name}.direct.json").read_text())["stated"]
        return folder.name, given, *through(folder.name, rnd, buyer, cut, given)

    with ThreadPoolExecutor(3) as pool:
        answers = list(pool.map(answer, sorted((run / "direct").iterdir())))
        faults = list(pool.map(lambda f: (f[0], *through("fault-" + f[0].replace(" ", "-"), "kein-rabatt-0", "kunde-1", f[1])), FAULTS.items()))
    for name, given, ok, stated, r in answers:
        if not ok:
            print(f"WRONG {name}: direct {given}, flow {stated}, {r}")
    valid = [a for a in answers if a[1]]
    print(f"valid directly {len(valid)} of {len(answers)}; submitted by the flow with the same figures: {sum(a[2] for a in valid)} of {len(valid)}; "
          f"the others stopped without an order: {sum(a[2] for a in answers if not a[1])} of {len(answers) - len(valid)}")
    print(f"model calls in ase: {sum(a[4].get('calls', 0) for a in valid)}; median seconds: plan {statistics.median(a[4]['plan'] for a in valid):.2f}, run {statistics.median(a[4]['run'] for a in valid):.2f}")
    for name, ok, stated, _ in faults:
        print(f"{'stopped' if ok else 'WRONG'}: {name}")
    if not valid:
        return 1
    ws = out / valid[0][0] / "ws"
    rnd = valid[0][0].rsplit(".", 2)[1]
    c = subprocess.run([sys.executable, "bin/auction.py", "close-orders", f"auctions/{rnd}/auction.json", f"auctions/{rnd}/orders", "closed.json"], cwd=ws, capture_output=True, text=True)
    print(f"close-orders: exit {c.returncode}, {c.stdout.strip().splitlines()[-1] if c.stdout.strip() else c.stderr.strip()[-200:]}")
    return 0 if all(a[2] for a in answers) and all(f[1] for f in faults) and c.returncode == 0 else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
