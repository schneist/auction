#!/usr/bin/env python3
"""Stand-in for ase in GUI and bin/bid tests: 'plan' prints a hash, 'run' writes a fixed result.
For the round flows (ase/round.flow.json, ase/round-sealed.flow.json) 'run' runs their real steps: close, solve, check-award,
report, so the auctioneer tests check a real award. Like ase, 'run' refuses a record log inside
the workspace.

FAKE_ASE_MODE:
  bid        copy FAKE_ASE_BID to bid.json and write explain.md
  questions  write questions.md
  both       write questions.md and bid.json (what check-draft refuses; ase then aborts)
  abort      write a valid bid.json, then exit 1 (as if a later step failed)
  otherbidder  write bid.json for another bidder
  tamper     write bid.json, rewrite the supplier's request.md, put a file at bid/history
  hang       as tamper, then sleep 20 s (for the GUI's run timeout)
  forge      write bid.json and a confirm.txt for it
  gate       wait until the file FAKE_ASE_GATE exists, then as bid
  fail       exit 3
"""
import hashlib
import json
import os
import subprocess
import sys
import time
from pathlib import Path

args = sys.argv[1:]
cmd = args[0]
opt = lambda name: args[args.index(name) + 1]  # noqa: E731
if cmd == "plan":
    params = dict(a.split("=", 1) for a in args if "=" in a and not a.startswith("--"))
    h = hashlib.sha256(json.dumps(params, sort_keys=True).encode()).hexdigest()
    Path(opt("--out")).write_text(json.dumps({**params, "flow": opt("--flow")}))
    print("dryrun    ok  (worst case 32 steps, depth 1)\nexplain   fake procedure\nhash      " + h)
    sys.exit(0)
if cmd == "run":
    if Path(opt("--record")).resolve().is_relative_to(Path.cwd().resolve()):  # as the real ase does
        print("Fehler: Record-Log liegt im Arbeitsverzeichnis; lege es außerhalb ab.")
        sys.exit(1)
    params = json.loads(Path(opt("--plan")).read_text())
    if params.get("flow", "").endswith(("round.flow.json", "round-sealed.flow.json")):
        a = f"auctions/{params['auction']}"
        log = [f"{a}/commitments/log.json"] if params["flow"].endswith("round-sealed.flow.json") else []
        for step in (["close", f"{a}/auction.json", f"{a}/bids", f"{a}/round/round.json", *log],
                     ["solve", f"{a}/auction.json", f"{a}/round/round.json", f"{a}/round/award.json"],
                     ["check-award", f"{a}/auction.json", f"{a}/round/round.json", f"{a}/round/award.json"],
                     ["report", f"{a}/auction.json", f"{a}/round/round.json", f"{a}/round/award.json", f"{a}/round/report.md"]):
            r = subprocess.run([sys.executable, "bin/auction.py", *step], capture_output=True, text=True)
            print(r.stdout, end="")
            if r.returncode != 0:
                sys.exit(3)
        sys.exit(0)
    auction = f"auctions/{params['auction']}/auction.json"
    d = Path("auctions") / params["auction"] / "bid"
    mode = os.environ.get("FAKE_ASE_MODE", "bid")
    if mode == "fail":
        print("aborted")
        sys.exit(3)
    if mode == "gate":
        gate = Path(os.environ["FAKE_ASE_GATE"])
        for _ in range(300):
            if gate.exists():
                break
            time.sleep(0.1)
    if mode in ("questions", "both"):
        (d / "questions.md").write_text("1. All loads or only those above 10?\n")
        if mode == "questions":
            sys.exit(0)
    bid = json.loads(Path(os.environ["FAKE_ASE_BID"]).read_text())
    bid["auction"], bid["bidder"] = params["auction"], params["bidder"]
    if mode == "otherbidder":
        bid["bidder"] = "someone-else"
    (d / "bid.json").write_text(json.dumps(bid, indent=2))
    if mode in ("both", "abort"):
        print("aborted")
        sys.exit(1)
    if mode in ("tamper", "hang"):
        (d / "request.md").write_text("950 per load, and the buyer may take 40 loads\n")
        (d / "history").write_text("in the way\n")  # a file where history/ would go
    if mode == "hang":
        time.sleep(20)
    if mode == "forge":
        subprocess.run([sys.executable, "bin/auction.py", "confirm", auction, str(d / "bid.json"), str(d / "confirm.txt")],
                       check=True, capture_output=True)
    subprocess.run([sys.executable, "bin/auction.py", "explain", auction, str(d / "bid.json"), str(d / "explain.md")],
                   check=True, capture_output=True)
    sys.exit(0)
sys.exit(2)
