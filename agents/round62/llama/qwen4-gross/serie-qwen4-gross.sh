#!/usr/bin/env bash
# Qwen4-35B-A3B lokal in den 80 großen Runden (LLAMA_O71_20261217.md, Nachtrag 3): Fragen von Versuch 42, nur pivot,
# 595 Käufer, 1 Lauf, nur CPU, Einstellungen von Satz 1 (configs/qwen4-35b.json).
#   serie-qwen4-gross.sh probe|serie OUT FRAGEN      unter ase tools/lauf.sh, mit ASE_KOSTEN
# probe: längste Frage in Tokens, dann 4 Fragen (je Größe, klein und gross, die kürzeste der kleinsten und die längste der
# größten Runde). serie: alle, Runde für Runde abwechselnd aus den 8 Einstellungen; ein zweiter Start fragt nur, was fehlt.
# Exit 0, wenn jeder Aufruf ein Ergebnis hat; 1 sonst; 2 Aufruf; 3 Server; 4 längste Frage passt nicht in den Kontext.
set -u
: "${ASE_LAUF:?}" "${ASE_KOSTEN:?}"
[ $# -eq 3 ] && [[ $1 =~ ^(probe|serie)$ ]] || { echo "usage: $0 probe|serie OUT FRAGEN" >&2; exit 2; }
cd "$(dirname "$0")"; art=$1; out=$2; fragen=$3
mapfile -t faelle < <(python3 - "$fragen" "$art" <<'P'
import json, sys
from pathlib import Path
R = Path(sys.argv[1]); d = json.loads((R / "cases.json").read_text()); n = {r["id"]: len(r["orders"]) for r in d["rounds"]}
c = [x for x in d["cases"] if x["rule"] == "pivot"]; assert len(c) == 595, len(c)
if sys.argv[2] == "probe":
    for g in ("klein", "gross"):
        k = sorted((n[x["round"]], len((R / "prompts" / f"{x['id']}.txt").read_text()), x["id"]) for x in c if x["round"].startswith(g))
        print(k[0][2]); print(k[-1][2])
else:
    g = {}
    for x in c:
        k, r = x["round"].rsplit("-", 1); g.setdefault((int(r), k), []).append(x["id"])
    for k in sorted(g): print("\n".join(g[k]))
P
)
[ ${#faelle[@]} -eq $([ "$art" = probe ] && echo 4 || echo 595) ] || { echo "falsche Zahl von Fällen: ${#faelle[@]}"; exit 2; }
echo "START $art $(date -Is), Ergebnisse da: $(find "$out" -name result.json 2>/dev/null | wc -l)"
./llama_dienst.sh qwen4-35b > "$out.dienst.$(date +%s).log" 2>&1 < /dev/null & srv=$!
trap 'kill $srv 2>/dev/null; wait $srv 2>/dev/null' EXIT
ok=0; for i in $(seq 200); do sleep 3; curl -s -m 2 http://127.0.0.1:8091/health | grep -q '"ok"' && { ok=1; break; }; kill -0 $srv 2>/dev/null || break; done
[ $ok = 1 ] || { echo "Server nicht bereit"; exit 3; }
python3 - "$fragen" <<'P' || exit 4
import json, sys, urllib.request
from pathlib import Path
def ruf(p, x):
    return json.load(urllib.request.urlopen(urllib.request.Request("http://127.0.0.1:8091" + p, json.dumps(x).encode(), {"Content-Type": "application/json"}), timeout=60))
R = Path(sys.argv[1]); v = []
for c in json.loads((R / "cases.json").read_text())["cases"]:
    t = ruf("/apply-template", {"messages": [{"role": "user", "content": (R / "prompts" / f"{c['id']}.txt").read_text()}]})["prompt"]
    v.append((len(ruf("/tokenize", {"content": t, "parse_special": True})["tokens"]), c["id"]))
v.sort(); print(f"Tokens je Frage mit Vorlage: {v[0][0]} bis {v[-1][0]} ({v[-1][1]}), Median {v[len(v)//2][0]}, Summe {sum(a for a, _ in v)}; Kontext 8192")
print(f"bleibt für die Antwort bei der längsten Frage: {8192 - v[-1][0]} Tokens (Grenze der Ausgabe 8000)")
sys.exit(v[-1][0] > 4096)
P
rc=0; t=$(date +%s); python3 llama_melden.py 1 "$out" "$fragen" qwen4-35b "${faelle[@]}" || rc=1
echo "ENDE $(date -Is) Exit $rc in $(( $(date +%s) - t )) s, Ergebnisse $(find "$out" -name result.json | wc -l) von ${#faelle[@]}, Fehler $(find "$out" -name fehler.json | wc -l)"
exit $rc
