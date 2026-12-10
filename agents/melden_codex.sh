#!/usr/bin/env bash
# Trial 49: melden.sh with a model of a third provider through the Codex CLI `codex` (Harrysole, Windows, Git-Bash,
# the user's own login), for the questions of trial 42 (`melden_gross.py fragen`). One call for each case of CASES and
# each of N runs, in an empty directory, read-only, so the model has nothing to read and can change nothing.
# Usage: melden_codex.sh N OUT FRAGEN BIDDER MODEL CASE...   BIDDER is the folder name under OUT (e.g. codex-small),
# MODEL the name the CLI takes. Further arguments for `codex exec` (e.g. the effort) in CODEX_ARGS, split at spaces.
# Keeps under OUT/<BIDDER>/<CASE>/run-<i>: codex.jsonl (the events as the CLI prints them), last.txt (the last
# message), result.json in the shape melden_gross.py auswerten reads, stderr.txt.
# Starts only under ase tools/lauf.sh or tools/lauf-waechter.sh (ASE_LAUF set) and with ASE_KOSTEN.
# Exit 0 if every call gave a result, 1 if one did not, 2 usage.
#
# NOT CHECKED AGAINST THE REAL CLI (2026-12-10): the flags below and the shape of the events are written from memory
# and tried only against a stand-in. The session on Harrysole checks them against `codex exec --help` and one call.
# A call in which the model ran a command, or asked for one, gets no result.json and counts as "no result": the
# other models answered without tools. Which events mean that is a guess (TOOL below); the types seen are kept in
# result.json under codex.types, and the script names them when it finds no answer.
set -u
[ $# -ge 6 ] || { echo "usage: $0 N OUT FRAGEN BIDDER MODEL CASE..." >&2; exit 2; }
[ -n "${ASE_LAUF:-}" ] || { echo "$0: start it with ASE_REPO/tools/lauf.sh or tools/lauf-waechter.sh" >&2; exit 2; }
[ -n "${ASE_KOSTEN:-}" ] || { echo "$0: set ASE_KOSTEN to the cost told to the user before this start (here: the quota)" >&2; exit 2; }
n=$1; mkdir -p "$2"; out=$(cd "$2" && pwd); fragen=$(cd "$3" && pwd) || exit 2
b=$4; model=$5; shift 5
for c in "$@"; do [ -f "$fragen/prompts/$c.txt" ] || { echo "no prompt for case $c" >&2; exit 2; }; done
# shellcheck disable=SC2206
extra=(${CODEX_ARGS:-})
rc=0
for c in "$@"; do
  for i in $(seq 1 "$n"); do
    run="$out/$b/$c/run-$i"; [ -s "$run/result.json" ] && continue
    mkdir -p "$run"; tmp=$(mktemp -d); rm -f "$run/last.txt"
    last=$(cd "$run" && pwd -W 2>/dev/null || pwd)/last.txt
    (cd "$tmp" && MSYS_NO_PATHCONV=1 codex exec --model "$model" --sandbox read-only --skip-git-repo-check --json \
        --output-last-message "$last" ${extra[@]+"${extra[@]}"} "$(cat "$fragen/prompts/$c.txt")" \
        < /dev/null > "$run/codex.jsonl" 2> "$run/stderr.txt")
    rm -rf "$tmp"
    python3 - "$run/codex.jsonl" "$run/last.txt" "$run/result.json" <<'PY' || { echo "$b $c run $i: no result" >&2; rc=1; }
import json, re, sys
src, last, dst = sys.argv[1], sys.argv[2], sys.argv[3]
TOOL = re.compile(r"command|exec|shell|tool|patch|file_change|web_search|mcp", re.I)
types, usage, events = [], {}, 0

def walk(o):
    global usage
    if isinstance(o, dict):
        t = o.get("type")
        if isinstance(t, str) and t not in types:
            types.append(t)
        if isinstance(o.get("output_tokens"), int):
            usage = o
        for v in o.values():
            walk(v)
    elif isinstance(o, list):
        for v in o:
            walk(v)

try:
    for line in open(src, encoding="utf-8"):
        line = line.strip()
        if line.startswith("{"):
            walk(json.loads(line)); events += 1
except Exception as e:
    print(f"codex output is no JSON lines: {type(e).__name__}", file=sys.stderr); sys.exit(1)
try:
    text = open(last, encoding="utf-8").read().strip()
except OSError:
    text = ""
tools = [t for t in types if TOOL.search(t)]
if tools:
    print(f"the model used or asked for a tool: {tools}; types: {types}", file=sys.stderr); sys.exit(1)
if not text:
    print(f"empty or missing last message; {events} events; types: {types}", file=sys.stderr); sys.exit(1)
json.dump({"is_error": False, "result": text, "total_cost_usd": 0,
           "usage": {"input_tokens": usage.get("input_tokens", 0), "output_tokens": usage.get("output_tokens", 0),
                     "reasoning_output_tokens": usage.get("reasoning_output_tokens", 0),
                     "cached_input_tokens": usage.get("cached_input_tokens", 0)},
           "codex": {"events": events, "types": types}},
          open(dst, "w", encoding="utf-8"), indent=1)
PY
  done
done
exit $rc
