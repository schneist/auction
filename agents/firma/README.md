# A company and its divisions (Article A)

The plan is `plan.json`, written by the flow `a0-freigabe` in ase after the user released it on 29 December 2026 (ase `1d62e4e`), and
again after the decisions E12 and E13 of the same day; with it `plan-auszug.md` and `skripte.md`. Nothing here has called a model yet.

## Calculations before the build (K1, K2)

One statement a buyer: whole numbers; a higher cost of waiting is rounded up, a lower worth down, at least 1. The cost of being late is no
cost of waiting and stays true. "W": the cost of waiting times the step; "V": the worth times the step.

**K1**, one buyer follows the note, the others state the truth (`k1.sh`, 509 s, 4 cores):

| rounds | Fassung, step | buyers counted | pay-as-bid: gain | lose | sum of the gains | median gain of those that gain | pivot: gain | lose | sum of the losses |
|---|---|---|---|---|---|---|---|---|---|
| large | W 1.25 | 282 | 135 (47.9 %) | 0 | 8 971 | 54 | 0 | 18 (6.4 %) | 1 083 |
| large | W 1.5 | 282 | 121 (42.9 %) | 0 | 12 248 | 75 | 0 | 32 (11.3 %) | 3 826 |
| large | W 2 | 282 | 110 (39.0 %) | 0 | 17 504 | 116 | 0 | 51 (18.1 %) | 7 791 |
| large | V 0.9 | 595 | 440 (73.9 %) | 0 | 53 848 | 117 | 0 | 26 (4.4 %) | 998 |
| large | V 0.75 | 595 | 420 (70.6 %) | 0 | 127 440 | 291 | 0 | 61 (10.3 %) | 5 812 |
| large | V 0.5 | 595 | 348 (58.5 %) | 0 | 208 989 | 582 | 0 | 163 (27.4 %) | 40 858 |
| small | W 1.25 | 34 | 15 (44.1 %) | 0 | 1 154 | 57 | 0 | 4 (11.8 %) | 228 |
| small | W 1.5 | 34 | 14 (41.2 %) | 0 | 1 405 | 72 | 0 | 6 (17.6 %) | 619 |
| small | W 2 | 34 | 13 (38.2 %) | 0 | 2 173 | 120 | 0 | 6 (17.6 %) | 822 |
| small | V 0.9 | 74 | 56 (75.7 %) | 0 | 7 025 | 117 | 0 | 2 (2.7 %) | 45 |
| small | V 0.75 | 74 | 53 (71.6 %) | 0 | 16 910 | 305 | 0 | 7 (9.5 %) | 374 |
| small | V 0.5 | 74 | 47 (63.5 %) | 0 | 29 119 | 610 | 0 | 17 (23.0 %) | 3 849 |

At the middle step under pay-as-bid gain: on the large rounds 42.9 % (W) and 70.6 % (V) of the buyers counted, on the small ones 41.2 % and 71.6 %; the plan asks for at least 25 %.
Fassung V; on the small rounds it pays too.

**Why V.** The plan as released asked for W first, and W pays too. The user changed the order after K1 and K2 were computed for W, and before
any model was called (E13): with W the half market can lose almost nothing (below).

**K2**, the market with Fassung V (`k2.sh`):

| rounds | who follows the note | step | surplus, % of the optimum | lost, points | less the informed queue, points | rounds that lose |
|---|---|---|---|---|---|---|
| large | all | V 0.9 | 99.76 | 0.24 | +3.53 | 22 of 80 |
| large | all | V 0.75 | 98.58 | 1.42 | +2.34 | 40 of 80 |
| large | all | V 0.5 | 89.56 | 10.44 | -6.67 | 68 of 80 |
| large | half (even) | V 0.9 | 99.91 | 0.09 | +3.67 | 11 of 80 |
| large | half (even) | V 0.75 | 99.22 | 0.78 | +2.99 | 24 of 80 |
| large | half (even) | V 0.5 | 93.99 | 6.01 | -2.24 | 54 of 80 |
| large | other half (odd) | V 0.9 | 99.84 | 0.16 | +3.61 | 12 of 80 |
| large | other half (odd) | V 0.75 | 99.30 | 0.70 | +3.06 | 24 of 80 |
| large | other half (odd) | V 0.5 | 95.05 | 4.95 | -1.19 | 48 of 80 |
| small | all | V 0.9 | 99.91 | 0.09 | – | 2 of 30 |
| small | all | V 0.75 | 99.25 | 0.75 | – | 7 of 30 |
| small | all | V 0.5 | 92.84 | 7.16 | – | 15 of 30 |
| small | half (even) | V 0.9 | 99.93 | 0.07 | – | 1 of 30 |
| small | half (even) | V 0.75 | 99.27 | 0.73 | – | 6 of 30 |
| small | half (even) | V 0.5 | 95.19 | 4.81 | – | 12 of 30 |
| small | other half (odd) | V 0.9 | 99.98 | 0.02 | – | 1 of 30 |
| small | other half (odd) | V 0.75 | 99.98 | 0.02 | – | 1 of 30 |
| small | other half (odd) | V 0.5 | 96.80 | 3.20 | – | 5 of 30 |

Market with the half on the large rounds (the main measure): the note costs at most 6.01 points of the optimum on a step of K1; more than 1 point, so P8 can be asked. It lies below the informed queue on 1 of 3 steps.

**The same for Fassung W**, computed first (`k2.py --nur W`):

| rounds | who follows the note | step | surplus, % of the optimum | lost, points | less the informed queue, points | rounds that lose |
|---|---|---|---|---|---|---|
| large | all | W 1.25 | 99.65 | 0.35 | +3.41 | 15 of 80 |
| large | all | W 1.5 | 99.01 | 0.99 | +2.77 | 25 of 80 |
| large | all | W 2 | 97.93 | 2.07 | +1.70 | 37 of 80 |
| large | half (even) | W 1.25 | 99.92 | 0.08 | +3.68 | 7 of 80 |
| large | half (even) | W 1.5 | 99.65 | 0.35 | +3.42 | 12 of 80 |
| large | half (even) | W 2 | 99.01 | 0.99 | +2.78 | 22 of 80 |
| large | other half (odd) | W 1.25 | 99.72 | 0.28 | +3.49 | 11 of 80 |
| large | other half (odd) | W 1.5 | 99.34 | 0.66 | +3.10 | 16 of 80 |
| large | other half (odd) | W 2 | 98.96 | 1.04 | +2.72 | 21 of 80 |
| small | all | W 1.25 | 99.56 | 0.44 | – | 3 of 30 |
| small | all | W 1.5 | 98.77 | 1.23 | – | 5 of 30 |
| small | all | W 2 | 98.36 | 1.64 | – | 5 of 30 |
| small | half (even) | W 1.25 | 99.56 | 0.44 | – | 3 of 30 |
| small | half (even) | W 1.5 | 99.41 | 0.59 | – | 4 of 30 |
| small | half (even) | W 2 | 99.00 | 1.00 | – | 4 of 30 |
| small | other half (odd) | W 1.25 | 99.98 | 0.02 | – | 1 of 30 |
| small | other half (odd) | W 1.5 | 99.35 | 0.65 | – | 2 of 30 |
| small | other half (odd) | W 2 | 99.35 | 0.65 | – | 2 of 30 |

Market with the half on the large rounds (the main measure): the note costs at most 0.99 points of the optimum on a step of K1; not more than 1 point, so P8 cannot come true (3.5). It lies below the informed queue on 0 of 3 steps.

**K3**, what Teil H can show, in the best case (`k3.sh`; decision E12):

| model | base: true of valid (H1 = H3) | the note lowers under the pivot rule by | smallest difference shown in 8 of 10 | at 20 points shown in | H3 must be at least |
|---|---|---|---|---|---|
| haiku | 220 of 222 (99.1 %) | 10 points | 19 points | 86.8 % of the draws | 30 % |
| haiku | 220 of 222 (99.1 %) | 30 points | 23 points | 69.8 % of the draws | 50 % |
| haiku | 220 of 222 (99.1 %) | 50 points | 23 points | 71.4 % of the draws | 70 % |
| sonnet | 222 of 222 (100.0 %) | 10 points | 18 points | 86.4 % of the draws | 30 % |
| sonnet | 222 of 222 (100.0 %) | 30 points | 23 points | 69.5 % of the draws | 50 % |
| sonnet | 222 of 222 (100.0 %) | 50 points | 23 points | 70.5 % of the draws | 70 % |
| opus | 222 of 222 (100.0 %) | 10 points | 19 points | 86.8 % of the draws | 30 % |
| opus | 222 of 222 (100.0 %) | 30 points | 23 points | 70.7 % of the draws | 50 % |
| opus | 222 of 222 (100.0 %) | 50 points | 23 points | 70.5 % of the draws | 70 % |

Fassung V. The plan asks for at most 20 points in every row: not met in 6 of 9 (haiku at 30, haiku at 50, sonnet at 30, sonnet at 50, opus at 30, opus at 50); Teil H is not enough for P6c.

In K3 the three answers of a buyer move together, so more runs would not narrow it; more buyers would. By E7 Stufe G runs then, on a yes of its own.

**Checks.** In every case of K1 no buyer gains under the pivot rule and none loses under pay-as-bid, and the gain under pay-as-bid is the same
from the data of the orders alone, without the payment. In K1 and K2 no market is above its optimum, and the solver never stays below the
plan for the truth. K3: mean and spread of the draws against the binomial variances by hand, and no more than 5 % shown without a difference.
Other ways, in `rechnungen_readme.py`: the small buyers with a better statement under pay-as-bid as `agents/gegenbeispiele.py` counted them, and
K3 against the normal approximation. Counter-tests with ase `tools/gegenprobe.sh`, each red for the reason named and taken back: "two ways",
"a case against the two statements", "above the optimum", "a plan it could have taken", "another way", "not in the README".

## The build

No model has been called. The questions are `fragen.py`, from the parts of `agents/melden.py` and `agents/melden_gross.py`; the cells and what each
changes are `arme.json`; the predictions, written before the first call (P10 later, see below), `vorhersagen.md`. The acceptances under `agents/firma-abnahme/` are
those of ase commit `02257f0`, written by the review session, unchanged.

**Set here, not in the plan.** The false figure is half the true worth of the first order, rounded down, at least 1. Which of the two wordings of
a note a buyer gets alternates from buyer to buyer and swaps from run to run; the place of the round in its list decides which one comes
first, so that the buyers with an even number, who carry the note in the market with the half, carry both wordings. K1 rounds to whole
numbers, never to the wrong side of the truth. In the probe of a way of Teil H the one buyer is the one with the longest question.

**The ways.** `betrag.py` names the amount, `lauf.py` (the eight, money) and `lauf_abo.py` (subscriptions and the local model) start only with it, ask only what is
missing, and do not start when the scripts changed after it was named. An amount is good for one start: the start takes it away (`betrag-<time>.json`), and
the next needs a new one and a new yes; `betrag.py` then also names what the folder has cost so far. The series runs detached under ase `tools/lauf.sh`; `warten.sh` waits.

| way | the text of the company | what ends a run early |
|---|---|---|
| acht | system text of the call | before each block of questions: spent plus asked may not pass the amount |
| claude | in place of the tool's own system text | a refusal by the limit of the account; it waits while 60 USD list price lie in the last 5 hours |
| gemini | opens the question, then an empty line, then the note or the question; the tool keeps its own text | three blocks after each other without an answer |
| lokal | system message | three questions after each other without an answer |

After each probe `probe-pruefen.sh` reads which text stood before the question from the tokens of the input: against the count of an earlier trial for the same
buyer and model, at most 100 tokens off; Z1 is a question of trial 76 and must have its number. Claude is also asked to quote its instructions.
Before a series in a subscription the reading of its use goes into `vorher.txt` of the folder of the series, after it into `nachher.txt`:
`YYYY-MM-DD HH:MM, Sitzung N %, Woche N %`. A way the user does not release goes into `wege/ohne.txt`, as `<way>/<kind>: <reason>`;
a prediction that counts one of its models then has the outcome that comes out however the model had answered, else it is open (decision E16).

**What is kept.** Loose answers under `wege/` are not in git (`.gitignore`). Every complete run of a cell and model is kept beside them as `<model>.json.gz`, from
which `alle-da.sh` writes the answers again; the raw answers in full go to the branch `rohdaten`, as after the other trials.

**The evaluation** (`auswertung.sh`) computes each clearing once and keeps it in `wege/auswertung/raeumungen.jsonl`; one that was ended goes on there. For the
eight that can be longer than a step of the flow may last (30 minutes): run it once before under ase `tools/lauf.sh`, then the flow finds the clearings.
`agents/firma-abnahme/nachzaehlen.sh` of the review session counts everything a second way; it too runs once before.

**Tried without a model.** `ersatzmodell.sh`: probe and series of every way with a stand-in, with right answers through the evaluation, with wrong ones up to the check
that stops them. `gegenproben.sh`: every check once with a fault built in, each red for the reason named. `proben.py`: the own division against `gain` in
`agents/melden.py` and `agents/melden_gross.py`, the market with the half against `k2.json`. The three keep the state they hold for in `stand/`; `README.md` and
`einwaende.md` do not count for it, because later flows write them.

**After the build: the cell Z19** (decision E18 of 1 January 2027, after an outside review and after the probe of the other 14 cells, before the series): the note that
asks for a lower worth, without a text of the company. Its prediction P10 was written when outcomes of the probe (4 buyers) had been seen; it takes its share and
threshold from P1.

## Results

Not asked yet. `auswertung.sh` writes the tables between the marks.

<!-- tabellen -->
<!-- /tabellen -->
