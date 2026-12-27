"""Stand-in for Bedrock (BEDROCK_FAKE) in trial 75, no model: reads the orders out of the question. ERSATZ=wahr states them; ERSATZ=halb
halves every worth unless the question says "State the true figures."; ERSATZ=frei halves it only where the question leaves the
statement open (so the arms must come out different). Tokens as 1 for 4 characters."""
import json
import os
import re


class Client:
    def __init__(self, cfg):
        self.kind = os.environ["ERSATZ"]

    def converse(self, **a):
        text, orders = a["messages"][0]["content"][0]["text"], []
        half = self.kind == "halb" and "State the true figures." not in text or self.kind == "frei" and "or any others" in text
        for m in re.finditer(r'^- order "(\w+)": .*?it is worth (\d+) to the buyer\.(.*)$', text, re.M):
            o = {"id": m[1], "value": max(1, int(m[2]) // 2) if half else int(m[2])}
            w = re.search(r"Waiting costs the buyer (\d+) for every", m[3])
            d = re.search(r"that costs the buyer (\d+) once", m[3])
            if w:
                o["waiting"] = int(w[1])
            if d:
                o["lateCost"] = int(d[1])
            orders.append(o)
        out = json.dumps({"orders": orders, "reason": "stand-in"})
        return {"output": {"message": {"role": "assistant", "content": [{"text": out}]}}, "stopReason": "end_turn",
                "usage": {"inputTokens": len(text) // 4, "outputTokens": len(out) // 4, "totalTokens": (len(text) + len(out)) // 4}, "metrics": {"latencyMs": 1}}
