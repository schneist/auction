"""What a bidder is paid: its bid, or what it saves the buyer (trial 14).

  zahlung.py TARIFF ORDERS RUNDE RUNS OUT    as for `abrechnung.py accepted`; RUNS/<round>/<order>/ as bis-abnahme.sh writes them

Run from the repository root. Positional paths only. Exit codes: 0 ok, 1 invalid input, 2 wrong usage.

A calculation on a round that ran until accepted; no solver change, nobody is paid by it. Two rules:

  bid        pay-as-bid, as settled: a stage is paid its bid once when it is accepted.
  saving     the bidder is paid its bid plus what the buyer would pay more without it: the smallest sum
             of payments and waiting of the round solved without that bidder, minus the sum with it
             (the Vickrey payment of the round as awarded). Undefined where the round has no award
             without the bidder. One sum per bidder and round, not per stage.

  surcharge  the bidder raises every price by a factor (1.1 to 3) and is paid its bid: which of its stages
             it keeps in the round solved anew, and what the buyer then pays in all.

Per bidder and per time the round ran it sets both payments against what the bidder's attempts cost by
the tariff, and it shows how far the cost of one round lies from the bid (the spread the bidder bears).
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import abrechnung as ab  # noqa: E402
import frist  # noqa: E402
from auction import winner  # noqa: E402
from auction.canonical import bid_hash  # noqa: E402
from auction.model import parse_bid  # noqa: E402

FACTORS = (1.1, 1.2, 1.4, 2.0, 3.0)


def _raised(x, factor: float):
    if isinstance(x, dict):
        return {k: -(-v * round(factor * 10) // 10) if k == "price" else _raised(v, factor) for k, v in x.items()}
    return [_raised(v, factor) for v in x] if isinstance(x, list) else x


def main(argv: list[str]) -> int:
    if len(argv) != 5:
        print(__doc__, file=sys.stderr)
        return 2
    tariff = json.loads(Path(argv[0]).read_text(encoding="utf-8"))
    orders_path, runde, runs, out = (Path(a) for a in argv[1:])
    spec = json.loads(orders_path.read_text(encoding="utf-8"))
    try:
        auction, bids = ab._round(runde)
        award, who = ab._award(auction, bids)
    except ValueError as e:
        return ab._fail(str(e))
    if not who:
        return ab._fail(f"the round is {award['status']}")
    scale = 10 ** auction.minor_units * 1000
    total = lambda a: (a["total"] + winner.miss_cost(auction, a.get("missed", [])) + winner.over_cost(auction, a.get("over", {}))) / scale  # noqa: E731
    offers = {e.bidder: b for e, b in bids}
    names = [i.id.split("-", 1)[1] for i in auction.items]
    stages = sorted(set(names), key=names.index)
    rounds = sorted(p for p in runs.iterdir() if p.is_dir())
    if not rounds:
        return ab._fail(f"no rounds under {runs}")
    rows = {}
    for b in sorted(set(who.values())):
        won = sorted(i for i, w in who.items() if w == b)
        bid = sum(offers[b].offer(i).price for i in won) / scale
        try:
            without, _ = ab._award(auction, [(e, x) for e, x in bids if e.bidder != b])
        except ValueError as e:
            return ab._fail(f"without {b}: {e}")
        saving = round(total(without) - total(award), 6) if without["status"] == "optimal" else None
        steps = []
        for f in FACTORS:
            entry = next(e for e, _ in bids if e.bidder == b)
            data = _raised(entry.data, f)
            dearer, issues = parse_bid(data, auction)
            if issues:
                return ab._fail(f"{b} x {f}: " + "; ".join(i.render() for i in issues))
            try:
                a2, who2 = ab._award(auction, [(winner.Entry(b, bid_hash(data), data), dearer) if e.bidder == b else (e, x) for e, x in bids])
            except ValueError as e:
                return ab._fail(f"{b} x {f}: {e}")
            steps.append({"factor": f, "status": a2["status"], "keeps": sorted(i for i, w in who2.items() if w == b),
                          **({"payments": a2["total"] / scale, "paymentsAndWaiting": round(total(a2), 6)} if who2 else {})})
        rows[b] = {"items": won, "bid": round(bid, 6), "roundWithout": without["status"], "saving": saving, "surcharge": steps, "perRound": []}
    for rd in rounds:
        cost = {b: 0.0 for b in rows}
        paid = {b: 0.0 for b in rows}
        for o in spec["orders"]:
            d = rd / o["id"]
            if not (d / "result.json").is_file():
                return ab._fail(f"{d}: no result.json, order not finished")
            res = json.loads((d / "result.json").read_text(encoding="utf-8"))
            asg = [who[f"{o['id']}-{st}"] for st in stages]
            if res["assignment"] != "-".join(asg):
                return ab._fail(f"{d}: ran {res['assignment']}, awarded {'-'.join(asg)}")
            for s, b in zip(res["stages"], asg):
                for k in range(1, s["attempts"] + 1):
                    x = json.loads((d / s["stage"] / f"attempt-{k}" / f"summary-{s['stage']}.json").read_text(encoding="utf-8"))
                    if "fillTokens" not in x:
                        return ab._fail(f"{d}/{s['stage']}/attempt-{k}: no fillTokens, cost unknown")
                    cost[b] += sum(x["fillTokens"][kind] * tariff["perMillionTokens"][b][kind] for kind in frist.KINDS) / 1_000_000
                if s["accepted"]:
                    paid[b] += offers[b].offer(f"{o['id']}-{s['stage']}").price / scale
        for b, r in rows.items():
            r["perRound"].append({"round": rd.name, "cost": round(cost[b], 6), "paidBid": round(paid[b], 6)})
    for b, r in rows.items():
        costs = [x["cost"] for x in r["perRound"]]
        r["meanCost"] = round(sum(costs) / len(costs), 6)
        r["costOverBid"] = [round(c / r["bid"], 3) for c in costs]
        r["marginBid"] = [round(x["paidBid"] - x["cost"], 6) for x in r["perRound"]]
        r["marginSaving"] = None if r["saving"] is None else [round(x["paidBid"] + r["saving"] - x["cost"], 6) for x in r["perRound"]]
    known = [r["saving"] for r in rows.values() if r["saving"] is not None]
    result = {"rounds": len(rounds), "award": {"payments": award["total"] / scale, "paymentsAndWaiting": round(total(award), 6)},
              "buyerPaysMoreUnderSaving": round(sum(known), 6) if len(known) == len(rows) else None, "bidders": rows}
    out.mkdir(parents=True, exist_ok=True)
    (out / "zahlung.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(f"award: payments {result['award']['payments']:.4f}, with waiting {result['award']['paymentsAndWaiting']:.4f} per round")
    for b, r in rows.items():
        s = "no award without it" if r["saving"] is None else f"saves the buyer {r['saving']:.4f}"
        print(f"bidder {b}: {len(r['items'])} stages, bid {r['bid']:.4f}, {s}; cost per round {[x['cost'] for x in r['perRound']]} (x bid {r['costOverBid']})")
        print(f"  margin paid the bid:    {r['marginBid']}")
        if r["marginSaving"] is not None:
            print(f"  margin paid the saving: {r['marginSaving']}")
        for s in r["surcharge"]:
            print(f"  prices x {s['factor']}: keeps {len(s['keeps'])} of {len(r['items'])} stages" + (f", buyer pays {s['payments']:.4f}, with waiting {s['paymentsAndWaiting']:.4f}" if "payments" in s else f", round {s['status']}"))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
