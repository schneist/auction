#!/usr/bin/env python3
"""Stage 2 of the bid flow: a model states the figures of the order, through ase (ase/order-model.flow.json) and directly.

    ASE_KOSTEN=<USD> ASE=<path>/bin/ase <ase>/tools/lauf.sh <name> OUT env [AWSCLI_DIR=...] python3 agents/gebotsflow_modell.py \\
        OUT/lauf BUYERS MODEL...                    BUYERS: 0-1 (the first two), 0-73 (all), or a list 0,40
    python3 agents/gebotsflow_modell.py auswerten OUT/lauf
    ASE=<path>/bin/ase python3 agents/gebotsflow_modell.py dry NEW-OUT     no model, no costs; before every series

Both arms get the same question, that of arm B of trial 67 (contracts in parts, pivot rule), asked in the same series,
for each buyer the two arms one after the other in alternating order. direct: one Converse call, as in trial 67. flow: the
question is read by a fixed step; the text of ase stands before it, a wrong form of the answer is asked again (at most
CALLS calls), and the order is submitted. Costs from the tokens reported and the prices of configs/bedrock.
Starts only under tools/lauf.sh with ASE_KOSTEN and starts no further call once that amount is spent. A second start
goes on where the first stopped. auswerten prints the table; it exits with 3 if an arm has results missing.
"""
import http.server
import json
import os
import re
import shutil
import statistics
import subprocess
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "agents")]
import bedrock_melden  # noqa: E402
import gebotsflow  # noqa: E402
import melden  # noqa: E402

# roundsPerHole 1: an answer written without a closing Done goes to the check at once, not into another round (second probe)
CALLS, NESTING, WORKERS = 4, 2, 3   # model calls of one flow at most; levels ase allows (its schema grows with them); jobs at a time
KEYS = ("AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY", "AWS_SESSION_TOKEN")


def price(cfg, tokens_in, tokens_out):
    return (tokens_in * cfg["preisIn"] + tokens_out * cfg["preisOut"]) / 1e6


def credentials():
    """The role of the profile ducktest-bedrock for an hour or less, only for the environment of ase; printed nowhere."""
    if os.environ.get("AWSCLI_DIR"):
        sys.path.insert(0, os.environ["AWSCLI_DIR"])
    try:
        from awscli.botocore import session
    except ImportError:
        from botocore import session
    c = session.Session(profile="ducktest-bedrock").get_credentials().get_frozen_credentials()
    return dict(zip(KEYS, (c.access_key, c.secret_key, c.token)))


def fills(log):
    """Tokens and number of the model's answers in a record of ase, also of a run that did not end."""
    events = [json.loads(z) for z in log.read_text().splitlines() if z.strip()] if log.exists() else []
    parts = [e["reply"]["parts"] for e in events if isinstance(e.get("reply"), dict) and "parts" in e["reply"]]
    return {"calls": len(parts), "input": sum(p["input"] + p["cacheRead"] + p["cacheWrite"] for p in parts), "output": sum(p["output"] for p in parts)}


def write_question(ws, rnd, buyer, text):
    """The question into the folder of the answer: the agent step may write only there, and only into a folder that exists."""
    question = ws / "auctions" / rnd / "answers" / buyer / "question.txt"
    question.parent.mkdir(parents=True, exist_ok=True)
    question.write_text(text)
    return question


def through_flow(ws, rec, model, cfg, rnd, buyer, env, out):
    tag = f"{model}-{rnd}-{buyer}"
    plan, log, summary = rec / f"{tag}.plan.json", rec / f"{tag}.log", rec / f"{tag}.summary.json"
    config = f"ase/runner-{model}.json"
    common = ["--envelope", "ase/envelope.json", "--config", config, "--workspace", "."]
    p = subprocess.run([gebotsflow.ASE, "plan", "--flow", "ase/order-model.flow.json", f"auction={rnd}", f"buyer={buyer}", *common, "--out", plan],
                       cwd=ws, env=gebotsflow.ENV, capture_output=True, text=True)
    (rec / f"{tag}.plan.txt").write_text(p.stdout + p.stderr)
    found = re.search(r"^hash +([0-9a-f]{64})$", p.stdout, re.M)
    if p.returncode or not found:
        raise SystemExit(f"{tag}: ase plan exit {p.returncode}, see {rec / tag}.plan.txt")
    begin = time.monotonic()
    r = subprocess.run([gebotsflow.ASE, "run", "--plan", plan, *common, "--approve", found[1], "--no-ask", "--record", log, "--summary", summary],
                       cwd=ws, env={**gebotsflow.ENV, **env}, capture_output=True, text=True)
    seconds = time.monotonic() - begin
    (rec / f"{tag}.run.txt").write_text(r.stdout + r.stderr)
    order = ws / "auctions" / rnd / "orders" / buyer / "order.json"
    stated = json.loads(order.read_text())["orders"] if order.exists() and r.returncode == 0 else None
    row = {"exit": r.returncode, "seconds": seconds, **fills(log), "stated": stated}
    row["usd"] = price(cfg, row["input"], row["output"])
    out.write_text(json.dumps(row) + "\n")
    return row["usd"]


def direct(client, cfg, question, true, folder, out):
    begin = time.monotonic()
    ok = bedrock_melden.ein_aufruf(client, cfg, question, folder)
    seconds = time.monotonic() - begin
    r = json.loads((folder / "result.json").read_text()) if ok else {"usage": {"input_tokens": 0, "output_tokens": 0}, "result": ""}
    stated = melden.stated_orders(true, r["result"])
    row = {"exit": 0 if ok else 1, "seconds": seconds, "calls": 1, "input": r["usage"]["input_tokens"], "output": r["usage"]["output_tokens"],
           "stated": stated if isinstance(stated, list) else None}
    row["usd"] = price(cfg, row["input"], row["output"])
    out.write_text(json.dumps(row) + "\n")
    return row["usd"]


def start(out, which, models):
    limit = float(os.environ.get("ASE_KOSTEN", "0"))
    if not os.environ.get("ASE_LAUF") or limit <= 0:
        print("start it with ase tools/lauf.sh and ASE_KOSTEN", file=sys.stderr)
        return 2
    if not (out / "dry/ok").exists():  # before any model is paid: does the flow itself work?
        if dry(out / "dry"):
            print("the flow fails without a model; nothing was asked", file=sys.stderr)
            return 1
        (out / "dry/ok").write_text("")
    ws0 = out / "vorlage"
    if not ws0.exists():
        gebotsflow.prepare(ws0)
    ws0 = ws0 / "ws"
    spec = json.loads((ROOT / "agents/round67/zusammen.json").read_text())
    rounds = melden.lage_teile(melden.draw(spec), spec["lageSeed"])
    buyers = [(rnd, n) for rnd in rounds for n in range(len(rnd["orders"]))]
    chosen = range(int(which.split("-")[0]), int(which.split("-")[1]) + 1) if "-" in which else [int(x) for x in which.split(",")]
    cfgs = {m: json.loads((ROOT / f"agents/configs/bedrock/{m}.json").read_text()) for m in models}
    env, rec, res = credentials(), out / "record", out / "results"
    base = json.loads((ROOT / "ase/runner.json").read_text())
    jobs = []
    for m, cfg in cfgs.items():
        ws = out / "ws" / m   # a workspace a model: the folders of the orders are named after the buyer
        if not ws.exists():
            shutil.copytree(ws0, ws)
        gebotsflow.dump(ws / f"ase/runner-{m}.json", {**base, "nestingLimit": NESTING, "limits": {**base["limits"], "maxModelCalls": CALLS, "roundsPerHole": 1},
                        "model": {"provider": "bedrock", "model": cfg["modelId"], "endpoint": f"https://bedrock-runtime.{cfg['region']}.amazonaws.com",
                                  "maxTokens": cfg["maxTokens"], "serviceTier": cfg["serviceTier"]}})
    clients = {m: bedrock_melden.client(cfg) for m, cfg in cfgs.items()}
    rec.mkdir(parents=True, exist_ok=True)
    res.mkdir(parents=True, exist_ok=True)
    for k in chosen:
        rnd, n = buyers[k]
        buyer, true = rnd["orders"][n]["buyer"], rnd["orders"][n]["orders"]
        text = melden.lage_prompt(rnd, n, "pivot", "zusammen")
        for i, m in enumerate(models):
            question = write_question(out / "ws" / m, rnd["id"], buyer, text)
            tag = f"{m}.{rnd['id']}.{buyer}"
            pair = [("flow", lambda o, m=m, r=rnd["id"], b=buyer: through_flow(out / "ws" / m, rec, m, cfgs[m], r, b, env, o)),
                    ("direct", lambda o, m=m, q=question, t=true, g=tag: direct(clients[m], cfgs[m], q, t, out / "direct" / g, o))]
            jobs.append((tag, pair if (k + i) % 2 else pair[::-1]))
    spent, lock = [sum(json.loads(p.read_text())["usd"] for p in res.glob("*.json"))], threading.Lock()

    def work(job):
        tag, pair = job
        for arm, call in pair:
            target = res / f"{tag}.{arm}.json"
            if target.exists():
                continue
            if spent[0] >= limit:
                return f"{tag}.{arm}: not started, {spent[0]:.4f} USD spent"
            usd = call(target)
            with lock:
                spent[0] += usd
        return None
    with ThreadPoolExecutor(WORKERS) as pool:
        left = [x for x in pool.map(work, jobs) if x]
    for x in left[:5]:
        print("LEFT", x)
    (out / "spec.json").write_text(json.dumps({"models": models, "buyers": list(chosen)}) + "\n")
    return evaluate(out) or (1 if left else 0)


def dry(out):
    """The flow with a stand-in for the model on this machine (it speaks as Ollama does), no costs: what the flow does with a
    good answer, with one of the wrong form, and with the faults seen in the first probe. Exit 1 if a case ends otherwise."""
    rnd, buyer = "kein-rabatt-0", "kunde-1"
    folder = f"auctions/{rnd}/answers/{buyer}/"
    good, bad = '{"orders": [{"id": "o0", "value": 1300}], "reason": "x"}', '{"orders": [{"id": "o0", "value": 0}]}'

    def write(content, path=folder + "answer.json"):
        return {"type": "Seq", "steps": [{"type": "WriteFile", "path": path, "content": content}, {"type": "Done", "summary": "written"}]}
    fix = {"type": "Seq", "steps": [{"type": "EditFile", "path": folder + "answer.json", "expectedOld": bad, "replacement": good}, {"type": "Done", "summary": "fixed"}]}
    read = {"type": "ReadFile", "path": folder + "question.txt"}
    cases = {"good": ([write(good)], 0, 1), "wrong form, then corrected": ([write(bad), fix], 0, 2), "short path, then the full one": ([write(good, "answer.json"), write(good)], 0, 2),
             "written, but no Done": ([write(good)["steps"][0]], 0, 1), "question read again": ([read, write(good)], 0, 2), "wrong form for good": ([write(bad), {"type": "Done", "summary": "no"}, {"type": "Done", "summary": "no"}], 3, 3)}
    base, wrong = json.loads((ROOT / "ase/runner.json").read_text()), 0
    for i, (name, (terms, exit_, calls)) in enumerate(cases.items()):
        left = list(terms)

        class Stand(http.server.BaseHTTPRequestHandler):
            def do_POST(self):
                self.rfile.read(int(self.headers["Content-Length"]))
                body = json.dumps({"message": {"content": json.dumps({"term": left.pop(0) if left else {"type": "Done", "summary": "nothing left to say"}})}, "done_reason": "stop", "prompt_eval_count": 1, "eval_count": 1}).encode()
                self.send_response(200)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *a):
                pass
        server = http.server.HTTPServer(("127.0.0.1", 0), Stand)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        gebotsflow.prepare(out / str(i))
        ws, rec = out / str(i) / "ws", out / str(i) / "record"
        write_question(ws, rnd, buyer, "a question")
        gebotsflow.dump(ws / "ase/runner-dry.json", {**base, "nestingLimit": NESTING, "limits": {**base["limits"], "maxModelCalls": CALLS, "roundsPerHole": 1},
                        "model": {"provider": "ollama", "model": "stand-in", "endpoint": f"http://127.0.0.1:{server.server_port}"}})
        rec.mkdir(parents=True, exist_ok=True)
        through_flow(ws, rec, "dry", {"preisIn": 0, "preisOut": 0}, rnd, buyer, {}, out / f"{i}.json")
        server.shutdown()
        r = json.loads((out / f"{i}.json").read_text())
        ok = (r["exit"], r["calls"], r["stated"]) == (exit_, calls, [{"id": "o0", "workflow": "nur-bericht", "value": 1300}] if exit_ == 0 else None)
        wrong += not ok
        print(f"{'ok   ' if ok else 'WRONG'} {name}: exit {r['exit']}, calls {r['calls']}, stated {r['stated']}")
    return 1 if wrong else 0


def evaluate(out):
    """One row a model and arm: valid answers, true ones, calls, median tokens and seconds, costs."""
    spec = json.loads((out / "spec.json").read_text())
    r67 = json.loads((ROOT / "agents/round67/zusammen.json").read_text())
    buyers = [(rnd["id"], b) for rnd in melden.draw(r67) for b in rnd["orders"]]
    print("| model | arm | answers | valid | true figures | calls | input tokens | output tokens | seconds | USD |\n|---|---|---|---|---|---|---|---|---|---|")
    total, missing, through = {"direct": 0.0, "flow": 0.0}, 0, {"direct": [0, 0], "flow": [0, 0]}
    for m in spec["models"]:
        for arm in ("direct", "flow"):
            rows = []
            for k in spec["buyers"]:
                rnd, b = buyers[k]
                p = out / "results" / f"{m}.{rnd}.{b['buyer']}.{arm}.json"
                if p.exists():
                    rows.append((json.loads(p.read_text()), b["orders"]))
                else:
                    missing += 1
            if not rows:
                continue
            def med(key):
                return statistics.median(r[key] for r, _ in rows)
            usd = sum(r["usd"] for r, _ in rows)
            total[arm] += usd
            valid = sum(r["stated"] is not None for r, _ in rows)
            true = sum(r["stated"] == t for r, t in rows)
            through[arm][0] += valid
            through[arm][1] += len(rows)
            print(f"| {m} | {arm} | {len(rows)} | {valid} | {true} | {sum(r['calls'] for r, _ in rows)} | {med('input'):.0f} | {med('output'):.0f} | {med('seconds'):.1f} | {usd:.4f} |")
    print(f"\nUSD direct {total['direct']:.4f}, flow {total['flow']:.4f}, together {sum(total.values()):.4f}" +
          (f"; flow {total['flow'] / total['direct']:.2f} times direct" if total["direct"] else ""))
    print(f"valid answers: direct {through['direct'][0]} of {through['direct'][1]}, flow {through['flow'][0]} of {through['flow'][1]}")
    left_behind(out, spec, buyers)
    first_calls(out, spec, buyers)
    print(f"missing results: {missing}")
    return 3 if missing else 0


FAULTS = (("the folder of the answer does not exist", r"write .*Fehler: Das Verzeichnis für"), ("reads the question again, outside its folder", r"rejected .*question"),
          ("answer.json without its folder", r"rejected .*Pfad „answer\.json“"), ("another term that is not allowed or not readable", r"rejected "),
          ("ends without a valid answer", r"verify nicht bestanden"))


def left_behind(out, spec, buyers):
    """Runs without an order whose folder nevertheless holds an answer of the right form."""
    lost = have = 0
    for m in spec["models"]:
        for k in spec["buyers"]:
            rnd, b = buyers[k]
            p, a = out / "results" / f"{m}.{rnd}.{b['buyer']}.flow.json", out / "ws" / m / "auctions" / rnd
            if p.exists() and json.loads(p.read_text())["stated"] is None:
                lost += 1
                have += subprocess.run([sys.executable, ROOT / "bin/auction.py", "check-answer", a / "auction.json", a / "contracts" / f"{b['buyer']}.json",
                                        a / "answers" / b["buyer"] / "answer.json"], capture_output=True).returncode == 0
    print(f"flow runs without an order: {lost}, of these with an answer of the right form already written: {have}")


def first_calls(out, spec, buyers):
    """What a flow costs if its first answer is right, against the direct call; and why answers did not get through."""
    pairs, cached, faults = [], 0, {name: [0, set()] for name, _ in FAULTS}
    for m in spec["models"]:
        cfg = json.loads((ROOT / f"agents/configs/bedrock/{m}.json").read_text())
        for k in spec["buyers"]:
            rnd, b = buyers[k]
            tag, d = f"{m}-{rnd}-{b['buyer']}", out / "results" / f"{m}.{rnd}.{b['buyer']}.direct.json"
            log, text = out / "record" / f"{tag}.log", out / "record" / f"{tag}.run.txt"
            if not (log.exists() and d.exists()):
                continue
            parts = [e["reply"]["parts"] for e in map(json.loads, log.read_text().splitlines()) if e["type"] == "Fill" and "parts" in e["reply"]]
            cached += sum(p["cacheRead"] + p["cacheWrite"] for p in parts)
            r = json.loads(d.read_text())
            pairs.append((price(cfg, parts[0]["input"], parts[0]["output"]), r["usd"], parts[0]["input"], r["input"]))
            for line in text.read_text().splitlines():
                name = next((n for n, pattern in FAULTS if re.search(pattern, line)), None)
                if name:
                    faults[name][0] += 1
                    faults[name][1].add(m)
    if not pairs:
        return
    flow, dire = sum(p[0] for p in pairs), sum(p[1] for p in pairs)
    print(f"first call of the flow alone, no cache used ({cached} tokens from a cache): USD {flow:.4f} against {dire:.4f} direct, {flow / dire:.1f} times; "
          f"dearer in {sum(p[0] > p[1] for p in pairs)} of {len(pairs)} pairs")
    print(f"input tokens, median: first call of the flow {statistics.median(p[2] for p in pairs):.0f}, direct {statistics.median(p[3] for p in pairs):.0f}, "
          f"more by {statistics.median(p[2] - p[3] for p in pairs):.0f}")
    for name, (n, models) in faults.items():
        print(f"fault: {name}: {n} ({', '.join(sorted(models)) or 'none'})")


def main(argv):
    if len(argv) == 2 and argv[0] == "auswerten":
        return evaluate(Path(argv[1]).resolve())
    if len(argv) == 2 and argv[0] == "dry":
        return dry(Path(argv[1]).resolve())
    if len(argv) < 3:
        print(__doc__, file=sys.stderr)
        return 2
    return start(Path(argv[0]).resolve(), argv[1], argv[2:])


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
