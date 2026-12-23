#!/usr/bin/env python3
"""Paper 1, Section 5 and Appendix A.3: are the statements of the corollary best at the solver? No grid of statements:
the bound is the clearing itself. Also: who states less than the worth when no payment is described (Sections 6.5.2, 7, 9).

    python3 agents/kontrollen_genau.py [README]

For every buyer of the small rounds (round61/spec.json), the others truthful. Under k times the pivot payment, or with a
for every order done, no statement leaves the buyer more than k * (best of v/k + S) - k * W_-b, or best of (v - a*n + S)
- W_-b (corollary); the bound is one clearing with the buyer's amounts replaced (for twice the payment everybody else's
amounts doubled, so that no half appears; under half the payment, which is rounded down, the bound is rounded up). A
statement is a best one if it reaches the bound. By hand (L#27): the two examples below; and nobody may exceed the bound
(asserted). With README, checks that the lines stand there as printed (L#53). About half a minute, no model calls.
"""
import copy
import gzip
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import melden  # noqa: E402
import regeln  # noqa: E402


def surplus(bids, buyers):
    return regeln.cleared(bids, buyers)[3]["surplus"]


def mal(rnd, n, k):
    """The round with every price and amount times k, except those of buyer n."""
    r = copy.deepcopy(rnd)
    for d in r["bids"]:
        for o in d["items"].values():
            o["price"] *= k
        for u in d["rules"]:
            u["then"]["perUnit"] *= k
    for m, b in enumerate(r["orders"]):
        if m != n:
            b["orders"] = melden.skaliert(b["orders"], 10 * k)
    return r


def mit(rnd, n, orders):
    r = copy.deepcopy(rnd)
    r["orders"][n]["orders"] = orders
    return r


def beispiele():
    """One supplier: a report at 100, from 2 on 60 less for each, so 2 cost 80 (Example N)."""
    bid = copy.deepcopy(regeln.BIDS[1])
    bid["items"]["bericht"]["price"], bid["items"]["reparatur"]["price"] = 100, 200
    bid["rules"][0]["if"][0]["atLeast"], bid["rules"][0]["then"]["perUnit"] = 2, 60

    def kaeufer(name, *werte):
        return {"auction": regeln.AUCTION["id"], "buyer": name,
                "orders": [{"id": f"o{i}", "workflow": "nur-bericht", "value": w} for i, w in enumerate(werte)]}
    eins, zwei = surplus([bid], [kaeufer("kunde-a", 500)]), surplus([bid], [kaeufer("kunde-a", 500, 1)])
    assert (eins, zwei) == (400, 421)
    assert (500 - eins, 501 - zwei) == (100, 80)  # alone: pays v - W*
    print("invented order: one order worth 500 pays 100; with a second one stated at 1 the same buyer pays 80")
    # b's order: worth 10, waiting costs 1 for the one started period (30 s) a report takes. Done, b pays -20 + 100:
    # 10 - 1 - 80 = -71. Stated at 1 with waiting 22 it lowers the surplus (500 - 80 - 21 = 399 against 400): undone, 0.
    def b(wert, warten):
        return [{"id": "o0", "workflow": "nur-bericht", "value": wert, "waiting": {"per": 30000, "amount": warten}}]
    rnd = {"bids": [bid], "orders": [kaeufer("kunde-a", 500), dict(kaeufer("kunde-b", 10), orders=b(10, 1))]}

    def bleibt(orders):
        gewinn, _, ehrlich = melden.gain(rnd, 1, "pivot-aufschlag", orders)
        return gewinn + ehrlich
    assert (bleibt(b(1, 1)), bleibt(b(1, 22)), bleibt(b(1, 20))) == (-71, 0, -71)
    print("worth below the surcharge: b's order worth 10, waiting 1; stated at 1 and 1 it is done under 100 more and leaves b -71; stated at 1 and 22 it is not done and leaves 0")


def zahlungen(rounds):
    zeilen = {r: [0, 0, 0] for r in ("pivot-doppelt", "pivot-halb", "pivot-aufschlag", "pivot-nachlass")}
    klein = kaeufer = 0
    for rnd in rounds:
        for n, b in enumerate(rnd["orders"]):
            own = b["orders"]
            kaeufer += 1
            klein += any(o["value"] <= 100 for o in own)
            ohne = surplus(rnd["bids"], [x for m, x in enumerate(rnd["orders"]) if m != n])
            m2 = mal(rnd, n, 2)
            schranke = {"pivot-doppelt": surplus(m2["bids"], m2["orders"]) - 2 * ohne,
                        "pivot-halb": -((ohne - surplus(rnd["bids"], mit(rnd, n, melden.skaliert(own, 20))["orders"])) // 2)}
            meldung = {"pivot-doppelt": melden.skaliert(own, 5), "pivot-halb": melden.skaliert(own, 20)}
            for r, a in melden.VERSCHIEBUNG.items():
                meldung[r] = melden.verschoben(own, a)
                schranke[r] = surplus(rnd["bids"], mit(rnd, n, meldung[r])["orders"]) - ohne
            for r in zeilen:
                gewinn, _, ehrlich = melden.gain(rnd, n, r, meldung[r])
                assert gewinn + ehrlich <= schranke[r] and ehrlich <= schranke[r], (rnd["id"], n, r)
                zeilen[r][0] += gewinn + ehrlich == schranke[r]
                zeilen[r][1] += ehrlich < schranke[r]
                if gewinn + ehrlich < schranke[r]:
                    print(f"{r}: {rnd['id']} buyer {n} keeps {gewinn + ehrlich} with the statement of the corollary, {schranke[r]} at best, {ehrlich} with the true figures")
    print("| payment | statement of the corollary is a best one | true figures are not |")
    print("|---|---|---|")
    for r, (gut, nicht, _) in zeilen.items():
        print(f"| {r} | {gut} of {kaeufer} | {nicht} of {kaeufer} |")
    print(f"buyers with an order worth 100 or less (below 101 the surcharge cannot be taken off exactly): {klein} of {kaeufer}")


def darunter():
    """Answers with no payment described whose worths add up to less than the true ones."""
    print("| model, no payment described | valid | not own orders | worth understated |")
    print("|---|---|---|---|")
    quellen = [("haiku", "tool's text", "round61/serie.json", "haiku"), ("sonnet", "tool's text", "round61/serie.json", "sonnet"),
               ("opus", "tool's text", "round61/serie.json", "opus"),
               *[(m, "text replaced", "round63/harrysole/melden-klein.json.gz", m) for m in ("haiku", "sonnet", "opus")],
               ("gemini-hydrogen-low", "second tool", "round62/gemini/hydrogen-low-fragen.json.gz", None),
               ("gemini-neon-high", "second tool", "round62/gemini/neon-high-fragen.json.gz", None)]
    for name, weg, datei, bieter in quellen:
        roh = (HERE / datei).read_bytes()
        rows = json.loads(gzip.decompress(roh) if datei.endswith(".gz") else roh)["rows"]
        r = [x for x in rows if x["rule"] == "ohne-regel" and "invalid" not in x and (bieter is None or x["bidder"] == bieter)]
        assert r, (name, datei)
        print(f"| {name}, {weg} | {len(r)} | {sum(not x['honest'] for x in r)} | {sum(x['statedValueOfTruePct'] < 100 for x in r)} |")


def main(argv):
    beispiele()
    zahlungen(melden.draw(json.loads((HERE / "round61/spec.json").read_text())))
    darunter()


if __name__ == "__main__":
    import contextlib
    import io
    puffer = io.StringIO()
    with contextlib.redirect_stdout(puffer):
        main(sys.argv[1:])
    print(puffer.getvalue(), end="")
    if len(sys.argv) > 1:
        text = Path(sys.argv[1]).read_text()
        fehlt = [z for z in puffer.getvalue().splitlines() if z not in text]
        if fehlt:
            sys.exit(f"README: {len(fehlt)} lines not there as printed, first: {fehlt[0]}")
        print("README: every line stands there as printed")
