#!/usr/bin/env python3
"""Trial 46: what makes pay-as-bid lose surplus, from the answers of trial 42, without a model call.

    python3 agents/mischung.py FRAGEN RUNS OUT.json     FRAGEN and RUNS as for `melden_gross.py auswerten`

A buyer of trial 42 answered without seeing the others, so its statement can be set next to statements of other
models. Two calculations on the 80 rounds under pay-as-bid, each a clearing of stated orders measured with the true
figures:

mixed:    every buyer of a round is one of the models, drawn at random (DRAWS draws a round, seeded); and one buyer
          of a round is the model `odd` while all others are the model `rest`, for every pair (the buyer is the first,
          so that the pairs differ only in the models).
uniform:  every buyer states the same share of its true worth, with its true costs of time ("worth") or with these
          scaled by the same share ("all"). No model takes part; it shows what an even shading costs by itself.

Checks (CLAUDE.md of ase, L#27, L#33): a round in which every buyer is the same model gives the surplus that
`melden_gross.py auswerten` wrote for that model and round (SERIE, another run of the calculation, read from the
file); the share 10/10 gives the optimum in every round; at every clearing the true surplus is at most the optimum and
the stated surplus at least that of the plan of the true orders in stated figures.
"""

from __future__ import annotations

import copy
import json
import random
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import melden  # noqa: E402
import melden_gross  # noqa: E402
import planer  # noqa: E402
import regeln  # noqa: E402

RULE = "pay-as-bid"
DRAWS = 3
SHARES = [10, 8, 6, 5, 4, 3]           # tenths of the true worth
SERIE = HERE / "round42" / "serie.json"


def true_surplus(rnd, stated):
    """The true surplus of the clearing of `stated` (the orders of all buyers of the round), with both bounds."""
    _, _, orders, award = melden_gross.cleared(rnd["bids"], rnd["orders"])
    _, _, o2, award2 = melden_gross.cleared(rnd["bids"], stated)
    got = sum(regeln.own_gain(e.buyer, t, award2, 0) for e, t in orders) - award2["total"]
    assert got <= award["surplus"], ("a clearing above the optimum", rnd["id"], got, award["surplus"])
    floor = sum(regeln.own_gain(e.buyer, t, award, 0) for e, t in o2) - award["total"]
    assert award2["surplus"] >= floor, ("the solver below a plan it could have taken", rnd["id"], award2["surplus"], floor)
    return got


def scaled(orders, tenths, times):
    out = copy.deepcopy(orders)
    for o in out:
        o["value"] = max(1, o["value"] * tenths // 10)
        if times:
            for field, inner in (("waiting", "amount"), ("deadline", "lateCost")):
                if field in o:
                    o[field][inner] = o[field][inner] * tenths // 10
                    if not o[field][inner]:
                        del o[field]
    return out


def run(fragen, runs):
    data = json.loads((fragen / "cases.json").read_text())
    for item in regeln.AUCTION["items"]:
        item["quantity"] = data["quantity"]
    models = sorted(p.name for p in runs.iterdir() if p.is_dir())
    written = {(j["bidder"], j["round"]): j["surplus"] for j in json.loads(SERIE.read_text())["joint"] if j["rule"] == RULE}
    rng = random.Random(46)
    rows = []
    for rnd in data["rounds"]:
        n = len(rnd["orders"])
        optimum = melden_gross.cleared(rnd["bids"], rnd["orders"])[3]["surplus"]
        said = {}
        for m in models:
            for k in range(n):
                path = runs / m / f"{rnd['id']}-k{k}-{RULE}" / "run-1" / "result.json"
                s = melden.stated_orders(rnd["orders"][k]["orders"], json.loads(path.read_text())["result"]) if path.exists() else "no result"
                said[m, k] = None if isinstance(s, str) else s

        def clearing(who):
            if any(said[m, k] is None for k, m in enumerate(who)):
                return None
            stated = copy.deepcopy(rnd["orders"])
            for k, m in enumerate(who):
                stated[k]["orders"] = said[m, k]
            return true_surplus(rnd, stated)

        row = {"round": rnd["id"], "config": planer.config_of(rnd), "buyers": n, "optimum": optimum, "pure": {}, "mixed": [], "odd": {}, "uniform": {}}
        for m in models:
            row["pure"][m] = clearing([m] * n)
            if (m, rnd["id"]) in written:
                assert row["pure"][m] == written[m, rnd["id"]], ("probe: a round of one model as trial 42 wrote it", m, rnd["id"], row["pure"][m], written[m, rnd["id"]])
            else:
                assert row["pure"][m] is None, ("probe: trial 42 left this round out", m, rnd["id"])
        for _ in range(DRAWS):
            who = [rng.choice(models) for _ in range(n)]
            row["mixed"].append({"who": who, "surplus": clearing(who)})
        for odd in models:
            for rest in models:
                if odd != rest:
                    row["odd"][f"{odd} among {rest}"] = clearing([odd] + [rest] * (n - 1))
        for times in (False, True):
            for t in SHARES:
                stated = copy.deepcopy(rnd["orders"])
                for k in range(n):
                    stated[k]["orders"] = scaled(rnd["orders"][k]["orders"], t, times)
                got = true_surplus(rnd, stated)
                if t == 10:
                    assert got == optimum, ("probe: the true orders give the optimum", rnd["id"])
                row["uniform"][f"{'all' if times else 'worth'} x {t}/10"] = got
        rows.append(row)
        print(rnd["id"], row["pure"], [x["surplus"] for x in row["mixed"]], flush=True)
    return {"models": models, "draws": DRAWS, "shares": SHARES, "rounds": rows, "summary": summary(rows, models)}


def pct(pairs):
    pairs = [(a, b) for a, b in pairs if a is not None]
    return {"rounds": len(pairs), "surplus": sum(a for a, _ in pairs), "optimum": sum(b for _, b in pairs),
            "pct": round(100 * sum(a for a, _ in pairs) / sum(b for _, b in pairs), 2) if pairs else None}


def summary(rows, models):
    out = {"pure": {m: pct([(r["pure"][m], r["optimum"]) for r in rows]) for m in models},
           "mixed": pct([(x["surplus"], r["optimum"]) for r in rows for x in r["mixed"]]),
           "odd": {k: pct([(r["odd"][k], r["optimum"]) for r in rows]) for k in rows[0]["odd"]},
           "uniform": {k: pct([(r["uniform"][k], r["optimum"]) for r in rows]) for k in rows[0]["uniform"]}}
    # a mixed round next to the mean of the rounds of its models alone, weighted by how many buyers each model has
    pairs = []
    for r in rows:
        for x in r["mixed"]:
            alone = [r["pure"][m] for m in x["who"]]
            if x["surplus"] is not None and None not in alone:
                pairs.append((x["surplus"], sum(alone) / len(alone), r["optimum"]))
    out["mixedAgainstAlone"] = {"draws": len(pairs), "mixedPct": round(100 * sum(a for a, _, _ in pairs) / sum(o for _, _, o in pairs), 2),
                                "alonePct": round(100 * sum(b for _, b, _ in pairs) / sum(o for _, _, o in pairs), 2),
                                "mixedBelowAlone": sum(a < b for a, b, _ in pairs)}
    return out


def main(argv):
    if len(argv) != 3:
        print(__doc__, file=sys.stderr)
        return 2
    result = run(Path(argv[0]), Path(argv[1]))
    Path(argv[2]).write_text(json.dumps(result, indent=1, sort_keys=True) + "\n", newline="\n")
    print(json.dumps(result["summary"], indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
