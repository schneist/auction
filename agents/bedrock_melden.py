#!/usr/bin/env python3
"""Trial 62: the calls of bedrock_melden.sh in one process, several at a time, through botocore (the copy inside the aws
CLI under AWSCLI_DIR, or an installed botocore). Same layout and result.json as before (bedrock.py ergebnis_aus).

    python3 agents/bedrock_melden.py N OUT FRAGEN BIDDER CASE...      (started by bedrock_melden.sh, not directly)

WORKERS (environment, default 4): calls at a time. A rate limit or an unavailable service is asked again after 2, 4,
..., 64 s; after that, and on any other error, the call is set aside as fehler.json and a second start asks it again.
BEDROCK_FAKE (only for bedrock_melden_test.sh): a Python file with a class Client(cfg) that stands in for Bedrock.
Exit 0 if every call gave a result, 1 if one did not, 2 usage.
"""
import concurrent.futures as cf
import importlib.util
import json
import os
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import bedrock  # noqa: E402

# Trial 68: ASE_SYSTEMTEXT_DATEI (environment) names a file whose text goes as the system text of every call (Converse
# "system"); its sha256 is kept in result.json under bedrock.systemtext_sha256. Unset: no system text, as before.
_SYS = os.environ.get("ASE_SYSTEMTEXT_DATEI")
SYSTEMTEXT = Path(_SYS).read_text() if _SYS else None
SYSTEMTEXT_SHA = __import__("hashlib").sha256(SYSTEMTEXT.encode()).hexdigest() if SYSTEMTEXT is not None else None

WIEDER = ("ThrottlingException", "ServiceUnavailableException", "ModelNotReadyException", "TooManyRequestsException",
          "InternalServerException")


def client(cfg):
    fake = os.environ.get("BEDROCK_FAKE")
    if fake:
        spec = importlib.util.spec_from_file_location("bedrock_fake", fake)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod.Client(cfg)
    if os.environ.get("AWSCLI_DIR"):
        sys.path.insert(0, os.environ["AWSCLI_DIR"])
    try:
        from awscli.botocore import session as bs
        from awscli.botocore.config import Config
    except ImportError:
        from botocore import session as bs
        from botocore.config import Config
    s = bs.Session(profile="ducktest-bedrock")
    return s.create_client("bedrock-runtime", region_name=cfg["region"],
                           config=Config(read_timeout=600, retries={"max_attempts": 1}, max_pool_connections=64))


def fehlercode(e):
    return (getattr(e, "response", None) or {}).get("Error", {}).get("Code") or type(e).__name__


def ein_aufruf(cl, cfg, prompt, run):
    run.mkdir(parents=True, exist_ok=True)
    res = run / "result.json"
    if res.exists():
        try:
            r = json.loads(res.read_text())
            if r.get("is_error") is False and r.get("result"):
                return True
        except ValueError:
            pass
        res.rename(run / "fehler.json")
    args = {"modelId": cfg["modelId"], "messages": [{"role": "user", "content": [{"text": prompt.read_text()}]}],
            "inferenceConfig": {"maxTokens": cfg.get("maxTokens", 8000)}}
    if cfg.get("serviceTier", "default") != "default":
        args["serviceTier"] = {"type": cfg["serviceTier"]}
    if SYSTEMTEXT is not None:
        args["system"] = [{"text": SYSTEMTEXT}]
    fehler = None
    for warte in (2, 4, 8, 16, 32, 64, None):
        try:
            r = cl.converse(**args)
            r.pop("ResponseMetadata", None)
            if bedrock.ergebnis_aus(r, cfg, res):
                if SYSTEMTEXT_SHA:
                    d = json.loads(res.read_text())
                    d.setdefault("bedrock", {})["systemtext_sha256"] = SYSTEMTEXT_SHA
                    res.write_text(json.dumps(d, indent=1, ensure_ascii=False))
                return True
            res.rename(run / "fehler.json")
            return False
        except Exception as e:  # noqa: BLE001 - every error is kept and the call asked again by a second start
            fehler = e
            if fehlercode(e) in WIEDER and warte is not None:
                time.sleep(warte)
                continue
            break
    code = fehlercode(fehler)
    (run / "fehler.json").write_text(json.dumps({"is_error": True, "error": str(fehler)[-2000:], "code": code,
                                                 "api_error_status": "throttled" if code in WIEDER else None}, indent=1))
    print(f"{run}: no result ({code}: {str(fehler)[:160]})", file=sys.stderr)
    return False


def main(argv):
    if len(argv) < 5:
        print(__doc__, file=sys.stderr)
        return 2
    n, out, fragen, b, cases = int(argv[0]), Path(argv[1]).resolve(), Path(argv[2]).resolve(), argv[3], argv[4:]
    cfg_path = HERE / "configs" / "bedrock" / f"{b}.json"
    if not cfg_path.exists():
        print(f"configs/bedrock/{b}.json missing", file=sys.stderr)
        return 2
    cfg = json.loads(cfg_path.read_text())
    prompts = [fragen / "prompts" / f"{c}.txt" for c in cases]
    for p in prompts:
        if not p.exists():
            print(f"no prompt for case {p.stem}", file=sys.stderr)
            return 2
    cl = client(cfg)
    jobs = [(p, out / b / p.stem / f"run-{i}") for p in prompts for i in range(1, n + 1)]
    with cf.ThreadPoolExecutor(max_workers=int(os.environ.get("WORKERS", "4"))) as ex:
        ok = list(ex.map(lambda j: ein_aufruf(cl, cfg, *j), jobs))
    return 0 if all(ok) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
