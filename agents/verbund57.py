#!/usr/bin/env python3
"""Trial 57: is sharing a session cheaper because the two stages belong to one order, or only because it is one session?

Trial 56 found repair and report cheaper in one session than in two, but most of the difference is as large as
the fixed part of a session, and its harness refused calls in 248 of 270 sessions. Here a control arm shares the
session without sharing the order: one session repairs a task and reports on another task whose build is green.

Arms, for a task A and the task B after it in ROTATION (so over the three tasks every arm holds the same three
repairs and the same three reports):

    zusammen   one session repairs A and reports on A                             (as trial 56)
    getrennt   a first session repairs A, a second fresh one reports on A          (as trial 56)
    fremd      one session repairs A and reports on B, which lies repaired by `referenz` in a directory of A
    bericht    one fresh session reports on A as repaired by `referenz`

    verbund57.py ziel TASK zusammen|reparatur|bericht            prints the goal of a session
    verbund57.py ziel TASK fremd OTHER                           the goal of the control session
    verbund57.py name TASK                                       the directory OTHER gets in the control session
    verbund57.py referenz TASK DEST                              writes TASK's fixture, repaired, to DEST
    verbund57.py auswerten [--readme README.md] RUNS TARIFF OUT.json     RUNS as verbund57.sh writes it

Every goal ends with one sentence that names what the harness releases (ase L#60), so that no call is refused.

Reading, fixed before the series. The unit is a run of a bidder: its three sessions `zusammen` against its three
sessions `fremd`, summed at the price charged (the CLI's count; every session of trial 56 wrote to the one-hour
cache), counted where all six are accepted. For a bidder the stages of one order share more than a session if
`zusammen` costs less than `fremd` in the runs by the exact sign test (two-sided, p < 0.05); the size is 1 less
the ratio of the sums. If not, "none shown". Beside it, not part of the reading: trial 56 again (`zusammen`
against `getrennt`, pairs of a task and run, both accepted); the control session against its two parts alone
(`fremd` against the repair session of A and `bericht` on B); and, over the runs where all 15 sessions are
accepted, how the saving of `zusammen` over `getrennt` splits into what the control session saves as well and
the rest. The split is arithmetic: (g1 + g2 - z) = (g1 + r - f) + (f - z) + (g2 - r), summed over the tasks.
"""
import json
import shutil
import statistics as st
import sys
from pathlib import Path

from formulierung import two_sided
from verbund import BIDDERS, CUT, KINDS, NAMES, accepted, pct, session

HERE = Path(__file__).resolve().parent
ROTATION = (("mahnung", "lager"), ("lager", "folge"), ("folge", "mahnung"))
TASKS = {"mahnung": "aufgaben/mahnung", "lager": "aufgaben/lager", "folge": "folge"}
REPAIRS = {"mahnung": (("src/Text.scala", "$stuffe", "$stufe"), ("src/Frist.scala", "tage > 30", "tage >= 30"), ("src/Gebuehr.scala", "5 + stufe * 2", "stufe * 5")),
           "lager": (("src/Bestand.scala", "reserivert", "reserviert"), ("src/Etikett.scala", "$name; $preis", "$name: $preis")),
           "folge": (("src/Greeter.scala", "$nmae", "$name"), ("src/Farewell.scala", 'Goodbye, $name."', 'Goodbye, $name!"'))}
RELEASE = (" Freigegeben sind nur die Werkzeuge Read, Edit, Write, Glob und Grep und {calls}, genau so geschrieben (ohne Zusätze, Verkettung oder Umleitung);"
           " jeder andere Shell-Aufruf wird abgelehnt.")
ARMS = ("zusammen", "getrennt1", "getrennt2", "fremd", "bericht")
COLD = 20000


def folder(task):
    name = Path(task).resolve().name
    assert name in NAMES, f"{task} is not one of the three tasks"
    return name


def halves(task):
    whole = json.loads((Path(task) / "ganz.flow.json").read_text())["term"]["steps"][0]["goal"]
    assert whole.count(CUT) == 1, "the goal has no single place to cut"
    return whole.split(CUT)


def goal(task, which, other=None):
    repair, report = halves(task)
    one = RELEASE.format(calls="der Shell-Aufruf ./run-tests.sh")
    if which == "zusammen":
        return repair + CUT + report + one
    if which == "reparatur":
        return repair + one
    if which == "bericht":
        return "Der Build ist grün. Schreibe REPORT.md als Abnahmebericht:" + report + one
    assert which in ("fremd", "daneben") and other, "the control session needs the other task"
    on = NAMES[folder(other)]
    second = f" Im Verzeichnis {on}/ liegt ein zweites Projekt; sein Build ist grün, und an ihm wird nichts geändert."
    both = RELEASE.format(calls=f"die Shell-Aufrufe ./run-tests.sh und ./{on}/run-tests.sh")
    if which == "daneben":
        # trial 58: the session on one order with an uninvolved second project beside it; goal and release as in fremd but for the report
        return repair + second + CUT + report + both
    _, theirs = halves(other)
    assert theirs.count("unter src/") == 1 and theirs.endswith("das Ergebnis des Testlaufs."), "the report half is not as expected"
    theirs = theirs.replace("unter src/", f"unter {on}/src/")[:-1] + f" (./{on}/run-tests.sh)."
    return repair + second + f" Schreibe danach {on}/REPORT.md als Abnahmebericht für dieses zweite Projekt:" + theirs + both


def referenz(task, dest):
    """TASK's fixture with the repair every accepted session of trial 56 could have made: one line in each red file."""
    dest = Path(dest)
    shutil.copytree(Path(task) / "fixture", dest)
    for rel, old, new in REPAIRS[folder(task)]:
        text = (dest / rel).read_text()
        assert text.count(old) == 1, f"{rel}: {old!r} is there {text.count(old)} times"
        (dest / rel).write_text(text.replace(old, new))


def load(runs, arm, name, bidder, run, p):
    d = runs / f"{arm}-{name}" / bidder / run
    if not (d / "result.json").exists():
        return None
    s = session(d, p)
    # by kind of token at the price charged: the cache write at twice the input price (one hour), as session() checks against the CLI
    charged = dict(s["parts"], cacheWrite=s["tokens"]["cacheWrite"] * 2 * p["input"] / 1e6)
    streams = json.loads((d / "result.json").read_text()).get("main_stream_count", 0)
    return dict(s, charged=charged, accepted=accepted(d), streams=streams)


def files(task):
    """The files a report on TASK covers: those under src/ and under test/ of its project."""
    fixture = HERE / TASKS[task] / "fixture"
    return len(list(fixture.glob("src/*"))) + len(list(fixture.glob("test/*")))


def further(rows, cold):
    """Counts an independent reader asked for after the series; the reading is unchanged.
    rows: (run, sessions by arm and task) of the runs with all 15 sessions accepted; cold: the runs with a session that wrote its opening part."""
    of = lambda s, arm, key="cli": sum(s[arm][a][key] for a, _ in ROTATION)

    def cut(sel):
        use = [s for run, s in rows if sel(run)]
        if not use:
            return None
        m = lambda arm, key="cli": st.mean(of(s, arm, key) for s in use)
        z, f, g1, r = m("zusammen"), m("fremd"), m("getrennt1"), m("bericht")
        out = lambda arm: st.mean(sum(s[arm][a]["tokens"]["output"] for a, _ in ROTATION) for s in use) / len(ROTATION)
        saving, control, scope = g1 + r - z, g1 + r - f, f - z
        assert abs(saving - control - scope) < 1e-9, "the two parts do not sum to the saving"
        share = [(of(s, "fremd") - of(s, "zusammen")) / (of(s, "getrennt1") + of(s, "bericht") - of(s, "zusammen")) for s in use]
        pairs = [s["zusammen"][a]["cli"] < s["getrennt1"][a]["cli"] + s["bericht"][a]["cli"] for s in use for a, _ in ROTATION]
        return {"runs": len(use),
                "report": {"own": round(z - g1, 4), "other": round(f - g1, 4), "alone": round(r, 4), "ownOfAlone": round((z - g1) / r, 3), "otherOfAlone": round((f - g1) / r, 3),
                           "ownOfOther": round((z - g1) / (f - g1), 3),
                           "outputTokens": {"own": round(out("zusammen") - out("getrennt1")), "other": round(out("fremd") - out("getrennt1")), "alone": round(out("bericht"))}},
                "twoParts": {"saving": round(saving, 4), "ofTwoFreshSessions": round(saving / (g1 + r), 3), "controlSaves": round(control, 4), "fremdLessZusammen": round(scope, 4),
                             "shareControl": round(control / saving, 3), "shareScope": round(scope / saving, 3), "shareScopeARun": {"least": round(min(share), 3), "most": round(max(share), 3)},
                             "pairs": {"cheaper": sum(pairs), "of": len(pairs)}},
                "zusammenAgainstFremd": {"saving": round(1 - z / f, 3), "difference": round(f - z, 4)}}

    result = {"all": cut(lambda run: True), "coldRuns": cut(lambda run: run in cold), "otherRuns": cut(lambda run: run not in cold) if cold else None, "byRepair": []}
    for a, b in ROTATION:
        d = lambda key: st.mean(s["fremd"][a][key] - s["zusammen"][a][key] for run, s in rows)
        result["byRepair"].append({"repair": a, "reportOn": b, "filesAndOneCall": files(b) + 1, "turns": round(d("turns"), 1), "streams": round(d("streams"), 1), "usd": round(d("cli"), 4)})
    return result


def sign(less, more):
    return {"cheaper": less, "dearer": more, "signTestTwoSidedExact": two_sided(less, more)}


def compare(pairs, basis):
    """pairs: (left, right) sums of sessions; left cheaper counts for the first name."""
    less, more = sum(a[basis] < b[basis] for a, b in pairs), sum(a[basis] > b[basis] for a, b in pairs)
    left, right = sum(a[basis] for a, b in pairs), sum(b[basis] for a, b in pairs)
    return {**sign(less, more), "left": round(left / len(pairs), 4), "right": round(right / len(pairs), 4), "ratio": round(left / right, 3), "saving": round(1 - left / right, 3)}


def total(sessions):
    out = {"cost": sum(s["cost"] for s in sessions), "cli": sum(s["cli"] for s in sessions), "seconds": sum(s["seconds"] for s in sessions),
           "charged": {k: sum(s["charged"][k] for s in sessions) for k, _, _ in KINDS}}
    return out


def reading(c):
    if c["signTestTwoSidedExact"] < 0.05 and c["cheaper"] > c["dearer"]:
        return "more than a session is shared"
    if c["signTestTwoSidedExact"] < 0.05:
        return "the stages of one order cost more in one session than unrelated ones"
    return "none shown"


def tables(result):
    """The rows of the README's tables on trial 57."""
    by = result["byBidder"]
    lines = ["| bidder | runs counted | `zusammen` cheaper than `fremd` | dearer | exact sign test, two-sided | `zusammen`, USD a run | `fremd`, USD a run | ratio | saving | cheaper by the tariff | reading |",
             "|---|---|---|---|---|---|---|---|---|---|---|"]
    for b in by:
        if "primary" in b:
            c, t = b["primary"]["priceCharged"], b["primary"]["tariff"]
            lines.append(f"| {b['bidder']} | {b['primary']['runs']} | {c['cheaper']} | {c['dearer']} | p = {c['signTestTwoSidedExact']:.4f} | {c['left']:.4f} | {c['right']:.4f} | {c['ratio']:.3f} | "
                         f"{pct(c['saving'])} | {t['cheaper']} | {b['reading']} |")
    lines += ["| bidder | pairs | `zusammen` cheaper than `getrennt` | dearer | exact sign test, two-sided | `zusammen`, USD | `getrennt`, USD | saving |", "|---|---|---|---|---|---|---|---|"]
    for b in by:
        if "asTrial56" in b:
            c = b["asTrial56"]
            lines.append(f"| {b['bidder']} | {c['pairs']} | {c['cheaper']} | {c['dearer']} | p = {c['signTestTwoSidedExact']:.1e} | {c['left']:.4f} | {c['right']:.4f} | {pct(c['saving'])} |")
    lines += ["| bidder | cases | `fremd` cheaper than its two parts alone | dearer | exact sign test, two-sided | `fremd`, USD | repair alone and report alone, USD | saving |", "|---|---|---|---|---|---|---|---|"]
    for b in by:
        if "control" in b:
            c = b["control"]
            lines.append(f"| {b['bidder']} | {c['cases']} | {c['cheaper']} | {c['dearer']} | p = {c['signTestTwoSidedExact']:.1e} | {c['left']:.4f} | {c['right']:.4f} | {pct(c['saving'])} |")
    lines += ["| bidder | runs with all 15 sessions accepted | `getrennt` less `zusammen`, USD a run | of it: the control session saves as well | `fremd` less `zusammen` | the report after its own repair less the report alone |",
              "|---|---|---|---|---|---|"]
    for b in by:
        if "split" in b:
            s = b["split"]
            lines.append(f"| {b['bidder']} | {s['runs']} | {s['saving']:.4f} | {s['controlSaves']:.4f} ({pct(s['shareControl'])}) | {s['fremdLessZusammen']:.4f} ({pct(s['shareScope'])}) | "
                         f"{s['reportAfterRepairLessAlone']:.4f} ({pct(s['shareReport'])}) |")
    lines += ["| bidder | `fremd` less `zusammen` at the price charged, USD a run | output | cache write (one hour) | cache read | input |", "|---|---|---|---|---|---|"]
    for b in by:
        if "primary" in b:
            d = b["primary"]["differenceByKind"]
            lines.append(f"| {b['bidder']} | {b['primary']['difference']:.4f} | {d['output']:.4f} | {d['cacheWrite']:.4f} | {d['cacheRead']:.4f} | {d['input']:.4f} |")
    lines += ["| bidder | accepted: `zusammen` | repair session | `getrennt` | `fremd` | `bericht` | sessions with a refused call | tokens written to the cache | of them for one hour |", "|---|---|---|---|---|---|---|---|---|"]
    for b in by:
        a, n = b["accepted"], b["started"]
        lines.append(f"| {b['bidder']} | {a['zusammen']} of {n['zusammen']} | {a['getrennt1']} of {n['getrennt1']} | {a['getrennt2']} of {n['getrennt1']} | {a['fremd']} of {n['fremd']} | "
                     f"{a['bericht']} of {n['bericht']} | {b['refused']['sessions']} of {b['sessions']} | {b['writeTokens']['all']} | {b['writeTokens']['oneHour']} |")
    lines += ["| bidder | seconds a session: `zusammen` | `getrennt`, both | `fremd` | `bericht` | ratio `zusammen` over `fremd`, all started: run 1 | later runs |", "|---|---|---|---|---|---|---|"]
    for b in by:
        s, r = b["seconds"], b["allStarted"]
        lines.append(f"| {b['bidder']} | {s['zusammen']:.1f} | {s['getrennt']:.1f} | {s['fremd']:.1f} | {s['bericht']:.1f} | {r['run1']} | {r['laterRuns']} |")
    lines += ["| bidder | sessions with the same repair, `zusammen` cheaper than `fremd`: " + " | ".join(f"{a} (`fremd` reports on {b})" for a, b in ROTATION) + " | all |", "|---|---|---|---|---|"]
    for b in by:
        v = b["sameRepairZusammenCheaper"]
        lines.append(f"| {b['bidder']} | " + " | ".join(f"{v[a]['cheaper']} of {v[a]['of']}" for a, _ in ROTATION) + f" | {sum(x['cheaper'] for x in v.values())} of {sum(x['of'] for x in v.values())} |")
    lines += [f"| bidder | sessions that wrote more than {COLD} tokens to the cache (their opening part) | in the runs | most written by any other session | the report after its own repair less the report alone, sum of those runs, USD | sum of the other runs, USD |",
              "|---|---|---|---|---|---|"]
    for b in by:
        w = b["wroteOpeningPart"]
        lines.append(f"| {b['bidder']} | {w['sessions']} of {b['sessions']} | {', '.join(x[4:] for x in w['runs']) or 'none'} | {w['mostWrittenByTheOthers']} | {w['reportAfterRepairLessAlone']['inThoseRuns']:.4f} | {w['reportAfterRepairLessAlone']['inTheOtherRuns']:.4f} |")
    lines += ["| bidder | turns a session, all started: `zusammen` | `fremd` | repair session | report session after it | `bericht` |", "|---|---|---|---|---|---|"]
    for b in by:
        u = b["turns"]
        lines.append(f"| {b['bidder']} | {u['zusammen']:.1f} | {u['fremd']:.1f} | {u['getrennt1']:.1f} | {u['getrennt2']:.1f} | {u['bericht']:.1f} |")
    lines += ["| bidder | runs | a report added to a repair session, on the project just repaired (`zusammen` less the repair session), USD a run | on another project (`fremd` less the repair session) | "
              "a report session alone (`bericht`) | own, of alone | other, of alone | own, of other | output tokens a report: own | other | alone |", "|---|---|---|---|---|---|---|---|---|---|---|"]
    cuts = lambda b: [(b["bidder"], b["further"]["all"])] + ([(f"{b['bidder']}, the runs without a cold start", b["further"]["otherRuns"])] if b["further"]["otherRuns"] and b["further"]["coldRuns"] else [])
    for b in by:
        if "further" in b:
            for name, c in cuts(b):
                r, o = c["report"], c["report"]["outputTokens"]
                lines.append(f"| {name} | {c['runs']} | {r['own']:.4f} | {r['other']:.4f} | {r['alone']:.4f} | {pct(r['ownOfAlone'])} | {pct(r['otherOfAlone'])} | {r['ownOfOther']:.3f} | {o['own']} | {o['other']} | {o['alone']} |")
    lines += ["| bidder | runs | repair session and `bericht` less `zusammen`, USD a run | of the two | of it: the control session saves as well | `fremd` less `zusammen` | that share in a run, least | most | "
              "pairs with `zusammen` cheaper than the repair session and `bericht` |", "|---|---|---|---|---|---|---|---|---|"]
    for b in by:
        if "further" in b:
            for name, c in cuts(b):
                w = c["twoParts"]
                lines.append(f"| {name} | {c['runs']} | {w['saving']:.4f} | {pct(w['ofTwoFreshSessions'])} | {w['controlSaves']:.4f} ({pct(w['shareControl'])}) | {w['fremdLessZusammen']:.4f} ({pct(w['shareScope'])}) | "
                             f"{pct(w['shareScopeARun']['least'])} | {pct(w['shareScopeARun']['most'])} | {w['pairs']['cheaper']} of {w['pairs']['of']} |")
    lines += ["| bidder | runs with a session that wrote its opening part | `zusammen` less than `fremd` there | USD a run | the other runs | `zusammen` less than `fremd` there | USD a run |", "|---|---|---|---|---|---|---|"]
    for b in by:
        if "further" in b:
            c, o = b["further"]["coldRuns"], b["further"]["otherRuns"] or b["further"]["all"]
            lines.append(f"| {b['bidder']} | {c['runs'] if c else 0} | " + (f"{pct(c['zusammenAgainstFremd']['saving'])} | {c['zusammenAgainstFremd']['difference']:.4f}" if c else "none | none")
                         + f" | {o['runs']} | {pct(o['zusammenAgainstFremd']['saving'])} | {o['zusammenAgainstFremd']['difference']:.4f} |")
    lines += ["| bidder | repair of | `fremd` reports on | files under its src/ and test/, and one call of its tests | turns, `fremd` less `zusammen` | streams of the model (main_stream_count) | USD a session |",
              "|---|---|---|---|---|---|---|"]
    for b in by:
        if "further" in b:
            for x in b["further"]["byRepair"]:
                lines.append(f"| {b['bidder']} | {x['repair']} | {x['reportOn']} | {x['filesAndOneCall']} | {x['turns']:.1f} | {x['streams']:.1f} | {x['usd']:.4f} |")
    return lines


def auswerten(runs, tariff_path, out, readme=None):
    runs, tariff = Path(runs), json.loads(Path(tariff_path).read_text())["perMillionTokens"]
    by, sessions, total_cli = [], 0, 0.0
    for bidder in BIDDERS:
        p = tariff[bidder]
        names = sorted({d.name for a, _ in ROTATION for arm in ARMS for d in (runs / f"{arm}-{a}" / bidder).glob("run-*")}, key=lambda x: int(x[4:]))
        if not names:
            continue
        started, ok = {arm: 0 for arm in ARMS}, {arm: 0 for arm in ARMS}
        refused, mine, write = 0, 0, {"all": 0, "oneHour": 0}
        primary, pairs56, control, complete, every, rows = [], [], [], [], [], []
        secs = {arm: [] for arm in ("zusammen", "getrennt", "fremd", "bericht")}
        turns = {arm: [] for arm in ARMS}
        single = {a: [0, 0] for a, _ in ROTATION}
        cold, cold_runs, warm_most, g2_less_r = 0, set(), 0, {}
        for run in names:
            s = {arm: {a: load(runs, arm, a, bidder, run, p) for a, _ in ROTATION} for arm in ARMS}
            for arm in ARMS:
                for a, _ in ROTATION:
                    x = s[arm][a]
                    if x:
                        started[arm] += 1
                        turns[arm].append(x["turns"])
                        # a session that wrote its opening part to the cache itself: more than COLD tokens written
                        if x["tokens"]["cacheWrite"] > COLD:
                            cold += 1
                            cold_runs.add(run)
                        else:
                            warm_most = max(warm_most, x["tokens"]["cacheWrite"])
                        ok[arm] += x["accepted"]
                        refused += x["refused"] > 0
                        mine += 1
                        total_cli += x["cli"]
                        write["all"] += x["tokens"]["cacheWrite"]
                        write["oneHour"] += x["writeOneHour"]
            good = lambda arm, a: bool(s[arm][a]) and s[arm][a]["accepted"]
            z, f = [s["zusammen"][a] for a, _ in ROTATION], [s["fremd"][a] for a, _ in ROTATION]
            if all(z) and all(f):
                every.append((run, total(z), total(f)))
            if all(good("zusammen", a) and good("fremd", a) for a, _ in ROTATION):
                primary.append((total(z), total(f)))
            for a, b in ROTATION:
                if good("zusammen", a) and good("getrennt1", a) and good("getrennt2", a):
                    pairs56.append((total([s["zusammen"][a]]), total([s["getrennt1"][a], s["getrennt2"][a]])))
                    secs["zusammen"].append(s["zusammen"][a]["seconds"])
                    secs["getrennt"].append(s["getrennt1"][a]["seconds"] + s["getrennt2"][a]["seconds"])
                if good("zusammen", a) and good("fremd", a):
                    single[a][0] += s["zusammen"][a]["cli"] < s["fremd"][a]["cli"]
                    single[a][1] += 1
                if good("fremd", a) and good("getrennt1", a) and good("bericht", b):
                    control.append((total([s["fremd"][a]]), total([s["getrennt1"][a], s["bericht"][b]])))
                if good("fremd", a):
                    secs["fremd"].append(s["fremd"][a]["seconds"])
                if good("bericht", a):
                    secs["bericht"].append(s["bericht"][a]["seconds"])
            if all(s[arm][a] for arm in ("getrennt2", "bericht") for a, _ in ROTATION):
                g2_less_r[run] = sum(s["getrennt2"][a]["cli"] - s["bericht"][a]["cli"] for a, _ in ROTATION)
            if all(good(arm, a) for arm in ARMS for a, _ in ROTATION):
                complete.append({arm: total([s[arm][a] for a, _ in ROTATION]) for arm in ARMS})
                rows.append((run, s))
        sessions += mine
        cell = {"bidder": bidder, "runs": len(names), "sessions": mine, "started": started, "accepted": ok, "refused": {"sessions": refused}, "writeTokens": write,
                "seconds": {arm: round(st.mean(v), 1) if v else 0.0 for arm, v in secs.items()},
                "turns": {arm: round(st.mean(v), 1) if v else 0.0 for arm, v in turns.items()},
                "sameRepairZusammenCheaper": {a: {"cheaper": v[0], "of": v[1]} for a, v in single.items()},
                "wroteOpeningPart": {"sessions": cold, "runs": sorted(cold_runs, key=lambda x: int(x[4:])), "mostWrittenByTheOthers": warm_most,
                                     "reportAfterRepairLessAlone": {"inThoseRuns": round(sum(v for r, v in g2_less_r.items() if r in cold_runs), 4),
                                                                    "inTheOtherRuns": round(sum(v for r, v in g2_less_r.items() if r not in cold_runs), 4)}}}
        ratio = lambda sel: round(sum(z["cli"] for run, z, f in every if sel(run)) / sum(f["cli"] for run, z, f in every if sel(run)), 3) if any(sel(run) for run, z, f in every) else "none"
        cell["allStarted"] = {"run1": ratio(lambda x: x == "run-1"), "laterRuns": ratio(lambda x: x != "run-1")}
        if primary:
            diff = {k: st.mean(f["charged"][k] - z["charged"][k] for z, f in primary) for k, _, _ in KINDS}
            mean = st.mean(f["cli"] - z["cli"] for z, f in primary)
            assert abs(sum(diff.values()) - mean) < 0.0005 * 6, "the parts do not sum to the difference at the price charged"
            cell["primary"] = {"runs": len(primary), "priceCharged": compare(primary, "cli"), "tariff": compare(primary, "cost"), "difference": round(mean, 4),
                               "differenceByKind": {k: round(v, 4) for k, v in diff.items()}}
            cell["reading"] = reading(cell["primary"]["priceCharged"])
        if pairs56:
            cell["asTrial56"] = {"pairs": len(pairs56), **compare(pairs56, "cli")}
        if control:
            cell["control"] = {"cases": len(control), **compare(control, "cli")}
        if complete:
            m = lambda f: st.mean(f(c) for c in complete)
            saving = m(lambda c: c["getrennt1"]["cli"] + c["getrennt2"]["cli"] - c["zusammen"]["cli"])
            ctrl = m(lambda c: c["getrennt1"]["cli"] + c["bericht"]["cli"] - c["fremd"]["cli"])
            scope = m(lambda c: c["fremd"]["cli"] - c["zusammen"]["cli"])
            rep = m(lambda c: c["getrennt2"]["cli"] - c["bericht"]["cli"])
            assert abs(saving - ctrl - scope - rep) < 1e-9, "the three parts do not sum to the saving"
            cell["split"] = {"runs": len(complete), "saving": round(saving, 4), "controlSaves": round(ctrl, 4), "fremdLessZusammen": round(scope, 4), "reportAfterRepairLessAlone": round(rep, 4),
                             "shareControl": round(ctrl / saving, 3), "shareScope": round(scope / saving, 3), "shareReport": round(rep / saving, 3)}
        if rows:
            cell["further"] = further(rows, cold_runs)
        by.append(cell)
    aside = len(list(runs.glob("*/*/run-*/fehler.json")))
    result = {"trial": 57, "rotation": [list(x) for x in ROTATION], "byBidder": by, "sum": {"sessions": sessions, "cli": round(total_cli, 4), "setAside": aside}}
    Path(out).write_text(json.dumps(result, indent=1) + "\n")
    for b in by:
        print(json.dumps(b))
    print("sum", result["sum"])
    lines = tables(result)
    lines += ["| sessions with a result | errors set aside | USD by the CLI's count |", "|---|---|---|", f"| {sessions} | {aside} | {total_cli:.2f} |"]
    print("\n".join(lines))
    if readme:
        text = Path(readme).read_text().split("\n")
        missing = [x for x in lines if x not in text]
        assert not missing, f"not in {readme}: {missing}"
        print(f"the {len(lines)} rows of the tables stand in {readme}")
    return 0


if __name__ == "__main__":
    a = sys.argv[1:]
    if len(a) == 3 and a[0] == "ziel" and a[2] in ("zusammen", "reparatur", "bericht"):
        print(goal(a[1], a[2]))
    elif len(a) == 4 and a[0] == "ziel" and a[2] in ("fremd", "daneben"):
        print(goal(a[1], a[2], a[3]))
    elif len(a) == 2 and a[0] == "name":
        print(NAMES[folder(a[1])])
    elif len(a) == 3 and a[0] == "referenz":
        referenz(a[1], a[2])
    elif len(a) == 4 and a[0] == "auswerten":
        sys.exit(auswerten(*a[1:]))
    elif len(a) == 6 and a[:2] == ["auswerten", "--readme"]:
        sys.exit(auswerten(*a[3:], readme=a[2]))
    else:
        print(__doc__, file=sys.stderr)
        sys.exit(2)
