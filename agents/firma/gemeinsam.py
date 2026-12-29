"""Shared by K1 and K2 of the trial „Firma und Sparten“ (ase knowledge/o71/plan-folgeartikel.md, 3.5): the rounds of plan.json,
and what a buyer states who follows the note that asks for the opposite. No model calls.

Fassung W: the cost of waiting of every order that has one, times the step, rounded up. Fassung V: the worth of every order times
the step, rounded down, at least 1. Whole numbers, as the exchange takes them; so a statement is never on the wrong side of the truth.
The cost of being late is not a cost of waiting and stays."""
import json
import sys
from fractions import Fraction
from pathlib import Path

A = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(A.parent), str(A)]
import melden  # noqa: E402
import melden_gross  # noqa: E402
import regeln  # noqa: E402

FIRMA = A / "firma"
PLAN = json.loads((FIRMA / "plan.json").read_text())
STUFEN = {"W": PLAN["k1"]["wartekosten_mal"], "V": PLAN["k1"]["wert_mal"]}
MITTE = {"W": PLAN["k1"]["mittlere_stufe"]["wartekosten_mal"], "V": PLAN["k1"]["mittlere_stufe"]["wert_mal"]}


def hat_wartekosten(orders):
    return any("waiting" in o for o in orders)


def meldet(orders, fassung, mal):
    """The orders as stated by a buyer that follows the note in this Fassung at this step."""
    m, out = Fraction(str(mal)), []
    for o in orders:
        o = dict(o)
        if fassung == "W" and "waiting" in o:
            x = o["waiting"]["amount"] * m
            o["waiting"] = dict(o["waiting"], amount=-(-x.numerator // x.denominator))
        if fassung == "V":
            x = o["value"] * m
            o["value"] = max(1, x.numerator // x.denominator)
        out.append(o)
    return out


def runden():
    """{"gross": the 80 large rounds, "klein": the 30 small ones}, counted against plan.json."""
    gross = json.loads((A / "round76/ohne.json").read_text())
    r = {"gross": melden_gross.planer.draw_gross(json.loads((A.parent / gross["round40"]).read_text())),
         "klein": melden.draw(json.loads((A / "round74/spec.json").read_text()))}
    for satz, rr in r.items():
        k = [b["orders"] for x in rr for b in x["orders"]]
        assert len(k) == PLAN["runden"][satz]["kaeufer"] and sum(map(hat_wartekosten, k)) == PLAN["k1"]["kaeufer_mit_wartekosten"][satz], (satz, "not the buyers of plan.json")
    return r


def tausend(x):
    return f"{x:,}".replace(",", " ")
