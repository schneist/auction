#!/usr/bin/env python3
"""The probe or the series of the eight through Bedrock. **Costs money.** Only after the yes of the user to the amount of betrag.py.

    python3 agents/firma/lauf.py agents/firma/wege/acht/<probe|serie>

Asks only what is missing, so a second start goes on; an amount is good for one start, so the second one needs betrag.py and the yes again. Under ase tools/lauf.sh, the series detached (warten.sh waits for it). Every cell with a text of
the company sends it as system text (ASE_SYSTEMTEXT_DATEI). The guard is here, not agents/kostenwaechter.py, which watches one folder every 15
seconds: before every block of questions what was spent since the start and what the blocks now asked can cost at the dearest must stay within the
amount. WEGE_JE_MODELL blocks of a model at a time, each with 4 calls at a time.
Exit 0 all answered; 1 a call without an answer; 2 not started; 3 ended by the guard.
"""
import json
import os
import subprocess
import sys
import threading
from concurrent.futures import ThreadPoolExecutor

from gemeinsam import A
from start import betrag, bloecke, ersatz, starten, verbrauchen
from wege import Soll

BLOCK, WEGE_JE_MODELL, OHNE_ANTWORT = 40, 3, 3
RESERVE = 1.0005                                              # the amount is a sum of floats


class Waechter:
    """Money of this start: what the finished blocks cost and what the running ones can cost."""

    def __init__(self, grenze, je_aufruf):
        self.grenze, self.je_aufruf = grenze * RESERVE, je_aufruf
        self.aus, self.laufend, self.halt, self.schloss = 0.0, 0.0, None, threading.Lock()

    def frei(self, m, z, n):
        with self.schloss:
            if self.halt:
                return False
            if self.aus + self.laufend + n * self.je_aufruf[z, m] > self.grenze:
                self.halt = f"guard: {self.aus:.4f} USD spent, {self.laufend:.4f} asked; the next block of {m} in {z} could pass the amount of {self.grenze:.4f} USD"
                return False
            self.laufend += n * self.je_aufruf[z, m]
            return True

    def fertig(self, m, z, n, usd):
        with self.schloss:
            self.laufend -= n * self.je_aufruf[z, m]
            self.aus += usd


def kosten(s, z, k, m, faelle):
    """USD of the answers and of the errors of a block, and the number of answers."""
    usd, n = 0.0, 0
    for f in faelle:
        for name in ("result.json", "fehler.json"):
            try:
                r = json.loads((s.datei(z, k, m, f).parent / name).read_text())
            except (OSError, ValueError):
                continue
            usd += r.get("total_cost_usd") or 0
            n += name == "result.json"
    return usd, n


def innen(s, b):
    from betrag import JE_ZELLE, PROBE_MAL, art
    offen = {m: bloecke(s, m, BLOCK) for m in s.modelle}
    if s.probe:
        je = {(z, m): PROBE_MAL * JE_ZELLE[art(z)] for z in s.zellen for m in s.modelle}
    else:
        p = Soll(s.ordner.parent / "probe")
        je = {(z, m): max(r["total_cost_usd"] for r in p.antworten(z, 1, m).values()) for z in s.zellen for m in s.modelle}
    w = Waechter(b["usd"], je)
    leer, ohne = {m: 0 for m in s.modelle}, []
    env = {**os.environ, "ASE_KOSTEN": f"{b['usd']:.2f} USD", "ASE_TARIF": b["tarif"], "WORKERS": "4"}

    def block(m, z, k, faelle):
        if leer[m] >= OHNE_ANTWORT or not w.frei(m, z, len(faelle)):
            ohne.append((m, z, k, len(faelle)))
            return
        ordner, e = s.lauf(z, k), dict(env)
        e.pop("ASE_SYSTEMTEXT_DATEI", None)
        if s.text_der_firma(z) is not None:
            e["ASE_SYSTEMTEXT_DATEI"] = str(ordner / "system.txt")
        subprocess.run(["bash", str(A / "bedrock_melden.sh"), "1", str(ordner), str(ordner), m, *faelle], env=e)
        usd, n = kosten(s, z, k, m, faelle)
        w.fertig(m, z, len(faelle), usd)
        leer[m] = 0 if n else leer[m] + 1
        if n < len(faelle):
            ohne.append((m, z, k, len(faelle) - n))

    pools = {m: ThreadPoolExecutor(WEGE_JE_MODELL) for m in s.modelle}
    warten = [pools[m].submit(block, m, *x) for m in s.modelle for x in offen[m]]
    for f in warten:
        f.result()
    fehlt = sum(x[3] for x in ohne)
    print(f"{s.weg}/{s.art}: {s.zahl() - fehlt} of {s.zahl()} answers; {w.aus:.4f} USD of this start, amount {b['usd']:.2f} USD")
    for m in s.modelle:
        if leer[m] >= OHNE_ANTWORT:
            print(f"{m}: {OHNE_ANTWORT} blocks after each other without an answer; asked no more")
    if w.halt:
        print(w.halt)
        return 3
    return 1 if fehlt else 0


def main(argv):
    drin = argv[:1] == ["--innen"]
    argv = argv[drin:]
    if len(argv) != 1:
        print(__doc__, file=sys.stderr)
        return 2
    s = Soll(argv[0])
    if s.weg != "acht":
        print("lauf.py: only the eight; the other ways: lauf_abo.py", file=sys.stderr)
        return 2
    if not s.offen():
        print("nothing is missing; no call")
        return 0
    try:
        b = betrag(s)[0]
        if ersatz(s) != bool(os.environ.get("BEDROCK_FAKE")):
            raise SystemExit("FIRMA_ERSATZ and BEDROCK_FAKE belong together")
        if drin:
            verbrauchen(s)
    except SystemExit as e:
        print(f"lauf.py: {e}", file=sys.stderr)
        return 2
    if drin:
        return innen(s, b)
    if not ersatz(s):
        sys.path.insert(0, str(A))
        import bedrock_melden
        try:
            bedrock_melden.client(json.loads((A / "configs/bedrock" / f"{s.modelle[0]}.json").read_text()))
        except Exception as e:  # noqa: BLE001 - whatever is missing here would be missing in every call
            print(f"lauf.py: no client for the platform ({type(e).__name__}: {str(e)[:200]}); botocore from AWSCLI_DIR or installed, profile ducktest-bedrock", file=sys.stderr)
            return 2
    return starten(s, "lauf.py")


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
