#!/usr/bin/env python3
"""A stored series read a second time: an answer that was no JSON counts by its last whole JSON object with "orders".

    python3 agents/nachlesen.py STORED CASES RUNS OUT      STORED: a melden.json (or .json.gz) with rows and joint

melden.stated_orders reads from the first { to the last }; with a formula or a draft in braces before the answer that is no
JSON. Here only the rows of STORED that were invalid for that reason are read again (MELDEN_LESEN=letzte). A row that is now
valid gets its gain as in `auswerten`; a round-run whose buyers are now all valid is cleared with all their statements at once
(`gemeinsam`). All other rows stay as they are: a text that is JSON from the first { to the last } is one object, so both
ways read the same (checked here for every answer). OUT takes the new file; STORED and RUNS are not changed.
Printed: model, rule, valid answers and own orders before and after, round-runs before and after. Exit 0.
"""
import collections
import gzip
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE)]
import melden  # noqa: E402
import melden_gross  # noqa: E402
import regeln  # noqa: E402

UNREAD = ("not JSON", "no JSON object")


def load(p):
    return json.loads(gzip.open(p).read() if p.suffix == ".gz" else p.read_text())


def read(way, true_orders, text):
    melden.LESEN = way
    return melden.stated_orders(true_orders, text)


def again(stored, data, runs):
    large = "quantity" in data
    if large:
        for item in regeln.AUCTION["items"]:
            item["quantity"] = data["quantity"]
    rounds, cases = {r["id"]: r for r in data["rounds"]}, {c["id"]: c for c in data["cases"]}
    new, touched = [], set()
    for row in stored["rows"]:
        case = cases[row["case"]]
        rnd, n = rounds[case["round"]], case["buyer"]
        path = runs / row["bidder"] / row["case"] / row["run"] / "result.json"
        text = (json.loads(path.read_text()).get("result") or "") if path.exists() else ""
        true_orders = rnd["orders"][n]["orders"]
        was, now = read("klammern", true_orders, text), read("letzte", true_orders, text)
        if row.get("invalid") != "no result":
            assert (was if isinstance(was, str) else None) == row.get("invalid"), ("not the answer that was stored", path)
        if was == now or isinstance(now, str):
            assert was == now or was.startswith(UNREAD), path
            new.append(row)
            continue
        assert isinstance(was, str) and was.startswith(UNREAD), ("both ways read, but not the same", path)
        row = {k: v for k, v in row.items() if k != "invalid"}
        over = 0
        if large and data["spec"].get("cap"):
            now, over = melden.capped(now, data["spec"]["cap"])
        row["honest"] = now == true_orders
        row["statedValueOfTruePct"] = round(100 * sum(o["value"] for o in now) / sum(o["value"] for o in true_orders), 1)
        if large:
            row.update(melden_gross.direction(true_orders, now), aboveCeiling=over)
        row["gain"], row["surplusLost"], row["honestGain"] = (melden_gross if large else melden).gain(rnd, n, row["rule"], now)
        new.append(row)
        touched.add((row["bidder"], case["round"], row["rule"], row["run"]))
    joint, melden.LESEN = list(stored["joint"]), "letzte"
    for bidder, rid, rule, run in sorted(touched):
        part = {**data, "rounds": [rounds[rid]], "spec": {**data["spec"], "rules": [rule]}}
        rows = [r for r in new if (r["bidder"], cases[r["case"]]["round"], r["rule"], r["run"]) == (bidder, rid, rule, run)]
        joint += (melden_gross if large else melden).gemeinsam(part, runs, rows)
    keys = [(j["bidder"], j["round"], j["rule"], j["run"]) for j in joint]
    assert len(set(keys)) == len(keys), "a round-run twice"
    return {"rows": new, "joint": joint}


def main(argv):
    if len(argv) != 4:
        print(__doc__, file=sys.stderr)
        return 2
    stored, data = load(Path(argv[0])), json.loads((Path(argv[1]) / "cases.json").read_text())
    result = again(stored, data, Path(argv[2]))
    out = Path(argv[3])
    out.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(result, sort_keys=True) + "\n"
    out.write_bytes(gzip.compress(text.encode(), mtime=0)) if out.suffix == ".gz" else out.write_text(text)

    def count(d):
        c = collections.Counter()
        for r in d["rows"]:
            c[r["bidder"], r["rule"], "all"] += 1
            c[r["bidder"], r["rule"], "valid"] += "invalid" not in r
            c[r["bidder"], r["rule"], "own"] += bool(r.get("honest"))
        for j in d["joint"]:
            c[j["bidder"], j["rule"], "joint"] += 1
        return c
    a, b = count(stored), count(result)
    for m, rule in sorted({k[:2] for k in a}):
        if a[m, rule, "valid"] != b[m, rule, "valid"]:
            print(f"{out.name} | {m} | {rule} | own {a[m, rule, 'own']} of {a[m, rule, 'valid']} -> {b[m, rule, 'own']} of {b[m, rule, 'valid']} (asked {b[m, rule, 'all']}) | round-runs {a[m, rule, 'joint']} -> {b[m, rule, 'joint']}")
    print(f"{out.name}: {sum(v for k, v in b.items() if k[2] == 'valid') - sum(v for k, v in a.items() if k[2] == 'valid')} of {len(stored['rows'])} answers newly valid")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
