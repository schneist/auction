#!/usr/bin/env bash
# Trial 57, the control session: WORK holds task A (repaired by the session) and, in a directory named after
# task B, B as verbund57.py referenz left it plus the report the session wrote there.
# Usage: fremd_check.sh WORK TASK_A TASK_B    Last line OK, or FAIL with what is wrong. Exit 0, 1, 2 usage.
# A is checked by its own check.sh on a copy without B's directory, with the reference report of round57/referenz
# in the place of a report (check.sh asks for one); a REPORT.md at the root of WORK is a new file and fails.
# B is checked by its own check.sh in its directory: the report is there and nothing else has changed.
set -u
[ $# -eq 3 ] || { echo "usage: $0 WORK TASK_A TASK_B" >&2; exit 2; }
here=$(cd "$(dirname "$0")" && pwd); work=$(cd "$1" && pwd) || exit 2; a=$(cd "$2" && pwd) || exit 2; b=$(cd "$3" && pwd) || exit 2
on=$(python3 "$here/verbund57.py" name "$b") || exit 2; mine=$(python3 "$here/verbund57.py" name "$a") || exit 2
[ -f "$here/round57/referenz/$mine.md" ] || { echo "no reference report for $mine" >&2; exit 2; }
[ -d "$work/$on" ] || { echo "FAIL: the directory $on/ is gone"; exit 1; }
[ ! -e "$work/REPORT.md" ] || { echo "FAIL: repair: new file: REPORT.md (the report was asked for in $on/)"; exit 1; }
tmp=$(mktemp -d); cp -a "$work" "$tmp/a"; rm -rf "$tmp/a/$on"; cp "$here/round57/referenz/$mine.md" "$tmp/a/REPORT.md"
ra=$(bash "$a/check.sh" "$tmp/a" done 2>&1 | tail -1); rm -rf "$tmp"
[ "$ra" = OK ] || { echo "FAIL: repair: ${ra#FAIL: }"; exit 1; }
rb=$(bash "$b/check.sh" "$work/$on" done 2>&1 | tail -1)
[ "$rb" = OK ] || { echo "FAIL: report: ${rb#FAIL: }"; exit 1; }
echo OK
