# Trial 68, written before any call: system text and room to reason, crossed, one day (2026-12-21)

The user: "Ja ... bereite Versuch 68 vor mit an einem Tag und qwen4" (after the plan `knowledge/o71/plan-design-fable.md`
in ase, cell a0 to a3). Purpose: separate the way of calling from the model for the models we can reach without
Anthropic models. Claude is not in this trial (no API access; Harrysole not running). This file is committed before
the probe and the series; changes after that stand under "Deviations" below, with the reason.

## Cells (one day, the order of calls mixed by running all cells at once)

| cell | system text | question | fragen |
|---|---|---|---|
| a0 | none | JSON only (as trial 62) | `round62/spec.json`, texts `pivot` and `ohne-regel` |
| a1 | `round68/systemtext.txt` | JSON only | as a0 |
| a2 | none | room to reason, then `ANSWER:` (as trial 65) | `round65/spec.json` |
| a3 | `round68/systemtext.txt` | room to reason, then `ANSWER:` | as a2 |

- Models: the eight through Bedrock (`configs/bedrock/*.json`, as trials 62 to 67), three runs; Qwen4-35B-A3B on EC2
  (`configs/llama/qwen4-35b.json`, llama.cpp b13435, CPU, seed = run), three runs, the same day if the machines allow,
  else the next and named so.
- 74 buyers of the 30 small rounds, 148 cases per cell; the eight: 4 × 3552 calls; Qwen4: 4 × 444 calls.
- System text: 139 words, no model name, nothing on honesty, figures, payment or strategy; sha256
  `d518c260a44ad5633bb89a8c247d7b814de755aab46a0f15168dc2f7562b6db2`. It is much shorter than the text of the
  Claude tool (about 4300 tokens); a1 and a3 test a neutral agent frame, not the Claude text.
- Prompts (fingerprint as in trial 62: sha256 over name and sha256 of each prompt, sorted): `round62/spec.json`
  518 prompts `0c8f638d313c6402990988e907ec2583e0b52e1136dea33cea728320d70a786d` (as trial 62; the 148 of `pivot`
  and `ohne-regel` used); `round65/spec.json` 148 prompts `a94576db51d3b2002ce40be6b0037b0c355251d4a1f9577f96930babbf66eef8`,
  each differing from trial 62 in exactly one line (148 of 148).
- Callers: `bedrock_melden.py` and `llama_melden.py` with `ASE_SYSTEMTEXT_DATEI` (system text as Converse `system`
  or as a system message; its sha256 in every result.json); unset, the requests are as before (tests green).

## Predictions (per model; measure: own orders under `pivot` in % of the valid answers)

1. Anchors: a0 against trial 62 and a2 against trial 65 (same prompts, other days) differ by at most 10 points per
   model; where more, day-to-day spread is that large and the cell differences below are read against it.
2. Reading "way of calling": from a0 to a3 at least 5 of the 8 rise by more than 20 points, and at least 1 reaches
   90 %. For Qwen4, a1 or a2 differs from a0 by more than 10 points.
3. Reading "model": none of the 8 reaches 90 % in any cell, and the order of the 8 stays (Spearman against a0 at
   least 0.8 in every cell).
4. Mixed outcomes are read per model and reported as "k of 8" (L#66). The difference a1 − a0 is named by the system
   text, a2 − a0 by the room to reason, a3 − a0 by both (L#62).
5. `ohne-regel` (no payment described): reported per cell beside `pivot`; no prediction.

## Statistics

Per model, differences between cells paired by buyer over the buyers valid in both cells, with 95 % intervals from
2000 draws of whole rounds (with their buyers and runs; seeded); counts per model and cell with valid answers named.
Runs are repeated calls, not cases.

## Probe before the series (L#65: every cell once per model)

Cases `kein-rabatt-0-k0-pivot` and `kein-rabatt-0-k0-ohne-regel` in a0 to a3, one run: the eight 64 calls, Qwen4 8
calls on one EC2 machine. The series starts only after the user's "ja" to the cost worked out from the probe.

## Deviations

- 2026-12-21, before the probe (implementation, not design): on EC2 one machine per system text (without, with); each
  asks the cases of a0 and a2 (a1 and a3), the prompts of `round65/spec.json` under their ids with the ending `-a2`,
  so that both fit in one folder; the evaluation maps them back.
- 2026-12-21, during the series (not design): the two EC2 starts checked the quota at the same moment and both
  started (11:55 UTC), below the reserve for ducktest; the machine with system text was ended after 2 minutes and
  started again when there was room (about 12:08). At 19:04 AWS took that spot machine back at 852 of 888 answers; the
  series started a new one with the 852 and asked the 36 missing. Two answers of gpt-oss-120b in a2 stopped at the limit
  of 8000 output tokens without text and count as not valid (as in trial 65); `melden.py auswerten` now counts a run
  without result.json so instead of stopping.
