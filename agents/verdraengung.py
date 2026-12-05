"""What each order pays for the orders it displaces (trials 6 and 7).

  verdraengung.py ROUND ORDERS WORK OUT    ROUND and ORDERS as for auftraege.py, WORK an empty directory for
                                           the rounds this solves, OUT the settlement (json)

Run from the repository root. Positional paths
only. Exit codes: 0 ok, 1 a round could not be solved, 2 wrong usage.

It solves the round with all orders and once without each order. Order i pays, for every other
order j, what j costs (bids plus late cost) with i in the round minus what j costs without i. The
sum over j is the Clarke pivot payment of i. The payments go to the auctioneer (user, 2026-12-05).
Paid to the displaced orders instead (user, 2026-12-04; commit 8327efe), a late order was paid twice
and gained by overstating its lateCost, because what it received depended on what it stated itself.

OUT also holds the test of that: the first late order states more than its true lateCost, in steps
up to STEPS thousandths more; `bestGain` is the most it can lower what it really bears. Not above 0.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

STEPS = 60


def main(argv: list[str]) -> int:
    if len(argv) != 4:
        print(__doc__.split("\n\nRun from")[0].split("\n\n", 1)[1])
        return 2
    ROUND, ORDERS, work, out = (Path(a) for a in argv)
    spec = json.loads(ORDERS.read_text(encoding="utf-8"))
    for o in spec["orders"]:  # the rounds are solved from WORK: name each order's round absolutely
        if "round" in o:
            o["round"] = str((ORDERS.parent / o["round"]).resolve())
    base = json.loads((ROUND / "auction.json").read_text(encoding="utf-8"))
    scale = 10 ** base["minorUnits"] * 1000
    stages = [i["id"] for i in base["items"]]
    price = {}  # per order: bidder -> stage -> price of its measured round
    for o in spec["orders"]:
        d = Path(o["round"]) if "round" in o else ROUND
        price[o["id"]] = {}
        for f in d.glob("bids/*/bid.json"):
            b = json.loads(f.read_text(encoding="utf-8"))
            price[o["id"]][b["bidder"]] = {s: x["price"] / scale for s, x in b["items"].items()}
    n = spec["capacity"]["write"]

    def run(orders: list[dict], name: str) -> dict:
        (work / f"{name}.json").write_text(json.dumps(dict(spec, orders=orders, auction="z-" + name)), encoding="utf-8")
        done = subprocess.run([sys.executable, "agents/auftraege.py", str(ROUND), str(work / f"{name}.json"), str(work / name)],
                              stdout=subprocess.DEVNULL)
        if done.returncode != 0:
            raise RuntimeError(f"round {name} failed")
        return {r["capacity"]: r for r in json.loads((work / name / "capacity.json").read_text(encoding="utf-8"))["awards"]}

    def settle(orders: list[dict], true_late: dict[str, float], name: str) -> dict:
        """Costs count the stated lateCost for the award and the payments, the true one for what an order really bears."""
        stated = {o["id"]: o["lateCost"] for o in orders}

        def cost(row: dict) -> dict:
            return {p["order"]: {"assignment": p["assignment"], "late": p["late"],
                                 "bids": sum(price[p["order"]][b][s] for b, s in zip(p["assignment"].split("-"), stages))} for p in row["orders"]}

        full = cost(run(orders, name)[n])
        rows = {i: {"assignment": c["assignment"], "late": c["late"], "bids": round(c["bids"], 6), "pays": {}} for i, c in full.items()}
        for o in orders:
            i = o["id"]
            without = cost(run([x for x in orders if x["id"] != i], f"{name}-ohne-{i}")[n])
            for j, c in full.items():
                if j == i:
                    continue
                delta = round((c["bids"] + (stated[j] if c["late"] else 0.0)) - (without[j]["bids"] + (stated[j] if without[j]["late"] else 0.0)), 6)
                if delta:
                    rows[i]["pays"][j] = delta
        for i, r in rows.items():
            r["trueCost"] = round(r["bids"] + (true_late[i] if r["late"] else 0.0) + sum(r["pays"].values()), 6)
            r["toAuctioneer"] = round(sum(r["pays"].values()), 6)
        return rows

    orders = spec["orders"]
    true_late = {o["id"]: o["lateCost"] for o in orders}
    try:
        truthful = settle(orders, true_late, "wahr")
        late = [i for i, r in truthful.items() if r["late"]]
        result = {"capacity": n, "orders": orders, "truthful": truthful}
        if late:  # the first late order states more than is true, step by step
            probe = late[0]
            tried = []
            for step in range(1, STEPS + 1):
                claim = round(true_late[probe] + step / 1000, 6)
                rows = settle([dict(o, lateCost=claim) if o["id"] == probe else o for o in orders], true_late, "probe")
                tried.append({"statedLateCost": claim, "assignment": rows[probe]["assignment"], "late": rows[probe]["late"],
                              "toAuctioneer": rows[probe]["toAuctioneer"], "trueCost": rows[probe]["trueCost"],
                              "gain": round(truthful[probe]["trueCost"] - rows[probe]["trueCost"], 6)})
            result["overstating"] = {"order": probe, "trueLateCost": true_late[probe], "bestGain": max(x["gain"] for x in tried), "tried": tried}
    except RuntimeError as e:
        print(f"error: {e}")
        return 1
    out.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(f"capacity {n}, truthful")
    for i, r in truthful.items():
        pays = ", ".join(f"{v:.4f} for {j}" for j, v in r["pays"].items()) or "nothing"
        print(f"  {i}: {r['assignment']}{' LATE' if r['late'] else ''}  bids {r['bids']:.4f}  pays the auctioneer {pays}  bears {r['trueCost']:.4f}")
    if "overstating" in result:
        o = result["overstating"]
        wins = next((x for x in o["tried"] if not x["late"]), None)
        print(f"{o['order']} overstating its lateCost of {o['trueLateCost']} (up to {o['tried'][-1]['statedLateCost']}): best gain {o['bestGain']:.4f}")
        if wins is not None:
            print(f"  from {wins['statedLateCost']} it is served on time ({wins['assignment']}), pays {wins['toAuctioneer']:.4f} and bears {wins['trueCost']:.4f}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
