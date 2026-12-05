"""What each order pays the orders it displaces (trials 6 and 7).

  verdraengung.py WORK OUT    WORK is an empty directory for the rounds this solves, OUT the settlement (json)

Reads agents/round3 and agents/round6/orders.json; run from the repository root. Positional paths
only. Exit codes: 0 ok, 1 a round could not be solved, 2 wrong usage.

For every capacity it solves the round with all orders and once without each order. Order i pays
order j what j costs (bids plus late cost) with i in the round, minus what j costs without i. The
sum over j is the Clarke pivot payment of i. The payments go to the displaced orders, not to the
auctioneer (user, 2026-12-04).

Paying the displaced has a price: what j receives depends on the lateCost j itself states. OUT also
holds that test: order `probe` states more than its true lateCost, as much as it can without changing
the award, and the settlement shows what it then receives.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROUND = Path("agents/round3")
ORDERS = Path("agents/round6/orders.json")


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print(__doc__.split("\n\nReads")[0].split("\n\n", 1)[1])
        return 2
    work, out = Path(argv[0]), Path(argv[1])
    spec = json.loads(ORDERS.read_text(encoding="utf-8"))
    base = json.loads((ROUND / "auction.json").read_text(encoding="utf-8"))
    scale = 10 ** base["minorUnits"] * 1000
    stages = [i["id"] for i in base["items"]]
    price = {}
    for f in ROUND.glob("bids/*/bid.json"):
        b = json.loads(f.read_text(encoding="utf-8"))
        price[b["bidder"]] = {s: o["price"] / scale for s, o in b["items"].items()}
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
                                 "bids": sum(price[b][s] for b, s in zip(p["assignment"].split("-"), stages))} for p in row["orders"]}

        full = cost(run(orders, name)[n])
        rows = {i: {"assignment": c["assignment"], "late": c["late"], "bids": round(c["bids"], 6), "pays": {}, "receives": {}} for i, c in full.items()}
        for o in orders:
            i = o["id"]
            without = cost(run([x for x in orders if x["id"] != i], f"{name}-ohne-{i}")[n])
            for j, c in full.items():
                if j == i:
                    continue
                delta = round((c["bids"] + (stated[j] if c["late"] else 0.0)) - (without[j]["bids"] + (stated[j] if without[j]["late"] else 0.0)), 6)
                if delta:
                    rows[i]["pays"][j] = delta
                    rows[j]["receives"][i] = delta
        for i, r in rows.items():
            r["trueCost"] = round(r["bids"] + (true_late[i] if r["late"] else 0.0) + sum(r["pays"].values()) - sum(r["receives"].values()), 6)
        return rows

    orders = spec["orders"]
    true_late = {o["id"]: o["lateCost"] for o in orders}
    try:
        truthful = settle(orders, true_late, "wahr")
        late = [i for i, r in truthful.items() if r["late"]]
        result = {"capacity": n, "orders": orders, "truthful": truthful}
        if late:  # the late order states more, up to just below what would change the award
            probe = late[0]
            best = None
            for cents in range(1, 2001):
                claim = round(true_late[probe] + cents / 1000, 6)
                rows = settle([dict(o, lateCost=claim) if o["id"] == probe else o for o in orders], true_late, "probe")
                if {i: r["assignment"] for i, r in rows.items()} != {i: r["assignment"] for i, r in truthful.items()}:
                    break
                best = (claim, rows)
            if best is not None:
                result["overstating"] = {"order": probe, "trueLateCost": true_late[probe], "statedLateCost": best[0], "settlement": best[1],
                                         "gain": round(truthful[probe]["trueCost"] - best[1][probe]["trueCost"], 6)}
    except RuntimeError as e:
        print(f"error: {e}")
        return 1
    out.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    for title, rows in (("truthful", truthful), ("overstating", result.get("overstating", {}).get("settlement"))):
        if rows is None:
            continue
        extra = f" ({result['overstating']['order']} states {result['overstating']['statedLateCost']} instead of {result['overstating']['trueLateCost']})" if title == "overstating" else ""
        print(f"capacity {n}, {title}{extra}")
        for i, r in rows.items():
            pays = ", ".join(f"{v:.4f} to {j}" for j, v in r["pays"].items()) or "nothing"
            gets = ", ".join(f"{v:.4f} from {j}" for j, v in r["receives"].items()) or "nothing"
            print(f"  {i}: {r['assignment']}{' LATE' if r['late'] else ''}  bids {r['bids']:.4f}  pays {pays}  receives {gets}  true cost {r['trueCost']:.4f}")
    if "overstating" in result:
        print(f"gain of {result['overstating']['order']} from overstating: {result['overstating']['gain']:.4f}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
