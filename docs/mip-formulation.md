# The MIP as built by `auction/winner.py` (state 2026-12-06)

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

## Solver settings

HiGHS, one thread, seed fixed, relative and absolute gap 0, feasibility tolerance 1e-9; an award
needs status optimal and passes `check-award` in exact integers. Measurements may set a gap,
threads and a time limit (`settings`); a solution within a gap above 0 is `gap-limit`, never optimal.

Optional start (`start_quantities`): quantities for every bid, e.g. from `auction/heuristic.py`
(drop/add over suppliers, per item the cheapest split by dynamic programming); the rule indicators
for them come from a solve with those quantities fixed, then HiGHS starts from that solution.
