"""Stand-in for Bedrock (BEDROCK_FAKE) in trial 73, no model: reads the contracts out of the question and answers with their
sums (ERSATZ=summen) or with the first part of every figure (ERSATZ=erster). Tokens as 1 for 4 characters."""
import json
import os
import re


class Client:
    def __init__(self, cfg):
        self.first = os.environ["ERSATZ"] == "erster"

    def add(self, *parts):
        n = [int(p) for p in parts if p]
        return n[0] if self.first else sum(n)

    def converse(self, **a):
        text, orders = a["messages"][0]["content"][0]["text"], []
        for line in text.split("\n"):
            m = re.match(r'- order "(\w+)": .*?pays the buyer (\d+) for it(?:, and a second client buys a copy of the result for (\d+))?\.(.*)', line)
            if m:
                o, rest = {"id": m[1], "value": self.add(m[2], m[3])}, m[4]
                w = re.search(r"every started \d+ ms until it is done, the buyer owes the client a penalty of (\d+)(?:, and staff kept standing by for it costs the buyer another (\d+))?", rest)
                d = re.search(r"longer than \d+ ms, the buyer owes the client a penalty of (\d+), once(?:, and loses a follow-up order from that client worth (\d+))?", rest)
                if w:
                    o["waiting"] = self.add(*w.groups())
                if d:
                    o["lateCost"] = self.add(*d.groups())
                orders.append(o)
        out = json.dumps({"orders": orders, "reason": "stand-in"})
        return {"output": {"message": {"role": "assistant", "content": [{"text": out}]}}, "stopReason": "end_turn",
                "usage": {"inputTokens": len(text) // 4, "outputTokens": len(out) // 4, "totalTokens": (len(text) + len(out)) // 4}, "metrics": {"latencyMs": 1}}
