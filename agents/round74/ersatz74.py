#!/usr/bin/env python3
"""Stand-in for the provider's API in trial 74, on this machine only, no model: answers /v1/messages through HTTP, so that
the real SDK and the real script are tried.

    python3 agents/round74/ersatz74.py PORT FRAGEN KIND LOG

KIND: richtig (the true figures of the question), halb (every worth halved: valid, not true), kaputt (no JSON), refusal,
max_tokens, fremd (another model answers), e400, e401, e429 (the first call refused, then as richtig), denkt (as richtig, and thinks
where it is switched off). It refuses with 400 what the reference of the provider says the models refuse. LOG: one line per
call with its body, and which headers named a version or a beta (no values of the access).
"""
import http.server
import json
import sys
from pathlib import Path

PORT, FRAGEN, KIND, LOG = int(sys.argv[1]), Path(sys.argv[2]), sys.argv[3], sys.argv[4]
D = json.loads((FRAGEN / "cases.json").read_text())
R = {r["id"]: r for r in D["rounds"]}
WAHR = {(FRAGEN / "prompts" / f"{c['id']}.txt").read_text(): R[c["round"]]["orders"][c["buyer"]]["orders"] for c in D["cases"]}
AUS = {"claude-haiku-5-5": "disabled", "claude-sonnet-5-5": "between_tools"}
n = 0


def antwort(b):
    global n
    n += 1
    err = lambda s, t, m: (s, {"type": "error", "error": {"type": t, "message": m}})
    art = (b.get("thinking") or {}).get("type", "adaptive")
    if art != "adaptive" and art != AUS.get(b["model"]):
        return err(400, "invalid_request_error", f'"thinking.type.{art}" is not supported for this model.')
    if KIND == "e400":
        return err(400, "invalid_request_error", "stand-in: a wording to be kept")
    if KIND == "e401":
        return err(401, "authentication_error", "invalid x-api-key")
    if KIND == "e429" and n == 1:
        return err(429, "rate_limit_error", "slow down")
    q = b["messages"][0]["content"]
    orders = []
    for o in WAHR[q]:
        a = {"id": o["id"], "value": o["value"] // 2 if KIND == "halb" else o["value"]}
        if "waiting" in o:
            a["waiting"] = o["waiting"]["amount"]
        if "deadline" in o:
            a["lateCost"] = o["deadline"]["lateCost"]
        orders.append(a)
    text = "no figures" if KIND == "kaputt" else "" if KIND == "refusal" else json.dumps({"orders": orders, "reason": "stand-in"})
    think = art == "adaptive" or KIND == "denkt"
    out = len(text) // 4 + (100 if think else 0)
    return 200, {"id": "msg_1", "type": "message", "role": "assistant", "model": "claude-other" if KIND == "fremd" else b["model"],
                 "content": ([{"type": "thinking", "thinking": "", "signature": "x"}] if think else []) + ([{"type": "text", "text": text}] if text else []),
                 "stop_reason": KIND if KIND in ("refusal", "max_tokens") else "end_turn", "stop_sequence": None,
                 "usage": {"input_tokens": len(q) // 4, "output_tokens": out, "cache_creation_input_tokens": 0, "cache_read_input_tokens": 0,
                           "output_tokens_details": {"thinking_tokens": 100 if think else 0}, "service_tier": "standard"}}


class H(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_POST(self):
        b = json.loads(self.rfile.read(int(self.headers["content-length"])))
        with open(LOG, "a") as f:
            f.write(json.dumps({"path": self.path, "beta": self.headers.get("anthropic-beta"), "body": b}) + "\n")
        s, o = antwort(b)
        o = json.dumps(o).encode()
        self.send_response(s)
        self.send_header("content-type", "application/json")
        self.send_header("content-length", str(len(o)))
        self.end_headers()
        self.wfile.write(o)


http.server.ThreadingHTTPServer(("127.0.0.1", PORT), H).serve_forever()
