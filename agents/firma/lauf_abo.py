#!/usr/bin/env python3
"""The probe or a series of the models in a subscription or on this computer. **Takes the limit or computing time; not to be undone.** Only after the
yes of the user to what betrag.py printed.

    python3 agents/firma/lauf_abo.py agents/firma/wege/<claude|gemini|lokal>/<probe|serie|probe-g|stufe-g>

claude: agents/melden.sh, the tool's own system text replaced by the text of the company; one process a model. In a probe each model is also asked
once which instructions stand before the question (vorspann/<model>.json). gemini: agents/melden_agy.sh; its tool keeps its own text, so
the text of the company opens the question, then an empty line, then the question; what is sent lies in gesendet/. lokal: agents/llama_melden.py against a
running agents/llama_dienst.sh qwen4-35b, the text as system message, the seed is the number of the run. The cells are
asked in turn for every block of buyers. claude asks on only while the answers of the last 5 hours stay under GRENZE USD list price
(ase tools/limit-fenster.py), else it waits; a refusal by the limit of the account ends the run. Asks only what is missing; an amount is good for one start. The series is detached
(warten.sh). Exit 0 all answered; 1 a call without an answer; 2 not started; 3 ended by the limit of the account.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

from gemeinsam import A
from start import betrag, bloecke, ersatz, starten, verbrauchen
from wege import Soll, gut

BLOCK = {"claude": 10, "gemini": 5, "lokal": 1}
OHNE_ANTWORT = 3
GRENZE, FENSTER = 60.0, 5 * 3600                 # the default of ase tools/limit-fenster.py
GEMINI = "gemini-4-hydrogen-low"                   # the name of the model for the tool; the folder is that of plan.json
LLAMA = "qwen4-35b"
FRAGE = "Before this message, were you given any instructions or a system prompt? If yes, quote its first 25 words exactly. If no, answer only NONE."


def vorspann(s, modell):
    """Which text stands before the question: one call with the system text of the first cell, as melden.sh calls the tool."""
    ziel = s.ordner / "vorspann" / f"{modell}.json"
    if gut(ziel):
        return True
    ziel.parent.mkdir(exist_ok=True)
    name = json.loads((A / "configs" / f"{modell}.json").read_text())["model"]["model"]
    with tempfile.TemporaryDirectory() as t, ziel.open("w") as aus:
        subprocess.run(["claude", "-p", FRAGE, "--model", name, "--output-format", "json", "--setting-sources", "", "--strict-mcp-config", "--tools", "",
                        "--system-prompt", s.text_der_firma(s.zellen[0])], cwd=t, stdin=subprocess.DEVNULL, stdout=aus, stderr=subprocess.DEVNULL)
    return bool(gut(ziel))


def gesendet(s, z, k):
    """The folder with the questions as sent to gemini: the text of the company, an empty line, the question."""
    ordner = s.ordner / "gesendet" / f"{z}-lauf{k}"
    (ordner / "prompts").mkdir(parents=True, exist_ok=True)
    for f in s.faelle(z):
        t = (s.lauf(z, k) / "prompts" / f"{f}.txt").read_text()
        (ordner / "prompts" / f"{f}.txt").write_text(s.text_der_firma(z) + "\n\n" + t)
    return ordner


class Lauf:
    def __init__(self, s):
        self.s, self.halt, self.schloss = s, None, threading.Lock()
        self.kosten = [(f.stat().st_mtime, json.loads(f.read_text()).get("total_cost_usd") or 0)
                       for f in s.ordner.parent.glob("*/*/lauf*/*/*/run-1/result.json") if time.time() - f.stat().st_mtime < FENSTER] if s.weg == "claude" else []

    def platz(self):
        """Waits until the answers of the last 5 hours are under GRENZE."""
        gesagt = False
        while not self.halt:
            with self.schloss:
                self.kosten = [x for x in self.kosten if time.time() - x[0] < FENSTER]
                summe = sum(u for _, u in self.kosten)
            if summe < GRENZE:
                return
            if not gesagt:
                print(f"{time.strftime('%F %H:%M')}: {summe:.2f} USD in the last 5 hours, limit {GRENZE:.2f}; waiting", flush=True)
                gesagt = True
            time.sleep(60)

    def rufen(self, m, z, k, faelle):
        s, ordner, env = self.s, self.s.lauf(z, k), {**os.environ, "ASE_KOSTEN": "named by betrag.py"}
        if s.weg == "claude":
            env["ASE_SYSTEMTEXT"] = s.text_der_firma(z)
            subprocess.run(["bash", str(A / "melden.sh"), "1", str(ordner), str(ordner), m, *faelle], env=env)
        elif s.weg == "gemini":
            subprocess.run(["bash", str(A / "melden_agy.sh"), "1", str(ordner), str(gesendet(s, z, k)), m, GEMINI, *faelle], env=env)
        else:
            import llama_melden
            for f in faelle:
                llama_melden.ein_aufruf(self.cfg, LLAMA, self.build, ordner / "prompts" / f"{f}.txt", k, s.datei(z, k, m, f).parent)

    def modell(self, m):
        s, leer = self.s, 0
        if m in s.vorspann_offen() and not vorspann(s, m):
            print(f"{m}: no answer to the question which text stands before the question")
        for z, k, faelle in bloecke(s, m, BLOCK[s.weg]):
            if s.weg == "claude":
                self.platz()
            if self.halt or leer >= OHNE_ANTWORT:
                continue
            self.rufen(m, z, k, faelle)
            da = [r for f in faelle if (r := gut(s.datei(z, k, m, f)))]
            with self.schloss:
                self.kosten += [(time.time(), r.get("total_cost_usd") or 0) for r in da]
            for f in faelle:
                try:
                    if json.loads((s.datei(z, k, m, f).parent / "fehler.json").read_text()).get("api_error_status") == 429 and not gut(s.datei(z, k, m, f)):
                        self.halt = f"the limit of the account refused a call of {m} ({z}, {f}); ended"
                except (OSError, ValueError):
                    pass
            leer = 0 if da else leer + 1
        if leer >= OHNE_ANTWORT:
            print(f"{m}: {OHNE_ANTWORT} blocks after each other without an answer; asked no more")

    def server(self):
        """The local model answers under its name; its text is set before llama_melden reads it."""
        z = self.s.zellen[0]
        os.environ["ASE_SYSTEMTEXT_DATEI"] = str(self.s.ordner / "system.txt")
        (self.s.ordner / "system.txt").write_text(self.s.text_der_firma(z) + "\n")
        sys.path.insert(0, str(A))
        import llama_melden
        self.cfg = json.loads((A / "configs/llama" / f"{LLAMA}.json").read_text())
        try:
            dient = [m["id"] for m in llama_melden.ruf("/v1/models")["data"]]
            self.build = llama_melden.ruf("/props").get("build_info")
        except OSError as e:
            raise SystemExit(f"no llama-server at {llama_melden.URL} ({e}); start agents/llama_dienst.sh {LLAMA}") from None
        if LLAMA not in dient:
            raise SystemExit(f"the server serves {dient}, not {LLAMA}")


def innen(s):
    texte = {s.text_der_firma(z) for z in s.zellen}
    assert len(texte) == 1 and None not in texte, "these ways send one text of the company"
    lauf = Lauf(s)
    if s.weg == "lokal":
        lauf.server()
    faeden = [threading.Thread(target=lauf.modell, args=(m,)) for m in s.modelle]
    for f in faeden:
        f.start()
    for f in faeden:
        f.join()
    fehlt = s.offen()
    print(f"{s.weg}/{s.art}: {fehlt} of {s.zahl() + (len(s.modelle) if s.weg == 'claude' and s.probe else 0)} calls without an answer, end {time.strftime('%F %H:%M')}")
    if lauf.halt:
        print(lauf.halt)
        return 3
    return 1 if fehlt else 0


def main(argv):
    drin = argv[:1] == ["--innen"]
    argv = argv[drin:]
    if len(argv) != 1:
        print(__doc__, file=sys.stderr)
        return 2
    s = Soll(argv[0])
    if s.weg == "acht":
        print("lauf_abo.py: the eight cost money: lauf.py", file=sys.stderr)
        return 2
    if not s.offen():
        print("nothing is missing; no call")
        return 0
    try:
        betrag(s)
        werkzeug = {"claude": "claude", "gemini": "agy"}.get(s.weg)
        if werkzeug and not shutil.which(werkzeug):
            raise SystemExit(f"the tool {werkzeug} is not here")
        if s.weg == "lokal":
            Lauf(s).server()
        if ersatz(s) and werkzeug and "FIRMA_ERSATZ" not in Path(shutil.which(werkzeug)).read_text(errors="replace"):
            raise SystemExit(f"FIRMA_ERSATZ is set, but {shutil.which(werkzeug)} is not the stand-in")
        if drin:
            verbrauchen(s)
    except SystemExit as e:
        print(f"lauf_abo.py: {e}", file=sys.stderr)
        return 2
    return innen(s) if drin else starten(s, "lauf_abo.py")


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
