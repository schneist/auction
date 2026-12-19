#!/usr/bin/env python3
"""Cost guard of a series (trials 50 to 54): sums total_cost_usd of every result.json and fehler.json under SERIE,
less BASIS (answers taken over), and ends every run of agents/melden.sh that writes to SERIE when LIMIT is reached.
Since trial 54 it also ends them at the first call the account's usage limit refuses (HTTP 429) after its start:
asking on then brings nothing (trial 54: 2516 calls refused in six minutes, and the session itself was held up).

    python3 agents/kostenwaechter.py SERIE BASIS LIMIT

Exit 0: SERIE/budget.ende appeared, the limit was never reached; 1: the limit in USD was reached, runs ended;
3: the account's usage limit was reached, runs ended. Writes SERIE/budget.txt (the last sum) every 15 s and
SERIE/budget.stop when it ends the runs. Start it with ase tools/lauf.sh before the series; it makes SERIE if it is
not there yet (L#79)."""
import json, os, signal, sys, time
from pathlib import Path

def summe(serie):
    s = 0.0
    for name in ("result.json", "fehler.json"):
        for f in serie.glob(f"*/*/run-*/{name}"):
            try:
                s += json.loads(f.read_text()).get("total_cost_usd") or 0
            except (ValueError, OSError):
                pass  # being written
    return s

def laeufe(serie):
    out = []
    for p in Path("/proc").iterdir():
        if p.name.isdigit():
            try:
                a = (p / "cmdline").read_bytes().split(b"\0")
            except OSError:
                continue
            if len(a) > 3 and a[0].endswith(b"bash") and a[1].endswith(b"melden.sh") and str(serie).encode() in a:
                out.append(int(p.name))
    return out

def limit(serie, seit):
    """Calls the account's usage limit refused (HTTP 429) since the start."""
    n = 0
    for f in serie.glob("*/*/run-*/fehler.json"):
        try:
            if f.stat().st_mtime > seit and json.loads(f.read_text()).get("api_error_status") == 429:
                n += 1
        except (ValueError, OSError):
            pass
    return n

def main(argv):
    serie, basis, grenze = Path(argv[0]).resolve(), float(argv[1]), float(argv[2])
    serie.mkdir(parents=True, exist_ok=True)   # L#79: started before the series made it, it ended at once (17.12.)
    seit = time.time()
    while True:
        neu = summe(serie) - basis
        abgewiesen = limit(serie, seit)
        if abgewiesen:
            pids = laeufe(serie)
            for pid in pids:
                os.kill(pid, signal.SIGTERM)
            (serie / "budget.stop").write_text(f"Limit des Kontos: {abgewiesen} Aufrufe abgewiesen; {neu:.4f} USD neu; beendet: {pids}\n")
            print(f"budget: Limit des Kontos erreicht ({abgewiesen} Aufrufe abgewiesen), {len(pids)} Läufe beendet, {neu:.4f} USD neu")
            return 3
        (serie / "budget.txt").write_text(f"{neu:.4f} USD neu, Grenze {grenze:.2f}, {time.strftime('%H:%M:%S')}\n")
        if neu >= grenze:
            pids = laeufe(serie)
            for pid in pids:
                os.kill(pid, signal.SIGTERM)
            (serie / "budget.stop").write_text(f"{neu:.4f} USD neu >= {grenze:.2f}; beendet: {pids}\n")
            print(f"budget: Grenze erreicht ({neu:.4f} >= {grenze:.2f}), {len(pids)} Läufe beendet")
            return 1
        if (serie / "budget.ende").exists():
            print(f"budget: Ende, {neu:.4f} USD neu, Grenze {grenze:.2f} nicht erreicht")
            return 0
        time.sleep(15)

if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
