#!/usr/bin/env python3
"""Trial 74: the calls of its two arms (an: thinking on; aus: off, opus at the lowest effort) for haiku, sonnet and opus
through the API of their provider, under the cost guard.

    python3 agents/round74/lauf74.py anhalt                    a guess of the cost before any call, from trial 63 B
    python3 agents/round74/lauf74.py probe OUT FRAGEN          one buyer, once per arm and model: 6 calls
    python3 agents/round74/lauf74.py hochrechnen OUT N         from the probe in OUT: what it shows, and the cost of N runs
    python3 agents/round74/lauf74.py serie OUT FRAGEN N        all 74 buyers, N runs; needs ASE_PROBE=<OUT of the probe>

FRAGEN: `melden.py fragen round74/spec.json`, checked against round74/fragen.sha256. OUT/<arm>/<model>/<case>/run-<i>/
result.json. Start under ase tools/lauf.sh with ASE_KOSTEN_USD, the amount told to the user; PYTHON names the Python with the
package anthropic. The buyer of the probe is the one whose answers of opus cost most in the tool (trial 63 B), so that its
calls are dear ones; the series is projected at them (ase L#96) and does not start above the amount (L#119), nor if the probe
is not complete, or haiku or sonnet thought with thinking off. A second start asks only what is missing. Exit 0 all
answered, 1 a call without an answer, 2 usage or not started, 3 the guard stopped the runs, 4 an error every call would meet.
"""
import hashlib
import json
import os
import statistics
import subprocess
import sys
from pathlib import Path

A = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(A))
import tabellen_artikel as ta  # noqa: E402
import tarifzeile  # noqa: E402

ARMS, MODELS = ("an", "aus"), ("haiku", "sonnet", "opus")
NAME = {"an": "thinking on", "aus": "thinking off (opus: low effort)"}


def werkzeug(m):
    """The rows of trial 63 B for the same questions, asked in the tool; without the answers that had the descriptions of
    connected tools before the question (more than 3 times the median input, README A130)."""
    r = [r for r in ta.lies("round63/harrysole/melden-klein.json.gz")["rows"] if r["bidder"] == m and r["rule"] == "pivot"]
    mid = statistics.median(x["inputTokens"] for x in r)
    return [x for x in r if x["inputTokens"] <= 3 * mid]


def anhalt(m):
    """USD of one answer of the tool at the prices of the API, nothing cached."""
    c = json.loads((A / f"configs/anbieter/{m}.json").read_text())
    return lambda r: (r["inputTokens"] * c["preisIn"] + r["outputTokens"] * c["preisOut"]) / 1e6


def probe_case():
    usd, je = anhalt("opus"), {}
    for r in werkzeug("opus"):
        je.setdefault(r["case"], []).append(usd(r))
    return max(sorted(je), key=lambda c: statistics.mean(je[c]))


def digest(folder):
    h = hashlib.sha256()
    for f in sorted((folder / "prompts").iterdir()):
        h.update(f.name.encode() + b"\0" + f.read_bytes() + b"\0")
    return h.hexdigest()


def results(out, arm, m):
    return [json.loads(f.read_text()) for f in sorted((out / arm / m).glob("*/run-*/result.json"))]


def projection(out, runs):
    """Amounts by arm at the calls of the probe, the rows of the table, and what speaks against a series."""
    top, rows, gegen = {}, [], []
    for a in ARMS:
        for m in MODELS:
            r = results(out, a, m)
            if len(r) != 1:
                gegen.append(f"{a}, {m}: {len(r)} answers instead of 1")
                continue
            r, u = r[0], r[0]["usage"]
            tool = statistics.median(x["inputTokens"] for x in werkzeug(m) if x["case"] == probe_case())
            b = r["anbieter"]
            top[a] = top.get(a, 0) + r["total_cost_usd"] * 74 * runs
            rows.append(f"| {NAME[a]} | {m} | {u['input_tokens']} | {tool:.0f} | {tool - u['input_tokens']:+.0f} | {u['output_tokens']} | {b['denkTokens']} | {'yes' if b['denkblock'] else 'no'} | {r['stop_reason']} | {r['total_cost_usd']:.6f} |")
            if r["stop_reason"] != "end_turn":
                gegen.append(f"{a}, {m}: ended with {r['stop_reason']}")
            if a == "aus" and m != "opus" and (b["denkblock"] or b["denkTokens"]):
                gegen.append(f"{a}, {m}: thought with thinking off ({b['denkTokens']} tokens)")
            if u.get("cache_creation_input_tokens") or u.get("cache_read_input_tokens"):
                gegen.append(f"{a}, {m}: a cache was used, none was asked for")
    return top, rows, gegen


def main(argv):
    if argv == ["anhalt"]:
        c, t = probe_case(), {m: [anhalt(m)(r) for r in werkzeug(m)] for m in MODELS}
        p = {m: max(anhalt(m)(r) for r in werkzeug(m) if r["case"] == c) for m in MODELS}
        print(f"before any call, from the tokens of trial 63 B in the tool ({', '.join(f'{m} {len(t[m])}' for m in MODELS)} answers) at the prices of the API, nothing cached, both arms as if thinking: "
              f"probe (buyer {c}) {2 * sum(p.values()):.4f} USD; series of 3 runs {2 * 222 * sum(statistics.mean(t[m]) for m in MODELS):.2f} USD ("
              + ", ".join(f"{m} {2 * 222 * statistics.mean(t[m]):.2f}" for m in MODELS) + ")")
        return 0
    if len(argv) == 3 and argv[0] == "hochrechnen" and argv[2].isdigit():
        top, rows, gegen = projection(Path(argv[1]), int(argv[2]))
        print("| arm | model | input tokens | in the tool | more there | output tokens | of these thinking | thinking block | ended with | USD |\n|---|---|---|---|---|---|---|---|---|---|", *rows, sep="\n")
        print(f"probe: {sum(x['total_cost_usd'] for a in ARMS for m in MODELS for x in results(Path(argv[1]), a, m)):.4f} USD; series of {argv[2]} runs ({74 * int(argv[2]) * 6} calls) at the calls of the probe: "
              f"{sum(top.values()):.2f} USD ({', '.join(f'{NAME[a]} {top.get(a, 0):.2f}' for a in ARMS)}); money, through the API of the provider")
        print(tarifzeile.zeile("anbieter", sum(top.values())))
        print("against a series: " + ("; ".join(gegen) or "nothing"))
        return 1 if gegen else 0
    if not (len(argv) == 3 and argv[0] == "probe" or len(argv) == 4 and argv[0] == "serie" and argv[3].isdigit()):
        print(__doc__, file=sys.stderr)
        return 2
    if not os.environ.get("ASE_LAUF") or not os.environ.get("ASE_KOSTEN_USD"):
        print("lauf74: start it under ase tools/lauf.sh, with ASE_KOSTEN_USD = the amount told to the user", file=sys.stderr)
        return 2
    art, out, fragen, amount, n = argv[0], Path(argv[1]).resolve(), Path(argv[2]).resolve(), float(os.environ["ASE_KOSTEN_USD"]), int(argv[3]) if argv[0] == "serie" else 1
    if digest(fragen) != (A / "round74/fragen.sha256").read_text().split()[0]:
        print(f"lauf74: {fragen}: not the questions of round74/fragen.sha256", file=sys.stderr)
        return 2
    cases = [probe_case()] if art == "probe" else [c["id"] for c in json.loads((fragen / "cases.json").read_text())["cases"]]
    share = {a: amount / 2 for a in ARMS}
    if art == "serie":
        if not os.environ.get("ASE_PROBE"):
            print("lauf74: no series without its probe (ASE_PROBE)", file=sys.stderr)
            return 2
        probe = Path(os.environ["ASE_PROBE"])
        top, _, gegen = projection(probe, n)
        if not os.environ.get("ANBIETER_ERSATZ") and any(x.get("ersatz") for a in ARMS for m in MODELS for x in results(probe, a, m)):
            gegen.append("the probe is of the stand-in, not of the API")
        if round(sum(top.values()), 2) > amount:
            gegen.append(f"{sum(top.values()):.2f} USD projected, amount {amount}: ask again with this sum, or for fewer runs")
        gegen += filter(None, [tarifzeile.verlangt(tarifzeile.zeile("anbieter", sum(top.values())))])
        if gegen:
            print("lauf74: not started: " + "; ".join(gegen), file=sys.stderr)
            return 2
        share = {a: amount * top[a] / sum(top.values()) for a in ARMS}
    env = {**os.environ, "ASE_KOSTEN": f"{amount} USD"}
    guards, calls = {}, []
    for a in ARMS:
        (out / a).mkdir(parents=True, exist_ok=True)
        for f in ("budget.ende", "budget.stop"):       # left by a run before: would end the new guard at once
            (out / a / f).unlink(missing_ok=True)
        guards[a] = subprocess.Popen([sys.executable, str(A / "kostenwaechter.py"), str(out / a), "0", f"{share[a]:.4f}"], stdout=(out / a / "waechter.txt").open("w"), stderr=subprocess.STDOUT)
        calls += [subprocess.Popen(["bash", str(A / "anbieter_melden.sh"), str(n), str(out / a), str(fragen), a, m, *cases], env=env) for m in MODELS]
    rc = [p.wait() for p in calls]
    for a in ARMS:
        (out / a / "budget.ende").touch()
    stopped = [a for a in ARMS if guards[a].wait() != 0]
    got = {a: sum(len(results(out, a, m)) for m in MODELS) for a in ARMS}
    print(f"{got} of {len(cases) * n * 3} answers an arm; {sum(x['total_cost_usd'] for a in ARMS for m in MODELS for x in results(out, a, m)):.4f} USD; "
          f"exits {rc}; stopped by the guard: {stopped or 'none'}")
    return 3 if stopped else 4 if 4 in rc else 2 if 2 in rc else 1 if any(rc) else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
