#!/usr/bin/env python3
"""Trial 62: helper of bedrock_melden.sh for calls to Amazon Bedrock (Converse API through the aws CLI).

    python3 agents/bedrock.py frage PROMPT.txt MSG.json              the question as the messages of a Converse call
    python3 agents/bedrock.py ergebnis RAW.json CONFIG.json RESULT.json   the answer in the shape melden.py reads
    python3 agents/bedrock.py fehler STDERR.txt FEHLER.json           an error, with "throttled" for a rate limit

RESULT.json: {"is_error", "result", "usage": {"input_tokens", "output_tokens"}, "total_cost_usd", "model",
"service_tier", "stop_reason", "bedrock": {...}}. The cost is computed from the tokens the call reports and the prices
of CONFIG (USD per million tokens, from the AWS Price List; `preisQuelle` names it). No `session_id`: these calls do not
count on the limit of the account the session runs on (ase tools/limit-fenster.py counts only answers with one).
The answer is the text blocks of the message; reasoning blocks are kept under bedrock.reasoning, not in the answer.
Exit 0; 1 if RAW has no text (the call counts as no result); 2 usage.
"""
import json
import sys
from pathlib import Path


def frage(prompt, msg):
    text = Path(prompt).read_text()
    Path(msg).write_text(json.dumps([{"role": "user", "content": [{"text": text}]}]))
    return 0


def ergebnis(raw, config, result):
    return 0 if ergebnis_aus(json.loads(Path(raw).read_text()), json.loads(Path(config).read_text()), result) else 1


def ergebnis_aus(r, c, result):
    """Writes RESULT.json from the Converse response r (a dict) and the config c; True if the answer has text."""
    blocks = ((r.get("output") or {}).get("message") or {}).get("content") or []
    text = "".join(b["text"] for b in blocks if "text" in b)
    reasoning = [b["reasoningContent"] for b in blocks if "reasoningContent" in b]
    u = r.get("usage") or {}
    tin, tout = u.get("inputTokens", 0), u.get("outputTokens", 0)
    cost = (tin * c["preisIn"] + tout * c["preisOut"]) / 1e6
    out = {"is_error": not text, "result": text, "usage": {"input_tokens": tin, "output_tokens": tout},
           "total_cost_usd": round(cost, 8), "model": c["modelId"], "region": c["region"],
           "service_tier": (r.get("serviceTier") or {}).get("type", c.get("serviceTier", "default")),
           "stop_reason": r.get("stopReason"), "bedrock": {"metrics": r.get("metrics"), "reasoning": reasoning,
           "maxTokens": c.get("maxTokens"), "preisQuelle": c.get("preisQuelle")}}
    Path(result).write_text(json.dumps(out, indent=1, ensure_ascii=False, default=str))
    return bool(text)


def fehler(stderr, path):
    t = Path(stderr).read_text() if Path(stderr).exists() else ""
    status = "throttled" if ("Throttling" in t or "TooManyRequests" in t or "ServiceUnavailable" in t) else None
    Path(path).write_text(json.dumps({"is_error": True, "error": t[-2000:], "api_error_status": status}, indent=1))
    return 0


def main(argv):
    if len(argv) == 3 and argv[0] == "frage":
        return frage(*argv[1:])
    if len(argv) == 4 and argv[0] == "ergebnis":
        return ergebnis(*argv[1:])
    if len(argv) == 3 and argv[0] == "fehler":
        return fehler(*argv[1:])
    print(__doc__, file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
