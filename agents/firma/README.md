# A company and its divisions (Article A)

The plan is `plan.json`, written by the flow `a0-freigabe` in ase after the user released it on 29 December 2026 (ase `1d62e4e`), with
`plan-auszug.md` and `skripte.md`. Nothing here has called a model yet.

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
Fassung W; on the small rounds it pays too.

**K2**, the market with the Fassung K1 chose (`k2.sh`, 94 s, 4 cores):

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

**The same for Fassung V**, computed after K1 and K2 for the question to the user which Fassung to take (`k2.py --nur V`):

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

**Checks.** In every case of K1 no buyer gains under the pivot rule and none loses under pay-as-bid, and the gain under pay-as-bid is the same
from the data of the orders alone, without the payment. In K1 and K2 no market is above its optimum, and the solver never stays below the
plan for the truth. Another way: `agents/gegenbeispiele.py` found a better statement under pay-as-bid for 56 of the 74 small buyers on its
grid; at V 0.9 it is 56 here. Counter-tests with ase `tools/gegenprobe.sh`, each red for the reason named and taken back: "two ways",
"a case against the two statements", "above the optimum", "a plan it could have taken".

**K3** is not written: as planned it has no number (ase `knowledge/o71/ANFRAGE_ARTIKEL_A_START.md`, 29 December).
