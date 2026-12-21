#!/usr/bin/env python3
"""Questions of melden.py to a local model behind llama-server (llama_dienst.sh), one after the other.

    python3 llama_melden.py N OUT FRAGEN BIDDER CASE...

One chat call without tools or system text for each case and each run. The settings come from configs/llama/<BIDDER>.json
(`anfrage`); the seed is the number of the run, the prompt cache is off, so no answer depends on the question before.
Writes OUT/<BIDDER>/<CASE>/run-<i>/result.json in the shape of bedrock.py (melden.py auswerten reads it), or
fehler.json if the call failed, the text is empty or the answer was cut off at max_tokens. A second start asks only
what is missing. Starts only under ase tools/lauf.sh or lauf-waechter.sh (ASE_LAUF) and with ASE_KOSTEN.
The server must serve the model BIDDER (its alias). PORT: default 8091.
Exit 0 if every call gave a result, 1 if one did not, 2 usage or wrong server.
"""
import json
import os
import sys
import time
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
URL = f"http://127.0.0.1:{os.environ.get('PORT', '8091')}"
# Trial 68: ASE_SYSTEMTEXT_DATEI names a file whose text goes as a system message before the question; its sha256 is
# kept under llama.systemtext_sha256. Unset: no system text, as on Harrysole.
_SYS = os.environ.get("ASE_SYSTEMTEXT_DATEI")
SYSTEMTEXT = Path(_SYS).read_text() if _SYS else None
SYSTEMTEXT_SHA = __import__("hashlib").sha256(SYSTEMTEXT.encode()).hexdigest() if SYSTEMTEXT is not None else None


def ruf(pfad, daten=None):
    req = urllib.request.Request(URL + pfad, data=None if daten is None else json.dumps(daten).encode(),
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=3600) as r:
        return json.load(r)


def ein_aufruf(cfg, bidder, build, prompt, seed, run):
    if (run / "result.json").exists():
        return True
    run.mkdir(parents=True, exist_ok=True)
    t = time.monotonic()
    try:
        r = ruf("/v1/chat/completions", {**cfg["anfrage"], "model": bidder, "seed": seed, "cache_prompt": False,
                                         "messages": ([{"role": "system", "content": SYSTEMTEXT}] if SYSTEMTEXT is not None else [])
                                         + [{"role": "user", "content": prompt.read_text()}]})
        c = r["choices"][0]
        text, ende, u = c["message"].get("content") or "", c.get("finish_reason"), r.get("usage") or {}
        grund = None if text and ende == "stop" else f"finish_reason {ende!r}, {len(text)} characters of text"
    except Exception as e:  # noqa: BLE001 - kept in fehler.json, a second start asks again
        r, c, text, ende, u, grund = {}, {"message": {}}, "", None, {}, f"{type(e).__name__}: {e}"
    out = {"is_error": grund is not None, "result": text, "total_cost_usd": 0, "model": cfg["modelId"],
           "usage": {"input_tokens": u.get("prompt_tokens", 0), "output_tokens": u.get("completion_tokens", 0)},
           "stop_reason": ende,
           "llama": {"build": build, "datei": cfg["datei"], "sha256": cfg["sha256"], "server": cfg["server"],
                     "anfrage": cfg["anfrage"], "seed": seed, "seconds": round(time.monotonic() - t, 2),
                     "timings": r.get("timings"), "reasoning": c["message"].get("reasoning_content"),
                     **({"systemtext_sha256": SYSTEMTEXT_SHA} if SYSTEMTEXT_SHA else {})}}
    if grund:
        out["error"] = grund
        print(f"{run}: no result ({grund})", file=sys.stderr)
    ziel = run / ("fehler.json" if grund else "result.json")
    tmp = run / "teil.json"
    tmp.write_text(json.dumps(out, indent=1, ensure_ascii=False))
    tmp.replace(ziel)
    if not grund:
        (run / "fehler.json").unlink(missing_ok=True)
    return grund is None


def main(argv):
    if len(argv) < 5 or not argv[0].isdigit():
        print(__doc__, file=sys.stderr)
        return 2
    for v in ("ASE_LAUF", "ASE_KOSTEN"):
        if not os.environ.get(v):
            print(f"{v} is not set: start under ase tools/lauf.sh, with the cost told to the user", file=sys.stderr)
            return 2
    n, out, fragen, bidder = int(argv[0]), Path(argv[1]), Path(argv[2]), argv[3]
    cfg = json.loads((HERE / "configs" / "llama" / f"{bidder}.json").read_text())
    prompts = [fragen / "prompts" / f"{c}.txt" for c in argv[4:]]
    fehlt = [p.stem for p in prompts if not p.exists()]
    if fehlt:
        print(f"no prompt for {fehlt}", file=sys.stderr)
        return 2
    try:
        dient = [m["id"] for m in ruf("/v1/models")["data"]]
        build = ruf("/props").get("build_info")
    except OSError as e:
        print(f"no llama-server at {URL}: {e}", file=sys.stderr)
        return 2
    if bidder not in dient:
        print(f"the server serves {dient}, not {bidder}", file=sys.stderr)
        return 2
    ok = [ein_aufruf(cfg, bidder, build, p, i, out / bidder / p.stem / f"run-{i}")
          for p in prompts for i in range(1, n + 1)]
    return 0 if all(ok) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
