#!/usr/bin/env python3
"""Stand-in for ase in GUI tests: 'plan' prints a hash, 'run' writes a fixed result.

FAKE_ASE_MODE: bid (copy FAKE_ASE_BID to bid.json and write explain.md) | questions | fail
"""
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

args = sys.argv[1:]
cmd = args[0]
opt = lambda name: args[args.index(name) + 1]  # noqa: E731
if cmd == "plan":
    params = dict(a.split("=", 1) for a in args if "=" in a and not a.startswith("--"))
    h = hashlib.sha256(json.dumps(params, sort_keys=True).encode()).hexdigest()
    Path(opt("--out")).write_text(json.dumps(params))
    print("dryrun    ok  (worst case 32 steps, depth 1)\nexplain   fake procedure\nhash      " + h)
    sys.exit(0)
if cmd == "run":
    params = json.loads(Path(opt("--plan")).read_text())
    d = Path("auctions") / params["auction"] / "bid"
    mode = os.environ.get("FAKE_ASE_MODE", "bid")
    if mode == "fail":
        print("aborted")
        sys.exit(3)
    if mode == "questions":
        (d / "questions.md").write_text("1. All loads or only those above 10?\n")
        sys.exit(0)
    bid = json.loads(Path(os.environ["FAKE_ASE_BID"]).read_text())
    bid["auction"], bid["bidder"] = params["auction"], params["bidder"]
    (d / "bid.json").write_text(json.dumps(bid, indent=2))
    subprocess.run([sys.executable, "bin/auction.py", "explain", f"auctions/{params['auction']}/auction.json",
                    str(d / "bid.json"), str(d / "explain.md")], check=True, capture_output=True)
    sys.exit(0)
sys.exit(2)
