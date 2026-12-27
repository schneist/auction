#!/usr/bin/env python3
"""Trial 74: haiku, sonnet and opus through the API of their provider, without the tool: one message, the question, and
nothing before it (no system text, no tools, no cache_control, no fallback to another model). The provider's SDK for
Python. Same layout as melden.sh, so melden.py auswerten, vollstaendig.py and kostenwaechter.py work unchanged.

    python3 agents/anbieter_melden.py N OUT FRAGEN ARM MODEL CASE...    (started by anbieter_melden.sh, not directly)

configs/anbieter/<MODEL>.json names the model, maxTokens, the prices and what each ARM sends as `thinking` and `effort`.
WORKERS (environment, default 4): calls at a time. The SDK asks again after a rate limit, an error of the server or a lost
connection (6 times, with its own waits); a call still without an answer is set aside as fehler.json, and a second start
asks it again. An error that every further call would meet (400, 401, 403, 404, or an answer of another model) stops the
rest at once; its wording is in fehler.json. An answer that ended otherwise than with end_turn (refusal, max_tokens), or
without text, is an answer that is not valid: `result` says so, its text is kept under anbieter.text, it is not asked again.

Access: the client without arguments takes it from the environment or from the sign-in on the machine. Only where it comes
from is printed. No header of a request is written anywhere; ANTHROPIC_LOG, which would log them, stops the start.
ANBIETER_ERSATZ (only for tests): the address of a stand-in on this machine; its answers carry "ersatz": true.
Exit 0 every call has an answer; 1 one has none; 2 usage; 4 stopped at an error that every call would meet.
"""
import concurrent.futures as cf
import json
import os
import sys
import threading
from pathlib import Path

HERE = Path(__file__).resolve().parent
VERBOTEN = {"ANTHROPIC_LOG": "it can log the headers with the key", "ANTHROPIC_BASE_URL": "the calls would go elsewhere",
            "ANTHROPIC_CUSTOM_HEADERS": "it changes the calls"}


def argumente(cfg, arm, prompt):
    """What is sent, all of it."""
    return {"model": cfg["model"], "max_tokens": cfg["maxTokens"], "messages": [{"role": "user", "content": prompt}], **cfg["arme"][arm]}


def kosten(u, cfg):
    """USD from the tokens; written to a cache 1.25 times, read from it 0.1 times the input price (none is asked for)."""
    n = lambda k: u.get(k) or 0
    return ((n("input_tokens") + 1.25 * n("cache_creation_input_tokens") + 0.1 * n("cache_read_input_tokens")) * cfg["preisIn"] + n("output_tokens") * cfg["preisOut"]) / 1e6


def ergebnis(r, cfg, arm, ersatz=False):
    """result.json from the response r (a dict)."""
    text = "".join(b["text"] for b in r["content"] if b["type"] == "text")
    grund, u = r.get("stop_reason"), r["usage"]
    gut = grund == "end_turn" and text.strip()
    out = {"is_error": False, "result": text if gut else f"[no valid answer: stop_reason {grund}{'' if text.strip() else ', no text'}]",
           "usage": u, "total_cost_usd": round(kosten(u, cfg), 8), "model": r["model"], "stop_reason": grund, "service_tier": u.get("service_tier"),
           "anbieter": {"arm": arm, **cfg["arme"][arm], "maxTokens": cfg["maxTokens"], "preisQuelle": cfg["preisQuelle"], "stop_details": r.get("stop_details"),
                        "denkblock": any(b["type"] in ("thinking", "redacted_thinking") for b in r["content"]),
                        "denkTokens": (u.get("output_tokens_details") or {}).get("thinking_tokens")}}
    if not gut:
        out["anbieter"]["text"] = text
    if ersatz:
        out["ersatz"] = True
    return out


def schreiben(path, data):
    tmp = path.with_suffix(".neu")
    tmp.write_text(json.dumps(data, indent=1, ensure_ascii=False))
    tmp.rename(path)


def ein_aufruf(cl, cfg, arm, prompt, run, halt, ersatz):
    import anthropic
    res = run / "result.json"
    if res.exists():
        return True
    if halt.is_set():
        return False
    run.mkdir(parents=True, exist_ok=True)
    alle = code = None
    try:
        r = cl.messages.create(**argumente(cfg, arm, prompt.read_text())).to_dict()
        schreiben(res, ergebnis(r, cfg, arm, ersatz))
        if r["model"] == cfg["model"] or r["model"].startswith(cfg["model"] + "-2"):   # the same, or with its date
            return True
        alle, text = True, f"asked {cfg['model']}, answered {r['model']}"
    except (anthropic.BadRequestError, anthropic.AuthenticationError, anthropic.PermissionDeniedError, anthropic.NotFoundError) as e:
        alle, code, text = True, e.status_code, e.message
    except anthropic.APIStatusError as e:
        code, text = e.status_code, e.message
    except anthropic.APIConnectionError as e:
        text = type(e).__name__
    except (anthropic.AnthropicError, TypeError) as e:
        if isinstance(e, TypeError) and "authentication" not in str(e):
            raise
        alle, text = True, f"no access: {e}"    # the SDK finds none (2.25.0: a TypeError at the first call)
    if alle:
        halt.set()
    # "throttled", not 429: for the guard, 429 is the used-up limit of an account (kostenwaechter.py)
    schreiben(run / "fehler.json", {"is_error": True, "error": text[-2000:], "status": code, "api_error_status": "throttled" if code in (429, 529) else None,
                                    "anbieter": {"arm": arm, **cfg["arme"][arm]}})
    print(f"{run}: {'STOP, ' if alle else ''}no result ({code}: {text[:300]})", file=sys.stderr)
    return False


def main(argv):
    if len(argv) < 6 or not argv[0].isdigit():
        print(__doc__, file=sys.stderr)
        return 2
    n, out, fragen, arm, m, cases = int(argv[0]), Path(argv[1]).resolve(), Path(argv[2]).resolve(), argv[3], argv[4], argv[5:]
    cfg_path = HERE / "configs" / "anbieter" / f"{m}.json"
    cfg = json.loads(cfg_path.read_text()) if cfg_path.exists() else {"arme": {}}
    prompts = [fragen / "prompts" / f"{c}.txt" for c in cases]
    lack = [str(p) for p in prompts if not p.exists()]
    if arm not in cfg["arme"] or lack:
        print(f"no arm {arm} in {cfg_path}" if arm not in cfg["arme"] else f"no question {lack[0]}", file=sys.stderr)
        return 2
    ersatz = os.environ.get("ANBIETER_ERSATZ")
    bad = [k for k in VERBOTEN if os.environ.get(k)]
    if bad and not ersatz or ersatz and not ersatz.startswith("http://127.0.0.1:"):
        print("; ".join(f"unset {k}: {VERBOTEN[k]}" for k in bad) or "ANBIETER_ERSATZ: only http://127.0.0.1:<port>", file=sys.stderr)
        return 2
    import anthropic
    if ersatz:
        for k in VERBOTEN:
            os.environ.pop(k, None)
        cl, woher = anthropic.Anthropic(api_key="ersatz-zugang-7391", base_url=ersatz, max_retries=2), "stand-in"
    else:
        try:
            cl = anthropic.Anthropic(max_retries=6)
        except anthropic.AnthropicError as e:
            print(f"no access: {e}", file=sys.stderr)
            return 4
        woher = next((k for k in ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "ANTHROPIC_PROFILE") if os.environ.get(k)), "the sign-in on this machine")
    print(f"{m}, arm {arm}: {cfg['model']} {json.dumps(cfg['arme'][arm])}; access: {woher}; SDK {anthropic.__version__}")
    halt = threading.Event()
    jobs = [(p, out / m / p.stem / f"run-{i}") for p in prompts for i in range(1, n + 1)]
    with cf.ThreadPoolExecutor(max_workers=int(os.environ.get("WORKERS", "4"))) as ex:
        ok = list(ex.map(lambda j: ein_aufruf(cl, cfg, arm, *j, halt, bool(ersatz)), jobs))
    return 4 if halt.is_set() else 0 if all(ok) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
