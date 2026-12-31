"""What a probe or a series of the trial „Firma und Sparten“ asks, on every way, and what of it is there. No model calls.

A folder is <root>/<way>/<kind>, on disk agents/firma/wege/<way>/<kind>: the way is acht, claude, gemini or lokal, the kind probe, serie, probe-g or stufe-g.
In it <cell>/lauf<k>/ holds prompts/<case>.txt, system.txt where the cell has a text of the company, and <model>/<case>/run-1/result.json as the
scripts in agents/ write it. `Soll(folder)` names cells, runs, models and cases. A complete run is kept in git as
<model>.json.gz (`packen`), from which `auspacken` writes the answers again; the loose files are not in git.

FIRMA_RUNDEN=<n> (only for the stand-in, never under agents/firma/wege): a series asks the first n rounds only."""
import gzip
import hashlib
import json
import os
import sys
from pathlib import Path

from fragen import REGEL, SATZ, ZELLEN, Fragen, systemtext
from gemeinsam import A, FIRMA, PLAN

sys.path.insert(0, str(A / "round73"))
import lauf73  # noqa: E402

WEGE = FIRMA / "wege"
H = {w["weg"]: w["modelle"] for w in PLAN["teil_h"]["wege"]}
MODELLE = {"acht": PLAN["modelle"], "claude": H["Abo Claude"], "gemini": H["Abo Gemini"], "lokal": H["lokal"]}
ARTEN = {"acht": ("probe", "serie"), **{w: ("probe", "serie", "probe-g", "stufe-g") for w in ("claude", "gemini", "lokal")}}
PROBE_VON = {"serie": "probe", "stufe-g": "probe-g"}
OHNE = {"stand", "wege", "muster", "__pycache__"}             # folders of agents/firma that do not count for the state, as skripte.md names them
SPAETER = {"README.md", "einwaende.md"}                    # written by the flows after the build (a5-lesen, a7-auswertung); no script reads them
_FRAGEN = []


def fragen():
    if not _FRAGEN:
        _FRAGEN.append(Fragen())
    return _FRAGEN[0]


def pruefsumme():
    """The state for which tests, counter-tests and the run with the stand-in hold: every file of agents/firma and agents/firma-abnahme."""
    h = hashlib.sha256()
    for wurzel in (FIRMA, A / "firma-abnahme"):
        for f in sorted(p for p in wurzel.rglob("*") if p.is_file()):
            teile = f.relative_to(wurzel).parts
            if "__pycache__" in teile or wurzel == FIRMA and (teile[0] in OHNE or f.name in SPAETER and len(teile) == 1):
                continue
            h.update(f"{wurzel.name}/{'/'.join(teile)}".encode() + b"\0" + hashlib.sha256(f.read_bytes()).digest())
    return h.hexdigest()


def ase():
    """The clone of ase: ASE_REPO, or beside this one."""
    p = Path(os.environ.get("ASE_REPO") or A.parent.parent / "agentic-step-engine")
    if not (p / "tools/lauf.sh").is_file():
        raise SystemExit(f"no clone of ase at {p}; set ASE_REPO")
    return p


def gut(datei):
    """The result if it is an answer, else None."""
    try:
        r = json.loads(datei.read_text())
    except (OSError, ValueError):
        return None
    return r if r.get("is_error") is False and r.get("result") else None


class Soll:
    def __init__(self, ordner):
        self.ordner = Path(ordner).resolve()
        self.art, self.weg = self.ordner.name, self.ordner.parent.name
        if self.art not in ARTEN.get(self.weg, ()):
            raise SystemExit(f"{ordner}: not <way>/<kind>; the ways and their kinds: {ARTEN}")
        self.g = self.art in ("probe-g", "stufe-g")
        self.probe = self.art.startswith("probe")
        self.zellen = [z["zelle"] for z in PLAN["zellen"]] if self.weg == "acht" else PLAN["stufe_g"] if self.g else [z["zelle"] for z in PLAN["teil_h"]["zellen"]]
        self.satz = SATZ[self.zellen[0]]
        self.laeufe = 1 if self.probe or self.g else PLAN["runden"][self.satz]["laeufe"]
        self.modelle = MODELLE[self.weg]
        self.nur_runden = int(os.environ.get("FIRMA_RUNDEN") or 0)
        if self.nur_runden and WEGE in self.ordner.parents:
            raise SystemExit("FIRMA_RUNDEN is for the stand-in, not for agents/firma/wege")
        self._kaeufer = None

    def kaeufer(self):
        """[(round, buyer)] every cell asks: all of them; in a probe on the large rounds those of trial 73, on the small ones the
        buyer with the longest question (the same in every cell, so that the cells of a model differ only as they should)."""
        if self._kaeufer is None:
            f, z = fragen(), self.zellen[0]
            alle = [(i, n) for _, i, n in f.faelle(z)]
            if self.probe and self.satz == "gross":
                want = {c.rsplit("-", 1)[0] for c in lauf73.probe_cases({"rounds": f.runden["gross"]})}
                alle = [(i, n) for fall, i, n in f.faelle(z) if fall.split("-pivot")[0] in want]
                assert len(alle) == 4
            elif self.probe:
                alle = [max(alle, key=lambda x: (len(f.frage("H1", *x, 1)), -x[0], -x[1]))]
            elif self.nur_runden:
                alle = [x for x in alle if x[0] < self.nur_runden]
            self._kaeufer = alle
        return self._kaeufer

    def fall(self, zelle, i, n):
        return f"{fragen().runden[self.satz][i]['id']}-k{n}-{REGEL[ZELLEN[zelle]['regel']]}"

    def faelle(self, zelle):
        return [self.fall(zelle, i, n) for i, n in self.kaeufer()]

    def lauf(self, zelle, k):
        return self.ordner / zelle / f"lauf{k}"

    def laeufe_alle(self):
        return [(z, k) for k in range(1, self.laeufe + 1) for z in self.zellen]

    def zahl(self):
        return len(self.kaeufer()) * len(self.laeufe_alle()) * len(self.modelle)

    def datei(self, zelle, k, modell, fall):
        return self.lauf(zelle, k) / modell / fall / "run-1" / "result.json"

    def antworten(self, zelle, k, modell):
        """{case: result} of the answers that are there."""
        return {f: r for f in self.faelle(zelle) if (r := gut(self.datei(zelle, k, modell, f)))}

    def stand(self):
        """{(cell, run, model): {case: result}}"""
        return {(z, k, m): self.antworten(z, k, m) for z, k in self.laeufe_alle() for m in self.modelle}

    def vorspann_offen(self):
        """The models of claude whose probe has not yet said which text stands before the question."""
        return [m for m in self.modelle if self.weg == "claude" and self.probe and not gut(self.ordner / "vorspann" / f"{m}.json")]

    def offen(self):
        """The number of calls that are missing."""
        return sum(len(self.faelle(z)) - len(r) for (z, _, _), r in self.stand().items()) + len(self.vorspann_offen())

    def schreiben(self):
        for z, k in self.laeufe_alle():
            fragen().schreiben(self.ordner, z, k, set(self.faelle(z)))

    def text_der_firma(self, zelle):
        return systemtext(ZELLEN[zelle])


FELDER = ("is_error", "result", "usage", "total_cost_usd", "model", "stop_reason")


def packen(soll):
    """Writes <cell>/lauf<k>/<model>.json.gz for every complete run; the same bytes for the same answers."""
    for (z, k, m), r in soll.stand().items():
        if len(r) == len(soll.faelle(z)):
            kurz = {f: {x: a[x] for x in FELDER if x in a} for f, a in r.items()}
            inhalt = gzip.compress(json.dumps(kurz, ensure_ascii=False, sort_keys=True).encode(), mtime=0)
            ziel = soll.lauf(z, k) / f"{m}.json.gz"
            if not ziel.exists() or ziel.read_bytes() != inhalt:
                ziel.write_bytes(inhalt)


def auspacken(soll):
    """The questions, and the answers of every packed run that are not there as files; returns their number."""
    soll.schreiben()
    n = 0
    for z, k in soll.laeufe_alle():
        for m in soll.modelle:
            pack = soll.lauf(z, k) / f"{m}.json.gz"
            if pack.exists():
                for fall, r in json.loads(gzip.decompress(pack.read_bytes())).items():
                    ziel = soll.datei(z, k, m, fall)
                    if not ziel.exists():
                        ziel.parent.mkdir(parents=True, exist_ok=True)
                        ziel.write_text(json.dumps(r, ensure_ascii=False))
                        n += 1
    return n
