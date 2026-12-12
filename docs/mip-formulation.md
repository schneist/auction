# The MIP as built by `auction/winner.py` (state 2026-12-07)

What `winner.solve` hands to HiGHS, row by row, with the thesis numbers (chapter 4.1) where a row
corresponds to one. Everything is integer (binaries are integers in 0..1); amounts in cents.

## Sets and data

| symbol | meaning |
|---|---|
| S, I | suppliers (bids), items |
| P_is, F_is | base price and maximum quantity of item i in bid s (`items`) |
| W_i | demand of item i (announcement) |
| R_s | rules of bid s; for rule r: effect (kind, items I_r, per-unit amount π_r or lump sum A_r, `above` D_r) and conditions N_r |
| G_s | exclusive groups of bid s |
| U_r = max(0, Σ_{i∈I_r} F_is − D_r) | largest volume of a per-unit rule |

## Variables (per bid s)

| variable | range | meaning |
|---|---|---|
| x_is | 0..F_is | quantity of item i from s, cost P_is |
| c_r | 0/1 | rule r fires; cost +A_r (lump-sum markup) or −A_r (lump-sum discount) |
| y_r | 0..U_r | volume of a per-unit rule, cost −π_r (discount) or +π_r (markup) |
| j_n | 0/1 | condition n holds |
| z_r | 0/1 | markup only: Σx > D_r |
| *tight only:* ζ_ik, ξ_ik | 0/1, 0..hi_k | piece k of item i's exact price is used; quantity in it |

Objective: min Σ P·x − Σ π·y_disc + Σ π·y_markup − Σ A·c_lumpdisc + Σ A·c_lumpmarkup.

## Constraints of the thesis model

| row | thesis |
|---|---|
| Σ_s x_is ≥ W_i | (1) demand |
| x_is ≤ F_is (variable bound) | (2) |
| y_r ≤ U_r·c_r | (4d) |
| y_r ≥ Σ_{i∈I_r} x_is − D_r − B_r(1 − c_r), B_r = Σ F + D_r + 1 | volume exact when fired |
| discounts: y_r ≤ Σ x − D_r·c_r | (3d) |
| markups: Σx ≥ (D_r+1)·z_r, Σx ≤ D_r + B_r·z_r, y_r ≤ U_r·z_r, y_r ≤ Σx − D_r + B_r(1−z_r) | (3m), volume max(0, Σx − D_r) |
| MinQuantity n: Σ_{i∈I_n} x ≥ T_n·j_n and Σ x ≤ T_n − 1 + B_n·j_n, B_n = Σ F − T_n + 1 | (7), (8) |
| MinSpend n (discounts only): Σ P·x ± Σ π·y (per-unit rules on those items) ≥ T_n·j_n | (6) |
| c_r ≤ j_n for every condition n of r | (5d), (5l): a discount may fire only if its conditions hold |
| markups: c_r ≥ Σ_n j_n − (|N_r| − 1) | (5m), (5k): forced when all conditions hold |
| Σ_{r∈g} c_r ≤ 1 for every exclusive group g | the Ē sets of (5) |

The thesis writes exclusions inside (5); LESS states them as groups. Big constants are always
quantities, never amounts.

## Rows beyond the thesis

From LESS and the announcement (inactive in the pilot instances):

- capacities of a bid: Σ_{i∈C} x_is ≤ max;
- requirements of the announcement: Σ a_is·x_is ≤ bound (a `product` of rates as Σ −ln(a)·x ≤ −ln(min)),
  optionally relaxed by a 0/1 miss variable at `missCost` or an integer overrun variable at `overCost`;
- scenario rows (§4.2, only in scenarios, never in the award): quantity/spend per supplier, number of winners.

**Tighter formulation** (default since 2026-12-05, `tight=False` turns it off; valid inequalities,
the set of integer solutions is unchanged):

- (a) per item i of bid s whose rules are local (every condition a MinQuantity on i alone, the
  effect on i alone or a lump sum, in no exclusive group): the exact price p(q) as affine pieces
  (lo_k, hi_k, a_k, b_k) and
  x_is = Σ_k ξ_ik, lo_k·ζ_ik ≤ ξ_ik ≤ hi_k·ζ_ik, Σ_k ζ_ik ≤ 1,
  P_is·x_is + Σ (local effects: ±π·y, ±A·c) ≥ Σ_k (a_k·ζ_ik + b_k·ξ_ik) − 0.5
  (half a cent of slack; the row is not scaled, see P6);
- (b) a markup with one MinQuantity condition "at least 1" (e.g. a supplier's overhead over all
  its items): for each of its items c_r ≥ Σ_k ζ_ik where (a) applies, else F_is·c_r ≥ x_is.
  This is the disaggregated "open facility" link.

- (c) *measurements only* (`item_bounds=True`): per item i, Σ_s (P_is·x_is + its local effects)
  ≥ f_i − 0.5, where f_i is the cheapest cover of W_i by all suppliers at their local prices for
  *at least* q units (an all-units discount can make more units cheaper), computed exactly by
  dynamic programming (min-plus convolution over the suppliers). Valid because each supplier's local
  terms are at least its local price (row (a)) and the quantities cover the demand. It lifts the LP
  bound of a 30×50 pilot round from 62.4 to 67.4 million cents (best known award 69.8 million): the
  LP otherwise mixes the pieces of several suppliers below any integer split. Not used for awards: on
  one of 72 small pilot rounds HiGHS 1.16's presolve then proved a bound 20 cents above a feasible
  award and called a worse one optimal (correct with presolve off).

## Benders decomposition (`auction/benders.py`)

For rounds whose rules are all item-local or a per-supplier charge (a lump-sum markup on "at least 1
unit" of everything the bid offers), with no capacities, requirements or scenarios:

- master: min Σ_s A_s·c_s + Σ_i η_i, c_s binary, η_i ≥ f_i(all suppliers);
- for a set S the master proposes, per item the exact cover cost f_i(S) by dynamic programming, and
  the cut η_i ≥ f_i(S) − Σ_{s∉S} d_is·c_s with d_is = min(f_i(S) − f_i(all), max_q(λ·q − p̃_is(q))),
  λ the smallest slope with F_S(w) ≥ f_i(S) − λ·(W_i − w) for all w (F_S the cover cost table of S,
  p̃ the at-least price). Valid for every set: suppliers outside S deliver q_s, S covers the rest;
  missing suppliers only raise the cost;
- the neighbours of each proposed set (one supplier more or less) are evaluated too; their values
  are upper bounds, their cuts are added where the master point violates them;
- the award for the best set is priced by `winner.solve(..., fixed_quantities=...)`; optimal when the
  master's bound reaches it. Models with all quantities fixed are solved without presolve: with it,
  HiGHS 1.16 called a price 2 % too high optimal on the tight model (P10).

Same optimum as the MIP on 72 small pilot rounds (`tests/test_benders.py`).

**In the award** (`winner.award`, the `solve` command): where `benders.applicable` allows it and no
measurements are given, Benders runs for at most `AWARD_SECONDS` (600 s; at 500 s it was far ahead of the MIP, P10). Its award is optimal
only if it is proven optimal and `benders.verify_master` confirms the bound: the final master
(every cut, gap 0) is solved again by HiGHS without presolve and, if pyscipopt is installed, by
SCIP; each must reach the award's total. The award names the confirming solvers
(`solver.verified`). Otherwise (not proven within the budget, or not confirmed) the award is
Benders' best, with status `time-limit` and `bound`: the smallest of Benders' own bound and the
dual bounds of HiGHS without presolve and SCIP on the final master, each given at most 60 s
(`benders.confirm_bound`, solvers in `solver.boundBy`), rounded down to an amount. Until P11 the
MIP took over here without a time limit; on the 20 of 40 hard 30-supplier instances where that
happened it found nothing cheaper in 20 more minutes and proved far less (5.5–10.6 % against
Benders' 0.0–2.0 %, [P11](../pilot/results/p11-2026-12-12.md)). Rounds Benders does not apply to
get the MIP with the same budget and HiGHS's bound. What the second solve does not check: the
validity of the cuts themselves, which rests on the derivation above and the tests against the MIP.
Ties among equally cheap awards: the tie rule of sealed rounds (docs/winner-determination.md), for
optimal awards only.

## Solver settings

HiGHS, one thread, seed fixed, relative and absolute gap 0, feasibility tolerance 1e-9; an award
needs status optimal and passes `check-award` in exact integers. Measurements may set a gap,
threads and a time limit (`settings`); a solution within a gap above 0 is `gap-limit`, never optimal.

Optional start (`start_quantities`): quantities for every bid, e.g. from `auction/heuristic.py`
(drop/add over suppliers, per item the cheapest split by dynamic programming); the rule indicators
for them come from a solve with those quantities fixed (without presolve), then HiGHS starts from that solution.
