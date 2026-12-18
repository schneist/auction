#!/usr/bin/env python3
"""Trial 62: where the loss of the eight models comes from, when all buyers of a round state at once.

    python3 agents/zerlegung_verlust.py rechnen FRAGEN RUNS OUT RULE [MODEL ...] [--je-gruppe N]
    python3 agents/zerlegung_verlust.py tabelle OUT RULE [README]

FRAGEN: the questions of trial 42 (`melden_gross.py fragen`); RUNS: the answers of trial 62 (RUNS/<model>/<case>/run-<i>);
the valid round-runs come from agents/round62/large/<model>-v42.json.gz. For every round-run in which every buyer gave a
valid answer, the round is cleared three times besides the optimum: with the statements as given (S), with the stated
worths and the true costs of waiting and of being late (W), and with the true worths and the stated costs of time (T).
The loss is the optimum less the true surplus of the clearing. The loss of S is split into the part of the worths (W),
the part of the costs of time (T) and the rest, S - W - T (both together); the three parts add up to S (L#62).

Checks (L#27, L#33): S equals the surplus of the same round-run in the melden.json of trial 62 (a second way); no
clearing is worth more than the optimum. Writes OUT/<model>-<RULE>.jsonl,
one line per round-run with the seconds it took, and continues where a line is there (L#49). With --je-gruppe N
at most N new round-runs per setting of the rounds and model: a sample to measure the duration (L#45, L#54). `tabelle` prints per model
the losses in % of the optimum, summed over the round-runs, and their sum; the last row sums the round-runs of all
models that are there (weighted by the optimum), next to the rows per model (L#66). With README, checks that the
table stands there as printed (L#53).
"""
import copy
import gzip
import json
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import melden_gross as mg  # noqa: E402
import planer  # noqa: E402
import regeln  # noqa: E402

MODELS = ["kimi-k2.5", "glm-5", "deepseek-v3.2", "qwen3-235b", "nova-pro", "mistral-large-3", "gpt-oss-120b", "gemma3-27b"]


def nur_werte(true, stated):
    """The stated worths, every cost of time as it is."""
    out = []
    for t, s in zip(true, stated):
        o = copy.deepcopy(t)
        o["value"] = s["value"]
        out.append(o)
    return out


def nur_zeit(true, stated):
    """The true worths, the costs of time as stated (a cost stated as 0 is no cost, as in melden.stated_orders)."""
    out = []
    for t, s in zip(true, stated):
        o = copy.deepcopy(s)
        o["value"] = t["value"]
        out.append(o)
    return out


def wahrer_ueberschuss(rnd, bid_data, orders, variant):
    _, _, _, award2 = mg.cleared(bid_data, variant)
    return sum(regeln.own_gain(e.buyer, t, award2, 0) for e, t in orders) - award2["total"]


def rechnen(fragen, runs, out, rule, models, limit):
    data = json.loads((fragen / "cases.json").read_text())
    for item in regeln.AUCTION["items"]:
        item["quantity"] = data["quantity"]
    out.mkdir(parents=True, exist_ok=True)
    for m in models:
        melden = json.loads(gzip.open(HERE / "round62" / "large" / f"{m}-v42.json.gz").read())
        valid = {(r["case"], r["run"]) for r in melden["rows"] if r["bidder"] == m and "invalid" not in r}
        joint = {(j["round"], j["run"]): j for j in melden["joint"] if j["bidder"] == m and j["rule"] == rule}
        ziel = out / f"{m}-{rule}.jsonl"
        fertig = set()
        if ziel.exists():
            fertig = {(z["round"], z["run"]) for z in map(json.loads, ziel.read_text().splitlines())}
        n = {}
        with ziel.open("a") as f:
            for rnd in data["rounds"]:
                auction, bids, orders, award = mg.cleared(rnd["bids"], rnd["orders"])
                cases = [f"{rnd['id']}-k{k}-{rule}" for k in range(len(rnd["orders"]))]
                for run in ("run-1", "run-2", "run-3"):
                    if (rnd["id"], run) in fertig or not all((c, run) in valid for c in cases):
                        continue
                    g = planer.config_of(rnd)
                    if limit is not None and n.get(g, 0) >= limit:
                        continue
                    t0 = time.time()
                    stated = copy.deepcopy(rnd["orders"])
                    for k, c in enumerate(cases):
                        text = json.loads((runs / m / c / run / "result.json").read_text())["result"]
                        stated[k]["orders"] = mg.stated_of(data, rule, rnd["orders"][k]["orders"], text)[0]
                    w = copy.deepcopy(rnd["orders"])
                    z = copy.deepcopy(rnd["orders"])
                    for k in range(len(rnd["orders"])):
                        w[k]["orders"] = nur_werte(rnd["orders"][k]["orders"], stated[k]["orders"])
                        z[k]["orders"] = nur_zeit(rnd["orders"][k]["orders"], stated[k]["orders"])
                    bid_data = mg.bids_of(rnd, rule)
                    opt = award["surplus"]
                    s = wahrer_ueberschuss(rnd, bid_data, orders, stated)
                    sw = wahrer_ueberschuss(rnd, bid_data, orders, w)
                    sz = wahrer_ueberschuss(rnd, bid_data, orders, z)
                    j = joint[(rnd["id"], run)]
                    assert s == j["surplus"] and opt == j["honestSurplus"], ("second way: melden.json", m, rnd["id"], run, s, j["surplus"])
                    assert max(s, sw, sz) <= opt, ("a clearing above the optimum", m, rnd["id"], run)
                    zeile = {"model": m, "round": rnd["id"], "run": run, "group": planer.config_of(rnd), "optimum": opt,
                             "S": opt - s, "W": opt - sw, "T": opt - sz, "sekunden": round(time.time() - t0, 2)}
                    f.write(json.dumps(zeile) + "\n")
                    f.flush()
                    n[g] = n.get(g, 0) + 1


def tabelle(out, rule, readme=None):
    t = ["| model | round-runs | loss, % of optimum | of it: worths | costs of time | both together | sum of the parts |",
         "|---|---|---|---|---|---|---|"]
    alle = []
    for m in MODELS + ["all"]:
        if m == "all":
            z = alle
        else:
            ziel = out / f"{m}-{rule}.jsonl"
            if not ziel.exists():
                continue
            z = [json.loads(x) for x in ziel.read_text().splitlines()]
            alle += z
        o = sum(x["optimum"] for x in z)
        S, W, T = (sum(x[k] for x in z) for k in ("S", "W", "T"))
        rest = S - W - T
        p = lambda v: f"{100 * v / o:.2f}"  # noqa: E731
        t.append(f"| {m} | {len(z)} | {p(S)} | {p(W)} | {p(T)} | {p(rest)} | {p(W + T + rest)} |")
    print("\n".join(t))
    if readme:
        missing = [line for line in t if line not in Path(readme).read_text()]
        if missing:
            print(f"README: {len(missing)} lines not there as printed, first: {missing[0]}", file=sys.stderr)
            return 1
        print("README: the table stands there as printed")
    return 0


def main(argv):
    if len(argv) >= 5 and argv[0] == "rechnen":
        limit = None
        if "--je-gruppe" in argv:
            i = argv.index("--je-gruppe")
            limit = int(argv[i + 1])
            argv = argv[:i] + argv[i + 2:]
        rechnen(Path(argv[1]), Path(argv[2]), Path(argv[3]), argv[4], argv[5:] or MODELS, limit)
        return 0
    if len(argv) in (3, 4) and argv[0] == "tabelle":
        return tabelle(Path(argv[1]), argv[2], argv[3] if len(argv) == 4 else None)
    print(__doc__, file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
