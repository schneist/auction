#!/usr/bin/env bash
# After the probe of a way: complete, answers read rightly, the text before the question, no refused calls (pruefen.py).
cd "$(dirname "$0")/../.." || exit 2
exec python3 agents/firma/pruefen.py probe "$@"
