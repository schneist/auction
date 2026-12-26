#!/usr/bin/env bash
# Probes for agents/saetze_artikel.py (ase L#111): agents/saetze_artikel_test.sh <ase clone>
# Green on the draft and the sheet as they stand; red, with the phrase named, on a changed number in each (draft, sheet, supplement), on a changed
# wording and on answers that changed below an unchanged text. Nothing in either clone is written.
set -u
here=$(cd "$(dirname "$0")" && pwd); k=${1:?ase clone}/knowledge/o71; d=$(mktemp -d) || exit 2; trap 'rm -rf "$d"' EXIT; n=0
probe() { # <name> <exit> <expected text> <script> <draft> <sheet> <supplement> [--offen]
  local name=$1 soll=$2 will=$3 out rc; shift 3; out=$(python3 "$@" 2>&1); rc=$?; n=$((n+1))
  [ "$rc" -eq "$soll" ] || { echo "probe $name: exit $rc, not $soll: $out"; exit 1; }
  case "$out" in *"$will"*) ;; *) echo "probe $name: expected „$will“: $out"; exit 1;; esac
}
s=$here/saetze_artikel.py; e=$k/entwurf-paper1.md; b=$k/infoblatt-jaamas.md; z=$k/zusatz-paper1.md
probe green 0 "information sheet: 4 of 4 phrases" "$s" "$e" "$b" "$z"
python3 - "$e" "$b" "$d" "$z" <<'E' || exit 1
import re, sys
e, b, d, z = open(sys.argv[1]).read(), open(sys.argv[2]).read(), sys.argv[3], open(sys.argv[4]).read()
def anders(text, muster, neu, ziel):
    t, n = re.subn(muster, neu, text, count=1)
    assert n == 1, f"probe: {muster} is not in the text"
    open(f"{d}/{ziel}", "w").write(t)
anders(e, r"states\s+it\s+in\s+\d+\s+of\s+222\s+answers\s+\(", "states it in 1 of 222 answers (", "e.md")
anders(z, r"\(68 against", "(67 against", "z.md")
anders(b, r"in \d+ of \d+ answers on 30", "in 1 of 1447 answers on 30", "b.md")
anders(e, r"opus\s+moves\s+to\s+the\s+best", "opus goes to the best", "w.md")
E
probe number 1 "draft, 6.4: not there with the numbers of the data" "$s" "$d/e.md" "$b" "$z"
probe sheet 1 "information sheet, 2: not there with the numbers of the data" "$s" "$e" "$d/b.md" "$z"
probe supplement 1 "supplement, S8: not there with the numbers of the data: sonnet under twice the payment (68 against" "$s" "$e" "$b" "$d/z.md"
probe wording 1 "draft, 6.5.1: not there with the numbers of the data: opus moves to the best" "$s" "$d/w.md" "$b" "$z"
mkdir "$d/agents"; cp "$here"/*.py "$here/README.md" "$d/agents/"; for r in "$here"/round*/; do ln -s "${r%/}" "$d/agents/$(basename "$r")"; done
rm "$d/agents/round67"; mkdir "$d/agents/round67"; for f in "$here"/round67/*; do ln -s "$f" "$d/agents/round67/"; done
rm "$d/agents/round67/serie-D.json.gz"; python3 - "$here/round67/serie-D.json.gz" "$d/agents/round67/serie-D.json.gz" <<'E'
import gzip, json, sys
x = json.load(gzip.open(sys.argv[1])); r = next(r for r in x["rows"] if r["bidder"] == "sonnet" and r["honest"]); r["honest"] = False
gzip.open(sys.argv[2], "wt").write(json.dumps(x))
E
probe data 1 "work the figures out (D) they give them in 221, 221 and 222 of 222" "$d/agents/saetze_artikel.py" "$e" "$b" "$z"
probe open 0 "that is not checked here:" "$s" "$e" "$b" "$z" --offen
echo "saetze_artikel: $n probes green"
