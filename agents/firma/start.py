"""Shared by lauf.py and lauf_abo.py: the conditions of a start, the start under ase tools/lauf.sh, the blocks of questions. No model calls."""
import datetime
import json
import os
import subprocess
import sys

from wege import FIRMA, WEGE, ase, pruefsumme

GRENZE_STUNDEN = 24                     # an amount older than this is named again
PROBE_WARTEN = 3400                     # seconds, below the 3600 of a step of the flow


def name(s):
    return f"firma-{s.weg}-{s.art}"


def ersatz(s):
    """True with the stand-in; it never writes under agents/firma/wege."""
    if not os.environ.get("FIRMA_ERSATZ"):
        return False
    if WEGE in s.ordner.parents:
        raise SystemExit("FIRMA_ERSATZ: the stand-in does not write under agents/firma/wege")
    return True


def verbrauchte(s):
    """The amounts of this folder that a start has used, the oldest first."""
    return sorted(s.ordner.glob("betrag-*.json"))


def verbrauchen(s):
    """An amount is good for one start: the start that is about to call takes betrag.json away, in one step, so that of two starts one gets it."""
    try:
        (s.ordner / "betrag.json").rename(s.ordner / f"betrag-{datetime.datetime.now(datetime.timezone.utc):%Y%m%dT%H%M%S%f}.json")
    except OSError:
        raise SystemExit("no start: another start has used this amount; name it again") from None


def betrag(s):
    """The amount named before this start; ends the start without it."""
    if not (s.ordner / "betrag.json").exists() and verbrauchte(s):
        raise SystemExit(f"no start: the amount was used by an earlier start; name it again: python3 agents/firma/betrag.py {s.ordner}, then the yes of the user")
    try:
        b = json.loads((s.ordner / "betrag.json").read_text())
    except (OSError, ValueError):
        raise SystemExit(f"no start without its amount: python3 agents/firma/betrag.py {s.ordner}, then the yes of the user") from None
    if b["stand"] != pruefsumme():
        raise SystemExit("no start: the scripts changed after the amount was named; name it again")
    alt = datetime.datetime.now(datetime.timezone.utc) - datetime.datetime.fromisoformat(b["zeit"])
    if alt > datetime.timedelta(hours=GRENZE_STUNDEN):
        raise SystemExit(f"no start: the amount is {alt} old; name it again")
    offen = s.offen()
    if offen > b["aufrufe"]:
        raise SystemExit(f"no start: {offen} calls are missing, the amount was named for {b['aufrufe']}")
    return b, offen


def starten(s, skript):
    """The run itself with the stand-in; else under tools/lauf.sh, a probe with waiting for its end."""
    s.schreiben()
    aufruf = [sys.executable, str(FIRMA / skript), "--innen", str(s.ordner)]
    if ersatz(s):
        return subprocess.run(aufruf, env={**os.environ, "ASE_LAUF": "1"}).returncode
    werkzeug = ase() / "tools"
    rc = subprocess.run(["bash", str(werkzeug / "lauf.sh"), name(s), str(s.ordner), *aufruf], cwd=FIRMA.parent.parent).returncode
    if rc or not s.probe:
        return rc
    rc = subprocess.run(["bash", str(werkzeug / "lauf-warten.sh"), name(s), str(s.ordner), str(PROBE_WARTEN)]).returncode
    print((s.ordner / f"{name(s)}.log").read_text()[-2000:])
    return rc


def bloecke(s, modell, groesse):
    """[(cell, run, [cases that are missing])]: run by run, in blocks of buyers, the cells of a block after each other, so that the cells of a
    comparison are asked at nearly the same time."""
    out, kk = [], s.kaeufer()
    for k in range(1, s.laeufe + 1):
        da = {z: s.antworten(z, k, modell) for z in s.zellen}
        for a in range(0, len(kk), groesse):
            for z in s.zellen:
                fehlt = [f for i, n in kk[a:a + groesse] if (f := s.fall(z, i, n)) not in da[z]]
                if fehlt:
                    out.append((z, k, fehlt))
    return out
