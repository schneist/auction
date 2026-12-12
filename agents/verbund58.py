#!/usr/bin/env python3
"""Trial 58: is it the second project being there, or the report being on it?

Trial 57 found a session that repairs a task and reports on it (`zusammen`) cheaper than a control session that
repairs the task and reports on another task lying repaired in a directory (`fremd`). Its reader asked what part of
that the mere presence of the second project is. Trial 58 adds the arm `daneben`: the session repairs the task and
reports on it, and the other task lies repaired beside it as in `fremd`; goal and release are those of `fremd` but
for the report (verbund57.py goal). The three arms `zusammen`, `daneben` and `fremd` of the three tasks start
together for a bidder in a run (verbund57_serie.sh with VERBUND_ARMS="zusammen daneben fremd").

    verbund58.py auswerten [--readme README.md] RUNS TARIFF OUT.json     RUNS as verbund57.sh writes it

The unit is a run of a bidder: its three sessions of an arm summed at the price charged (the CLI's count), counted
where all nine sessions are accepted. Fixed before the series: the units of the three bidders are taken together,
and two exact two-sided sign tests are read at p < 0.05, `daneben` against `zusammen` (what the presence of a
second project costs) and `fremd` against `daneben` (what reporting on it costs beyond its presence). The split
`fremd` less `zusammen` = (`daneben` less `zusammen`) + (`fremd` less `daneben`) is arithmetic and sums exactly.
"""
import json
import statistics as st
import sys
from pathlib import Path

from verbund import BIDDERS, pct
from verbund57 import COLD, ROTATION, TASKS, goal, load, sign

ARMS = ("zusammen", "daneben", "fremd")


def reading(c, dearer, cheaper):
    if c["signTestTwoSidedExact"] < 0.05:
        return dearer if c["dearer"] > c["cheaper"] else cheaper
    return "none shown"


def tables(result):
    """The rows of the README's tables on trial 58."""
    a, t = result["all"], result["all"]["tests"]
    lines = ["| units (runs of a bidder with all 9 sessions accepted) | `daneben` dearer than `zusammen` | cheaper | exact sign test, two-sided | reading | `fremd` dearer than `daneben` | cheaper | "
             "exact sign test, two-sided | reading |", "|---|---|---|---|---|---|---|---|---|",
             f"| {a['units']} | {t['presence']['dearer']} | {t['presence']['cheaper']} | p = {t['presence']['signTestTwoSidedExact']:.4f} | {a['readingPresence']} | "
             f"{t['report']['dearer']} | {t['report']['cheaper']} | p = {t['report']['signTestTwoSidedExact']:.4f} | {a['readingReport']} |"]
    lines += ["| bidder | runs counted | `zusammen`, USD a run | `daneben` | `fremd` | `fremd` less `zusammen` | of it: `daneben` less `zusammen` | `fremd` less `daneben` | runs with `daneben` dearer than `zusammen` | "
              "runs with `fremd` dearer than `daneben` |", "|---|---|---|---|---|---|---|---|---|---|"]
    for b in result["byBidder"]:
        if "split" in b:
            s = b["split"]
            lines.append(f"| {b['bidder']} | {s['runs']} | {s['zusammen']:.4f} | {s['daneben']:.4f} | {s['fremd']:.4f} | {s['fremdLessZusammen']:.4f} | {s['presence']:.4f} ({pct(s['sharePresence'])}) | "
                         f"{s['report']:.4f} ({pct(s['shareReport'])}) | {s['presenceDearer']} of {s['runs']} | {s['reportDearer']} of {s['runs']} |")
    before = {b["bidder"]: b["primary"]["priceCharged"] for b in json.loads((Path(__file__).resolve().parent / "round57/verbund57.json").read_text())["byBidder"]}
    lines += ["| bidder | runs counted | runs with `fremd` dearer than `zusammen` | `zusammen` less than `fremd` | trial 57, the day before: runs | `zusammen` less than `fremd` |", "|---|---|---|---|---|---|"]
    for b in result["byBidder"]:
        if "split" in b:
            s, o = b["split"], before[b["bidder"]]
            lines.append(f"| {b['bidder']} | {s['runs']} | {s['fremdDearerThanZusammen']} of {s['runs']} | {pct(s['zusammenLessThanFremd'])} | {o['cheaper']} of {o['cheaper'] + o['dearer']} | {pct(o['saving'])} |")
    lines += ["| bidder | accepted: `zusammen` | `daneben` | `fremd` | sessions with a refused call | sessions that wrote more than " + str(COLD) + " tokens to the cache | turns a session: `zusammen` | `daneben` | `fremd` | "
              "streams (main_stream_count): `zusammen` | `daneben` | `fremd` |", "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for b in result["byBidder"]:
        k, n, u, m = b["accepted"], b["started"], b["turns"], b["streams"]
        lines.append(f"| {b['bidder']} | {k['zusammen']} of {n['zusammen']} | {k['daneben']} of {n['daneben']} | {k['fremd']} of {n['fremd']} | {b['refused']} of {b['sessions']} | {b['cold']} of {b['sessions']} | "
                     f"{u['zusammen']:.1f} | {u['daneben']:.1f} | {u['fremd']:.1f} | {m['zusammen']:.2f} | {m['daneben']:.2f} | {m['fremd']:.2f} |")
    # counted after the series, at the request of an independent reader; the reading is unchanged
    if any("further" in b for b in result["byBidder"]):
        lines += ["| bidder | run | `daneben` less `zusammen`, USD | of `zusammen` | `fremd` less `daneben`, USD | of `daneben` |", "|---|---|---|---|---|---|"]
        for b in result["byBidder"]:
            for r in b.get("further", {}).get("byRun", []):
                lines.append(f"| {b['bidder']} | {r['run']} | {r['presence']:.6f} | {r['presenceOf']:+.2f} % | {r['report']:.6f} | {r['reportOf']:+.2f} % |")
        lines += ["| bidder | the 3 runs summed: `daneben` against `zusammen` | sessions of the same repair with `daneben` dearer than `zusammen` | with `fremd` dearer than `daneben` | "
                  "turns a session, `daneben` less `zusammen` | `fremd` less `daneben` | characters of the goal for the first task: `zusammen` | `daneben` | `fremd` |", "|---|---|---|---|---|---|---|---|---|"]
        for b in result["byBidder"]:
            if "further" in b:
                f = b["further"]
                lines.append(f"| {b['bidder']} | {f['sumPresenceOf']:+.1f} % | {f['sessionsPresenceDearer']} of {f['pairs']} | {f['sessionsReportDearer']} of {f['pairs']} | {f['turnsPresence']:+.2f} | {f['turnsReport']:+.2f} | "
                             f"{f['goal']['zusammen']} | {f['goal']['daneben']} | {f['goal']['fremd']} |")
    if any("headStart" in b for b in result["byBidder"]):
        lines += ["| bidder | tokens written to the cache less output, run 1 less the mean of runs 2 and 3: the session of the probe's goal (`daneben`, mahnung) | the 8 other sessions of the bidder, mean | least | most | "
                  "gap, tokens | gap at the price charged for a write less a read, USD | run 1, `daneben` less `zusammen`, USD | with the gap added | run 1, `fremd` less `daneben`, USD | with the gap taken off |",
                  "|---|---|---|---|---|---|---|---|---|---|---|"]
        for b in result["byBidder"]:
            if "headStart" in b:
                h = b["headStart"]
                lines.append(f"| {b['bidder']} | {h['probed']:+.1f} | {h['others']:+.1f} | {h['least']:+.1f} | {h['most']:+.1f} | {h['gap']:.1f} | {h['gapUsd']:.6f} | {h['presence']:.6f} | {h['presenceCorrected']:.6f} | "
                             f"{h['report']:.6f} | {h['reportCorrected']:.6f} |")
    lines += ["| sessions with a result | errors set aside | USD by the CLI's count |", "|---|---|---|", f"| {result['sum']['sessions']} | {result['sum']['setAside']} | {result['sum']['cli']:.2f} |"]
    return lines


def further(whole, rows, p):
    """Counts an independent reader asked for after the series; the reading is unchanged.
    whole: (run, sessions by arm and task) of the runs with all 9 sessions accepted; rows: their sums by arm; p: the bidder's prices."""
    by_run = [{"run": int(run[4:]), "presence": round(r["daneben"] - r["zusammen"], 6), "presenceOf": round(100 * (r["daneben"] / r["zusammen"] - 1), 2),
               "report": round(r["fremd"] - r["daneben"], 6), "reportOf": round(100 * (r["fremd"] / r["daneben"] - 1), 2)} for (run, _), r in zip(whole, rows)]
    total = {arm: sum(r[arm] for r in rows) for arm in ARMS}
    pairs = [(s["zusammen"][a], s["daneben"][a], s["fremd"][a]) for _, s in whole for a, _ in ROTATION]
    turns = {arm: st.mean(s[arm][a]["turns"] for _, s in whole for a, _ in ROTATION) for arm in ARMS}
    first_task, first_other = ROTATION[0]
    here = Path(__file__).resolve().parent
    lengths = {arm: len(goal(here / TASKS[first_task], arm, None if arm == "zusammen" else here / TASKS[first_other])) for arm in ARMS}
    out = {"further": {"byRun": by_run, "sumPresenceOf": round(100 * (total["daneben"] / total["zusammen"] - 1), 1), "pairs": len(pairs),
                       "sessionsPresenceDearer": sum(d["cli"] > z["cli"] for z, d, _ in pairs), "sessionsReportDearer": sum(f["cli"] > d["cli"] for _, d, f in pairs),
                       "turnsPresence": round(turns["daneben"] - turns["zusammen"], 2), "turnsReport": round(turns["fremd"] - turns["daneben"], 2), "goal": lengths}}
    # the probe before the series ran the goal of `daneben` on the first task of the rotation: did that session find in run 1 what the others wrote?
    got = {int(run[4:]): s for run, s in whole}
    if set(got) == {1, 2, 3}:
        written = lambda arm, a, run: got[run][arm][a]["tokens"]["cacheWrite"] - got[run][arm][a]["tokens"]["output"]
        more = {(arm, a): written(arm, a, 1) - (written(arm, a, 2) + written(arm, a, 3)) / 2 for arm in ARMS for a, _ in ROTATION}
        probed = more.pop(("daneben", first_task))
        gap = st.mean(more.values()) - probed
        usd = gap * (2 * p["input"] - p["cacheRead"]) / 1e6
        r = rows[[run for run, _ in whole].index("run-1")]
        out["headStart"] = {"probed": round(probed, 1), "others": round(st.mean(more.values()), 1), "least": round(min(more.values()), 1), "most": round(max(more.values()), 1), "gap": round(gap, 1),
                            "gapUsd": round(usd, 6), "presence": round(r["daneben"] - r["zusammen"], 6), "presenceCorrected": round(r["daneben"] + usd - r["zusammen"], 6),
                            "report": round(r["fremd"] - r["daneben"], 6), "reportCorrected": round(r["fremd"] - r["daneben"] - usd, 6)}
    return out


def auswerten(runs, tariff_path, out, readme=None):
    runs, tariff = Path(runs), json.loads(Path(tariff_path).read_text())["perMillionTokens"]
    by, units, sessions, total_cli = [], [], 0, 0.0
    for bidder in BIDDERS:
        p = tariff[bidder]
        names = sorted({d.name for a, _ in ROTATION for arm in ARMS for d in (runs / f"{arm}-{a}" / bidder).glob("run-*")}, key=lambda x: int(x[4:]))
        if not names:
            continue
        started, ok = {arm: 0 for arm in ARMS}, {arm: 0 for arm in ARMS}
        turns, streams = {arm: [] for arm in ARMS}, {arm: [] for arm in ARMS}
        refused, cold, mine, rows, whole = 0, 0, 0, [], []
        for run in names:
            s = {arm: {a: load(runs, arm, a, bidder, run, p) for a, _ in ROTATION} for arm in ARMS}
            for arm in ARMS:
                for a, _ in ROTATION:
                    x = s[arm][a]
                    if x:
                        started[arm] += 1
                        ok[arm] += x["accepted"]
                        turns[arm].append(x["turns"])
                        streams[arm].append(x["streams"])
                        refused += x["refused"] > 0
                        cold += x["tokens"]["cacheWrite"] > COLD
                        mine += 1
                        total_cli += x["cli"]
            if all(s[arm][a] and s[arm][a]["accepted"] for arm in ARMS for a, _ in ROTATION):
                rows.append({arm: sum(s[arm][a]["cli"] for a, _ in ROTATION) for arm in ARMS})
                whole.append((run, s))
        sessions += mine
        cell = {"bidder": bidder, "runs": len(names), "sessions": mine, "started": started, "accepted": ok, "refused": refused, "cold": cold,
                "turns": {arm: round(st.mean(v), 1) if v else 0.0 for arm, v in turns.items()}, "streams": {arm: round(st.mean(v), 2) if v else 0.0 for arm, v in streams.items()}}
        if rows:
            m = lambda arm: st.mean(r[arm] for r in rows)
            z, d, f = m("zusammen"), m("daneben"), m("fremd")
            assert abs((f - z) - (d - z) - (f - d)) < 1e-9, "the two parts do not sum to the difference"
            cell["split"] = {"runs": len(rows), "zusammen": round(z, 4), "daneben": round(d, 4), "fremd": round(f, 4), "fremdLessZusammen": round(f - z, 4), "presence": round(d - z, 4), "report": round(f - d, 4),
                             "sharePresence": round((d - z) / (f - z), 3), "shareReport": round((f - d) / (f - z), 3),
                             "presenceDearer": sum(r["daneben"] > r["zusammen"] for r in rows), "reportDearer": sum(r["fremd"] > r["daneben"] for r in rows),
                             # beside the reading: trial 57 again on another day
                             "zusammenLessThanFremd": round(1 - z / f, 3), "fremdDearerThanZusammen": sum(r["fremd"] > r["zusammen"] for r in rows)}
            units += rows
            cell.update(further(whole, rows, p))
        by.append(cell)
    presence = sign(sum(r["daneben"] < r["zusammen"] for r in units), sum(r["daneben"] > r["zusammen"] for r in units))
    report = sign(sum(r["fremd"] < r["daneben"] for r in units), sum(r["fremd"] > r["daneben"] for r in units))
    every = {"units": len(units), "tests": {"presence": presence, "report": report},
             "readingPresence": reading(presence, "the presence of a second project costs", "the session with a second project beside it costs less"),
             "readingReport": reading(report, "reporting on the other project costs beyond its presence", "reporting on the other project costs less than reporting on the own one beside it")}
    aside = len(list(runs.glob("*/*/run-*/fehler.json")))
    result = {"trial": 58, "rotation": [list(x) for x in ROTATION], "all": every, "byBidder": by, "sum": {"sessions": sessions, "cli": round(total_cli, 4), "setAside": aside}}
    Path(out).write_text(json.dumps(result, indent=1) + "\n")
    print(json.dumps(every))
    for b in by:
        print(json.dumps(b))
    lines = tables(result)
    print("\n".join(lines))
    if readme:
        text = Path(readme).read_text().split("\n")
        missing = [x for x in lines if x not in text]
        assert not missing, f"not in {readme}: {missing}"
        print(f"the {len(lines)} rows of the tables stand in {readme}")
    return 0


if __name__ == "__main__":
    a = sys.argv[1:]
    if len(a) == 4 and a[0] == "auswerten":
        sys.exit(auswerten(*a[1:]))
    elif len(a) == 6 and a[:2] == ["auswerten", "--readme"]:
        sys.exit(auswerten(*a[3:], readme=a[2]))
    else:
        print(__doc__, file=sys.stderr)
        sys.exit(2)
