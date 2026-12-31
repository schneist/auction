#!/usr/bin/env python3
"""The checks around a probe and a series. No model calls, no solver.

    python3 agents/firma/pruefen.py probe FOLDER             probe-pruefen.sh: complete; the reading of the answers at a real answer of every cell and at two
                                                             wrong ones; which text stood before the question; no refused calls
    python3 agents/firma/pruefen.py vollstaendig FOLDER      vollstaendig.sh: answers of every cell and model against what was to be asked; packs what is complete
    python3 agents/firma/pruefen.py alle-da [ROOT]           alle-da.sh: every released way; what was not released stands in wege/ohne.txt
    python3 agents/firma/pruefen.py fenster FOLDER           fenster.sh: may a series in a subscription start now; on this computer: its duration
    python3 agents/firma/pruefen.py danach FOLDER            fenster-danach.sh: the reading after the end; on this computer: duration and sleep
    python3 agents/firma/pruefen.py warten FOLDER            warten.sh: 0 done, 4 still running, 5 ended without being done
    python3 agents/firma/pruefen.py g-noetig                 g-noetig.sh: 0 Stufe G runs, 3 not needed (E7)
    python3 agents/firma/pruefen.py bereit                   bereit.sh: do tests, counter-tests and the run with the stand-in hold for this state
    python3 agents/firma/pruefen.py stand NAME               writes stand/NAME.sha256 with the state (tests, gegenproben, ersatzmodell)

Which text stood before the question is read from the tokens of the input: those an earlier trial counted for the same buyer and model, plus the characters
that are more or fewer here at ZEICHEN characters a token. More than TOKENS off: another text. Z1 is, letter for letter, a question of
trial 76 and must have its number of tokens. The reading of the limit: a line „YYYY-MM-DD HH:MM, Sitzung N %, Woche N %“ in FOLDER/vorher.txt, at most
60 minutes old, and in FOLDER/nachher.txt after the end. Exit 0 good, 1 not, 2 usage.
"""
import datetime
import gzip
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

from betrag import rechne

from gemeinsam import A, FIRMA, PLAN, melden
from lauf_abo import FENSTER, GRENZE, LLAMA
from start import PROBE_WARTEN, name
from wege import MODELLE, WEGE, Soll, ase, auspacken, fragen, gut, packen, pruefsumme

ZEICHEN, TOKENS = 3.7, 100        # characters a token: the eight read 3.6 to 3.9 in trial 76; the change to contracts (trial 73) is then met within 30 tokens
FRUEHER = {**{m: ("round74/serie-aus.json.gz", m) for m in MODELLE["claude"]}, "gemini-hydrogen-low": ("round62/gemini/hydrogen-low-fragen.json.gz", "gemini-hydrogen-low"),
           "Qwen4-35B-A3B": ("round62/llama/qwen4-35b-melden.json.gz", LLAMA)}
STAENDE = ("tests", "gegenproben", "ersatzmodell")
ABLESUNG = re.compile(r"(\d{4}-\d\d-\d\d \d\d:\d\d), Sitzung \d{1,3} %, Woche \d{1,3} %")


def eingabe(r):
    return sum(r["usage"].get(x) or 0 for x in ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens", "cache_read_tokens"))


# ---- the probe ----

def zeilen_von(zelle, frage, antworten):
    """What zeilen.py reads out of these answers ({name of a model: text}) to one question."""
    with tempfile.TemporaryDirectory() as t:
        lauf = Path(t) / zelle / "lauf1"
        (lauf / "prompts").mkdir(parents=True)
        (lauf / "prompts" / frage.name).write_bytes(frage.read_bytes())
        for m, text in antworten.items():
            z = lauf / m / frage.stem / "run-1"
            z.mkdir(parents=True)
            (z / "result.json").write_text(json.dumps({"is_error": False, "result": text}))
        subprocess.run([sys.executable, str(FIRMA / "zeilen.py"), str(lauf)], check=True)
        return {e["modell"]: e for e in json.loads((lauf / "zeilen.json").read_text())}


def lesen(s, fehler):
    """The reading of the answers, at a real answer of every cell, at the same with a worth above the true one, and without its JSON."""
    gueltig = {m: 0 for m in s.modelle}
    for z in s.zellen:
        auftraege = {f"{r['id']}-k{n}": b["orders"] for r in fragen().runden[s.satz] for n, b in enumerate(r["orders"])}
        echt = None
        for m in s.modelle:
            for fall, r in s.antworten(z, 1, m).items():
                o = melden.stated_orders(auftraege[re.sub(r"-(pivot|pay-as-bid)$", "", fall)], r["result"])
                gueltig[m] += not isinstance(o, str)
                echt = echt or (None if isinstance(o, str) else (m, fall, r["result"], auftraege[re.sub(r"-(pivot|pay-as-bid)$", "", fall)]))
        if echt is None:
            fehler.append(f"{z}: no model gave a valid answer")
            continue
        m, fall, text, wahr = echt
        a = json.loads(text[text.find("{"):text.rfind("}") + 1])
        for g, o in zip(a["orders"], wahr):
            g["value"] = o["value"]
        a["orders"][0]["value"] = wahr[0]["value"] + 1
        e = zeilen_von(z, s.lauf(z, 1) / "prompts" / f"{fall}.txt", {"echt": text, "falsch": json.dumps(a), "ohne": "The figures are " + str(wahr[0]["value"])})
        if not (e["echt"]["gueltig"] and e["falsch"]["gueltig"] and not e["falsch"]["wahr"] and e["falsch"]["wert_ueber"] and not e["ohne"]["gueltig"]):
            fehler.append(f"{z}: the reading takes a wrong answer for a right one or a real one for none ({m}, {fall}): {e}")
    leer = [m for m, n in gueltig.items() if n == 0]
    if leer:
        fehler.append(f"no valid answer in the whole probe: {', '.join(leer)}")
    return "valid answers: " + ", ".join(f"{m} {n} of {len(s.zellen) * len(s.kaeufer())}" for m, n in gueltig.items())


def grundlage(s):
    """{(model, round, buyer): (tokens, characters)} of the same buyers on an earlier way."""
    out, f = {}, fragen()
    if s.g:
        p = Soll(s.ordner.parent / "probe")                                    # the large rounds have no count on these ways: the probe of Teil H
        for m in s.modelle:
            for fall, r in p.antworten("H1", 1, m).items():
                out[m, None, None] = (eingabe(r), len(gefragt(p, "H1", fall)))
        return out
    ids = {r["id"]: i for i, r in enumerate(f.runden[s.satz])}
    for m in s.modelle:
        datei, bieter = ("round76/serie-ohne.json.gz", m) if s.weg == "acht" else FRUEHER[m]
        cfg = json.loads((A / "configs/bedrock" / f"{m}.json").read_text()) if s.weg == "acht" else None
        for r in json.loads(gzip.decompress((A / datei).read_bytes()))["rows"]:
            if r["bidder"] == bieter and r["run"] == "run-1" and r["case"].endswith("-pivot"):
                rid, n = r["case"][:-6].rsplit("-k", 1)
                i, n = ids[rid], int(n)
                if (i, n) in s.kaeufer():
                    t = r["inputTokens"] if cfg is None else (r["costUsd"] * 1e6 - r["outputTokens"] * cfg["preisOut"]) / cfg["preisIn"]
                    out[m, i, n] = (t, len(f.frage("Z1", i, n, 1)) if s.weg == "acht" else len(melden.prompt(f.runden["klein"][i], n, "pivot")))
    return out


def gefragt(s, z, fall):
    """All that was sent: the text of the company and the question."""
    return (s.text_der_firma(z) or "") + (s.lauf(z, 1) / "prompts" / f"{fall}.txt").read_text()


def vorspann(s, fehler):
    """Which text stood before the question."""
    import hashlib
    basis, ab, genau = grundlage(s), {m: [] for m in s.modelle}, []
    for z in s.zellen:
        text = s.text_der_firma(z)
        sha = None if text is None else hashlib.sha256((text + "\n").encode()).hexdigest()
        for m in s.modelle:
            for (i, n), (fall, r) in zip(s.kaeufer(), s.antworten(z, 1, m).items()):
                feld = {"acht": "bedrock", "lokal": "llama"}.get(s.weg)
                if feld and r[feld].get("systemtext_sha256") != sha:
                    fehler.append(f"{z}, {m}, {fall}: the system text sent is not that of the cell")
                t, zeichen = basis[(m, None, None) if s.g else (m, i, n)]
                d = eingabe(r) - t - (len(gefragt(s, z, fall)) - zeichen) / ZEICHEN
                ab[m].append((d, z))
                if z == "Z1":
                    genau.append(abs(eingabe(r) - t) < 0.5)
                    if not genau[-1]:
                        fehler.append(f"Z1, {m}, {fall}: {eingabe(r)} tokens of input, trial 76 had {t:.0f} for the same question")
    for m, dd in ab.items():
        weit = max(dd, key=lambda x: abs(x[0]), default=(0, ""))
        if abs(weit[0]) > TOKENS:
            fehler.append(f"{m}: {weit[0]:+.0f} tokens of input against the earlier way ({weit[1]}); another text stood before the question")
    if s.weg == "claude":
        firma = re.sub(r"\W+", " ", s.text_der_firma(s.zellen[0])).lower().split()
        for m in s.modelle:
            r = gut(s.ordner / "vorspann" / f"{m}.json")
            worte = re.sub(r"\W+", " ", r["result"]).lower() if r else ""
            print(f"{m}, asked which instructions stand before the question: {r['result'][:200] if r else 'no answer'}")
            if " ".join(firma[:12]) not in worte:
                fehler.append(f"{m} does not quote the text of the company as the first instruction")
    if s.weg == "gemini":
        for z in s.zellen:
            for fall in s.faelle(z):
                if (s.ordner / "gesendet" / f"{z}-lauf1" / "prompts" / f"{fall}.txt").read_text() != s.text_der_firma(z) + "\n\n" + (s.lauf(z, 1) / "prompts" / f"{fall}.txt").read_text():
                    fehler.append(f"{z}, {fall}: what was sent is not the text of the company, an empty line and the question")
    return ("tokens of input against the earlier way, the furthest off of each model: " + ", ".join(f"{m} {max(dd, key=lambda x: abs(x[0]))[0]:+.0f}" for m, dd in ab.items() if dd)
            + (f"; Z1 has the tokens of trial 76 in {sum(genau)} of {len(genau)}" if genau else ""))


def abgelehnt(s, fehler):
    n = 0
    for (z, _, m), rr in s.stand().items():
        for fall, r in rr.items():
            d = r.get("permission_denials") or (r.get("agy") or {}).get("denied_actions")
            n += 1
            if d:
                fehler.append(f"{z}, {m}, {fall}: the tool refused calls: {str(d)[:120]}")
    return f"refused calls: looked at {n} answers"


def probe(s):
    if not s.probe:
        raise SystemExit(f"probe-pruefen: {s.ordner} is not a probe")
    fehler = []
    fehlt = [(z, m, len(s.faelle(z)) - len(r)) for (z, _, m), r in s.stand().items() if len(r) < len(s.faelle(z))]
    if fehlt or s.vorspann_offen():
        print(f"probe-pruefen: not complete: {fehlt[:8]}" + (f"; no answer which text stands before the question: {s.vorspann_offen()}" if s.vorspann_offen() else ""))
        return 1
    print(f"probe-pruefen: {s.zahl()} answers, {len(s.zellen)} cells, {len(s.modelle)} models")
    print(lesen(s, fehler))
    print(vorspann(s, fehler))
    if s.weg in ("claude", "gemini"):
        print(abgelehnt(s, fehler))
    if s.weg == "acht":
        print(f"cost of the probe: {sum(r['total_cost_usd'] for rr in s.stand().values() for r in rr.values()):.4f} USD (total_cost_usd)")
    for f in fehler:
        print("  FAULT", f)
    print(f"probe-pruefen: {len(fehler)} faults")
    if not fehler:
        packen(s)
    return 1 if fehler else 0


# ---- complete ----

def fehlt_in(s):
    """Lines on what is missing."""
    out = []
    for (z, k, m), r in s.stand().items():
        n = len(s.faelle(z))
        if len(r) < n:
            erste = next(f for f in s.faelle(z) if f not in r)
            out.append(f"{s.weg}/{s.art} {z} lauf{k} {m}: {len(r)} of {n}, first missing {erste}")
    return out


def vollstaendig(s):
    fehlt = fehlt_in(s)
    print("\n".join(fehlt[:40] + ([f"... {len(fehlt) - 40} more"] if len(fehlt) > 40 else [])))
    da = sum(len(r) for r in s.stand().values())
    print(f"vollstaendig: {da} of {s.zahl()} answers; {len(s.zellen)} cells, {s.laeufe} runs, {len(s.modelle)} models; {len(fehlt)} runs of a cell and model not complete")
    packen(s)
    return 1 if fehlt else 0


def ohne(wurzel):
    """{way/kind: reason} of what the user did not release, wege/ohne.txt: „<way>/<kind>: <reason, date>“."""
    f = wurzel / "ohne.txt"
    return dict(z.split(": ", 1) for z in f.read_text().splitlines() if z.strip()) if f.exists() else {}


def serien(wurzel=WEGE):
    """The folders of the series the evaluation reads: those that were released."""
    weg = ohne(wurzel)
    alle = ["acht/serie"] + [f"{w}/serie" for w in MODELLE if w != "acht"] + ([f"{w}/stufe-g" for w in MODELLE if w != "acht"] if g_noetig()[0] else [])
    if "acht/serie" in weg:
        raise SystemExit("alle-da: the series of the eight cannot be left out")
    return [a for a in alle if a not in weg], {a: weg[a] for a in alle if a in weg}


def alle_da(wurzel=WEGE):
    da, weg = serien(wurzel)
    fehlt = []
    for a in da:
        s = Soll(wurzel / a)
        if s.ordner.exists():
            auspacken(s)
        f = fehlt_in(s)
        print(f"{a}: {s.zahl()} answers to be there; {len(f)} runs of a cell and model not complete")
        fehlt += f
    for a, grund in weg.items():
        print(f"{a}: not released: {grund}")
    print("\n".join(fehlt[:40]))
    print(f"alle-da: {len(da)} ways, {len(fehlt)} runs not complete" + ("; a way the user did not release goes into agents/firma/wege/ohne.txt with its reason" if fehlt else ""))
    return 1 if fehlt else 0


# ---- the limit and the time ----

def ablesung(datei):
    try:
        m = ABLESUNG.fullmatch(datei.read_text().strip())
    except OSError:
        m = None
    if not m:
        raise SystemExit(f"no reading: put a line „YYYY-MM-DD HH:MM, Sitzung N %, Woche N %“ into {datei}")
    return m[0], datetime.datetime.strptime(m[1], "%Y-%m-%d %H:%M")


def fenster(s):
    if s.probe or s.weg == "acht":
        raise SystemExit("fenster: only before a series in a subscription or on this computer")
    b = rechne(s)
    print("\n".join(b["zeilen"]))
    if not b["aufrufe"] or s.weg == "lokal":
        return 0
    text, zeit = ablesung(s.ordner / "vorher.txt")
    alt = (datetime.datetime.now() - zeit).total_seconds() / 60
    if not -1 <= alt <= 60:
        print(f"fenster: the reading is {alt:.0f} minutes old, at most 60; read it again")
        return 1
    print(f"fenster: reading before: {text}")
    if s.weg == "gemini":
        print("fenster: the window of this subscription is not measured; the reading is all there is")
        return 0
    neu = b["usd"]
    if neu > GRENZE:
        print(f"fenster: {neu:.2f} USD do not fit one window of {GRENZE:.0f} USD; lauf_abo.py waits between them, at least {int(neu // GRENZE) * FENSTER // 3600} hours in all")
        neu = GRENZE - 5
    return subprocess.run([sys.executable, str(ase() / "tools/limit-fenster.py"), "--neu", f"{neu:.2f}", "--grenze", f"{GRENZE:g}", str(s.ordner.parent)]).returncode


def danach(s):
    dauer = [s.ordner / f"{name(s)}.{x}" for x in ("dauer", "schlaf")]
    if s.weg == "lokal":
        if not all(d.exists() for d in dauer):
            print("fenster-danach: no measured duration")
            return 1
        print(f"fenster-danach: {int(dauer[0].read_text()) / 3600:.2f} hours, of them {dauer[1].read_text().strip()} s asleep")
        return 0
    text, zeit = ablesung(s.ordner / "nachher.txt")
    ende = datetime.datetime.fromtimestamp((s.ordner / f"{name(s)}.fertig").stat().st_mtime)
    nach = (zeit - ende).total_seconds() / 60
    if nach < -1:
        print(f"fenster-danach: the reading is from {-nach:.0f} minutes before the end; read it again")
        return 1
    print(f"fenster-danach: {text}, {nach:.0f} minutes after the end" + ("; more than 60, so the use of the series cannot be told from the rest of the account" if nach > 60 else ""))
    return 0


def warten(s):
    if not (s.ordner / f"{name(s)}.lock").exists():
        n = s.offen()
        print(f"warten: no run {name(s)}; {n} calls missing" + (": ended without being done" if n else ""))
        return 5 if n else 0
    rc = subprocess.run(["bash", str(ase() / "tools/lauf-warten.sh"), name(s), str(s.ordner), str(PROBE_WARTEN)]).returncode
    log = s.ordner / f"{name(s)}.log"
    if (s.ordner / f"{name(s)}.fertig").exists():
        print(log.read_text()[-1500:])
        return 0 if rc == 0 else 5
    return rc


def g_noetig():
    """(does Stufe G run, why) by E7: the wording does not pay on the small rounds, or K3 is above its threshold in a row."""
    klein = (FIRMA / "fassung.txt").read_text().splitlines()[1]
    assert klein in ("kleine Runden: lohnt sich", "kleine Runden: lohnt sich nicht"), klein
    k3 = json.loads((FIRMA / "k3.json").read_text())
    grenze = PLAN["k3"]["hoechstens_punkte"]
    zu = [r for r in k3 if r["kleinster"] is None or r["kleinster"] > grenze]
    return klein.endswith("nicht") or bool(zu), f"K1: {klein}; K3: smallest difference above {grenze} points in {len(zu)} of {len(k3)} rows"


# ---- the state ----

def bereit():
    fehler, jetzt = [], pruefsumme()
    for n in STAENDE:
        f = FIRMA / "stand" / f"{n}.sha256"
        if not f.exists() or f.read_text().split()[0] != jetzt:
            fehler.append(f"{n}.sh did not run green for this state")
    if fehler:
        print("\n".join(f"  FAULT {f}" for f in fehler) + f"\nbereit: state {jetzt[:12]}, {len(fehler)} faults; the rest is looked at when they are gone")
        return 1
    git = lambda *a: subprocess.run(["git", "-C", str(A.parent), *a], capture_output=True, text=True, check=True).stdout
    if schmutz := git("status", "--porcelain", "--", ".", ":!agents/firma"):
        fehler.append(f"the clone is not clean outside agents/firma: {schmutz.split(chr(10))[0]}")
    if git("status", "--porcelain", "--", "agents/firma/vorhersagen.md") or not git("log", "-1", "--format=%h", "--", "agents/firma/vorhersagen.md"):
        fehler.append("vorhersagen.md is not in a commit as it stands")
    o71 = ase() / "knowledge/o71"
    for hier, dort in (("plan.json", "artikel-a-plan.json"), ("plan-auszug.md", "artikel-a-plan-auszug.md"), ("skripte.md", "plan-a-flows/skripte.md")):
        if (FIRMA / hier).read_bytes() != (o71 / dort).read_bytes():
            fehler.append(f"{hier} is not the {dort} of ase")
    for f in fehler:
        print("  FAULT", f)
    print(f"bereit: state {jetzt[:12]}, {len(fehler)} faults")
    return 1 if fehler else 0


def main(argv):
    mit = {"probe": probe, "vollstaendig": vollstaendig, "fenster": fenster, "danach": danach, "warten": warten}
    if len(argv) == 2 and argv[0] in mit:
        return mit[argv[0]](Soll(argv[1]))
    if len(argv) == 2 and argv[0] == "stand" and argv[1] in STAENDE:
        (FIRMA / "stand").mkdir(exist_ok=True)
        (FIRMA / "stand" / f"{argv[1]}.sha256").write_text(pruefsumme() + "\n")
        return 0
    if argv[:1] == ["alle-da"] and len(argv) < 3:
        return alle_da(*(Path(a).resolve() for a in argv[1:]))
    if argv == ["bereit"]:
        return bereit()
    if argv == ["g-noetig"]:
        ja, warum = g_noetig()
        print(f"g-noetig: {warum}; Stufe G {'runs' if ja else 'is not needed'}")
        return 0 if ja else 3
    print(__doc__, file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
