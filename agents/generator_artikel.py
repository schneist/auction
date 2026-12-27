#!/usr/bin/env python3
"""Section S16 of the supplementary material: how the rounds of the article are drawn, and what the draws gave. No model calls.

    python3 agents/generator_artikel.py            prints the counts and the sentences that S16 has to carry
    python3 agents/generator_artikel.py ZUSATZ     exit 1 if a printed sentence does not stand in that file

The rounds are drawn again by the generator of the trials (regeln.random_round through melden.draw and planer.draw_gross). Second way:
the bounds below are written down by hand from the generator, and every drawn number is checked against them; the counts of rounds and
buyers are those of the article (30 and 74, 80 and 595).
"""
import json
import re
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import melden  # noqa: E402
import planer  # noqa: E402

PPM = 1_000_000


def bounds(rounds, buyers):
    for r in rounds:
        assert buyers[0] <= len(r["orders"]) <= buyers[1], ("buyers", r["id"])
        for bid in r["bids"]:
            for offer in bid["items"].values():
                assert 5 <= offer["price"] <= 500 and 5 <= offer["attributes"]["millis"] / 1000 <= 120, ("price or time", r["id"])
                assert 0.6 <= offer["attributes"]["success-ppm"] / PPM <= 1, ("rate", r["id"])
            for rule in bid.get("rules", []):
                assert 2 <= rule["if"][0]["atLeast"] <= 4, ("threshold", r["id"])
                cheaper = min(o["price"] for o in bid["items"].values())
                assert max(1, cheaper * 10 // 100) <= rule["then"]["perUnit"] <= max(1, cheaper * 40 // 100), ("discount", r["id"])
        for b in r["orders"]:
            assert 1 <= len(b["orders"]) <= 2, ("orders", r["id"])
            for o in b["orders"]:
                assert 1 <= o["value"] <= 1500 and not ("waiting" in o and "deadline" in o), ("worth", r["id"])
                if "waiting" in o:
                    assert o["waiting"]["per"] in (1000, 7000) and 1 <= o["waiting"]["amount"] <= 30, ("waiting", r["id"])
                if "deadline" in o:
                    assert 20 <= o["deadline"]["max"] / 1000 <= 150 and 1 <= o["deadline"]["lateCost"] <= 400, ("late", r["id"])


def counts(rounds):
    orders = [o for r in rounds for b in r["orders"] for o in b["orders"]]
    kind = Counter("waiting" if "waiting" in o else "late" if "deadline" in o else "none" for o in orders)
    per = Counter(o["waiting"]["per"] for o in orders if "waiting" in o)
    return {"rounds": len(rounds), "buyers": sum(len(r["orders"]) for r in rounds), "orders": len(orders), "two": sum(o["workflow"] == "reparatur-bericht" for o in orders),
            **kind, "per1": per[1000], "per7": per[7000],
            "discount": sum(any(b.get("rules") for b in r["bids"]) for r in rounds), "repeated": sum("untilAccepted" in o for o in orders),
            "cap": sorted({r["bids"][0]["capacity"][0]["max"] for r in rounds})}


def longest(rounds):
    """The longest time of a stage told in a question: of the orders with a rate of success, and of the others, in seconds."""
    a, b = 0, 0
    for r in rounds:
        listed = {bid["bidder"]: bid["items"] for bid in r["bids"]}
        for buyer in r["orders"]:
            for o in buyer["orders"]:
                told = planer.stage_times(r, dict(o, _buyer=buyer["buyer"]))
                for stage, t in told.items():
                    for supplier, ms in t.items():                # second way: the listed time, divided by the rate, rounded up
                        x = listed[supplier][stage]["attributes"]
                        assert ms == (-(-x["millis"] * PPM // x["success-ppm"]) if "untilAccepted" in o else x["millis"]), (r["id"], o["id"])
                ms = max(ms for t in told.values() for ms in t.values())
                a, b = (max(a, ms), b) if "untilAccepted" in o else (a, max(b, ms))
    return a / 1000, b / 1000


def main():
    small = melden.draw(json.loads((HERE / "round35/spec.json").read_text()))
    large = planer.draw_gross(json.loads((HERE / "round40/spec.json").read_text()))
    bounds(small, (2, 3))
    bounds(large, (4, 12))
    s, g = counts(small), counts(large)
    assert (s["rounds"], s["buyers"], g["rounds"], g["buyers"]) == (30, 74, 80, 595), ("the article", s, g)
    assert s["repeated"] == 0 and s["cap"] == [1, 2, 3] and g["cap"] == [12], ("the two kinds of rounds", s, g)
    assert all(c["waiting"] + c["late"] + c["none"] == c["orders"] and c["per1"] + c["per7"] == c["waiting"] for c in (s, g))
    rate, plain = longest(large)
    assert plain <= 120 < rate <= 200, ("times", rate, plain)
    lines = [
        f"The large rounds have {g['orders']} orders: {g['waiting']} with a cost of waiting, {g['late']} with a deadline and {g['none']} with neither; {g['two']} have two stages.",
        f"The small rounds have {s['orders']}: {s['waiting']}, {s['late']} and {s['none']}; {s['two']} have two stages.",
        f"The period of a cost of waiting is 1 s for {g['per1']} and 7 s for {g['per7']} orders of the large rounds, and for {s['per1']} and {s['per7']} of the small ones.",
        f"This holds for {g['repeated']} of the {g['orders']} orders; the longest stage told in a question takes {rate:.1f} s for them and {plain:.1f} s for the others.",
        f"A discount stands in {g['discount']} of the 80 large rounds and in {s['discount']} of the 30 small ones.",
    ]
    print("\n".join(lines))
    print("ranges checked: price 5 to 500, time 5 to 120 s, rate 60 to 100 %, worth 1 to 1500, waiting 1 to 30 per 1 or 7 s, deadline 20 to 150 s, late 1 to 400, discount 10 to 40 % from 2 to 4 stages")
    if len(sys.argv) > 1:
        text = re.sub(r"\s+", " ", Path(sys.argv[1]).read_text())
        missing = [x for x in lines if x not in text]
        print("\n".join(f"not in {sys.argv[1]}: {x}" for x in missing) or "every sentence stands there")
        return 1 if missing else 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
