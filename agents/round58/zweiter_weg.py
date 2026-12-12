"""Trial 58, a second way: straight from total_cost_usd of the raw results, without verbund58.py or verbund57.py."""
import json, sys
from math import comb
from pathlib import Path
runs = Path(sys.argv[1])
cost = lambda arm, task, b, i: json.loads((runs / f"{arm}-{task}" / b / f"run-{i}" / "result.json").read_text())["total_cost_usd"]
tasks = ["mahnung", "lager", "folge"]
units = []
for b in ["haiku", "sonnet", "opus"]:
    rows = [[sum(cost(arm, t, b, i) for t in tasks) for arm in ("zusammen", "daneben", "fremd")] for i in (1, 2, 3)]
    units += rows
    z, d, f = (sum(r[k] for r in rows) / 3 for k in range(3))
    print(b, "a run: zusammen %.4f daneben %.4f fremd %.4f; fremd less zusammen %.4f = daneben less zusammen %.4f (%.1f %%) + fremd less daneben %.4f (%.1f %%)"
          % (z, d, f, f - z, d - z, 100 * (d - z) / (f - z), f - d, 100 * (f - d) / (f - z)))
    print("   by run, daneben less zusammen:", " ".join("%.4f" % (r[1] - r[0]) for r in rows), "; fremd less daneben:", " ".join("%.4f" % (r[2] - r[1]) for r in rows))
    for t in tasks:
        print("   %s by session, daneben less zusammen:" % t, " ".join("%.4f" % (cost("daneben", t, b, i) - cost("zusammen", t, b, i)) for i in (1, 2, 3)),
              "; fremd less daneben:", " ".join("%.4f" % (cost("fremd", t, b, i) - cost("daneben", t, b, i)) for i in (1, 2, 3)))
p = lambda k, n: min(1.0, 2 * sum(comb(n, j) for j in range(max(k, n - k), n + 1)) / 2 ** n)
up = sum(r[1] > r[0] for r in units); rep = sum(r[2] > r[1] for r in units)
print("units", len(units), "; daneben dearer than zusammen in", up, "p = %.4f" % p(up, len(units)), "; fremd dearer than daneben in", rep, "p = %.4f" % p(rep, len(units)))
all_ = list(runs.glob("*/*/run-*/result.json"))
print("sessions", len(all_), "USD %.4f" % sum(json.loads(f.read_text())["total_cost_usd"] for f in all_), "models", sorted({m for f in all_ for m in json.loads(f.read_text()).get("modelUsage", {})}))
sess = [(cost("daneben", t, b, i) - cost("zusammen", t, b, i), cost("fremd", t, b, i) - cost("daneben", t, b, i)) for b in ["haiku", "sonnet", "opus"] for t in tasks for i in (1, 2, 3)]
print("single sessions of the same repair: daneben dearer than zusammen in", sum(x > 0 for x, _ in sess), "of", len(sess), "; fremd dearer than daneben in", sum(y > 0 for _, y in sess), "of", len(sess))
