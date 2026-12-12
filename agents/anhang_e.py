#!/usr/bin/env python3
"""Appendix E of the article: what sharing a session saves, across orders (trial 31) and across the stages of an
order (trials 56, 57 and 58).

    python3 agents/anhang_e.py OUT.md

Nothing is computed anew: the script reads `round31/mehrere.json`, `round56/verbund.json` and
`round57/verbund57.json` and `round58/verbund58.json`. The tables of trials 56, 57 and 58 are the rows `verbund.py`,
`verbund57.py` and `verbund58.py` print and check against the README (`tables` of each). Checked before anything is
written: the figures the article states (EXPECT, typed from the README of the trials, a second way).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import verbund
import verbund57
import verbund58

HERE = Path(__file__).resolve().parent
# typed from the README: trial 31, cost of a complete session over as many single runs (2 and 4 orders) and the
# fixed part of a session as a share of one order by the line; trial 56, pairs and saving in per cent
EXPECT_31 = {"sonnet": (0.753, 0.655, 43), "opus": (0.767, 0.656, 48)}
EXPECT_56 = {"haiku": (29, 40.4), "sonnet": (19, 36.2), "opus": (29, 38.5)}
# trial 57: runs counted, runs with the session on one order cheaper than the control session, saving in per cent
EXPECT_57 = {"haiku": (10, 10, 13.9), "sonnet": (10, 10, 17.6), "opus": (10, 10, 18.4)}
# trial 58: units, units with `daneben` dearer than `zusammen` and cheaper, units with `fremd` dearer than `daneben`; by bidder the two parts in USD a run
EXPECT_58 = (9, 5, 4, 9)
EXPECT_58_PARTS = {"haiku": (0.0009, 0.0025), "sonnet": (-0.0038, 0.0433), "opus": (-0.0203, 0.0990)}


def scale():
    data = json.loads((HERE / "round31/mehrere.json").read_text())
    rows = ["| model | complete sessions of 2 orders, of 4 | cost of a session of 2 orders over two single runs | of 4 orders over four | fixed part a session, USD | "
            "each order, USD | one order by the line, USD | a single run measured before, USD | fixed part of one order by the line |", "|---|---|---|---|---|---|---|---|---|"]
    sessions = sum(c["sessions"] for c in data["cells"])
    orders = sum(c["sessions"] * c["orders"] for c in data["cells"])
    for line in data["lines"]:
        c, n = line["cost"], line["completeSessions"]
        share = round(100 * c["fixed"] / c["oneOrder"])
        assert (c["completeOverBase"]["2"], c["completeOverBase"]["4"], share) == EXPECT_31[line["bidder"]], ("trial 31 as the README states it", line["bidder"])
        rows.append(f"| {line['bidder']} | {n['2']}, {n['4']} | {c['completeOverBase']['2']:.3f} | {c['completeOverBase']['4']:.3f} | {c['fixed']:.4f} | {c['each']:.4f} | "
                    f"{c['oneOrder']:.4f} | {c['trial20']:.4f} | {share} % |")
    return sessions, orders, rows


def scope():
    data = json.loads((HERE / "round56/verbund.json").read_text())
    for b in data["byBidder"]:
        assert (b["pairs"], round(100 * b["saving"], 1)) == EXPECT_56[b["bidder"]] and b["zusammenCheaper"] == b["pairs"] and b["reading"] == "economy of scope", \
            ("trial 56 as the README states it", b["bidder"])
    rows, tabs = verbund.tables(data), []
    for i, line in enumerate(rows):
        if i + 1 < len(rows) and rows[i + 1].startswith("|---"):
            tabs.append([])
        tabs[-1].append(line)
    assert len(tabs) == 9, len(tabs)
    return data, tabs


def control():
    data = json.loads((HERE / "round57/verbund57.json").read_text())
    for b in data["byBidder"]:
        c = b["primary"]["priceCharged"]
        assert (b["primary"]["runs"], c["cheaper"], round(100 * c["saving"], 1)) == EXPECT_57[b["bidder"]], ("trial 57 as the README states it", b["bidder"])
    rows, tabs = verbund57.tables(data), []
    for i, line in enumerate(rows):
        if i + 1 < len(rows) and rows[i + 1].startswith("|---"):
            tabs.append([])
        tabs[-1].append(line)
    assert len(tabs) == 14, len(tabs)
    return data, tabs


def beside():
    data = json.loads((HERE / "round58/verbund58.json").read_text())
    a = data["all"]["tests"]
    assert (data["all"]["units"], a["presence"]["dearer"], a["presence"]["cheaper"], a["report"]["dearer"]) == EXPECT_58, "trial 58 as the README states it"
    for b in data["byBidder"]:
        assert (b["split"]["presence"], b["split"]["report"]) == EXPECT_58_PARTS[b["bidder"]], ("trial 58 as the README states it", b["bidder"])
    rows, tabs = verbund58.tables(data), []
    for i, line in enumerate(rows):
        if i + 1 < len(rows) and rows[i + 1].startswith("|---"):
            tabs.append([])
        tabs[-1].append(line)
    assert len(tabs) == 8, len(tabs)
    return data, tabs


def main(argv):
    if len(argv) != 1:
        print(__doc__, file=sys.stderr)
        return 2
    sessions, orders, scale_rows = scale()
    data, tabs = scope()
    data57, t57 = control()
    data58, t58 = beside()
    pairs = sum(b["pairs"] for b in data["byBidder"])
    started = sum(b["started"]["zusammen"] for b in data["byBidder"])
    L = ["## Appendix E: what sharing a session saves (trials 31, 56, 57 and 58)", "",
         "Both measurements use the models' own agent loop (the provider's command-line tool with the tools to read, edit and write files and to run the tests of the task) on three "
         "small tasks: a failing test in a small code base is repaired, and a report on the repair is written; a check accepts the result or not. Cost is counted by the tariff "
         "(list prices, a write to the cache at the price of the 5-minute cache), as fixed before the series, and where it says so at the price charged (the tool's own count; "
         "every session wrote to the cache for one hour, at twice the input price). \"zusammen\" and \"getrennt\" in the tables are the names of the two arms of trial 56 "
         "(together, apart); trial 57 adds \"fremd\" (a control session whose report is on another task) and \"bericht\" (a report alone), trial 58 \"daneben\" (beside: the session of \"zusammen\" with the second project of \"fremd\" lying in its directory).", "",
         "### E.1 Across orders: several orders in one session (trial 31)", "",
         f"A session does 2 or 4 orders one after another, each a copy of one of the three tasks; sonnet and opus, {sessions} sessions with {orders} orders. The base of a session is "
         "the sum of the mean single runs of its orders, measured before with the same tasks, tools and models (90 single runs). A line through the complete sessions of 2 and of 4 "
         "orders (session = fixed part + orders × part per order) gives the fixed part.", "",
         "**Table E.1.** Sessions of several orders against single runs.", ""] + scale_rows + ["",
         "Not separated: the shared start of a session and the model learning the pattern of the tasks (the three tasks have the same goal text). The single runs were measured on "
         "another day.", "",
         "### E.2 Across the stages of an order: repair and report in one session or in two (trial 56)", "",
         f"Arm \"zusammen\": one session repairs and reports. Arm \"getrennt\": a session with the repair as its goal, then a fresh session with the report as its goal in the work "
         f"directory the first left; nothing else passes between them. The three tasks with haiku, sonnet and opus, 10 runs; the two arms of a pair (a task, a model, a run) start at "
         f"the same moment: {data['sum']['sessions']} sessions, {started} pairs started. Fixed before the series: for a model the two stages cost less together than apart (the README "
         f"of the trial calls this an economy of scope) if the session with both stages costs less than the two in the pairs where both arms are accepted, by the exact sign test "
         f"(two-sided, p < 0.05); its size is 1 less the ratio of the mean costs.", "",
         f"**Table E.2.** The {pairs} pairs where both arms are accepted, by model.", ""] + tabs[0] + ["",
         "**Table E.3.** By task and model.", ""] + tabs[1] + ["",
         "**Table E.4.** The stages alone and together. The last two columns are arithmetic across the arms, not a measurement inside a session.", ""] + tabs[2] + ["",
         "**Table E.5.** The difference by kind of token. A split, not a cause.", ""] + tabs[3] + ["",
         "**Table E.6.** Acceptance and duration. The report sessions that were not accepted are an artifact of our harness (Table E.8), not a finding about reports; all sessions "
         "of a run ran side by side.", ""] + tabs[4] + ["",
         "**Table E.7.** Counted after the series, at the request of an independent reader: the pairs at the price charged, and the run as the unit (the pairs of a run summed; pairs "
         "of one run share the same minutes and the provider's cache).", ""] + tabs[5] + ["",
         "**Table E.8.** Calls the harness refused. Only the exact call of the tests was released; a call with a path, through the shell or with a second command after it was refused. "
         "The goal of the report session does not name the call. In every report session that was not accepted a call of the tests was refused.", ""] + tabs[6] + ["",
         "**Table E.9.** Run 1 against runs 2 to 10, and where the sessions wrote to the cache.", ""] + tabs[7] + ["",
         "**Table E.10.** The fixed part of a session from Table E.1 beside the difference of Table E.5 (two days apart).", ""] + tabs[8] + ["",
         "What trial 56 does not show. Whether the report gains from the repair that went before it in the same session: the fixed part of a session, which any two orders in a session "
         "share, is the larger part of the difference (Table E.10), and a control with the repair of one task and a report on another in one session was not run. How much of the saving "
         "is the harness: a refused call costs a turn, the arm with two sessions meets it twice, and there is no pair without a refused call. The size without a warm cache: all but 4 "
         "sessions read their opening part from a cache they had not written (counted by hand from the raw results), and in run 1, where the 4 are, the saving is smaller (Table E.9). Three small tasks "
         "of one kind, one harness, the same model in both sessions, one day.", "",
         "### E.3 The order or only the session: a control session (trial 57)", "",
         f"Four arms for a task A and the task B after it in the rotation mahnung, lager, folge, so that a run holds repairs of the same three tasks and reports on the same three tasks in the arms \"zusammen\" and \"fremd\". "
         f"\"zusammen\": one session repairs A and reports on A. \"getrennt\": a session repairs A, then a fresh session reports on A in the directory the first left. \"fremd\", the "
         f"control: one session repairs A and reports on B, which lies in a directory of A's work directory, repaired by a reference repair (the one changed line in each failing "
         f"file); the goal says that its build is green and that nothing in it is to be changed. \"bericht\": a fresh session reports on A as the reference repair leaves it. "
         f"Haiku, sonnet and opus, 10 runs, the 12 arms of a model in a run started at the same moment: {data57['sum']['sessions']} sessions, {data57['sum']['setAside']} errors. "
         f"The release of the harness is as in trial 56, but every goal ends with a sentence that names it; no call was refused. Fixed before the series: the unit is a run of a "
         f"model, its three sessions \"zusammen\" against its three sessions \"fremd\", summed at the price charged and counted where all six are accepted; the stages of one order "
         f"share more than a session if \"zusammen\" costs less in the runs by the exact sign test (two-sided, p < 0.05). Measured is a report on the project the session has "
         f"just repaired against a report on another project; a report of another order on the same project would have the same advantage.", "",
         "**Table E.11.** The reading: the session on one order against the control session, by run.", ""] + t57[0] + ["",
         "**Table E.12.** Session by session with the same repair. The report of the control session is on another task, of another size; the run, which holds every report once in "
         "each arm, is the unit of Table E.11.", ""] + t57[7] + ["",
         "**Table E.13.** Trial 56 again with a harness that refused no call: one session against a repair session and a report session.", ""] + t57[1] + ["",
         "**Table E.14.** The control session against its two parts alone (the repair session of the task and the report alone on the other task).", ""] + t57[2] + ["",
         "**Table E.15.** The saving of one session over two, split: what the control session saves over its parts as well, the control session less the session on one order, "
         "and the report after its own repair less the report alone. Arithmetic over the runs; the three parts sum to the saving.", ""] + t57[3] + ["",
         "**Table E.16.** The control session less the session on one order, by kind of token. A split, not a cause.", ""] + t57[4] + ["",
         "**Table E.17.** Turns a session.", ""] + t57[9] + ["",
         "**Table E.18.** Acceptance, refused calls and writes to the cache.", ""] + t57[5] + ["",
         "**Table E.19.** Sessions that wrote their opening part to the cache themselves. The sessions of a run that start together do so when the cache is cold (haiku in runs 1 "
         "and 2, which ran three hours apart); the report session after a repair starts later and reads it, which moves the third part of Table E.15 for haiku.", ""] + t57[8] + ["",
         "**Table E.20.** Duration, and run 1 against the later runs.", ""] + t57[6] + ["",
         "Counted after the series, at the request of an independent reader (Tables E.21 to E.24); the series, the arms and the reading are unchanged.", "",
         "**Table E.21.** What a report adds to a repair session (\"zusammen\" or \"fremd\" less the repair session of \"getrennt\"), beside a report session alone.", ""] + t57[10] + ["",
         "**Table E.22.** The saving against two sessions that share nothing (the repair session and the report alone), split in two parts that sum to it: what the control "
         "session saves as well, and the control session less the session on one order. The share of the second part is given for the runs with the least and the most.", ""] + t57[11] + ["",
         "**Table E.23.** The runs in which sessions wrote their opening part themselves against the others. The threshold of 20000 tokens was chosen after the series.", ""] + t57[12] + ["",
         "**Table E.24.** By repair: the turns and streams the control session takes more, beside the number of files its second project has under src/ and test/ and one call of "
         "its tests. The streams are a field of the tool's result that we read as requests to the model.", ""] + t57[13] + ["",
         "What trial 57 does not show. Whether the advantage belongs to the order or to the project: a report of another order on the project just repaired was not run. The size "
         "elsewhere: the report asks for exactly the files the repair reads, the files are a few lines long, and each task is paired with one other task only, so the 10 runs repeat "
         "3 pairs of tasks. The size with a cold cache: the percentages are percentages with a warm cache (Table E.23), and for sonnet and opus the cache was warm from sessions "
         "outside the series. Whether the two arms write the same reports: the reports were checked by keyword and number of lines and were not kept. The second project lies in a directory of the first, and what the directory itself costs (longer paths, a larger listing, two more sentences "
         "in the goal) counts against the control session; trial 58 (E.4) measures it. The other project is of the same kind, not another kind of work. Three "
         "small tasks, one harness, the same model in every session, one day.", "",
         "### E.4 The second project being there, or the report being on it (trial 58)", "",
         "The control session of trial 57 differs from the session on one order in two things: a second project lies in its directory, and its report is on that project. A third "
         "arm parts them. \"daneben\": one session repairs A and reports on A, while B lies repaired in a directory of A's work directory exactly as in \"fremd\"; its goal is "
         "the goal of \"zusammen\" with the sentence of \"fremd\" on the second project, and the test calls of both projects are released. So \"daneben\" and \"fremd\" "
         "differ in the project the report is on, \"daneben\" and \"zusammen\" in the second project being there (the directory, one sentence, one more released call). "
         f"Haiku, sonnet and opus, 3 runs, the 9 sessions of a model in a run started at the same moment: {data58['sum']['sessions']} sessions, {data58['sum']['setAside']} errors, "
         "on the day after trial 57. Fixed before the series: the unit is a run of a model, its three sessions of an arm summed at the price charged and counted where all nine "
         "are accepted; the units of the three models are read together by two exact sign tests (two-sided, p < 0.05, which 9 units reach only at 8 or 9 of 9).", "",
         "**Table E.25.** The reading: the 9 runs of the three models together.", ""] + t58[0] + ["",
         "**Table E.26.** By model: the control session less the session on one order, split into what the second project being there adds and what the report being on it adds. "
         "Arithmetic over 3 runs; the two parts sum to the difference, and a part can be negative or more than the whole.", ""] + t58[1] + ["",
         "**Table E.27.** Beside the reading: the session on one order against the control session in these runs and in trial 57.", ""] + t58[2] + ["",
         "**Table E.28.** Acceptance, refused calls, writes to the cache, turns and streams a session.", ""] + t58[3] + ["",
         "**Table E.29.** Sessions and cost.", ""] + t58[7] + ["",
         "Counted after the series, at the request of an independent reader (Tables E.30 to E.32); the series, the arms and the reading are unchanged.", "",
         "**Table E.30.** The 9 runs one by one.", ""] + t58[4] + ["",
         "**Table E.31.** By model: the three runs summed, single sessions with the same repair, turns (not calls of the model; those are the streams of Table E.28), and the "
         "length of the goals.", ""] + t58[5] + ["",
         "**Table E.32.** A head start from the probe. A probe of one session a model ran the goal of \"daneben\" on mahnung and ended 18 s before the series began. In run 1 every session wrote "
         "more to the cache than the same session in runs 2 and 3, except the three with the probe's goal; we conjecture that they found the block with their goal in the cache. "
         "The last four columns add the gap back: no sign turns.", ""] + t58[6] + ["",
         "What trial 58 does not show. That the second project being there costs nothing: with 9 units a cost would have shown only if it pointed one way in 8, and a small one, "
         "or one for a single model, is not excluded. For haiku the session with the second project beside it is the dearer one in 3 of 3 runs, for sonnet and opus in 1 of 3 "
         "(Tables E.26, E.30 and E.31); 3 runs a model cannot test that, and it stands as a count, not as a finding. The shares of Table E.26: the part of the report has its "
         "sign in every run, the part of the second project being there has no steady sign. \"Being there\" is the directory, one sentence in the goal and one more released "
         "call together, for a project the goal calls green and not to be changed; by their closing words 22 of the 27 sessions did not run its tests, 2 ran them (haiku) and "
         "3 do not say (read by hand). What \"the report is on the other project\" holds: files the session has not read for the repair and a second call of tests; the trial "
         "does not part another project from files not read yet. Every session found its opening part in the cache, and in run 1 one session a model found more (Table E.32). "
         "Otherwise the limits of trial 57 hold.", ""]
    Path(argv[0]).write_text("\n".join(L), newline="\n")
    print("\n".join(L))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
