"""Coordination trial: bids for agents from measurements, and a stage sequence from the award.

  bids  TARIFF RESULTS OUT   write OUT/auction.json and OUT/bids/<bidder>/bid.json from measured series
  folge AWARD CONFIGS OUT    write an ase stage sequence (*.folge.json) that gives each lot to its winner

Positional paths only, no flags. Exit codes: 0 ok, 1 invalid input, 2 wrong usage.

RESULTS holds one dataset per lot and bidder, RESULTS/<lot>/<bidder>.json, as `ase series end` writes it
(series.json). A lot is one kind of agent work with its own flow and check; a bidder is a model
configuration. No model takes part here: a bid is computed, not claimed.

  price per run = mean tokens of the series x tariff of the bidder, rounded up to minor units
  admitted      = the series counts, has at least `minRuns` runs and at least `minPassed` passed the check
  demand        = `runs` in the tariff file, for every lot; every admitted bidder offers up to that many

The tariff is one number per bidder (amount per million tokens). ase records one token sum per model
call (input, output and cache together), so this is an approximation, not an invoice.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

USAGE = __doc__.split("\n\nPositional")[0].split("\n\n", 1)[1]


def _fail(msg: str) -> int:
    print(f"error: {msg}")
    return 1


def bids(tariff_path: str, results: str, out: str) -> int:
    tariff = json.loads(Path(tariff_path).read_text(encoding="utf-8"))
    minor, runs = tariff["minorUnits"], tariff["runs"]
    lots = sorted(p.name for p in Path(results).iterdir() if p.is_dir())
    if not lots:
        return _fail(f"no lots under {results}")
    offers: dict[str, dict[str, dict]] = {}
    lines = []
    for lot in lots:
        for f in sorted(Path(results, lot).glob("*.json")):
            bidder = f.stem
            if bidder not in tariff["perMillionTokens"]:
                return _fail(f"no tariff for bidder {bidder}")
            d = json.loads(f.read_text(encoding="utf-8"))
            rs = d["runs"]
            passed = sum(1 for r in rs if r["check"])
            mean = sum(r["tokens"] for r in rs) / len(rs)
            # amount per million tokens is given in major units with at most 2 decimals
            per_million_minor = round(tariff["perMillionTokens"][bidder] * 100) * 10 ** (minor - 2)
            price = -(-round(mean) * per_million_minor // 1_000_000)
            ok = d["standing"]["counts"] and len(rs) >= tariff["minRuns"] and passed >= tariff["minPassed"]
            lines.append(f"{lot:12} {bidder:8} passed {passed}/{len(rs)}  tokens mean {round(mean):6}  "
                         f"price {price:5}  {'admitted' if ok else 'not admitted'}")
            if ok and price > 0:
                offers.setdefault(bidder, {})[lot] = {"price": price, "max": runs}
    auction = {
        "id": tariff["auction"], "title": tariff["title"], "currency": tariff["currency"], "minorUnits": minor,
        "items": [{"id": lot, "name": f"Lot {lot}", "unit": "runs", "quantity": runs} for lot in lots],
        "rules": {"maxRules": 0, "maxConditions": 1},
    }
    o = Path(out)
    (o / "bids").mkdir(parents=True, exist_ok=True)
    (o / "auction.json").write_text(json.dumps(auction, indent=2) + "\n", encoding="utf-8")
    for bidder, items in sorted(offers.items()):
        (o / "bids" / bidder).mkdir(exist_ok=True)
        bid = {"auction": auction["id"], "bidder": bidder, "items": items, "rules": [], "exclusive": []}
        (o / "bids" / bidder / "bid.json").write_text(json.dumps(bid, indent=2) + "\n", encoding="utf-8")
    (o / "admission.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
    return 0


def folge(award_path: str, configs: str, out: str) -> int:
    award = json.loads(Path(award_path).read_text(encoding="utf-8"))
    if award.get("status") != "optimal":
        return _fail(f"award status is {award.get('status')}, no stage sequence")
    by_lot: dict[str, list[str]] = {}
    for w in award["winners"]:
        for lot, q in w["quantities"].items():
            if q > 0:
                by_lot.setdefault(lot, []).append(w["bidder"])
    split = {lot: bs for lot, bs in by_lot.items() if len(bs) != 1}
    if split:
        # a stage has exactly one configuration; a lot shared between bidders cannot be one stage
        return _fail(f"lot shared between bidders, not expressible as one stage: {split}")
    here = Path(out).parent
    lots_dir = Path(__file__).parent / "lots"
    order = json.loads((lots_dir / "order.json").read_text(encoding="utf-8"))
    if sorted(order) != sorted(by_lot):
        return _fail(f"award covers {sorted(by_lot)}, lots/order.json names {sorted(order)}")

    def rel(p: Path) -> str:
        import os
        return os.path.relpath(p, here).replace("\\", "/")

    stufen = []
    for lot in order:
        bidder = by_lot[lot][0]
        cfg = Path(configs) / f"{bidder}.json"
        if not cfg.is_file():
            return _fail(f"no configuration {cfg}")
        stufen.append({"name": lot, "flow": rel(lots_dir / lot / "lot.flow.json"),
                       "envelope": rel(lots_dir / lot / "envelope.json"), "config": rel(cfg), "werte": {}})
    doc = {
        "description": f"Lots in order, each filled by the winner of award round {award['round']} "
                       f"(auction {award['auction']}, total {award['total']}): "
                       + ", ".join(f"{lot} by {by_lot[lot][0]}" for lot in order),
        "params": {}, "stufen": stufen,
    }
    Path(out).write_text(json.dumps(doc, indent=2) + "\n", encoding="utf-8")
    print(doc["description"])
    return 0


def main(argv: list[str]) -> int:
    if len(argv) == 4 and argv[0] == "bids":
        return bids(*argv[1:])
    if len(argv) == 4 and argv[0] == "folge":
        return folge(*argv[1:])
    print(USAGE)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
