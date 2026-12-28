#!/usr/bin/env python3
"""Trial 73: the calls of its three arms through Bedrock, the eight models, under the cost guard.

    python3 agents/round73/lauf73.py probe OUT FRAGEN            one buyer of each of PROBE_CONFIGS, once per arm and model: 96 calls
    python3 agents/round73/lauf73.py hochrechnen OUT N           from the probe in OUT: tokens and the cost of a series of N runs
    python3 agents/round73/lauf73.py serie OUT FRAGEN N          all 595 buyers, N runs; needs ASE_PROBE=<OUT of the probe>

FRAGEN holds melden/, rechnen/ and gemeldet/ (melden_gross.py fragen round73/<arm>.json); the questions are checked against
round73/fragen.sha256. OUT/<arm>/<model>/<case>/run-<i>/result.json as bedrock_melden.sh writes it. Start under ase tools/lauf.sh
with ASE_KOSTEN_USD, the amount told to the user. The series is projected from the probe at the dearest call of each arm and model
(ase L#96) and does not start above the amount (L#119); one guard per arm, the amount shared as projected. A second start asks only
what is missing. Exit 0 all answered, 1 a call without an answer, 2 usage or not started, 3 a guard stopped the runs.
"""
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

A = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(A))
import tarifzeile  # noqa: E402

ROUND, ARMS = "round73", ("melden", "rechnen", "gemeldet")          # trial 76 sets its own (round76/lauf76.py)
MODELS = ("kimi-k2.5", "glm-5", "deepseek-v3.2", "qwen3-235b", "nova-pro", "mistral-large-3", "gpt-oss-120b", "gemma3-27b")
PROBE_CONFIGS = ("klein-1p-kein-rabatt", "klein-3p-grosser-rabatt", "gross-1p-grosser-rabatt", "gross-3p-kein-rabatt")


def digest(folder):
    h = hashlib.sha256()
    for f in sorted((folder / "prompts").iterdir()):
        h.update(f.name.encode() + b"\0" + f.read_bytes() + b"\0")
    return h.hexdigest()


def probe_cases(data):
    """Of each of the four configurations the first buyer with one order that waits and one with a deadline."""
    out = []
    for c in PROBE_CONFIGS:
        out.append(next(f"{r['id']}-k{n}-pivot" for r in data["rounds"] if r["id"].rsplit("-", 1)[0] == c for n, b in enumerate(r["orders"])
                        if any("waiting" in o for o in b["orders"]) and any("deadline" in o for o in b["orders"])))
    return out


def results(out, arm, model):
    return [json.loads(f.read_text()) for f in sorted((out / arm / model).glob("*/run-*/result.json"))]


def projection(out, runs, buyers=595):
    """{arm: USD} at the dearest call, the same at the mean call, and the rows of the table."""
    top, mean, rows = {}, {}, []
    for a in ARMS:
        for m in MODELS:
            r = results(out, a, m)
            assert len(r) == len(PROBE_CONFIGS), ("the probe is not complete", a, m, len(r))
            c = [x["total_cost_usd"] for x in r]
            top[a], mean[a] = top.get(a, 0) + max(c) * buyers * runs, mean.get(a, 0) + sum(c) / len(c) * buyers * runs
            rows.append(f"| {a} | {m} | {sum(x['usage']['input_tokens'] for x in r) / len(r):.0f} | {sum(x['usage']['output_tokens'] for x in r) / len(r):.0f} | {max(x['usage']['output_tokens'] for x in r)} | {sum(c):.6f} |")
    return top, mean, rows


def main(argv):
    if len(argv) == 3 and argv[0] == "hochrechnen":
        top, mean, rows = projection(Path(argv[1]), int(argv[2]))
        print("| arm | model | input tokens, mean | output tokens, mean | output tokens, most | probe, USD |\n|---|---|---|---|---|---|", *rows, sep="\n")
        spent = sum(x["total_cost_usd"] for a in ARMS for m in MODELS for x in results(Path(argv[1]), a, m))
        print(f"probe: {spent:.4f} USD; series of {argv[2]} runs ({595 * int(argv[2]) * len(ARMS) * len(MODELS)} calls): {sum(mean.values()):.2f} USD at the mean call, {sum(top.values()):.2f} USD at the dearest; by arm at the dearest: "
              + ", ".join(f"{a} {top[a]:.2f}" for a in ARMS))
        print(tarifzeile.zeile(tarifzeile.bedrock(MODELS), sum(top.values()), MODELS))
        return 0
    if not (len(argv) == 3 and argv[0] == "probe" or len(argv) == 4 and argv[0] == "serie" and argv[3].isdigit()):
        print(__doc__, file=sys.stderr)
        return 2
    if not os.environ.get("ASE_LAUF") or not os.environ.get("ASE_KOSTEN_USD"):
        print("lauf73: start it under ase tools/lauf.sh, with ASE_KOSTEN_USD = the amount told to the user", file=sys.stderr)
        return 2
    art, out, fragen, amount, n = argv[0], Path(argv[1]).resolve(), Path(argv[2]).resolve(), float(os.environ["ASE_KOSTEN_USD"]), int(argv[3]) if argv[0] == "serie" else 1
    want = dict(reversed(x.split()) for x in (A / ROUND / "fragen.sha256").read_text().splitlines())
    for a in ARMS:
        if digest(fragen / a) != want[a]:
            print(f"lauf73: {fragen / a}: not the questions of {ROUND}/fragen.sha256", file=sys.stderr)
            return 2
    data = json.loads((fragen / ARMS[0] / "cases.json").read_text())
    cases = probe_cases(data) if art == "probe" else [c["id"] for c in data["cases"]]
    share = {a: amount / len(ARMS) for a in ARMS}
    if art == "serie":
        if not os.environ.get("ASE_PROBE"):
            print("lauf73: no series without its probe (ASE_PROBE)", file=sys.stderr)
            return 2
        top, _, _ = projection(Path(os.environ["ASE_PROBE"]), n)
        if round(sum(top.values()), 2) > amount:      # to the cent, as printed and told to the user; the guards end the runs at the amount
            print(f"lauf73: {sum(top.values()):.2f} USD projected at the dearest calls, amount {amount}; not started. Ask again with this sum, or for fewer runs", file=sys.stderr)
            return 2
        if gate := tarifzeile.verlangt(tarifzeile.zeile(tarifzeile.bedrock(MODELS), sum(top.values()), MODELS)):
            print(f"lauf73: {gate}", file=sys.stderr)
            return 2
        share = {a: amount * top[a] / sum(top.values()) for a in ARMS}
    env = {**os.environ, "ASE_KOSTEN": f"{amount} USD"}
    guards, calls = {}, []
    for a in ARMS:
        (out / a).mkdir(parents=True, exist_ok=True)
        for f in ("budget.ende", "budget.stop"):       # left by a run before: would end the new guard at once
            (out / a / f).unlink(missing_ok=True)
        guards[a] = subprocess.Popen([sys.executable, str(A / "kostenwaechter.py"), str(out / a), "0", f"{share[a]:.4f}"], stdout=(out / a / "waechter.txt").open("w"), stderr=subprocess.STDOUT)
        calls += [subprocess.Popen(["bash", str(A / "bedrock_melden.sh"), str(n), str(out / a), str(fragen / a), m, *cases], env=env) for m in MODELS]
    bad = sum(p.wait() != 0 for p in calls)
    for a in ARMS:
        (out / a / "budget.ende").touch()
    stopped = [a for a in ARMS if guards[a].wait() != 0]
    got = {a: sum(len(results(out, a, m)) for m in MODELS) for a in ARMS}
    spent = sum(x["total_cost_usd"] for a in ARMS for m in MODELS for x in results(out, a, m))
    print(f"{got} of {len(cases) * n * len(MODELS)} answers an arm; {spent:.4f} USD; processes with a call without an answer: {bad}; stopped by the guard: {stopped or 'none'}")
    return 3 if stopped else 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
