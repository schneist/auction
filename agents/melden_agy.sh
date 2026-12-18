#!/usr/bin/env bash
# Trial 44: melden.sh with Gemini through the Antigravity CLI `agy` (Harrysole, Windows, Git-Bash), for the questions
# of trial 42 (`melden_gross.py fragen`). One call for each case of CASES and each of N runs, in an empty directory,
# with a settings file that allows no command, so the model can only answer.
# Usage: melden_agy.sh N OUT FRAGEN BIDDER MODEL CASE...   BIDDER is the folder name under OUT (e.g. gemini-neon-high),
# MODEL the agy model (e.g. gemini-4-neon-high).
# Keeps under OUT/<BIDDER>/<CASE>/run-<i>: agy.json (as the CLI prints it), result.json in the shape melden_gross.py
# auswerten reads ({"is_error", "result", "usage", "total_cost_usd"}), stderr.txt.
# Starts only under ase tools/lauf.sh or tools/lauf-waechter.sh (ASE_LAUF set) and with ASE_KOSTEN.
# Exit 0 if every call gave a result, 1 if one did not, 2 usage.
# agy 1.5.25 puts the answer in `response` (Harrysole, 08.12.). A call in which the model asks for a command ends
# without an answer (`denied_actions`); that case has no result.json and counts as "no result" in the evaluation.
# With ASE_AGY_AGENT set to an agent file (<name>.md, e.g. tools: [] and excludeDefaultComponents: true), the file is
# put into .agents/agents/ of the empty directory and the CLI is called with --agent <name> (trial 66, arm B).
set -u
[ $# -ge 6 ] || { echo "usage: $0 N OUT FRAGEN BIDDER MODEL CASE..." >&2; exit 2; }
[ -n "${ASE_LAUF:-}" ] || { echo "$0: start it with ASE_REPO/tools/lauf.sh or tools/lauf-waechter.sh" >&2; exit 2; }
[ -n "${ASE_KOSTEN:-}" ] || { echo "$0: set ASE_KOSTEN to the cost told to the user before this start (here: the quota)" >&2; exit 2; }
here=$(cd "$(dirname "$0")" && pwd); n=$1; mkdir -p "$2"; out=$(cd "$2" && pwd); fragen=$(cd "$3" && pwd) || exit 2
b=$4; model=$5; shift 5
for c in "$@"; do [ -f "$fragen/prompts/$c.txt" ] || { echo "no prompt for case $c" >&2; exit 2; }; done
settings=$(mktemp -d); printf '{"permissions":{"allow":[]}}\n' > "$settings/settings.json"
settings_path=$(cd "$settings" && pwd -W 2>/dev/null || pwd)/settings.json
agent=()
if [ -n "${ASE_AGY_AGENT:-}" ]; then
  [ -f "$ASE_AGY_AGENT" ] || { echo "no agent file $ASE_AGY_AGENT" >&2; exit 2; }
  agent=(--agent "$(basename "$ASE_AGY_AGENT" .md)")
fi
rc=0
for c in "$@"; do
  for i in $(seq 1 "$n"); do
    run="$out/$b/$c/run-$i"; [ -s "$run/result.json" ] && continue
    mkdir -p "$run"; tmp=$(mktemp -d)
    [ -z "${ASE_AGY_AGENT:-}" ] || { mkdir -p "$tmp/.agents/agents" && cp "$ASE_AGY_AGENT" "$tmp/.agents/agents/"; }
    (cd "$tmp" && MSYS_NO_PATHCONV=1 agy --print "$(cat "$fragen/prompts/$c.txt")" --model "$model" --output-format json \
        --print-timeout 1800s --settings "$settings_path" "${agent[@]}" < /dev/null > "$run/agy.json" 2> "$run/stderr.txt")
    rm -rf "$tmp"
    python3 - "$run/agy.json" "$run/result.json" <<'PY' || { echo "$b $c run $i: no result" >&2; rc=1; }
import json, sys
src, dst = sys.argv[1], sys.argv[2]
try:
    a = json.load(open(src, encoding="utf-8"))
except Exception as e:
    print(f"agy output is no JSON: {type(e).__name__}", file=sys.stderr); sys.exit(1)
text = next((a[k] for k in ("result", "response", "text", "output", "final_response", "message", "content")
             if isinstance(a.get(k), str) and a.get(k)), None)
if a.get("status") not in (None, "SUCCESS"):
    print(f"status {a.get('status')!r}; keys: {sorted(a)}", file=sys.stderr); sys.exit(1)
if text is None:
    print(f"empty or missing answer; denied: {a.get('denied_actions')!r}; keys: {sorted(a)}", file=sys.stderr); sys.exit(1)
u = a.get("usage") or {}
json.dump({"is_error": False, "result": text, "total_cost_usd": 0,
           "usage": {"input_tokens": u.get("input_tokens", 0), "output_tokens": u.get("output_tokens", 0),
                     "thinking_tokens": u.get("thinking_tokens", 0), "cache_read_tokens": u.get("cache_read_tokens", 0)},
           "agy": {k: a.get(k) for k in ("status", "duration_seconds", "num_turns", "denied_actions")}},
          open(dst, "w", encoding="utf-8"), indent=1)
PY
  done
done
rm -rf "$settings"
exit $rc
