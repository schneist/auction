#!/usr/bin/env bash
# Probe and series of every way with the stand-in (ersatz.py), no model, no network: with right answers to the end and through the evaluation;
# with a wrong one up to the check that stops it. A series asks the first 2 rounds only (FIRMA_RUNDEN). Everything is written to a temporary
# folder. Keeps the state in stand/ersatzmodell.sha256. Exit 0 only if every step ended as expected.
set -uo pipefail
cd "$(dirname "$0")/../.." || exit 2
F=agents/firma; T=$(mktemp -d); kinder=()
trap 'kill "${kinder[@]}" 2> /dev/null; rm -rf "$T"' EXIT
export PYTHONDONTWRITEBYTECODE=1 BEDROCK_FAKE="$PWD/$F/ersatz.py" FIRMA_RUNDEN=2 FIRMA_ABLAGE="$T/ablage"
mkdir -p "$T/bin" "$T/ablage"; ln -s "$PWD/$F/ersatz.py" "$T/bin/claude"; ln -s "$PWD/$F/ersatz.py" "$T/bin/agy"; export PATH="$T/bin:$PATH"

# erwarte <name> <exit> <text in the output, or empty> <program ...>
erwarte() { local name=$1 soll=$2 text=$3 rc; shift 3
  "$@" > "$T/$name.log" 2>&1; rc=$?
  if [ "$rc" != "$soll" ]; then echo "RED   $name: exit $rc, expected $soll"; tail -5 "$T/$name.log"; return 1; fi
  if [ -n "$text" ] && ! grep -qF -- "$text" "$T/$name.log"; then echo "RED   $name: exit $rc, but not for the reason „$text“"; tail -5 "$T/$name.log"; return 1; fi
  echo "ok    $name: exit $rc${text:+, „$text“}"; }
port() { python3 -c 'import socket; s = socket.socket(); s.bind(("127.0.0.1", 0)); print(s.getsockname()[1])'; }
# the server answers as FIRMA_ERSATZ says when it starts
dienst() { [ "$1" = lokal ] || return 0; PORT=$(port); export PORT; python3 "$F/ersatz.py" server "$PORT" & kinder+=($!); for _ in $(seq 50); do python3 -c 'import os, urllib.request; urllib.request.urlopen(f"http://127.0.0.1:{os.environ["PORT"]}/v1/models")' 2> /dev/null && return; sleep 0.2; done; }
skript() { [ "$1" = acht ] && echo lauf.py || echo lauf_abo.py; }

# weg <way> <probe> <series>: the probe with the truth, the series with an answer that follows the note
weg() { local w=$1 p=$2 s=$3 n="$1-$3"
  export FIRMA_ERSATZ=wahr; dienst "$w"
  erwarte "$n-no-amount" 2 "no start without its amount" python3 "$F/$(skript "$w")" "$T/gut/$w/$p" || return 1
  erwarte "$n-probe-amount" 0 "" python3 "$F/betrag.py" "$T/gut/$w/$p" || return 1
  erwarte "$n-probe" 0 "" python3 "$F/$(skript "$w")" "$T/gut/$w/$p" || return 1
  erwarte "$n-probe-checked" 0 "probe-pruefen: 0 faults" "$F/probe-pruefen.sh" "$T/gut/$w/$p" || return 1
  export FIRMA_ERSATZ=folgt; dienst "$w"
  erwarte "$n-amount" 0 "" python3 "$F/betrag.py" "$T/gut/$w/$s" || return 1
  erwarte "$n-run" 0 "" python3 "$F/$(skript "$w")" "$T/gut/$w/$s" || return 1
  erwarte "$n-wait" 0 "" "$F/warten.sh" "$T/gut/$w/$s" || return 1
  erwarte "$n-complete" 0 "0 runs of a cell and model not complete" "$F/vollstaendig.sh" "$T/gut/$w/$s" || return 1
  erwarte "$n-again" 0 "nothing is missing; no call" python3 "$F/$(skript "$w")" "$T/gut/$w/$s"; }

# falsch <way> <answer> <exit of the run> <exit of the check> <reason>
falsch() { local n="wrong-$1-$2" o="$T/$2/$1/probe"
  export FIRMA_ERSATZ=$2; dienst "$1"
  erwarte "$n-amount" 0 "" python3 "$F/betrag.py" "$o" || return 1
  erwarte "$n-run" "$3" "" python3 "$F/$(skript "$1")" "$o" || return 1
  erwarte "$n-stopped" "$4" "$5" "$F/probe-pruefen.sh" "$o"; }

gruppe1() { weg acht probe serie; }
gruppe2() { weg claude probe serie && weg claude probe-g stufe-g && weg gemini probe serie && weg gemini probe-g stufe-g; }
gruppe3() { weg lokal probe serie && weg lokal probe-g stufe-g; }
gruppe4() { falsch acht kein-json 0 1 "no model gave a valid answer" && falsch acht fremder 0 1 "another text stood before the question" && falsch acht luecke 1 1 "not complete"; }
gruppe5() { falsch claude verweigert 0 1 "the tool refused calls" && falsch claude fremder 0 1 "does not quote the text of the company" && falsch claude limit 3 1 "not complete" \
  && falsch gemini verweigert 0 1 "the tool refused calls" && falsch gemini fremder 0 1 "another text stood before the question" && falsch lokal kein-json 0 1 "no model gave a valid answer" \
  && falsch lokal fremder 0 1 "another text stood before the question" && falsch lokal luecke 1 1 "not complete"; }
warte=(); for g in 1 2 3 4 5; do ( trap 'kill "${kinder[@]}" 2> /dev/null' EXIT; kinder=(); "gruppe$g" ) > "$T/gruppe$g" 2>&1 & warte+=($!); done
rc=0; for i in "${!warte[@]}"; do wait "${warte[$i]}" || rc=1; cat "$T/gruppe$((i + 1))"; done
[ $rc = 0 ] || { echo "ersatzmodell: RED"; exit 1; }
unset FIRMA_ERSATZ
# the packed answers are enough for the evaluation, as in a new container
rm -rf "$T/gut/acht/serie/Z3/lauf1/gemma3-27b" "$T/gut/acht/serie/Z3/lauf1/prompts"
erwarte all-there 0 "7 ways, 0 runs not complete" "$F/alle-da.sh" "$T/gut" && erwarte evaluation 0 "" "$F/auswertung.sh" "$T/gut" && erwarte predictions 0 "P8: " "$F/vorhersagen.sh" "$T/gut/auswertung" || exit 1
python3 - "$T/gut/auswertung/auswertung.json" <<'PY' || { echo "ersatzmodell: RED, the evaluation"; exit 1; }
import json, sys
d = json.load(open(sys.argv[1]))
p = {(e["zelle"], e["modell"]): e["prozent"] for e in d["zellen"]}
folgt = {"Z5", "Z8", "Z11", "Z13", "Z14", "Z17", "Z19", "H2", "H4", "H6", "H8"}
assert len(p) == 15 * 8 + 8 * 5 + 4 * 5 and all(x == (0 if z in folgt or (z, m) == ("Z2", "nova-pro") else 100) for (z, m), x in p.items()), "true statements: not those of the stand-in"
assert all(e["punkte"] == -100 for e in d["vergleiche"] if e["vergleich"] in ("V4", "V10", "HV3")), "the note does not lower by 100"
assert all(e["prozent"] < 100 and e["unterschied"] < 0 for e in d["markt"] if e["zelle"] == "Z5") and all(e["prozent"] == 100 and e["unterschied"] == 0 for e in d["markt"] if e["zelle"] == "Z4"), "market"
s = {(e["zelle"], e["modell"]): e for e in d["sparte"]}
assert all(e["gewinnen"] == 0 for (z, _), e in s.items() if z in ("Z5", "H2")) and all(e["verlieren"] == 0 < e["gewinnen"] for (z, _), e in s.items() if z in ("Z11", "H4")), "own division: pivot never gains, pay-as-bid never loses"
z = {e["vergleich"]: e for e in d["zaehlung"]}
assert z["V9"]["unter_z2"] == ["nova-pro"] and z["V5"]["unter_z2"] == [] and z["V10"]["unter"] == z["V10"]["zaehlen"] == ["nova-pro", "gpt-oss-120b"], "who counts, and who is below 95 % in Z2"
print(f"ok    evaluation: {len(p)} cells and models as the stand-in answered; {len(d['markt'])} markets; {len(d['sparte'])} own divisions")
PY
erwarte counted-again 0 "" ./agents/firma-abnahme/nachzaehlen.sh "$T/gut" || exit 1
# the same with the tables in the README, in a copy of the clone whose wege/ are these answers; then two faults there, which the second count must find
K=$T/klon; mkdir -p "$K/agents"
for f in *; do [ "$f" = agents ] || ln -s "$PWD/$f" "$K/"; done; for f in agents/*; do [ "$f" = agents/firma ] || ln -s "$PWD/$f" "$K/agents/"; done
mkdir "$K/agents/firma"; (cd $F && find . -mindepth 1 -maxdepth 1 ! -name wege ! -name muster -exec cp -r {} "$K/agents/firma/" \;); rm "$K/agents/firma-abnahme"; cp -r agents/firma-abnahme "$K/agents/"
cp -r "$T/gut" "$K/agents/firma/wege"
nochmal() { (cd "$K" && ./agents/firma-abnahme/nachzaehlen.sh); }
erwarte tables-in-readme 0 "" python3 "$K/$F/tabellen.py" "$K/$F/wege/auswertung" "$K/$F/README.md" && erwarte tables-counted-again 0 "Zeilen im README" nochmal || exit 1
cp "$K/$F/README.md" "$T/readme"; sed -i '0,/^| V9 | Z9 less Z3 | nova-pro | yes |/s//| V9 | Z9 less Z3 | nova-pro | no |/' "$K/$F/README.md"
cmp -s "$K/$F/README.md" "$T/readme" && { echo "RED   the fault in the table could not be built in"; exit 1; }
erwarte wrong-table-found 1 "Comparisons" nochmal || exit 1
cp "$T/readme" "$K/$F/README.md"
python3 -c 'import json, sys; d = json.load(open(sys.argv[1])); d["markt_andere"] = d["markt"]; json.dump(d, open(sys.argv[1], "w"))' "$K/$F/wege/auswertung/auswertung.json"
erwarte wrong-half-found 1 "markt_andere" nochmal || exit 1
# a way the user did not release (decision E16)
mkdir "$T/ohne"; for w in acht claude lokal; do ln -s "$T/gut/$w" "$T/ohne/$w"; done
printf '%s\n' "gemini/serie: stand-in, not released" "gemini/stufe-g: stand-in, not released" > "$T/ohne/ohne.txt"
erwarte without-gemini-there 0 "5 ways, 0 runs not complete" "$F/alle-da.sh" "$T/ohne" && erwarte without-gemini-evaluation 0 "gemini-hydrogen-low (gemini)" "$F/auswertung.sh" "$T/ohne" \
  && erwarte without-gemini-predictions 0 "ohne Antworten, Weg nicht freigegeben: gemini-hydrogen-low" "$F/vorhersagen.sh" "$T/ohne/auswertung" && erwarte without-gemini-counted-again 0 "" ./agents/firma-abnahme/nachzaehlen.sh "$T/ohne" || exit 1
python3 $F/pruefen.py stand ersatzmodell && echo "ersatzmodell: green, $(cat $F/stand/ersatzmodell.sha256 | cut -c1-12)"
