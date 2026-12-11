"""Trial 57, a second way: straight from total_cost_usd of the raw results, without verbund57.py."""
import json, sys
from pathlib import Path
runs = Path(sys.argv[1])
cost = lambda arm, task, b, i: json.loads((runs / f"{arm}-{task}" / b / f"run-{i}" / "result.json").read_text())["total_cost_usd"]
tasks = ["mahnung", "lager", "folge"]
after = {"mahnung": "lager", "lager": "folge", "folge": "mahnung"}
for b in ["haiku", "sonnet", "opus"]:
    z = [sum(cost("zusammen", t, b, i) for t in tasks) for i in range(1, 11)]
    f = [sum(cost("fremd", t, b, i) for t in tasks) for i in range(1, 11)]
    g = [sum(cost("getrennt1", t, b, i) + cost("getrennt2", t, b, i) for t in tasks) for i in range(1, 11)]
    c = [sum(cost("getrennt1", t, b, i) + cost("bericht", after[t], b, i) for t in tasks) for i in range(1, 11)]
    print(b, "runs with zusammen below fremd", sum(x < y for x, y in zip(z, f)), "of 10; a run: zusammen %.4f fremd %.4f ratio %.3f; getrennt less zusammen %.4f; parts alone less fremd %.4f; fremd less zusammen %.4f"
          % (sum(z) / 10, sum(f) / 10, sum(z) / sum(f), (sum(g) - sum(z)) / 10, (sum(c) - sum(f)) / 10, (sum(f) - sum(z)) / 10))
    print("   by run, fremd less zusammen:", " ".join("%.4f" % (y - x) for x, y in zip(z, f)))
    pairs = [(cost("zusammen", t, b, i), cost("fremd", t, b, i)) for t in tasks for i in range(1, 11)]
    print("   single sessions of the same repair, zusammen below fremd:", sum(x < y for x, y in pairs), "of 30;",
          " ".join("%s %d" % (t, sum(cost("zusammen", t, b, i) < cost("fremd", t, b, i) for i in range(1, 11))) for t in tasks))
print("two-sided sign test at 10 of 10: %.4f" % (2 * 0.5 ** 10))
import statistics as st
res = lambda arm, task, b, i: json.loads((runs / f"{arm}-{task}" / b / f"run-{i}" / "result.json").read_text())
for b in ["haiku", "sonnet", "opus"]:
    for arm in ["zusammen", "fremd", "getrennt1", "getrennt2", "bericht"]:
        rs = [res(arm, t, b, i) for t in tasks for i in range(1, 11)]
        print(b, arm, "turns a session %.1f, output tokens %.0f, cache read tokens %.0f, cache write tokens %.0f" % (st.mean(r["num_turns"] for r in rs), st.mean(r["usage"]["output_tokens"] for r in rs),
              st.mean(r["usage"]["cache_read_input_tokens"] for r in rs), st.mean(r["usage"]["cache_creation_input_tokens"] for r in rs)))
models = sorted({m for f in runs.glob("*/*/run-*/result.json") for m in json.loads(f.read_text()).get("modelUsage", {})})
print("models:", models)
import os
ts = sorted(f.stat().st_mtime for f in runs.glob("*/*/run-*/result.json"))
import datetime as dt
print("results written from", dt.datetime.fromtimestamp(ts[0], dt.UTC).strftime("%H:%M:%S"), "to", dt.datetime.fromtimestamp(ts[-1], dt.UTC).strftime("%H:%M:%S"), "UTC;", sum(1 for t in ts if t < ts[0] + 3600), "in the first hour")
