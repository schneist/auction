#!/usr/bin/env bash
# Trial 63 B: melden.sh passes ASE_SYSTEMTEXT to the CLI as --system-prompt, also when empty, and nothing when unset.
# A fake claude in PATH writes its arguments; no model call. With ASE_EFFORT, --effort (trial 66). Exit 0: 5 probes green; 1: one red (named).
set -u
here=$(cd "$(dirname "$0")" && pwd); T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
cat > "$T/claude" <<'EOS'
#!/usr/bin/env bash
printf '%s\n' "$#" "$@" > "$ARGS_OUT"; echo '{"is_error": false, "result": "{}", "total_cost_usd": 0}'
EOS
chmod +x "$T/claude"; mkdir -p "$T/fragen/prompts"; echo frage > "$T/fragen/prompts/c1.txt"
rc=0
probe() {  # name expected-args-joined-by-| env...
  local name=$1 want=$2; shift 2
  env -u ASE_EFFORT "$@" PATH="$T:$PATH" ARGS_OUT="$T/$name" ASE_LAUF=test ASE_KOSTEN=0 bash "$here/melden.sh" 1 "$T/out-$name" "$T/fragen" haiku c1 > /dev/null 2>&1
  got=$(tr '\n' '|' < "$T/$name")
  if [ "$got" = "$want" ]; then echo "ok   $name"; else echo "rot  $name: $got" >&2; rc=1; fi
}
base='-p|frage|--model|claude-haiku-5-5|--output-format|json|--setting-sources||--tools||'
probe unset "10|$base" -u ASE_SYSTEMTEXT
probe leer "12|$base--system-prompt||" ASE_SYSTEMTEXT=
probe text "12|$base--system-prompt|a b  c|" "ASE_SYSTEMTEXT=a b  c"
probe effort "12|$base--effort|low|" -u ASE_SYSTEMTEXT ASE_EFFORT=low
probe beides "14|$base--system-prompt||--effort|low|" ASE_SYSTEMTEXT= ASE_EFFORT=low
exit $rc
