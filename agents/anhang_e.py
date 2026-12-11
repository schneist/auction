#!/usr/bin/env python3
"""Appendix E of the article: what sharing a session saves, across orders (trial 31) and across the stages of an
order (trial 56).

    python3 agents/anhang_e.py OUT.md

Nothing is computed anew: the script reads `round31/mehrere.json` and `round56/verbund.json`. The tables of trial
56 are the rows `verbund.py` prints and checks against the README (`verbund.tables`). Checked before anything is
written: the figures the article states (EXPECT, typed from the README of the trials, a second way).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import verbund

HERE = Path(__file__).resolve().parent
# typed from the README: trial 31, cost of a complete session over as many single runs (2 and 4 orders) and the
# fixed part of a session as a share of one order by the line; trial 56, pairs and saving in per cent
EXPECT_31 = {"sonnet": (0.753, 0.655, 43), "opus": (0.767, 0.656, 48)}
EXPECT_56 = {"haiku": (29, 40.4), "sonnet": (19, 36.2), "opus": (29, 38.5)}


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


def main(argv):
    if len(argv) != 1:
        print(__doc__, file=sys.stderr)
        return 2
    sessions, orders, scale_rows = scale()
    data, tabs = scope()
    pairs = sum(b["pairs"] for b in data["byBidder"])
    started = sum(b["started"]["zusammen"] for b in data["byBidder"])
    L = ["## Appendix E: what sharing a session saves (trials 31 and 56)", "",
         "Both measurements use the models' own agent loop (the provider's command-line tool with the tools to read, edit and write files and to run the tests of the task) on three "
         "small tasks: a failing test in a small code base is repaired, and a report on the repair is written; a check accepts the result or not. Cost is counted by the tariff "
         "(list prices, a write to the cache at the price of the 5-minute cache), as fixed before the series, and where it says so at the price charged (the tool's own count; "
         "every session wrote to the cache for one hour, at twice the input price). \"zusammen\" and \"getrennt\" in the tables are the names of the two arms of trial 56 "
         "(together, apart).", "",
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
         "of one kind, one harness, the same model in both sessions, one day.", ""]
    Path(argv[0]).write_text("\n".join(L), newline="\n")
    print("\n".join(L))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
