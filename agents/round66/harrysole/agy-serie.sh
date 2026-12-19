#!/usr/bin/env bash
# Versuch 66, Arm B, kleine Serie (AGY_O71_20261218.md, Nachtrag 1): claude-opus-5-5-low und claude-sonnet-5-5-low mit
# dem eigenen Agenten, 37 Käufer der Gruppe kein-rabatt, Texte pivot, ohne-regel, pivot-doppelt, 1 Lauf, 222 Aufrufe.
#   agy-serie.sh ZIEL FRAGEN AGENT      unter ase tools/lauf.sh, im auction-Klon starten
# Reihenfolge: Runde für Runde, Käufer für Käufer, je Käufer erst das eine Modell (3 Texte), dann das andere.
# Vor jedem Käufer (höchstens 6 Aufrufe) agy usage, Kontingent „Claude and GPT models“:
#   Woche unter 35 % -> Exit 4; fünf Stunden unter 10 % -> warten bis zum neuen Fenster; nicht lesbar -> Exit 6.
# Ab 24 Ergebnissen einmal: verbrauchte Punkte seit ZIEL.anfang, hochgerechnet auf 222; mehr als 70 -> Exit 7.
# Zwei Käufer nacheinander ganz ohne neues Ergebnis -> Exit 5. Ein zweiter Start fragt nur, was fehlt.
# Exit 0, wenn jeder Fall ein Ergebnis hat, sonst 1; 2 Aufruf.
set -u
: "${ASE_LAUF:?}" "${ASE_KOSTEN:?}"
[ $# -eq 3 ] || { echo "usage: $0 ZIEL FRAGEN AGENT" >&2; exit 2; }
ziel=$1; fragen=$2; export ASE_AGY_AGENT=$3; modelle=(claude-opus-5-5-low claude-sonnet-5-5-low); leer=0; n=0
mkdir -p "$ziel"
stand() { # setzt woche, fuenf, reset
  local u i
  for i in 1 2 3; do
    u=$(timeout 60 agy usage 2>/dev/null | grep '^Claude and GPT models')
    woche=$(awk -F'\t' '/Weekly/{sub("%","",$3);print $3}' <<<"$u"); fuenf=$(awk -F'\t' '/Five Hour/{sub("%","",$3);print $3}' <<<"$u")
    reset=$(awk -F'\t' '/Five Hour/{print $4}' <<<"$u")
    [[ $woche =~ ^[0-9]+$ && $fuenf =~ ^[0-9]+$ ]] && return 0
    sleep "${PAUSE:-30}"
  done
  echo "agy usage nicht lesbar"; return 1
}
zahl() { find "$ziel" -name result.json -size +0 | wc -l; }
ende() { stand; echo "ENDE $(date -Is) Exit $1 Grund $2: $(zahl) von 222 Ergebnissen, Woche $woche %, fünf Stunden $fuenf %"; exit "$1"; }
mapfile -t kaeufer < <(python3 - "$fragen/cases.json" <<'P'
import json, sys
g = {}
for c in json.load(open(sys.argv[1]))["cases"]:
    k, r = c["round"].rsplit("-", 1)
    if k == "kein-rabatt" and c["rule"] in ("pivot", "ohne-regel", "pivot-doppelt"):
        b = c["id"][:-len(c["rule"]) - 1]
        g.setdefault((int(r), b), {})[c["rule"]] = c["id"]
for k in sorted(g): print(" ".join(g[k][r] for r in ("pivot", "ohne-regel", "pivot-doppelt")))
P
)
[ ${#kaeufer[@]} -eq 37 ] || { echo "erwartet 37 Käufer, gefunden ${#kaeufer[@]}"; exit 2; }
stand || ende 6 usage
[ -s "$ziel.anfang" ] || echo "$woche" > "$ziel.anfang"
anfang=$(cat "$ziel.anfang")
echo "START $(date -Is): $(zahl) von 222 Ergebnissen da, Woche $woche % (Anfang der Serie $anfang %), fünf Stunden $fuenf %"
for z in "${kaeufer[@]}"; do
  read -ra faelle <<<"$z"; fehlt=0
  for m in "${modelle[@]}"; do for c in "${faelle[@]}"; do [ -s "$ziel/$m/$c/run-1/result.json" ] || fehlt=1; done; done
  [ $fehlt = 1 ] || continue
  stand || ende 6 usage
  hat=$(zahl); echo "$(date -Is) $hat/222 Woche $woche % fünf Stunden $fuenf %"
  if [ "$hat" -ge 24 ] && [ ! -e "$ziel.geprueft" ]; then
    p=$(( (anfang - woche) * 222 / hat ))
    echo "Hochrechnung nach $hat Aufrufen: $((anfang - woche)) Punkte, auf 222 rund $p Punkte (Grenze 70)"
    [ $(( (anfang - woche) * 222 )) -le $(( 70 * hat )) ] || ende 7 hochrechnung
    echo "$hat $p" > "$ziel.geprueft"
  fi
  [ "$woche" -ge 35 ] || ende 4 woche
  while [ "$fuenf" -lt 10 ]; do
    w=$(( $(date -d "$reset" +%s) - $(date +%s) + 60 )); [ "$w" -gt 60 ] || w=60
    echo "$(date -Is) fünf Stunden $fuenf %, warte $w s"; sleep "${PAUSE:-$w}"; stand || ende 6 usage
    [ "$woche" -ge 35 ] || ende 4 woche
  done
  for m in "${modelle[@]}"; do bash agents/melden_agy.sh 1 "$ziel" "$fragen" "$m" "$m" "${faelle[@]}"; done
  if [ "$(zahl)" -gt "$hat" ]; then leer=0; else leer=$((leer+1)); fi
  [ $leer -lt 2 ] || ende 5 ohne-ergebnis
done
[ "$(zahl)" -eq 222 ] && ende 0 fertig
ende 1 fertig
