#!/usr/bin/env python3
"""The amount of a probe or a series, with its ground and how it is billed. No model calls.

    python3 agents/firma/betrag.py agents/firma/wege/<way>/<probe|serie|probe-g|stufe-g>

A probe: from earlier series (plan-folgeartikel.md 3.8 and 3.12), said as such. A series: only from its complete probe, at the dearest call of
each cell and model (acht) or of each model (claude), times the calls that are missing. For acht money over AWS; for claude the
list price as a measure of the account's limit; for gemini calls and tokens, the limit is not measured; for lokal the duration, by ase tools/dauer-hochrechnen.py for
each kind of question. Writes <folder>/betrag.json, without which lauf.py and lauf_abo.py do not start; it is good for one start. Exit 1: the amount cannot be named.
"""
import datetime
import json
import os
import subprocess
import sys
from pathlib import Path

from fragen import ZELLEN
from gemeinsam import A
from wege import PROBE_VON, Soll, ase, pruefsumme

sys.path.insert(0, str(A))
import tarifzeile  # noqa: E402

JE_ZELLE = {"gegeben": 3.39 / 9520, "aus Verträgen": 4.03 / 9520}                    # plan 3.8: the dearest arm of trial 76 and of trial 73
PROBE_MAL = 2
CLAUDE = {"probe": 22.80 / 5328, "probe-g": 92.00 / 7140}                            # plan 3.8 and 3.12, list price
LOKAL = {"probe": 59.1, "probe-g": 59.1}                                             # seconds a call on the small rounds, plan 3.12


def art(zelle):
    return ZELLEN[zelle]["zahlen"]


def ausgegeben(s):
    """USD of every answer and error that lies in the folder."""
    usd = 0.0
    for f in s.ordner.glob("*/lauf*/*/*/run-1/*.json"):
        try:
            usd += json.loads(f.read_text()).get("total_cost_usd") or 0
        except (ValueError, OSError):
            pass
    return usd


def rechne(s):
    """{"aufrufe", "soll", "usd", "zeilen", ...} for what is missing."""
    da = s.stand()
    offen = {(z, k, m): len(s.faelle(z)) - len(r) for (z, k, m), r in da.items()}
    n = sum(offen.values())
    extra = len(s.vorspann_offen())
    out = {"aufrufe": n + extra, "soll": s.zahl(), "usd": 0.0, "sekunden": None, "tarif": None}
    zeilen = [f"{s.weg}/{s.art}: {out['aufrufe']} calls of this start"
              + (f" ({extra} of them ask which text stands before the question)" if extra else "") + f"; {s.zahl()} answers in all, {s.zahl() - n} are there. "
              f"Cells {', '.join(s.zellen)}; {len(s.kaeufer())} buyers; {s.laeufe} run{'s' if s.laeufe > 1 else ''}; models {', '.join(s.modelle)}"]
    probe = None
    if not s.probe:
        p = Soll(s.ordner.parent / PROBE_VON[s.art])
        probe = p.stand()
        fehlt = sum(len(p.faelle(z)) - len(r) for (z, _, _), r in probe.items())
        if fehlt:
            raise SystemExit(f"betrag: {fehlt} answers of the probe {p.ordner} are missing; without it no amount for {s.art}")
    if s.weg == "acht":
        if s.probe:
            out["usd"] = PROBE_MAL * sum(x * JE_ZELLE[art(z)] for (z, _, _), x in offen.items())
            grund = f"without a probe, at the most: twice the {out['usd'] / PROBE_MAL:.2f} USD of the plan (3.8, by tariff from the tokens of trials 76 and 73), because the text of the company and the note are not in it"
        else:
            out["usd"] = sum(x * max(r["total_cost_usd"] for r in probe[z, 1, m].values()) for (z, _, m), x in offen.items())
            mittel = sum(x * sum(r["total_cost_usd"] for r in probe[z, 1, m].values()) / len(probe[z, 1, m]) for (z, _, m), x in offen.items())
            grund = f"by tariff from the tokens of the probe, every call as dear as the dearest of its cell and model; at the mean call {mittel:.2f} USD"
        out["tarif"] = tarifzeile.zeile(tarifzeile.bedrock(s.modelle), out["usd"], s.modelle)
        zeilen += [f"amount: {out['usd']:.2f} USD", f"ground: {grund}", "billing: money, over AWS; the guard of lauf.py ends the run at this amount", out["tarif"]]
    elif s.weg == "claude":
        if s.probe:
            out["usd"] = out["aufrufe"] * CLAUDE[s.art]
            grund = "without a probe, the mean list price a call of the plan (3.8, 3.12)"
        else:
            teuer = {m: max(r["total_cost_usd"] for (_, _, mm), rr in probe.items() if mm == m for r in rr.values()) for m in s.modelle}
            out["usd"] = sum(x * teuer[m] for (_, _, m), x in offen.items())
            grund = "total_cost_usd of the probe, every call as dear as the dearest of its model: " + ", ".join(f"{m} {u:.4f}" for m, u in teuer.items())
        out["tarif"] = tarifzeile.zeile("konto", out["usd"])
        zeilen += [f"amount: {out['usd']:.2f} USD as a measure of the limit", f"ground: {grund}", "billing: no bill, it counts on the limit of the account", out["tarif"]]
    elif s.weg == "gemini":
        if s.probe:
            grund = "how much of the limit this takes is not measured"
        else:
            t = [r["usage"]["input_tokens"] + r["usage"]["output_tokens"] + r["usage"].get("thinking_tokens", 0) for rr in probe.values() for r in rr.values()]
            grund = f"tokens of the probe, {sum(t) / len(t):.0f} a call at the mean, {max(t)} at most: at most {n * max(t)} tokens; which part of the limit that is, is not measured"
        zeilen += ["amount: 0.00 USD", f"ground: {grund}", "billing: no bill, it counts on the limit of the subscription"]
    else:
        if s.probe:
            out["sekunden"] = n * LOKAL[s.art]
            grund = "without a probe, 59.1 s a call on the small rounds (plan 3.12)" + ("; the large rounds take longer" if s.g else "")
        else:
            gruppen = {}
            for (z, _, _), rr in probe.items():
                gruppen.setdefault(art(z), []).extend(r["llama"]["seconds"] for r in rr.values())
            fragen = {a: sum(x for (z, _, _), x in offen.items() if art(z) == a) for a in gruppen}
            args = [f"{a}:{max(fragen[a], len(t))}:{len(t)}:{sum(t):.1f}" for a, t in gruppen.items()]
            if os.environ.get("FIRMA_ERSATZ"):                              # the stand-in may run where ase is not to be seen
                gesagt = "stand-in"
            else:
                r = subprocess.run([sys.executable, str(ase() / "tools/dauer-hochrechnen.py"), *args], capture_output=True, text=True)
                if r.returncode:
                    raise SystemExit("betrag: " + r.stderr.strip())
                gesagt = " ".join(r.stdout.split())
            out["sekunden"] = sum(fragen[a] * sum(t) / len(t) for a, t in gruppen.items())
            grund = "seconds of the probe for each kind of question; " + gesagt
        zeilen += [f"duration: {out['sekunden'] / 3600:.1f} hours on this computer", f"ground: {grund}", "billing: none; computing time"]
    schon = ausgegeben(s)
    if schon and s.weg in ("acht", "claude"):
        zeilen.append(f"already in this folder from earlier starts: at least {schon:.4f} USD" + (" as a measure of the limit" if s.weg == "claude" else f"; with this start at most {schon + out['usd']:.2f} USD")
                      + " (an error that was asked again counts only once)")
    if out["aufrufe"] == 0:
        zeilen.append("nothing is missing: this start asks no model")
    return {**out, "zeilen": zeilen}


def main(argv):
    if len(argv) != 1:
        print(__doc__, file=sys.stderr)
        return 2
    s = Soll(argv[0])
    b = rechne(s)
    s.ordner.mkdir(parents=True, exist_ok=True)
    (s.ordner / "betrag.json").write_text(json.dumps({**b, "stand": pruefsumme(), "zeit": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")}, ensure_ascii=False, indent=1) + "\n")
    print("\n".join(b["zeilen"]))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
