"""What the choice is worth (trial 24): the provider's large model, the provider's menu, an own harness, an own model.

  wahl.py SPEC OUT    SPEC (json, see round24/spec.json), OUT (json)

Run from the repository root. Positional paths only. Exit codes: 0 ok, 1 invalid input, 2 wrong usage.

A calculation, no solver and no runs, on the lots of schnitt.py (trial 22): whole orders at the cost and
seconds measured with each model's own loop (trial 20), stage lots as a hard and an easy part with an
assumed share of work added by the cut, assumed rates at which the smaller models get the hard part
accepted. Three orders arrive together; the sum is payments plus waiting, mean over the profiles of a
set (SPEC.waiting.profileSets: orders whose time is dear, orders whose time is cheap).

The model run by the buyer himself is one more bidder. Its cost is that of the machine, not a price per
token: SPEC.selfHosted gives the hourly rate of a cluster and a fitted latency function (source there).
An order by it takes  turns x prefill(x) + y x decode(x, batch)  seconds for the turns, the context per
turn x and the tokens written y that `tokensLike` needed in trial 20 (no cache between turns), and costs
those seconds at the hourly rate, divided by the batch and by the utilization: the machine is paid for
whether it works or not. Its rate on the hard part is that of `rateLike`. Not measured: whether such a
model does these tasks at all.

Five buyers:
  large         every order as a whole to the provider's large model
  menu          every order as a whole to the cheapest of the provider's models (payments and waiting)
  own model     every order as a whole to the model he runs himself
  harness       whole orders and stage lots over the provider's models
  harness+own   the same with the own model as a further bidder

Scenarios: the provider's prices times a factor (the own model's cost stays), and the large model free,
rationed to one lot at a time, or gone.
"""

from __future__ import annotations

import itertools
import math
import json
import sys
from pathlib import Path

from schnitt import best


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print(__doc__, file=sys.stderr)
        return 2
    path = Path(argv[0])
    spec = json.loads(path.read_text(encoding="utf-8"))
    large, own, per_hour = spec["large"], spec["selfHosted"], spec["waiting"]["usdPerHour"]
    cells = json.loads((path.parent / spec["whole"]).read_text(encoding="utf-8"))["cells"]
    tasks = list(spec["shares"])
    if any(c["accepted"] != c["runs"] or "tokens" not in c for c in cells):
        print("error: SPEC.whole needs every run accepted and the token counts", file=sys.stderr)
        return 1
    whole = {t: {c["bidder"]: (c["cost"]["mean"], c["seconds"]["mean"]) for c in cells if c["task"] == t} for t in tasks}
    share = {}
    for t in tasks:
        a = json.loads((path.parent / spec["shares"][t] / "attributes.json").read_text(encoding="utf-8"))[large]
        hard = max(a, key=lambda s: a[s]["costPerAttempt"])
        share[t] = (a[hard]["costPerAttempt"] / sum(v["costPerAttempt"] for v in a.values()),
                    a[hard]["secondsPerAttempt"] / sum(v["secondsPerAttempt"] for v in a.values()))
    lat = own["latency"]
    own_seconds = {}
    for t in tasks:
        c = next(c for c in cells if c["task"] == t and c["bidder"] == own["tokensLike"])
        x = c["tokens"]["inputSide"] / c["turns"]
        own_seconds[t] = (c["turns"] * (lat["a"] * x * x + lat["b"] * x + lat["c"])
                          + c["tokens"]["output"] * (lat["d"] + lat["e"] * own["batch"] + lat["f"] * own["batch"] * x), x)
    provider = sorted(whole[tasks[0]])

    def lots(t, rates, cut, factor, bidders, util, stages):
        offer = {b: (whole[t][b][0] * factor, whole[t][b][1]) for b in bidders if b != own["name"]}
        if own["name"] in bidders:
            sec = own_seconds[t][0]
            offer[own["name"]] = (sec * own["usdPerHour"] / 3600 / own["batch"] / util, sec)
        rate = {b: 1.0 if b == large else rates[0] if b in ("haiku", own["name"]) else rates[1] for b in offer}
        hc, hs = share[t]
        out = [((b, c / rate[b], s / rate[b]),) for b, (c, s) in offer.items() if rate[b] > 0]
        if stages:
            for b1, b2 in itertools.product(offer, repeat=2):
                if rate[b1] > 0:
                    out.append(((b1, hc * offer[b1][0] * (1 + cut) / rate[b1], hs * offer[b1][1] * (1 + cut) / rate[b1]),
                                (b2, (1 - hc) * offer[b2][0] * (1 + cut), (1 - hs) * offer[b2][1] * (1 + cut))))
        return out

    sets = {}
    for name, profiles in spec["waiting"]["profileSets"].items():
        sets[name] = []
        for counts in profiles:
            ways = list(itertools.permutations(counts))
            if len(ways) != math.factorial(len(counts)):
                print("error: a profile of waiting machines does not count with all its orders (weights of the profiles differ)", file=sys.stderr)
                return 1
            sets[name] += [[c * per_hour / 3600 for c in way] for way in ways]
    rows = []
    for (time, ways), rates, factor, state, cut, util in itertools.product(sets.items(), spec["rates"], spec["providerPrice"], spec["largeModel"], spec["cut"], own["utilization"]):
        models = [b for b in provider if not (state == "out" and b == large)]
        at_once = 1 if state == "one" else len(tasks) * 2
        buyers = {"large": ([large] if state != "out" else [], False), "menu": (models, False), "ownModel": ([own["name"]], False),
                  "harness": (models, True), "harnessOwn": (models + [own["name"]], True)}
        row = {"time": time, "haiku": rates[0], "sonnet": rates[1], "providerPrice": factor, "largeModel": state, "cut": cut, "utilization": util}
        for name, (bidders, stages) in buyers.items():
            options = [lots(t, rates, cut, factor, bidders, util, stages) for t in tasks]
            if any(not o for o in options):
                row[name] = None  # no bidder gets these orders accepted
                continue
            total = used = 0.0
            for r in ways:
                b = best(options, r, at_once, large)
                total += b[0]
                used += b[1]
            row[name] = round(total / len(ways), 4)
            if name == "harnessOwn":
                row["largeLots"] = round(used / len(ways), 2)
        rows.append(row)
    cheapest = min(provider, key=lambda b: sum(whole[t][b][0] for t in tasks))
    even = {str(u): round(sum(own_seconds[t][0] for t in tasks) * own["usdPerHour"] / 3600 / own["batch"] / u / sum(whole[t][cheapest][0] for t in tasks), 1)
            for u in own["utilization"]}
    out = Path(argv[1])
    out.parent.mkdir(parents=True, exist_ok=True)
    doc = {"ownModelAsDearAs": {"model": cheapest, "atProviderPriceTimes": even},
           "ownModel": {t: {"seconds": round(own_seconds[t][0], 1), "contextPerTurn": round(own_seconds[t][1]),
                            "usdAtFullUse": round(own_seconds[t][0] * own["usdPerHour"] / 3600 / own["batch"], 4)} for t in tasks},
           "rows": rows}
    out.write_text(json.dumps(doc, indent=1) + "\n", encoding="utf-8")
    print("own model per order (seconds, context per turn, USD at full use):", doc["ownModel"])
    print(f"money only: the own model costs what {cheapest} costs at the provider's prices times", even, "(by utilization)")
    print("time  haiku sonnet price large  cut  use    large     menu  own model  harness  harness+own")
    for r in rows:
        f = lambda k: "      - " if r[k] is None else f"{r[k]:8.4f}"
        print(f"{r['time']:5} {r['haiku']:5} {r['sonnet']:6} {r['providerPrice']:5} {r['largeModel']:5} {r['cut']:4} {r['utilization']:4} {f('large')} {f('menu')} {f('ownModel')}  {f('harness')} {f('harnessOwn')}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
