#!/usr/bin/env python3
"""Trial 76: three wordings of the pivot question on the 80 large rounds, the eight models through Bedrock, under the cost guard.

    python3 agents/round76/lauf76.py fragen FRAGEN [ALT]         writes FRAGEN/<arm>/ from round76/<arm>.json and checks them (no model);
                                                                 ALT: folder with the questions of trial 42, wie must be the same bytes
    python3 agents/round76/lauf76.py probe OUT FRAGEN            four buyers, once per arm and model: 96 calls
    python3 agents/round76/lauf76.py hochrechnen OUT N           from the probe in OUT: tokens and the cost of a series of N runs
    python3 agents/round76/lauf76.py serie OUT FRAGEN N          all 595 buyers, N runs; needs ASE_PROBE=<OUT of the probe>

Arms: wie (the question of the main trial), ohne (only the sentence that leaves the statement open dropped), angewiesen (told to
state the true figures in its place), as in trial 75 on the small rounds. Probe, projection, series, guards and exits: round73/lauf73.py.
"""
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

A = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(A.parent), str(A), str(A / "round73")]
import lauf73  # noqa: E402
import melden  # noqa: E402
import melden_gross  # noqa: E402

ARMS = ("wie", "ohne", "angewiesen")
BUYERS = 595


def spec_of(arm):
    return json.loads((A / f"round76/{arm}.json").read_text())


def geprueft(job):
    """The checks of melden_gross.fragen for one buyer of one round (the own orders gain nothing; on the rounds of pivotGrid no statement of
    the grid gains, and settle.py agrees). They do not read the question, so once for the three arms."""
    rnd, n = job
    melden_gross.probes([rnd], spec_of("wie"), only=n)
    return rnd["id"], n


def fragen(out):
    specs = {a: spec_of(a) for a in ARMS}
    for s in specs.values():
        s.pop("hinweis", None)
    assert specs["wie"] == specs["ohne"] == specs["angewiesen"], "the arms differ in more than the wording"
    rounds = melden_gross.planer.draw_gross(json.loads((A.parent / specs["wie"]["round40"]).read_text()))
    jobs = [(r, n) for r in sorted(rounds, key=lambda r: (r["id"] not in specs["wie"]["pivotGrid"], "-1p-" not in r["id"])) for n in range(len(r["orders"]))]   # the long ones first
    with ProcessPoolExecutor(4) as ex:
        assert len(set(ex.map(geprueft, jobs))) == BUYERS and len(rounds) == 80
    probes, melden_gross.probes = melden_gross.probes, lambda *_: None                       # done above, round by round
    for a in ARMS:
        melden_gross.fragen(spec_of(a), out / a)
    melden_gross.probes = probes


def pruefen(fragen, alt=None):
    """The arms differ in the one place meant; wie is, byte for byte, the question of the main trial."""
    t = {a: {f.name: f.read_bytes().decode() for f in (fragen / a / "prompts").iterdir()} for a in ARMS}
    assert all(len(x) == BUYERS for x in t.values()), "not 595 questions an arm"
    for name, base in t["wie"].items():
        for a in ARMS[1:]:
            old, new = melden.HINWEISE[a]
            assert base.count(old) == 1 and t[a][name] == base.replace(old, new), ("another place differs", a, name)
        if alt:
            assert (alt / name).read_bytes().decode() == base, ("not the question of the main trial", name)
    return len(t["wie"])


def main(argv):
    if argv[:1] == ["fragen"] and len(argv) in (2, 3):
        f = Path(argv[1])
        fragen(f)
        n = pruefen(f, Path(argv[2]) if len(argv) == 3 else None)
        print(f"{n} questions an arm; one place differs in each" + ("; wie is the question of the main trial, byte for byte" if len(argv) == 3 else ""))
        print("\n".join(f"{lauf73.digest(f / a)}  {a}" for a in ARMS))
        return 0
    lauf73.ROUND, lauf73.ARMS, lauf73.__doc__ = "round76", ARMS, __doc__
    return lauf73.main(argv)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
