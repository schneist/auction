"""What each order costs the other orders (trial 6): the payment that would make a stated lateCost truthful.

  verdraengung.py WORK    WORK is an empty directory for the rounds this solves

Reads agents/round3 and agents/round6/orders.json; run from the repository root. For every capacity
it solves the round with all orders and once without each order. Displacement of order i = what the
other orders cost (bids plus late cost) with i in the round, minus what they cost without i
(Clarke pivot). A calculation: nobody pays this in the auction as built.
"""
import json, subprocess, sys, itertools
from pathlib import Path
S = Path(sys.argv[1]); R = Path("agents/round3")
spec = json.loads(Path("agents/round6/orders.json").read_text())
base = json.loads((R/"auction.json").read_text()); scale = 10**base["minorUnits"]*1000
stages = [i["id"] for i in base["items"]]
price = {}
for f in R.glob("bids/*/bid.json"):
    b = json.loads(f.read_text()); price[b["bidder"]] = {s: o["price"]/scale for s, o in b["items"].items()}
def run(orders, name):
    sp = dict(spec, orders=orders, auction="z-"+name)
    (S/f"{name}.json").write_text(json.dumps(sp))
    subprocess.run([sys.executable, "agents/auftraege.py", str(R), str(S/f"{name}.json"), str(S/name)], check=True, stdout=subprocess.DEVNULL)
    return {r["capacity"]: r for r in json.loads((S/name/"capacity.json").read_text())["awards"]}
def cost(row, late):  # per order: payments for its lots + its late cost
    out = {}
    for p in row["orders"]:
        pay = sum(price[b][s] for b, s in zip(p["assignment"].split("-"), stages))
        out[p["order"]] = (pay, late[p["order"]] if p["late"] else 0.0, p["assignment"], p["late"])
    return out
orders = spec["orders"]; late = {o["id"]: o["lateCost"] for o in orders}
full = run(orders, "all")
wo = {o["id"]: run([x for x in orders if x["id"] != o["id"]], "ohne-"+o["id"]) for o in orders}
for n in range(0, 5):
    c = cost(full[n], late); print(f"capacity {n}: total {full[n]['total']:.4f}")
    for o in orders:
        i = o["id"]; others_with = sum(c[j][0]+c[j][1] for j in c if j != i)
        ext = others_with - wo[i][n]["total"]
        print(f"  {i}: {c[i][2]}{' LATE' if c[i][3] else ''}  bids {c[i][0]:.4f}  late {c[i][1]:.4f}  displacement {ext:.4f}")
