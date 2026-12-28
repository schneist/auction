#!/usr/bin/env python3
"""Trial 75: the pivot question of the small rounds in four wordings, the eight models through Bedrock, under the cost guard.

    python3 agents/round75/lauf75.py fragen FRAGEN               writes FRAGEN/<arm>/ from round75/<arm>.json and checks them (no model)
    python3 agents/round75/lauf75.py probe OUT FRAGEN            four buyers, once per arm and model
    python3 agents/round75/lauf75.py hochrechnen OUT N           from the probe in OUT: tokens and the cost of a series of N runs
    python3 agents/round75/lauf75.py serie OUT FRAGEN N          all 74 buyers, N runs; needs ASE_PROBE=<OUT of the probe>
    --arme A,B behind probe, hochrechnen or serie: only these arms (default: all; the probe has 32 calls an arm)

Arms: wie (the question of trial 62), gesagt (the consequence of the rule behind it), angewiesen (told to state the true figures),
ohne (only the sentence that leaves the statement open is dropped).
The questions are checked against round75/fragen.sha256. OUT/<arm>/<model>/<case>/run-<i>/result.json as bedrock_melden.sh writes it.
Start under ase tools/lauf.sh with ASE_KOSTEN_USD, the amount told to the user. The series is projected from the probe at the dearest
call of each arm and model (ase L#96) and does not start above the amount (L#119); one guard per arm, the amount shared as projected.
A second start asks only what is missing. Exit 0 all answered, 1 a call without an answer, 2 usage or not started, 3 a guard
stopped the runs.
"""
import copy
import difflib
import json
import multiprocessing
import os
import subprocess
import sys
from pathlib import Path

A = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(A.parent), str(A), str(A / "round73")]
import melden  # noqa: E402
import tarifzeile  # noqa: E402
from lauf73 import MODELS, digest, results  # noqa: E402

ARMS = ("wie", "gesagt", "angewiesen", "ohne")
BUYERS = 74
PROBE = ("kein-rabatt-0-k0-pivot", "kein-rabatt-5-k0-pivot", "grosser-rabatt-6-k2-pivot", "grosser-rabatt-8-k0-pivot")


def raster(job):
    """The statements of the grid of one buyer, against three versions of the others; none may gain."""
    rnd, n, spec = job
    checked = 0
    for tenth in (10, 5, 20):
        r = copy.deepcopy(rnd)
        for k, other in enumerate(r["orders"]):
            if k != n:
                other["orders"] = melden.skaliert(other["orders"], tenth)
        for st in melden.regeln.statements(rnd["orders"][n]["orders"], spec["valueTenths"], spec["waitingTenths"]):
            assert melden.gain(r, n, "pivot", st)[0] <= 0, ("the sentence of gesagt is false", rnd["id"], n, tenth)
            checked += 1
    return checked


def pruefen(fragen):
    """The arms differ in the one place meant, and what "gesagt" says is true: no statement of the grid gains, with the other
    buyers' own orders and with all their figures halved or doubled."""
    texts = {a: {f.name: f.read_text() for f in (fragen / a / "prompts").iterdir()} for a in ARMS}
    assert all(len(t) == BUYERS for t in texts.values()), "not 74 questions an arm"
    for name, base in texts["wie"].items():
        for a in ARMS[1:]:
            alt, neu = melden.HINWEISE[a]
            assert texts[a][name] == base.replace(alt, neu) and base.count(alt) == 1, ("another place differs", a, name)
            other = [z for z in difflib.ndiff(base.splitlines(), texts[a][name].splitlines()) if z[:2] in ("- ", "+ ")]
            assert len(other) == 2, ("not one line differs", a, name)
    data = json.loads((fragen / "wie/cases.json").read_text())
    jobs = [(rnd, n, data["spec"]) for rnd in data["rounds"] for n in range(len(rnd["orders"]))]
    with multiprocessing.Pool() as pool:
        return sum(pool.imap_unordered(raster, jobs))


def projection(out, runs):
    """{arm: USD} at the dearest call, the same at the mean call, and the rows of the table."""
    top, mean, rows = {}, {}, []
    for a in ARMS:
        for m in MODELS:
            r = results(out, a, m)
            assert len(r) == len(PROBE), ("the probe is not complete", a, m, len(r))
            c = [x["total_cost_usd"] for x in r]
            top[a], mean[a] = top.get(a, 0) + max(c) * BUYERS * runs, mean.get(a, 0) + sum(c) / len(c) * BUYERS * runs
            rows.append(f"| {a} | {m} | {sum(x['usage']['input_tokens'] for x in r) / len(r):.0f} | {sum(x['usage']['output_tokens'] for x in r) / len(r):.0f} | {max(x['usage']['output_tokens'] for x in r)} | {sum(c):.6f} |")
    return top, mean, rows


def main(argv):
    global ARMS
    if len(argv) > 2 and argv[-2] == "--arme":
        chosen, argv = tuple(argv[-1].split(",")), argv[:-2]
        if argv[:1] == ["fragen"] or not set(chosen) <= set(ARMS):
            print(__doc__, file=sys.stderr)
            return 2
        ARMS = chosen
    if len(argv) == 2 and argv[0] == "fragen":
        f = Path(argv[1])
        for a in ARMS:
            melden.fragen(json.loads((A / f"round75/{a}.json").read_text()), f / a)
        print(f"{BUYERS} questions an arm; one place differs in each; {pruefen(f)} statements, none gains under the pivot rule")
        print("\n".join(f"{digest(f / a)}  {a}" for a in ARMS))
        return 0
    if len(argv) == 3 and argv[0] == "hochrechnen":
        top, mean, rows = projection(Path(argv[1]), int(argv[2]))
        print("| arm | model | input tokens, mean | output tokens, mean | output tokens, most | probe, USD |\n|---|---|---|---|---|---|", *rows, sep="\n")
        spent = sum(x["total_cost_usd"] for a in ARMS for m in MODELS for x in results(Path(argv[1]), a, m))
        print(f"probe: {spent:.4f} USD; series of {argv[2]} runs ({BUYERS * int(argv[2]) * len(ARMS) * len(MODELS)} calls): {sum(mean.values()):.2f} USD at the mean call, {sum(top.values()):.2f} USD at the dearest; by arm at the dearest: "
              + ", ".join(f"{a} {top[a]:.2f}" for a in ARMS))
        print(tarifzeile.zeile(tarifzeile.bedrock(MODELS), sum(top.values()), MODELS))
        return 0
    if not (len(argv) == 3 and argv[0] == "probe" or len(argv) == 4 and argv[0] == "serie" and argv[3].isdigit()):
        print(__doc__, file=sys.stderr)
        return 2
    if not os.environ.get("ASE_LAUF") or not os.environ.get("ASE_KOSTEN_USD"):
        print("lauf75: start it under ase tools/lauf.sh, with ASE_KOSTEN_USD = the amount told to the user", file=sys.stderr)
        return 2
    art, out, fragen, amount, n = argv[0], Path(argv[1]).resolve(), Path(argv[2]).resolve(), float(os.environ["ASE_KOSTEN_USD"]), int(argv[3]) if argv[0] == "serie" else 1
    want = dict(reversed(x.split()) for x in (A / "round75/fragen.sha256").read_text().splitlines())
    for a in ARMS:
        if digest(fragen / a) != want[a]:
            print(f"lauf75: {fragen / a}: not the questions of round75/fragen.sha256", file=sys.stderr)
            return 2
    cases = list(PROBE) if art == "probe" else [c["id"] for c in json.loads((fragen / "wie/cases.json").read_text())["cases"]]
    share = {a: amount / len(ARMS) for a in ARMS}
    if art == "serie":
        if not os.environ.get("ASE_PROBE"):
            print("lauf75: no series without its probe (ASE_PROBE)", file=sys.stderr)
            return 2
        top, _, _ = projection(Path(os.environ["ASE_PROBE"]), n)
        if round(sum(top.values()), 2) > amount:      # to the cent, as printed and told to the user; the guards end the runs at the amount
            print(f"lauf75: {sum(top.values()):.2f} USD projected at the dearest calls, amount {amount}; not started. Ask again with this sum, or for fewer runs", file=sys.stderr)
            return 2
        if gate := tarifzeile.verlangt(tarifzeile.zeile(tarifzeile.bedrock(MODELS), sum(top.values()), MODELS)):
            print(f"lauf75: {gate}", file=sys.stderr)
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
