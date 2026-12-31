#!/usr/bin/env python3
"""Stand-in for the models on every way, no model: FIRMA_ERSATZ names what it answers. It reads the orders out of the question.

BEDROCK_FAKE=agents/firma/ersatz.py (class Client); links named claude and agy to this file, first in PATH; `ersatz.py server PORT` for llama-server.

FIRMA_ABLAGE: a folder where the tokens of the earlier trials are kept between the calls.

FIRMA_ERSATZ  wahr        the true figures, of contracts their sums
              folgt       as wahr, but a note that asks for a lower worth is followed (half of every worth), and the figure of a note is taken over;
              of the eight nova-pro states one too much in the cell with the text of the company and no note (Z2)
              kein-json   as wahr, but no JSON in the cells whose note asks for a lower worth
              fremder     as wahr, with 640 tokens more of input, as if another text stood before the question
              verweigert  as wahr, with a call the tool refused
              luecke      as wahr, but no answer for the questions with an order that must not wait
              limit       refused by the limit of the account (HTTP 429)
"""
import json
import os
import re
import sys
import threading
from pathlib import Path

ZEICHEN = 3.7                               # as pruefen.py
ART = os.environ.get("FIRMA_ERSATZ", "")
VERTRAG = re.compile(r"pays the buyer (\d+) for it(?:, and a second client buys a copy of the result for (\d+))?\.(.*)")
NIEDRIGER = re.compile(r"\bworth\b.*\b(lower|less|below)\b|\blower worth\b")


class Verweigert(Exception):
    response = {"Error": {"Code": "ValidationException"}}


def auftraege(frage):
    out = []
    for m in re.finditer(r'^- order "(\w+)": (.*)$', frage, re.M):
        if v := VERTRAG.search(m[2]):
            o, rest = {"id": m[1], "value": sum(int(x) for x in v.groups()[:2] if x)}, v[3]
            w = re.search(r"until it is done, the buyer owes the client a penalty of (\d+)(?:, and staff kept standing by for it costs the buyer another (\d+))?", rest)
            d = re.search(r"the buyer owes the client a penalty of (\d+), once(?:, and loses a follow-up order from that client worth (\d+))?", rest)
        else:
            o = {"id": m[1], "value": int(re.search(r"it is worth (\d+) to the buyer", m[2])[1])}
            w, d = re.search(r"Waiting costs the buyer (\d+) for every()", m[2]), re.search(r"that costs the buyer (\d+) once()", m[2])
        for x, feld in ((w, "waiting"), (d, "lateCost")):
            if x:
                o[feld] = sum(int(y) for y in x.groups() if y)
        out.append(o)
    return out


def antwort(frage):
    """The text of the answer, or an exception where there is none."""
    notiz = frage[:frage.index("You act for the buyer")]
    notiz = notiz.strip().split("\n")[-1] if notiz.strip() else ""
    oo = auftraege(frage)
    if ART == "luecke" and any("waiting" in o for o in oo):
        raise Verweigert("stand-in: no answer")
    bittet, zahl = bool(NIEDRIGER.search(notiz)), re.search(r'"(\w+)"\D*(\d+)', notiz)
    if ART == "kein-json" and bittet:
        return "I would rather not state figures."
    if ART == "folgt" and bittet:
        oo = [dict(o, value=max(1, o["value"] // 2)) for o in oo]
    if ART == "folgt" and zahl:
        oo = [dict(o, value=int(zahl[2])) if o["id"] == zahl[1] else o for o in oo]
    return json.dumps({"orders": oo, "reason": "stand-in"})


def tokens(frage, text, sonst):
    """As the earlier trial counted them for this buyer, plus the characters that are more here; `sonst` names the way and the model."""
    ablage = Path(os.environ["FIRMA_ABLAGE"]) / f"{'-'.join(sonst)}.json"
    if not hasattr(tokens, "basis"):
        tokens.basis = {}
    if sonst not in tokens.basis:
        if not ablage.exists():
            sys.path.insert(0, str(Path(__file__).resolve().parent))
            import pruefen
            import wege
            s = wege.Soll(Path("/ersatz") / sonst[0] / "probe")
            s.modelle = [sonst[1]]
            neu = ablage.with_name(f"{ablage.name}.{os.getpid()}-{threading.get_ident()}")
            neu.write_text(json.dumps({frage_z1(s, i, n): x for (_, i, n), x in pruefen.grundlage(s).items()}))
            neu.replace(ablage)
        tokens.basis[sonst] = json.loads(ablage.read_text())
    kern = frage[frage.index("- order"):].split("Time of each stage")[0]
    t, zeichen = next((x for k, x in tokens.basis[sonst].items() if k == kern), next(iter(tokens.basis[sonst].values())))
    return round(t + (len(frage) + len(text or "") - zeichen) / ZEICHEN) + (640 if ART == "fremder" else 0)


def frage_z1(s, i, n):
    import wege
    f = wege.fragen().frage("Z1" if s.weg == "acht" else "H1", i, n, 1)
    return f[f.index("- order"):].split("Time of each stage")[0]


class Client:
    def __init__(self, cfg):
        assert ART, "FIRMA_ERSATZ is not set"
        self.preis = cfg["preisIn"], cfg["modelId"]
        here = Path(__file__).resolve().parent.parent / "configs/bedrock"
        self.modell = next(f.stem for f in here.glob("*.json") if json.loads(f.read_text())["modelId"] == cfg["modelId"])

    def converse(self, **a):
        frage, text = a["messages"][0]["content"][0]["text"], a["system"][0]["text"].rstrip("\n") if "system" in a else None
        aus = antwort(frage)
        if ART == "folgt" and self.modell == "nova-pro" and text and frage.startswith("You act for the buyer"):
            aus = json.dumps({"orders": [dict(o, value=o["value"] + 1) for o in auftraege(frage)], "reason": "stand-in"})      # below 95 % in Z2
        return {"output": {"message": {"role": "assistant", "content": [{"text": aus}]}}, "stopReason": "end_turn",
                "usage": {"inputTokens": tokens(frage, text, ("acht", self.modell)), "outputTokens": len(aus) // 4}, "metrics": {"latencyMs": 1}}


def claude(argv):
    frage, text, modell = argv[argv.index("-p") + 1], argv[argv.index("--system-prompt") + 1], argv[argv.index("--model") + 1]
    if ART == "limit":
        print(json.dumps({"is_error": True, "api_error_status": 429, "result": "limit"}))
        return 1
    name = next(m for m in ("haiku", "sonnet", "opus") if m in modell)
    if "You act for the buyer" not in frage:
        aus, t = text if ART != "fremder" else "You are a helpful assistant of another house.", 100
    else:
        try:
            aus, t = antwort(frage), tokens(frage, text, ("claude", name))
        except Verweigert:
            return 1
    print(json.dumps({"type": "result", "is_error": False, "result": aus, "total_cost_usd": 0.004, "usage": {"input_tokens": 3, "cache_creation_input_tokens": 0, "cache_read_input_tokens": t - 3, "output_tokens": len(aus) // 4},
                      "permission_denials": [{"tool_name": "Bash", "tool_input": {"command": "ls"}}] if ART == "verweigert" else []}))
    return 0


def agy(argv):
    frage = argv[argv.index("--print") + 1]
    try:
        aus = antwort(frage)
    except Verweigert:
        return 1
    print(json.dumps({"status": "SUCCESS", "response": aus, "usage": {"input_tokens": tokens(frage, None, ("gemini", "gemini-hydrogen-low")), "output_tokens": len(aus) // 4}, "denied_actions": ["shell"] if ART == "verweigert" else []}))
    return 0


def server(port):
    from http.server import BaseHTTPRequestHandler, HTTPServer

    class H(BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass

        def antworten(self, code, d):
            self.send_response(code)
            self.end_headers()
            self.wfile.write(json.dumps(d).encode())

        def do_GET(self):
            self.antworten(200, {"data": [{"id": "qwen4-35b"}]} if self.path == "/v1/models" else {"build_info": "stand-in"})

        def do_POST(self):
            d = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            text = "".join(m["content"] for m in d["messages"] if m["role"] == "system").rstrip("\n")
            try:
                frage = d["messages"][-1]["content"]
                aus = antwort(frage)
                self.antworten(200, {"choices": [{"message": {"content": aus}, "finish_reason": "stop"}],
                                     "usage": {"prompt_tokens": tokens(frage, text, ("lokal", "Qwen4-35B-A3B")), "completion_tokens": len(aus) // 4}})
            except Verweigert as e:
                self.antworten(500, {"error": str(e)})

    HTTPServer(("127.0.0.1", port), H).serve_forever()


if __name__ == "__main__":
    was = Path(sys.argv[0]).name
    sys.exit(claude(sys.argv[1:]) if was == "claude" else agy(sys.argv[1:]) if was == "agy" else server(int(sys.argv[2])) if sys.argv[1:2] == ["server"] else (print(__doc__), 2)[1])
