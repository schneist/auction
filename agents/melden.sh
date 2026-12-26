#!/usr/bin/env bash
# Trial 35: one model call for each case of CASES and each of N runs, without tools, in an empty directory.
# Usage: melden.sh N OUT FRAGEN BIDDER CASE...   FRAGEN is the folder written by `melden.py fragen`; BIDDER names
# configs/<BIDDER>.json. Keeps result.json (as the CLI prints it) under OUT/<BIDDER>/<CASE>/run-<i>.
# Starts only under ase tools/lauf.sh (ASE_LAUF set) and with ASE_KOSTEN, the cost told to the user before.
# With ASE_SYSTEMTEXT set (also to the empty string), the CLI's own system text is replaced by it (--system-prompt;
# trial 63 B: the organisation's guidelines stay, the text of the CLI goes). Unset: the CLI's own text, as before.
# --strict-mcp-config (since 2026-12-26): only MCP servers named on the command line, and none is. Without it 3 of 56180
# stored calls carried the descriptions of the account's connected tools (agents/eingabe_zaehlen.py, README A130).
# With ASE_EFFORT set (low, medium, high, xhigh, max), the CLI is called with --effort (trial 66: depth of thinking).
# Exit 0 if every call gave a result, 1 if one did not, 2 usage.
set -u
[ $# -ge 5 ] || { echo "usage: $0 N OUT FRAGEN BIDDER CASE..." >&2; exit 2; }
[ -n "${ASE_LAUF:-}" ] || { echo "$0: start it with ASE_REPO/tools/lauf.sh <name> <dir> $0 ..." >&2; exit 2; }
[ -n "${ASE_KOSTEN:-}" ] || { echo "$0: set ASE_KOSTEN to the cost told to the user before this start, e.g. ASE_KOSTEN='0.30 USD, said 17:10' (also for one probe run)" >&2; exit 2; }
here=$(cd "$(dirname "$0")" && pwd); n=$1; mkdir -p "$2"; out=$(cd "$2" && pwd); fragen=$(cd "$3" && pwd) || exit 2; b=$4; shift 4
[ -f "$here/configs/$b.json" ] || { echo "configs/$b.json missing" >&2; exit 2; }
model=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["model"]["model"])' "$here/configs/$b.json") || exit 2
for c in "$@"; do [ -f "$fragen/prompts/$c.txt" ] || { echo "no prompt for case $c" >&2; exit 2; }; done
rc=0
for c in "$@"; do
  for i in $(seq 1 "$n"); do
    run="$out/$b/$c/run-$i"
    # an answer that is there is not asked again; an error left as a result (trial 54: the run was ended between
    # writing it and setting it aside) is set aside now and asked again
    if [ -s "$run/result.json" ]; then
      python3 -c 'import json,sys; r=json.load(open(sys.argv[1])); sys.exit(0 if r.get("is_error") is False and r.get("result") else 1)' "$run/result.json" 2> /dev/null && continue
      mv "$run/result.json" "$run/fehler.json"
    fi
    mkdir -p "$run"; tmp=$(mktemp -d)
    (cd "$tmp" && claude -p "$(cat "$fragen/prompts/$c.txt")" --model "$model" --output-format json --setting-sources "" --strict-mcp-config --tools "" \
        ${ASE_SYSTEMTEXT+--system-prompt "$ASE_SYSTEMTEXT"} ${ASE_EFFORT:+--effort "$ASE_EFFORT"} < /dev/null > "$run/result.json" 2> "$run/stderr.txt")
    rm -rf "$tmp"
    # a call that ended in an error (a limit, a refusal) is no result: set aside, so that a second start asks again
    python3 -c 'import json,sys; r=json.load(open(sys.argv[1])); sys.exit(0 if r.get("is_error") is False and r.get("result") else 1)' "$run/result.json" 2> /dev/null \
      || { [ -e "$run/result.json" ] && mv "$run/result.json" "$run/fehler.json"; echo "$b $c run $i: no result" >&2; rc=1; }
  done
done
exit $rc
