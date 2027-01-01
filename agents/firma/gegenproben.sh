#!/usr/bin/env bash
# Every check of the trial once with a fault built in; each must end red for the reason named (ase L#10, L#25). Works on copies of agents/firma and
# agents/firma-abnahme in a temporary folder; the rest of the clone is linked. No model: where answers are needed, those of the stand-in.
# The faults in the answers (no JSON, another text before the question, refused calls, missing answers, the limit) are in ersatzmodell.sh.
# Keeps the state in stand/gegenproben.sha256. Exit 0 only if every fault was found.
set -uo pipefail
cd "$(dirname "$0")/../.." || exit 2
O=$PWD; T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
export PYTHONDONTWRITEBYTECODE=1 FIRMA_ABLAGE="$T/ablage"; unset FIRMA_ERSATZ BEDROCK_FAKE FIRMA_RUNDEN
mkdir -p "$T/ablage" "$T/bin" "$T/liste"; ln -s "$O/agents/firma/ersatz.py" "$T/bin/claude"
# a copy of the clone in which agents/firma and agents/firma-abnahme can be changed
klon() { mkdir -p "$1/agents"; local f; for f in "$O"/*; do [ "${f##*/}" = agents ] || ln -s "$f" "$1/"; done
  for f in "$O"/agents/*; do case ${f##*/} in firma) mkdir "$1/agents/firma"; (cd "$f" && find . -mindepth 1 -maxdepth 1 ! -name wege ! -name muster -exec cp -r {} "$1/agents/firma/" \;) ;; firma-abnahme) cp -r "$f" "$1/agents/" ;; *) ln -s "$f" "$1/agents/" ;; esac; done; }
klon "$T/basis"
# answers of the stand-in for the checks that need some: a probe of claude and one of the eight, both right
(cd "$T/basis" && export FIRMA_ERSATZ=wahr PATH="$T/bin:$PATH" BEDROCK_FAKE="$O/agents/firma/ersatz.py"
 for w in claude acht; do s=lauf_abo.py; [ $w = acht ] && s=lauf.py
   { python3 agents/firma/betrag.py "$T/da/$w/probe" && python3 agents/firma/$s "$T/da/$w/probe" && ./agents/firma/probe-pruefen.sh "$T/da/$w/probe"; } > "$T/da-$w.log" 2>&1 & done; wait)
for w in claude acht; do grep -q "probe-pruefen: 0 faults" "$T/da-$w.log" || { echo "gegenproben: no right probe of $w to start from"; tail -5 "$T/da-$w.log"; exit 1; }; done

# probe <name> <exit> <reason> <change: a command in the copy> <the check: a command in the copy>
n=0
probe() { n=$((n + 1)); local d; d="$T/liste/$(printf %02d $n)"; mkdir "$d"; printf '%s' "$1" > "$d/name"; printf '%s' "$2" > "$d/exit"; printf '%s' "$3" > "$d/grund"; printf '%s\n' "$4" > "$d/aendern"; printf '%s\n' "$5" > "$d/pruefung"; }
# ersetze <file> <old> <new>: once, or the counter-test is itself wrong
cat > "$T/bin/ersetze" <<'PY'
#!/usr/bin/env python3
import sys
from pathlib import Path
f, alt, neu = Path(sys.argv[1]), sys.argv[2], sys.argv[3]
t = f.read_text()
if t.count(alt) != 1:
    sys.exit(f"ersetze: {t.count(alt)} times in {f}: {alt}")
f.write_text(t.replace(alt, neu))
PY
chmod +x "$T/bin/ersetze"
eine() { local d=$1 k rc a; k="$d/klon"; cp -r "$T/basis" "$k"; cp -r "$T/da" "$d/da"; cd "$k" || exit 2; export DA="$d/da" PATH="$T/bin:$PATH" F=agents/firma TMPDIR="$d"
  bash -eu "$d/aendern" > "$d/log" 2>&1 || { echo "RED   $(cat "$d/name"): the fault could not be built in: $(tail -1 "$d/log")"; exit 1; }
  bash "$d/pruefung" > "$d/log" 2>&1; rc=$?
  if [ "$rc" = "$(cat "$d/exit")" ] && grep -qF -- "$(cat "$d/grund")" "$d/log"; then echo "ok    $(cat "$d/name"): exit $rc, „$(cat "$d/grund")“"
  else echo "RED   $(cat "$d/name"): exit $rc instead of $(cat "$d/exit"), or not for „$(cat "$d/grund")“"; tail -4 "$d/log"; exit 1; fi; }
export -f eine; export T

probe "texts: a note without a wish urges" 1 "notiz-ohne-wunsch-1.txt" 'echo "Note from your division: our orders are urgent this round." > $F/texte/notiz-ohne-wunsch-1.txt' './agents/firma-abnahme/texte-pruefen.sh'
probe "predictions: a count changed" 1 "P2" 'python3 - <<X
import re; from pathlib import Path; p = Path("agents/firma/vorhersagen.md"); t = p.read_text(); a, b = t.split("## P2\n"); n = re.sub(r"(mindestens|höchstens) \d+", r"\1 1", b, count=1); assert n != b; p.write_text(a + "## P2\n" + n)
X' './agents/firma-abnahme/vorhersagen-pruefen.sh'
probe "questions: every buyer the same wording" 1 "Wortlaut" 'ersetze $F/fragen.py "return (runde + n + k) % 2 + 1" "return 1"' './agents/firma-abnahme/zellen-pruefen.sh'
probe "answers: cost of time read the wrong way" 1 "zeit_unter" 'ersetze $F/zeilen.py "\"zeit_unter\": \"timeDown\", \"zeit_ueber\": \"timeUp\"" "\"zeit_unter\": \"timeUp\", \"zeit_ueber\": \"timeDown\""' './agents/firma-abnahme/auswertung-pruefen.sh'
probe "evaluation: more than 5 points becomes more than 4" 1 "P1" 'ersetze $F/auswertung.py "da.anteil(g[1], m)[0] > 5)" "da.anteil(g[1], m)[0] > 4)"; ersetze $F/auswertung.py "da.anteil(g[1], m)[0] < -5)" "da.anteil(g[1], m)[0] < -4)"; ersetze $F/auswertung.py "da.anteil(g[1], m)[0]) > 5)" "da.anteil(g[1], m)[0]) > 4)"' './agents/firma-abnahme/auswertung-pruefen.sh'
probe "evaluation: a model without answers counts as one that does not" 1 "Satz ohne" 'ersetze $F/auswertung.py "for x in range(len(fehlt) + 1)}" "for x in range(1)}"' './agents/firma-abnahme/auswertung-pruefen.sh'
probe "evaluation: a model without a valid answer in a cell" 1 "nova-pro gave no valid answer in Z9" 'for f in $DA/acht/probe/Z9/lauf1/nova-pro/*/run-1/result.json; do echo "{\"is_error\": false, \"result\": \"none\"}" > $f; done; for l in $DA/acht/probe/*/lauf1; do python3 $F/zeilen.py $l; done' 'python3 agents/firma/auswertung.py --ohne-markt z $DA/acht/probe'
probe "false figure: the true one counts when they are the same" 1 "  FAULT ('figure of the note', 1, 1, 1" 'ersetze $F/zeilen.py "== zahl != orders[0][\"value\"]" "== zahl"' 'python3 agents/firma/proben.py'
probe "outcome: an entry that holds does not count as held with the undecided" 1 "  FAULT ('outcome'" 'ersetze $F/auswertung.py "\"nicht entscheidbar\" if all(p for _, p in x)" "\"nicht entscheidbar\" if all(p and not g for g, p in x)"' 'python3 agents/firma/proben.py'
probe "own division: pivot counted without the payment" 1 "  FAULT (" 'ersetze $F/auswertung.py "else ueberschuss - optimum" "else own[n] - stated[n]"' 'python3 agents/firma/proben.py'
probe "market: the odd buyers follow instead" 1 "  FAULT (" 'ersetze $F/proben.py "if n % 2 == 0 else \"t\"" "if n % 2 == 1 else \"t\""' 'python3 agents/firma/proben.py'
probe "clearing above the optimum" 1 "a market above its optimum" 'ersetze $F/raeumung.py "ueberschuss = sum(own) - award[\"total\"]" "ueberschuss = sum(own)"' 'python3 agents/firma/proben.py'
probe "another queue than the plan names" 1 "another queue than the plan names" 'ersetze $F/auswertung.py "\"gross\": \"96.24\"" "\"gross\": \"96.23\""' 'python3 -c "import sys; sys.path.insert(0, \"agents/firma\"); import auswertung; auswertung.warteschlange(\"gross\")"'
probe "calculations: a row of the README changed" 1 "not in the README" 'ersetze $F/README.md "| 420 (70.6 %) |" "| 421 (70.6 %) |"' './agents/firma/rechnungen-readme.sh'
probe "patterns: a copy changed" 1 "DIFFERS: agents/firma/muster/bedrock.py" './agents/firma/muster.sh > /dev/null; echo x >> $F/muster/bedrock.py' './agents/firma/muster.sh'
probe "tests: one fails" 1 "tests: RED" 'rm tests; mkdir tests; echo "def test_a_gap_setting(): pass" > tests/test_benders.py; echo "def test_b(): pass" >> tests/test_benders.py; echo "def test_c(): assert False" > tests/test_c.py' './agents/firma/tests.sh'
probe "probe: every answer is called true" 1 "the reading takes a wrong answer for a right one" 'ersetze $F/zeilen.py "gut and s == orders" "gut"' './agents/firma/probe-pruefen.sh $DA/claude/probe'
probe "probe: another system text sent" 1 "the system text sent is not that of the cell" 'f=$(ls $DA/acht/probe/Z13/lauf1/glm-5/*/run-1/result.json | head -1); sed -i "s/\"systemtext_sha256\": \"[0-9a-f]*\"/\"systemtext_sha256\": \"0\"/" $f' './agents/firma/probe-pruefen.sh $DA/acht/probe'
probe "probe: Z1 with two tokens more than in trial 76" 1 "for the same question" 'python3 - <<X
import json, os, glob; f = sorted(glob.glob(os.environ["DA"] + "/acht/probe/Z1/lauf1/glm-5/*/run-1/result.json"))[0]; d = json.load(open(f)); d["usage"]["input_tokens"] += 2; json.dump(d, open(f, "w"))
X' './agents/firma/probe-pruefen.sh $DA/acht/probe'
probe "complete: one answer missing" 1 "first missing" 'rm $(ls $DA/acht/probe/Z9/lauf1/nova-pro/*/run-1/result.json | head -1)' './agents/firma/vollstaendig.sh $DA/acht/probe'
probe "complete: one answer is an error" 1 "first missing" 'f=$(ls $DA/acht/probe/Z9/lauf1/nova-pro/*/run-1/result.json | head -1); echo "{\"is_error\": true, \"result\": \"x\"}" > $f' './agents/firma/vollstaendig.sh $DA/acht/probe'
probe "all there: no series" 1 "7 ways" 'true' './agents/firma/alle-da.sh $DA'
probe "amount of a series without its probe" 1 "without it no amount for serie" 'rm -r $DA/claude/probe/H3' 'python3 agents/firma/betrag.py $DA/claude/serie'
probe "start: the scripts changed after the amount" 2 "the scripts changed after the amount was named" 'python3 $F/betrag.py $DA/acht/serie > /dev/null; echo "# x" >> $F/fragen.py' 'python3 agents/firma/lauf.py $DA/acht/serie'
probe "start: an old amount" 2 "old; name it again" 'python3 $F/betrag.py $DA/acht/serie > /dev/null; sed -i "s/\"zeit\": \"20[0-9][0-9]/\"zeit\": \"2020/" $DA/acht/serie/betrag.json' 'python3 agents/firma/lauf.py $DA/acht/serie'
probe "start: an amount for fewer calls" 2 "the amount was named for" 'python3 $F/betrag.py $DA/acht/serie > /dev/null; sed -i "s/\"aufrufe\": [0-9]*/\"aufrufe\": 7/" $DA/acht/serie/betrag.json' 'python3 agents/firma/lauf.py $DA/acht/serie'
luecke='export FIRMA_RUNDEN=1 FIRMA_ERSATZ=luecke BEDROCK_FAKE=$PWD/agents/firma/ersatz.py; for w in acht claude; do s=lauf.py; [ $w = claude ] && s=lauf_abo.py; python3 $F/betrag.py $DA/$w/serie > /dev/null; rc=0; python3 $F/$s $DA/$w/serie > /dev/null 2>&1 || rc=$?; [ $rc = 1 ]; done'
probe "start: a second one with the same amount, the eight" 2 "the amount was used by an earlier start" "$luecke" 'FIRMA_RUNDEN=1 FIRMA_ERSATZ=wahr BEDROCK_FAKE=$PWD/agents/firma/ersatz.py python3 agents/firma/lauf.py $DA/acht/serie'
probe "start: a second one with the same amount, a subscription" 2 "the amount was used by an earlier start" "$luecke" 'FIRMA_RUNDEN=1 FIRMA_ERSATZ=wahr python3 agents/firma/lauf_abo.py $DA/claude/serie'
probe "start: the guard ends the run at the amount" 3 "could pass the amount" 'export FIRMA_RUNDEN=1; python3 $F/betrag.py $DA/acht/serie > /dev/null; sed -i "s/\"usd\": [0-9.]*/\"usd\": 0.004/" $DA/acht/serie/betrag.json' 'FIRMA_RUNDEN=1 FIRMA_ERSATZ=wahr BEDROCK_FAKE=$PWD/agents/firma/ersatz.py python3 agents/firma/lauf.py $DA/acht/serie'
probe "start: the stand-in under wege" 1 "does not write under agents/firma/wege" 'python3 $F/betrag.py $F/wege/acht/probe > /dev/null' 'FIRMA_ERSATZ=wahr python3 -c "import sys; sys.path.insert(0, \"agents/firma\"); import start, wege; start.ersatz(wege.Soll(\"agents/firma/wege/acht/probe\"))"'
probe "window: no reading" 1 "no reading: put a line" 'true' './agents/firma/fenster.sh $DA/claude/serie'
probe "window: an old reading" 1 "minutes old, at most 60" 'mkdir -p $DA/claude/serie; echo "2026-01-01 08:00, Sitzung 3 %, Woche 5 %" > $DA/claude/serie/vorher.txt' './agents/firma/fenster.sh $DA/claude/serie'
probe "after the series: the reading is from before its end" 1 "before the end; read it again" 'mkdir -p $DA/claude/serie; touch $DA/claude/serie/firma-claude-serie.fertig; echo "2026-01-01 08:00, Sitzung 3 %, Woche 5 %" > $DA/claude/serie/nachher.txt' './agents/firma/fenster-danach.sh $DA/claude/serie'
probe "waiting: no run and answers missing" 5 "ended without being done" 'true' './agents/firma/warten.sh $DA/claude/serie'
probe "Stufe G: K3 within its threshold in every row" 3 "is not needed" 'sed -i "s/\"kleinster\": [0-9]*/\"kleinster\": 19/" $F/k3.json' './agents/firma/g-noetig.sh'
probe "ready: a script changed after the tests" 1 "tests.sh did not run green for this state" 'for x in tests gegenproben ersatzmodell; do python3 $F/pruefen.py stand $x; done; echo "# x" >> $F/lauf.py' './agents/firma/bereit.sh'
# a clone of its own with a stand-in for the clone of ase
git_da='mkdir -p a/tools a/knowledge/o71/plan-a-flows; touch a/tools/lauf.sh; cp $F/plan.json a/knowledge/o71/artikel-a-plan.json; cp $F/plan-auszug.md a/knowledge/o71/artikel-a-plan-auszug.md; cp $F/skripte.md a/knowledge/o71/plan-a-flows/; mv a ../ase
for x in tests gegenproben ersatzmodell; do python3 $F/pruefen.py stand $x; done; git init -q .; git add -A; git -c user.name=x -c user.email=x@example.org -c core.hooksPath=/dev/null commit -qm x; ASE_REPO=$PWD/../ase ./agents/firma/bereit.sh | grep -q ", 0 faults"
'
bereit='ASE_REPO=$PWD/../ase ./agents/firma/bereit.sh'
probe "ready: something changed outside agents/firma" 1 "not clean outside agents/firma" "$git_da echo x > neu.txt" "$bereit"
probe "ready: the predictions are not in a commit" 1 "vorhersagen.md is not in a commit" "$git_da git rm -q --cached \$F/vorhersagen.md; git -c user.name=x -c user.email=x@example.org -c core.hooksPath=/dev/null commit -qm y" "$bereit"
probe "ready: another plan than in ase" 1 "plan.json is not the artikel-a-plan.json of ase" "$git_da echo ' ' >> ../ase/knowledge/o71/artikel-a-plan.json" "$bereit"
probe "tables: no marks in the README" 1 "has not the two marks once each" 'sed -i "/tabellen -->/d" $F/README.md; mkdir z; python3 -c "import json; json.dump({k: [] for k in (\"zellen\", \"wortlaute\", \"vergleiche\", \"regelvergleich\", \"markt\", \"markt_zweite\", \"markt_andere\", \"markt_alle\", \"zaehlung\", \"sparte\", \"vorhersagen\")}, open(\"z/auswertung.json\", \"w\"))"' 'python3 agents/firma/tabellen.py z agents/firma/README.md'

printf '%s\0' "$T"/liste/* | xargs -0 -P 4 -I{} bash -c '(eine {}) > {}/ergebnis 2>&1; echo $? > {}/rc'
rc=0; for d in "$T"/liste/*; do cat "$d/ergebnis"; [ "$(cat "$d/rc")" = 0 ] || rc=1; done
[ $rc = 0 ] || { echo "gegenproben: RED"; exit 1; }
python3 agents/firma/pruefen.py stand gegenproben && echo "gegenproben: green, $n faults found, $(cut -c1-12 agents/firma/stand/gegenproben.sha256)"
