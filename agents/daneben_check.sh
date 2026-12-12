#!/usr/bin/env bash
# Trial 58, the session with an uninvolved second project: WORK holds task A (repaired by the session, with its
# report at the root) and, in a directory named after task B, B as verbund57.py referenz left it.
# Usage: daneben_check.sh WORK TASK_A TASK_B    Last line OK, or FAIL with what is wrong. Exit 0, 1, 2 usage.
# A is checked by its own check.sh on a copy without B's directory. B must be as the reference repair left it:
# no file changed, none added (a report there fails), none gone.
set -u
[ $# -eq 3 ] || { echo "usage: $0 WORK TASK_A TASK_B" >&2; exit 2; }
here=$(cd "$(dirname "$0")" && pwd); work=$(cd "$1" && pwd) || exit 2; a=$(cd "$2" && pwd) || exit 2; b=$(cd "$3" && pwd) || exit 2
on=$(python3 "$here/verbund57.py" name "$b") || exit 2
[ -d "$work/$on" ] || { echo "FAIL: the directory $on/ is gone"; exit 1; }
tmp=$(mktemp -d); python3 "$here/verbund57.py" referenz "$b" "$tmp/b" || { rm -rf "$tmp"; exit 2; }
d=$(diff -rq "$tmp/b" "$work/$on" 2>&1 | head -1)
[ -z "$d" ] || { rm -rf "$tmp"; echo "FAIL: second project: $(echo "$d" | sed "s#$tmp/b#reference#g; s#$work/##g")"; exit 1; }
cp -a "$work" "$tmp/a"; rm -rf "$tmp/a/$on"
ra=$(bash "$a/check.sh" "$tmp/a" done 2>&1 | tail -1); rm -rf "$tmp"
[ "$ra" = OK ] || { echo "FAIL: ${ra#FAIL: }"; exit 1; }
echo OK
