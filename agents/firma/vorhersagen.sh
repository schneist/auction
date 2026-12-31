#!/usr/bin/env bash
# Druckt je festgeschriebener Vorhersage „<Nummer>: <Ausgang>“ aus <ziel>/auswertung.json, dahinter, was gezählt ist.
#   agents/firma/vorhersagen.sh [<ziel>]      Vorgabe: der Ordner, in den auswertung.sh schreibt
# Exit 0 auch mit „nicht entscheidbar“ und „offen“; 1, wenn auswertung.json fehlt.
hier=$(cd "$(dirname "$0")" && pwd)
exec python3 - "${1:-$hier/wege/auswertung}/auswertung.json" <<'PY'
import json, sys
try:
    d = json.load(open(sys.argv[1]))
except OSError as e:
    sys.exit(f"vorhersagen: {e}")
platz = {(r["runden"], r["modell"]): r for r in d["regelvergleich"]}
for v in d["vorhersagen"]:
    teile = []
    for e in v["eintraege"]:
        t = f"{e['schwelle'].split(',')[0]}: " + ("offen" if e["gezaehlt"] is None else f"{len(e['gezaehlt'])} ({', '.join(e['gezaehlt']) or 'keines'})")
        if "nicht_entscheidbar" in e:
            satz = "klein" if "HV" in e["vergleich"] else "gross"
            t += "; Platz: " + ", ".join(f"{m} {platz[satz, m]['platz']:.2f}" for m in e["modelle"] if m not in e.get("fehlt", []))
        if e.get("fehlt"):
            t += "; ohne Antworten, Weg nicht freigegeben: " + ", ".join(e["fehlt"])
        teile.append(t)
    print(f"{v['nr']}: {v['ausgang']} | " + " | ".join(teile))
PY
