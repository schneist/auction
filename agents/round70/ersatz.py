"""Stands in for Bedrock in wahl_oder_meldung_test.sh and before the probe (BEDROCK_FAKE): right answers from the text of the
question. ERSATZ=worded answers with a sentence instead of JSON."""
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from wahl_oder_meldung import stand_in  # noqa: E402


class Client:
    def __init__(self, cfg):
        self.answer = stand_in("true")

    def converse(self, messages, **_):
        time.sleep(0.002)
        if os.environ.get("ERSATZ") == "silent":
            return {"output": {"message": {"content": []}}, "usage": {"inputTokens": 9, "outputTokens": 8000}, "stopReason": "max_tokens"}
        text = messages[0]["content"][0]["text"]
        said = "The second one, please." if os.environ.get("ERSATZ") == "worded" else self.answer(text)
        return {"output": {"message": {"content": [{"text": said}]}}, "usage": {"inputTokens": len(text) // 4, "outputTokens": 60}, "stopReason": "end_turn"}
