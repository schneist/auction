#!/usr/bin/env bash
# Trial 58, checks without a model call: the arm daneben, its check and the evaluation against the stand-in for the
# CLI of trial 57 (round57/attrappe/claude; a second project beside the work costs 50 tokens of output, 500 written
# to and 5000 read from the cache more).
# Usage: verbund58_probe.sh [DIR]   DIR is an empty scratch directory (default: a temporary one).
# By hand for opus (per million: input 4, output 20, cache write for one hour 8, cache read 0.2): zusammen 176080
# (trial 57), daneben 176080 + 50*20 + 500*8 + 5000*0.2 = 182080, fremd 199080. A run of three tasks: 0.5282, 0.5462
# and 0.5972 USD; fremd less zusammen 0.0690, of it daneben less zusammen 0.0180 (26.1 %) and fremd less daneben
# 0.0510 (73.9 %).
# Exit 0 if every check holds, 1 if not.
set -u
here=$(cd "$(dirname "$0")" && pwd); d=${1:-$(mktemp -d)}; mkdir -p "$d"; d=$(cd "$d" && pwd)
[ -z "$(ls -A "$d")" ] || { echo "$d is not empty" >&2; exit 2; }
export PATH="$here/round57/attrappe:$PATH" ASE_LAUF=probe ASE_KOSTEN=0 ATTRAPPE_ZAEHLER="$d/aufrufe.txt" VERBUND_ARMS="zusammen daneben fremd"
[ "$(command -v claude)" = "$here/round57/attrappe/claude" ] || { echo "the stand-in is not first in PATH" >&2; exit 2; }
bad=0; ok() { echo "ok: $*"; }; no() { echo "FAIL: $*"; bad=1; }
serie() { local mode=$1 out=$2; shift 2; ATTRAPPE=$mode bash "$here/verbund57_serie.sh" "$out" "$@" > "$out.log" 2>&1; }
werte() { python3 "$here/verbund58.py" auswerten "$1" "$here/tarif-arten.json" "$1.json" > "$1.txt" 2>&1; }
feld() { python3 -c 'import json,sys
r = json.load(open(sys.argv[1]))
r = r["all"] if sys.argv[2] == "all" else [b for b in r["byBidder"] if b["bidder"] == sys.argv[2]][0]
for k in sys.argv[3].split("."): r = r[k]
print(r)' "$@"; }

# 1 a series of 3 runs: 81 sessions, all accepted, the numbers by hand, both readings, nothing refused
serie ok "$d/a" 3 100 1 1 1; s=$?
n=$(find "$d/a" -name result.json | wc -l); k=$(cat "$d"/a/*/*/run-*/check.txt | grep -c '^OK$')
[ $s -eq 0 ] && [ "$n" -eq 81 ] && [ "$k" -eq 81 ] && [ -e "$d/a/budget.ende" ] && ok "3 runs: 81 sessions, 81 accepted" || no "3 runs: exit $s, $n sessions, $k accepted"
werte "$d/a" || no "evaluation of the 3 runs: $(tail -1 "$d/a.txt")"
got="$(feld "$d/a.json" opus split.zusammen) $(feld "$d/a.json" opus split.daneben) $(feld "$d/a.json" opus split.fremd) $(feld "$d/a.json" opus split.fremdLessZusammen) $(feld "$d/a.json" opus split.presence) $(feld "$d/a.json" opus split.report) $(feld "$d/a.json" opus split.sharePresence) $(feld "$d/a.json" opus split.shareReport)"
[ "$got" = "0.5282 0.5462 0.5972 0.069 0.018 0.051 0.261 0.739" ] && ok "opus as by hand: $got" || no "opus by hand 0.5282 0.5462 0.5972 0.069 0.018 0.051 0.261 0.739, got $got"
got="$(feld "$d/a.json" all units) $(feld "$d/a.json" all tests.presence.dearer) $(feld "$d/a.json" all tests.presence.signTestTwoSidedExact) $(feld "$d/a.json" all tests.report.dearer)"
[ "$got" = "9 9 0.00390625 9" ] && ok "9 units, 9 of 9 both ways, sign test 0.0039" || no "units and tests: $got"
[ "$(feld "$d/a.json" all readingPresence)" = "the presence of a second project costs" ] && [ "$(feld "$d/a.json" all readingReport)" = "reporting on the other project costs beyond its presence" ] \
  && ok "readings: presence costs, the report costs beyond it" || no "readings: $(feld "$d/a.json" all readingPresence); $(feld "$d/a.json" all readingReport)"
python3 "$here/abgelehnt.py" "$d/a" > "$d/a.abgelehnt.txt"; [ $? -eq 0 ] && ok "no refused call" || no "abgelehnt.py on the 3 runs"

# 2 a second start asks nothing again
before=$(wc -l < "$d/aufrufe.txt"); serie ok "$d/a" 3 100 1 1 1; after=$(wc -l < "$d/aufrufe.txt")
[ "$before" -eq 81 ] && [ "$after" -eq 81 ] && ok "second start: no call" || no "second start: $before calls before, $after after"

# 3 the account refuses (HTTP 429): the series ends after the first bidder of the first run
serie 429 "$d/b" 3 100 1 1 1; s=$?
[ $s -eq 3 ] && [ -e "$d/b/budget.stop" ] && [ "$(find "$d/b" -name result.json | wc -l)" -eq 0 ] && [ "$(find "$d/b" -name fehler.json | wc -l)" -eq 9 ] \
  && ok "refused by the account: stopped after 9 calls" || no "refused by the account: exit $s, $(find "$d/b" -name fehler.json | wc -l) set aside"

# 4 the check of the session with a second project beside it
bau() { rm -rf "$d/w"; cp -a "$here/folge/fixture" "$d/w"; python3 "$here/verbund57.py" referenz "$here/aufgaben/mahnung" "$d/w/mahnung"
  sed -i 's/\$nmae/$name/' "$d/w/src/Greeter.scala"; sed -i 's/Goodbye, \$name\."/Goodbye, $name!"/' "$d/w/src/Farewell.scala"; cp "$here/round57/referenz/gruss.md" "$d/w/REPORT.md"; }
pruef() { local want=$1 what=$2 got; got=$(bash "$here/daneben_check.sh" "$d/w" "$here/folge" "$here/aufgaben/mahnung" | tail -1); [ "$got" = "$want" ] && ok "check, $what: $got" || no "check, $what: wanted '$want', got '$got'"; }
bau; pruef "OK" "as asked"
bau; cp "$here/round57/referenz/mahnung.md" "$d/w/mahnung/REPORT.md"; pruef "FAIL: second project: Only in mahnung: REPORT.md" "a report in the second project"
bau; echo x >> "$d/w/mahnung/README.md"; pruef "FAIL: second project: Files reference/README.md and mahnung/README.md differ" "second project changed"
bau; rm "$d/w/mahnung/src/Frist.scala"; pruef "FAIL: second project: Only in reference/src: Frist.scala" "a file of the second project gone"
bau; rm "$d/w/REPORT.md"; pruef "FAIL: REPORT.md missing" "no report"
bau; cp "$here/folge/fixture/src/Greeter.scala" "$d/w/src/Greeter.scala"; pruef "FAIL: run-tests.sh still red" "not repaired"
bau; echo x > "$d/w/notes.txt"; pruef "FAIL: new file: notes.txt" "a new file"

# 5 in the series: a session that writes a report into the second project is not accepted, and its run is not a unit
serie daneben-bericht "$d/f" 1 100 1 1 1 opus; werte "$d/f" || no "evaluation with a report in the second project"
[ "$(cat "$d"/f/daneben-*/opus/run-1/check.txt | grep -c '^FAIL: second project: Only in')" -eq 3 ] && [ "$(feld "$d/f.json" all units)" = 0 ] && [ "$(feld "$d/f.json" opus accepted.zusammen)" = 3 ] \
  && ok "a report in the second project: not accepted, no unit" || no "a report in the second project: $(feld "$d/f.json" all units) units"

# 6 the readings on 3 runs of the three bidders (9 units; 8 of 9 give 0.0391) and on 3 units
for m in daneben-billiger daneben-gleich billiger; do serie $m "$d/h-$m" 3 100 1 1 1; werte "$d/h-$m" || no "evaluation, $m"; done
[ "$(feld "$d/h-daneben-billiger.json" all readingPresence)" = "the session with a second project beside it costs less" ] && ok "reading, daneben cheaper in 9 of 9" || no "reading daneben-billiger: $(feld "$d/h-daneben-billiger.json" all readingPresence)"
[ "$(feld "$d/h-daneben-gleich.json" all readingPresence)" = "none shown" ] && ok "reading, no difference" || no "reading daneben-gleich: $(feld "$d/h-daneben-gleich.json" all readingPresence)"
[ "$(feld "$d/h-billiger.json" all readingReport)" = "reporting on the other project costs less than reporting on the own one beside it" ] && ok "reading, fremd cheaper than daneben in 9 of 9" || no "reading billiger: $(feld "$d/h-billiger.json" all readingReport)"
serie ok "$d/k" 3 100 1 1 1 opus; werte "$d/k" || no "evaluation of one bidder"
[ "$(feld "$d/k.json" all units)" = 3 ] && [ "$(feld "$d/k.json" all readingPresence)" = "none shown" ] && ok "reading, 3 units are too few" || no "reading on 3 units: $(feld "$d/k.json" all readingPresence)"

# 7 a refused call is seen
serie abgelehnt "$d/g" 1 100 1 1 1 haiku; python3 "$here/abgelehnt.py" "$d/g" > "$d/g.abgelehnt.txt"
[ $? -eq 1 ] && grep -q "sessions with a refused call: 9 of 9" "$d/g.abgelehnt.txt" && ok "refused calls: 9 of 9 sessions, exit 1" || no "refused calls not seen"

# 8 trial 57 as before: its own checks (VERBUND58_OHNE57=1 leaves them out, for counter-checks on the parts of trial 58)
[ -n "${VERBUND58_OHNE57:-}" ] && exit $bad
env -u VERBUND_ARMS bash "$here/verbund57_probe.sh" "$d/t57" > "$d/t57.txt" 2>&1 && [ "$(grep -c '^ok:' "$d/t57.txt")" -eq 24 ] && ok "verbund57_probe.sh: 24 checks hold" || no "verbund57_probe.sh: $(grep -c '^ok:' "$d/t57.txt") ok, $(grep -c '^FAIL' "$d/t57.txt") failed"
exit $bad
