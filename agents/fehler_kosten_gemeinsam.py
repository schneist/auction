#!/usr/bin/env python3
"""What a statement other than the true one costs its agent under the pivot rule when the OTHERS state what they stated. No model calls.

    python3 agents/fehler_kosten_gemeinsam.py SERIE OUT [ROUND ...]   one file a round in OUT; a second start does what is missing
    python3 agents/fehler_kosten_gemeinsam.py packen OUT              the rounds of OUT in one file, fehler_kosten_gemeinsam.json.gz
    python3 agents/fehler_kosten_gemeinsam.py tabelle                 the table from that file

From the review session (ase `knowledge/o71/kosten-eigener-fehler-gemeinsam.py`, b9a97f7), with this repository's paths; computed again
here with the same table. SERIE: v62/serie of v62.tgz (branch rohdaten). Every round-run of the 80 large rounds
with every answer valid; every buyer in it whose statement is not its own orders. Its result with its statement less that with its
true orders, the others stating the same both times. The surplus without the buyer is in both payments and cancels, so
  result(s) = own(award(s)) + W(s) - own stated part of W(s),   own() with the true figures.
Checks: the result with the true orders is never below the one with the statement (the truth is a best answer); the surplus of the round
is that stored for trial 62; with the others stating their TRUE orders the same function gives the stored gain. Exit 1 if not.
"""
import gzip
import json
import random
import statistics
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

A = Path(__file__).resolve().parent
KEPT = A / "fehler_kosten_gemeinsam.json.gz"
SERIE, OUT = Path(sys.argv[1] if len(sys.argv) > 2 else ".").resolve(), Path(sys.argv[2] if len(sys.argv) > 2 else ".").resolve()
sys.path[:0] = [str(A.parent), str(A)]
import melden  # noqa: E402
import planer  # noqa: E402
import regeln  # noqa: E402

M = "kimi-k2.5 glm-5 deepseek-v3.2 qwen3-235b nova-pro mistral-large-3 gpt-oss-120b gemma3-27b".split()
SPEC = json.loads((A / "round40/spec.json").read_text())


def one_round(rnd):
    t0 = time.time()
    for item in regeln.AUCTION["items"]:
        item["quantity"] = SPEC["quantity"]
    true = [o for _, o in regeln.load(rnd["bids"], rnd["orders"])[2]]
    cache = {}

    def clear(data):
        key = json.dumps(data, sort_keys=True)
        if key not in cache:
            _, _, orders, award = regeln.cleared(rnd["bids"], data)
            cache[key] = orders, award
        return cache[key]

    def result(data, n):
        orders, award = clear(data)
        name = orders[n][0].buyer
        return regeln.own_gain(name, true[n], award, 0) + award["surplus"] - regeln.own_gain(name, orders[n][1], award, 0)

    rows = []
    for m in M:
        d = json.loads(gzip.decompress((A / f"round62/large/{m}-v42.json.gz").read_bytes()))
        stored = {(r["case"], r["run"]): r for r in d["rows"] if r["rule"] == "pivot" and r["round"] == rnd["id"]}
        for j in d["joint"]:
            if j["rule"] != "pivot" or j["round"] != rnd["id"]:
                continue
            said = []
            for n, b in enumerate(rnd["orders"]):
                s = melden.stated_orders(b["orders"], json.loads((SERIE / m / f"{rnd['id']}-k{n}-pivot" / j["run"] / "result.json").read_text())["result"])
                assert not isinstance(s, str), ("a valid answer", rnd["id"], n, s)
                said.append(dict(b, orders=s))
            orders, award = clear(said)
            assert sum(regeln.own_gain(e.buyer, t, award, 0) for (e, _), t in zip(orders, true)) - award["total"] == j["surplus"], ("the stored surplus of the round", m, rnd["id"], j["run"])
            for n, b in enumerate(rnd["orders"]):
                r = stored[f"{rnd['id']}-k{n}-pivot", j["run"]]
                if r["honest"]:
                    continue
                g = result(said, n) - result(said[:n] + [b] + said[n + 1:], n)
                assert g <= 0, ("a statement gains", m, rnd["id"], n, g)
                if j["run"] == "run-1":
                    alone = [dict(x) for x in rnd["orders"]]
                    alone[n] = said[n]
                    assert result(alone, n) - result(rnd["orders"], n) == r["gain"], ("the stored gain, taken alone", m, rnd["id"], n)
                rows.append({"model": m, "round": rnd["id"], "run": j["run"], "buyer": n, "alone": r["gain"], "together": g})
    (OUT / f"{rnd['id']}.json").write_text(json.dumps(rows))
    return rnd["id"], len(cache), time.time() - t0


def tabelle():
    rows = json.loads(gzip.decompress(KEPT.read_bytes()))
    print("| model | departing answers in complete round-runs | cost nothing, others true | cost nothing, others as stated | free alone, costly together | costly alone, free together | median cost, others as stated | share together less alone, points (95 %, rounds drawn again) |")
    print("|---|---|---|---|---|---|---|---|")
    rng, ids = random.Random(71), sorted({r["round"] for r in rows})
    for m in M + ["all eight"]:
        x = [r for r in rows if m in (r["model"], "all eight")]
        a, t = sum(r["alone"] == 0 for r in x), sum(r["together"] == 0 for r in x)
        by = {k: [0, 0] for k in ids}
        for r in x:
            by[r["round"]][0] += 1
            by[r["round"]][1] += (r["together"] == 0) - (r["alone"] == 0)
        v = []
        for _ in range(4000):
            s = [by[k] for k in rng.choices(ids, k=len(ids))]
            v.append(100 * sum(b for _, b in s) / sum(a for a, _ in s))
        v.sort()
        loss = [-r["together"] for r in x if r["together"]]
        print(f"| {m} | {len(x)} | {a} ({100 * a / len(x):.1f} %) | {t} ({100 * t / len(x):.1f} %) | {sum(r['alone'] == 0 != r['together'] for r in x)} | "
              f"{sum(r['alone'] != 0 == r['together'] for r in x)} | {statistics.median(loss):g} | {100 * (t - a) / len(x):+.1f} ({v[100]:+.1f} to {v[3899]:+.1f}) |")


def main():
    if sys.argv[1:] == ["tabelle"]:
        return tabelle()
    if sys.argv[1:2] == ["packen"] and len(sys.argv) == 3:
        files = sorted(OUT.glob("*.json"))
        assert len(files) == 80, len(files)
        with gzip.GzipFile(KEPT, "wb", mtime=0) as g:
            g.write(json.dumps([r for f in files for r in json.loads(f.read_text())], separators=(",", ":")).encode())
        return None
    OUT.mkdir(parents=True, exist_ok=True)
    alle = [r for r in planer.draw_gross(SPEC) if (not sys.argv[3:] or r["id"] in sys.argv[3:]) and not (OUT / f"{r['id']}.json").exists()]
    alle.sort(key=lambda r: (r["id"] != "gross-1p-grosser-rabatt-3", -len(r["orders"])))  # the slowest round first
    with ProcessPoolExecutor(4) as ex:
        for rid, n, s in ex.map(one_round, alle):
            print(f"{rid}: {n} clearings, {s:.1f} s", flush=True)


if __name__ == "__main__":
    main()
