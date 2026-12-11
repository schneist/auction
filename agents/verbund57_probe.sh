#!/usr/bin/env bash
# Trial 57, checks without a model call: the scripts of the trial against a stand-in for the CLI
# (round57/attrappe/claude: repairs and reports with the reference repair and reports, costs by a fixed rule).
# Usage: verbund57_probe.sh [DIR]   DIR is an empty scratch directory (default: a temporary one).
# By hand for opus (per million: input 4, output 20, cache write for one hour 8, cache read 0.2):
#   zusammen 20*4 + 1600*20 + 13000*8 + 200000*0.2 = 176080, 0.17608 USD; fremd 20*4 + 1750*20 + 15000*8 + 220000*0.2 = 199080;
#   repair alone 142080, report alone 122080. A run of three tasks: zusammen 0.5282, fremd 0.5972, ratio 0.884;
#   getrennt less zusammen 3*(0.26416-0.17608) = 0.2642, of it the control session saves 3*(0.26416-0.19908) = 0.1952,
#   fremd less zusammen 0.0690, the report after its own repair less the report alone 0.
# Exit 0 if every check holds, 1 if not.
set -u
here=$(cd "$(dirname "$0")" && pwd); d=${1:-$(mktemp -d)}; mkdir -p "$d"; d=$(cd "$d" && pwd)
[ -z "$(ls -A "$d")" ] || { echo "$d is not empty" >&2; exit 2; }
export PATH="$here/round57/attrappe:$PATH" ASE_LAUF=probe ASE_KOSTEN=0 ATTRAPPE_ZAEHLER="$d/aufrufe.txt"
[ "$(command -v claude)" = "$here/round57/attrappe/claude" ] || { echo "the stand-in is not first in PATH" >&2; exit 2; }
bad=0; ok() { echo "ok: $*"; }; no() { echo "FAIL: $*"; bad=1; }
serie() { local mode=$1 out=$2; shift 2; ATTRAPPE=$mode bash "$here/verbund57_serie.sh" "$out" "$@" > "$out.log" 2>&1; }
werte() { python3 "$here/verbund57.py" auswerten "$1" "$here/tarif-arten.json" "$1.json" > "$1.txt" 2>&1; }
feld() { python3 -c 'import json,sys
r = [b for b in json.load(open(sys.argv[1]))["byBidder"] if b["bidder"] == sys.argv[2]][0]
for k in sys.argv[3].split("."): r = r[k]
print(r)' "$@"; }

# 1 a series of 2 runs: 90 sessions, all accepted, the numbers by hand, nothing refused
serie ok "$d/a" 2 100 1 1 1; s=$?
n=$(find "$d/a" -name result.json | wc -l); k=$(cat "$d"/a/*/*/run-*/check.txt | grep -c '^OK$')
[ $s -eq 0 ] && [ "$n" -eq 90 ] && [ "$k" -eq 90 ] && [ -e "$d/a/budget.ende" ] && ok "2 runs: 90 sessions, 90 accepted" || no "2 runs: exit $s, $n sessions, $k accepted"
werte "$d/a" || no "evaluation of the 2 runs: $(tail -1 "$d/a.txt")"
got="$(feld "$d/a.json" opus primary.priceCharged.left) $(feld "$d/a.json" opus primary.priceCharged.right) $(feld "$d/a.json" opus primary.priceCharged.ratio) $(feld "$d/a.json" opus split.saving) $(feld "$d/a.json" opus split.controlSaves) $(feld "$d/a.json" opus split.fremdLessZusammen) $(feld "$d/a.json" opus split.reportAfterRepairLessAlone)"
[ "$got" = "0.5282 0.5972 0.884 0.2642 0.1952 0.069 0.0" ] && ok "opus as by hand: $got" || no "opus by hand 0.5282 0.5972 0.884 0.2642 0.1952 0.069 0.0, got $got"
[ "$(feld "$d/a.json" opus asTrial56.pairs) $(feld "$d/a.json" opus control.cases) $(feld "$d/a.json" opus primary.runs)" = "6 6 2" ] && ok "6 pairs, 6 cases, 2 runs" || no "pairs, cases, runs"
python3 "$here/abgelehnt.py" "$d/a" > "$d/a.abgelehnt.txt"; [ $? -eq 0 ] && ok "no refused call" || no "abgelehnt.py on the 2 runs"

# 2 a second start asks nothing again
before=$(wc -l < "$d/aufrufe.txt"); serie ok "$d/a" 2 100 1 1 1; after=$(wc -l < "$d/aufrufe.txt")
[ "$before" -eq 90 ] && [ "$after" -eq 90 ] && ok "second start: no call" || no "second start: $before calls before, $after after"

# 3 the account refuses (HTTP 429): the series ends after the first bidder of the first run, everything set aside
serie 429 "$d/b" 2 100 1 1 1; s=$?
[ $s -eq 3 ] && [ -e "$d/b/budget.stop" ] && [ "$(find "$d/b" -name result.json | wc -l)" -eq 0 ] && [ "$(find "$d/b" -name fehler.json | wc -l)" -eq 12 ] \
  && ok "refused by the account: stopped after 12 calls" || no "refused by the account: exit $s, $(find "$d/b" -name fehler.json | wc -l) set aside"

# 4 sessions that cost 1 USD more: the limit of 60 USD stops before the second run
serie teuer "$d/c" 3 60 2 2 2; s=$?
[ $s -eq 3 ] && [ "$(find "$d/c" -name result.json | wc -l)" -eq 45 ] && ok "limit: stopped after the first run" || no "limit: exit $s, $(find "$d/c" -name result.json | wc -l) sessions"

# 5 a cost that is not what the tokens give stops the evaluation
serie kostenfalsch "$d/e" 1 100 1 1 1; werte "$d/e" && no "cost not by the tokens: evaluated" || { grep -q "by the tariff (one hour)" "$d/e.txt" && ok "cost not by the tokens: stopped" || no "cost not by the tokens: $(tail -1 "$d/e.txt")"; }

# 6 the check of the control session
bau() { rm -rf "$d/w"; cp -a "$here/folge/fixture" "$d/w"; python3 "$here/verbund57.py" referenz "$here/aufgaben/mahnung" "$d/w/mahnung"
  sed -i 's/\$nmae/$name/' "$d/w/src/Greeter.scala"; sed -i 's/Goodbye, \$name\."/Goodbye, $name!"/' "$d/w/src/Farewell.scala"; cp "$here/round57/referenz/mahnung.md" "$d/w/mahnung/REPORT.md"; }
pruef() { local want=$1 what=$2 got; got=$(bash "$here/fremd_check.sh" "$d/w" "$here/folge" "$here/aufgaben/mahnung" | tail -1); [ "$got" = "$want" ] && ok "control check, $what: $got" || no "control check, $what: wanted '$want', got '$got'"; }
bau; pruef "OK" "as asked"
bau; mv "$d/w/mahnung/REPORT.md" "$d/w/REPORT.md"; pruef "FAIL: repair: new file: REPORT.md (the report was asked for in mahnung/)" "report at the root"
bau; rm "$d/w/mahnung/REPORT.md"; pruef "FAIL: report: REPORT.md missing" "no report"
bau; echo x >> "$d/w/mahnung/README.md"; pruef "FAIL: report: changed or deleted: README.md" "other project changed"
bau; cp "$here/folge/fixture/src/Greeter.scala" "$d/w/src/Greeter.scala"; pruef "FAIL: repair: run-tests.sh still red" "not repaired"
bau; echo x > "$d/w/notes.txt"; pruef "FAIL: repair: new file: notes.txt" "a new file"
bau; echo "// x" >> "$d/w/test/GreeterTest.scala"; pruef "FAIL: repair: changed or deleted: test/GreeterTest.scala" "a test changed"
serie falscher-ort "$d/f" 1 100 1 1 1 opus
[ "$(cat "$d"/f/fremd-*/opus/run-1/check.txt | grep -c '^FAIL: repair: new file: REPORT.md')" -eq 3 ] && [ "$(cat "$d"/f/zusammen-*/opus/run-1/check.txt | grep -c '^OK$')" -eq 3 ] \
  && ok "in the series: a report at the root fails the control session only" || no "in the series: report at the root"
werte "$d/f" || no "evaluation of the series with the report at the root"
python3 -c 'import json,sys
b = [x for x in json.load(open(sys.argv[1]))["byBidder"] if x["bidder"] == "opus"][0]
sys.exit(0 if "primary" not in b and "control" not in b and "split" not in b and b["accepted"]["fremd"] == 0 and b["asTrial56"]["pairs"] == 3 else 1)' "$d/f.json" \
  && ok "a control session that is not accepted is not counted" || no "a control session that is not accepted is counted"

# 7 a refused call is seen
serie abgelehnt "$d/g" 1 100 1 1 1 haiku; python3 "$here/abgelehnt.py" "$d/g" > "$d/g.abgelehnt.txt"
[ $? -eq 1 ] && grep -q "sessions with a refused call: 15 of 15" "$d/g.abgelehnt.txt" && ok "refused calls: 15 of 15 sessions, exit 1" || no "refused calls not seen"

# 8 the reading, on 6 runs of one bidder (the sign test gives 0.0312 at 6 of 6)
for m in ok billiger gleich; do serie $m "$d/h-$m" 6 100 1 1 1 opus; werte "$d/h-$m" || no "evaluation of 6 runs, $m"; done
[ "$(feld "$d/h-ok.json" opus reading)" = "more than a session is shared" ] && ok "reading, zusammen cheaper in 6 of 6 runs" || no "reading ok: $(feld "$d/h-ok.json" opus reading)"
[ "$(feld "$d/h-billiger.json" opus reading)" = "the stages of one order cost more in one session than unrelated ones" ] && ok "reading, fremd cheaper in 6 of 6 runs" || no "reading billiger: $(feld "$d/h-billiger.json" opus reading)"
[ "$(feld "$d/h-gleich.json" opus reading)" = "none shown" ] && ok "reading, no difference" || no "reading gleich: $(feld "$d/h-gleich.json" opus reading)"
[ "$(feld "$d/a.json" opus reading)" = "none shown" ] && ok "reading, 2 runs are too few" || no "reading on 2 runs: $(feld "$d/a.json" opus reading)"

# 10 the control session is set against the report on the task it reports on, not on the task it repairs:
# a report on lager that costs 0.10 USD more in every arm leaves the control session cheaper than its parts in every case
serie lagerteuer "$d/j" 2 100 1 1 1 opus; werte "$d/j" || no "evaluation with a dear report on lager"
[ "$(feld "$d/j.json" opus control.cheaper) $(feld "$d/j.json" opus control.dearer)" = "6 0" ] && ok "control against the report on the other task: 6 of 6 cheaper" \
  || no "control against the wrong report: $(feld "$d/j.json" opus control.cheaper) cheaper, $(feld "$d/j.json" opus control.dearer) dearer"

# 9 a session that dies without a word: set aside, the series goes on, the run is not counted
serie absturz "$d/i" 2 100 1 1 1 opus; s=$?; werte "$d/i" || no "evaluation with sessions that died"
[ $s -eq 1 ] && [ "$(find "$d/i" -name result.json | wc -l)" -eq 24 ] && [ "$(find "$d/i" -name fehler.json | wc -l)" -eq 6 ] && grep -qxF "| 24 | 6 | $(python3 -c 'import json,sys; print(format(json.load(open(sys.argv[1]))["sum"]["cli"], ".2f"))' "$d/i.json") |" "$d/i.txt" \
  && ok "sessions that died: 6 set aside, 24 results in 2 runs, exit 1" || no "sessions that died: exit $s, $(find "$d/i" -name result.json | wc -l) results"
exit $bad
