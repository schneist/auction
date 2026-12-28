#!/usr/bin/env python3
"""Searches the solver for a counterexample to the sentences of the article about the three payment rules (ase L#142: "gains by
any statement that gets it served" stood eleven days in the draft and is false once waiting costs something).

    python3 agents/gegenbeispiele.py [README]    with README: exit 1 if the rows of its table do not stand there as printed (ase L#53)

For every buyer of the small rounds (round61/spec.json) and every statement of the grid there (the worths times 0.1 to 2, the costs
of time times 0 to 2) it clears and settles, once with the others truthful and once with every other buyer's amounts times a random
factor of 0.1 to 3 (seeded per round). Printed, with the cases that could have shown the opposite:
  1  pivot: no statement leaves the buyer more than the truth (Proposition 1a, "whatever the others state")
  2  list prices: a buyer whose one order is left out when it tells the truth gains exactly by the statements that get the order
     done at a payment below its worth net of its costs of time. Beside it the old sentence ("any statement that gets it done"):
     the search must find its counterexamples, or it finds nothing at all. For these buyers the grid also crosses worths times 1 to 10
     with costs of time times 0, 0.5 and 1.
  3  pay-as-bid and list prices: some statement of some buyer does better than the truth
A grid finds counterexamples, it does not prove that there is none: for 1 the proof is Appendix A. By hand (L#27): the gain is
computed here from the award and compared with melden.gain (pivot, pay-as-bid) for the first round. Exit 1 if a sentence
fails. No model calls; about 20 s.
"""
import copy
import json
import random
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import melden  # noqa: E402
import melden_gross  # noqa: E402
import regeln  # noqa: E402

SPEC = json.loads((HERE / "round61/spec.json").read_text())
RULES = ("pivot", "pay-as-bid", "list-price")


def utilities(rnd, stated, n):
    """What the award for the statements leaves buyer n in its true worth, by rule; and how its orders stand."""
    auction, bids, orders, award = regeln.cleared(rnd["bids"], stated)
    true = regeln.load(rnd["bids"], rnd["orders"])[2][n][1]
    name = orders[n][0].buyer
    pays = {r: melden.abrechnen(auction, bids, orders, award, r)["buyers"][n]["payment"] for r in RULES[:2]}
    pays["list-price"] = melden_gross.list_payment(rnd, name, award)
    net = regeln.own_gain(name, true, award, 0)
    return {r: net - pays[r] for r in RULES}, net, pays, [x["accepted"] for x in award["orders"] if x["buyer"] == name]


def crossed(orders):
    for v in (10, 12, 15, 20, 30, 50, 100):
        for w in (0, 5, 10):
            timed = list(regeln.statements(orders, [], [w]))
            yield [dict(o, value=o["value"] * v // 10) for o in (timed[0] if timed else orders)]


def one(job):
    rnd, n, false = job
    rng = random.Random(f"142-{rnd['id']}-{n}")
    data = copy.deepcopy(rnd["orders"])
    if false:
        data = [b if m == n else dict(b, orders=melden.skaliert(b["orders"], rng.randint(1, 30))) for m, b in enumerate(data)]
    truth, _, _, done = utilities(rnd, data, n)
    out = {"pivot": [0, 0], "gain": {r: 0 for r in RULES[1:]}, "done": 0, "below": [0, 0], "above": [0, 0]}
    left_out = len(done) == 1 and not done[0]
    own = rnd["orders"][n]["orders"]
    for s in [*regeln.statements(own, SPEC["valueTenths"], SPEC["waitingTenths"]), *(crossed(own) if left_out else ())]:
        u, net, pays, now = utilities(rnd, [dict(b, orders=s) if m == n else b for m, b in enumerate(data)], n)
        out["pivot"][0] += 1
        out["pivot"][1] += u["pivot"] > truth["pivot"]
        for r in RULES[1:]:
            out["gain"][r] |= u[r] > truth[r]
        if left_out and now[0]:
            kind = "below" if pays["list-price"] < net else "above"
            out[kind][0] += 1
            out[kind][1] += u["list-price"] > truth["list-price"]
    if not false and rnd["id"].endswith("-0"):        # the other way: melden.gain
        s = next(regeln.statements(rnd["orders"][n]["orders"], SPEC["valueTenths"], SPEC["waitingTenths"]))
        u = utilities(rnd, [dict(b, orders=s) if m == n else b for m, b in enumerate(data)], n)[0]
        assert all(melden.gain(rnd, n, r, s)[0] == u[r] - truth[r] for r in RULES[:2]), ("two ways", rnd["id"], n)
    out["left_out"] = left_out
    return out


def main(argv):
    if len(argv) > 1 or argv and not Path(argv[0]).is_file():
        print(__doc__, file=sys.stderr)
        return 2
    rounds = melden.draw(SPEC)
    bad, cases, table = 0, [0, 0], []
    for false in (False, True):
        jobs = [(r, n, false) for r in rounds for n in range(len(r["orders"]))]
        with ProcessPoolExecutor(4) as ex:
            rows = list(ex.map(one, jobs, chunksize=2))
        s = lambda k, i: sum(x[k][i] for x in rows)  # noqa: E731
        print(f"the others {'state random multiples' if false else 'truthful'}: {len(rows)} buyers, {s('pivot', 0)} statements")
        print(f"  1 pivot: better than the truth in {s('pivot', 1)} of {s('pivot', 0)}")
        print(f"  2 list prices: {sum(x['left_out'] for x in rows)} buyers with one order, left out when they tell the truth; {s('below', 0) + s('above', 0)} statements get it done; "
              f"payment below the worth net of time: {s('below', 1)} of {s('below', 0)} gain; not below: {s('above', 1)} of {s('above', 0)} gain")
        print("  3 some statement beats the truth: " + ", ".join(f"{r} for {sum(x['gain'][r] for x in rows)} of {len(rows)} buyers" for r in RULES[1:]))
        bad += s("pivot", 1) + (s("below", 1) != s("below", 0)) + s("above", 1) + any(not sum(x["gain"][r] for x in rows) for r in RULES[1:])
        table.append(f"| {'random multiples' if false else 'truthful'} | {s('pivot', 1)} of {s('pivot', 0)} | {s('below', 1)} of {s('below', 0)} | {s('above', 1)} of {s('above', 0)} | "
                     + " | ".join(f"{sum(x['gain'][r] for x in rows)} of {len(rows)}" for r in RULES[1:]) + " |")
        cases = [cases[0] + s("below", 0), cases[1] + s("above", 0)]
    bad += not all(cases)                                                    # no case, no search
    print("no counterexample to 1 and 2; examples for 3; the old sentence has some" if not bad else "A SENTENCE FAILS or has no case")
    print(*table, sep="\n")
    if argv:
        lack = [r for r in table if r not in Path(argv[0]).read_text()]
        print("README: " + ("; ".join(lack) + " not there" if lack else "every row stands there"))
        bad += len(lack)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
