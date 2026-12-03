# Winner determination

Runs at the auctioneer, as the ase flow [ase/round.flow.json](../ase/round.flow.json).
The flow has **no agent step**: no language model sees any bid. ase checks the flow,
shows it, and runs exactly the approved version (`--approve <hash> --no-ask`).

```
auctions/<auction>/auction.json              the announcement
auctions/<auction>/bids/<bidder>/bid.json    as submitted by the bidder
auctions/<auction>/bids/<bidder>/confirm.txt the bidder's confirmation (hash)
auctions/<auction>/round/round.json          written by close
auctions/<auction>/round/award.json          written by solve
auctions/<auction>/round/report.md           written by report
```

| step | command | |
|---|---|---|
| close | `close AUCTION BIDS OUT` | takes every `bids/<bidder>/` whose bid is valid, whose `bidder` equals the folder name and whose `confirm.txt` matches the bid's hash; lists the others as rejected with the reason |
| solve | `solve AUCTION ROUND OUT` | mixed-integer program on HiGHS, then the independent check; an award that fails the check is not written |
| check | `check-award AUCTION ROUND AWARD` | again, as a separate fixed step |
| report | `report AUCTION ROUND AWARD [OUT]` | the result in plain language |

## Model

Supplier and quantity selection (SQS), thesis chapter 4, §4.1: the buyer meets the demand of
every item at minimum total payment, given every supplier's LESS price function. Integer
variables throughout:

- x_i,s quantity of item i from supplier s, 0 ≤ x ≤ `max` (constraint 2); Σ_s x_i,s ≥ W_i (1);
- y_r volume of each per-unit rule, exactly max(0, Σx − `above`) when the rule fires (3d, 3m, 4d);
- c_r whether rule r fires; j_n whether condition n holds (5, 6, 7, 8);
- discounts: c_r ≤ j_n for each condition (optional for the buyer);
  markups: c_r = AND of its conditions (forced);
- exclusive groups: Σ c_r ≤ 1;
- objective: Σ P·x − Σ discounts + Σ markups − lump-sum discounts + lump-sum markups.

- requirements of the announcement (`requirements`, [bid-language.md](bid-language.md)): a `sum`
  is the row Σ a_i,s · x_i,s ≤ max; a `product` of rates becomes Σ −ln(a_i,s) · x_i,s ≤ −ln(min).
  The solver sees logarithms in floating point; `check-award` multiplies the rates as fractions and
  rejects an award that misses a requirement (`RequirementNotMet`), so it is never written.
  A requirement with `missCost` gets a 0/1 variable with that cost that lifts its row (the
  constant is the largest value the row can take, in units of the attribute, never an amount);
  the award lists what it misses under `missed`, recomputed exactly, and `check-award` compares.
- capacities of a bid: Σ x over its items ≤ `max`; `check-award` rejects `CapacityExceeded`.
  `winner.solve(..., side=…)` still takes further rows from code; nothing in the language needs it.

Big-M constants are always quantities (at most the sum of maximum quantities), never amounts,
so the floating-point solver is not asked to compare cents against millions. Payment is
pay-as-bid: every winner receives p_s(x_s) of its own bid. If the bids cannot cover the
demand, the round is `infeasible` and nobody wins.

The thesis' side constraints for scenario analysis (§4.2, 9–13) and its price feedback
(§4.2.1) are not part of this yet.

## Trust

- The award names the hash of `round.json`, and every winner the hash of its bid.
- `check-award` does not use the solver. For every winner it takes the quantities and the
  rules the award says were applied, and checks in exact integer arithmetic: quantities within
  the offer, every applied rule's conditions hold, every markup that applies is applied, no two
  rules of an exclusive group, and the payment equals the bid's price function. Then demand
  coverage and the total.
- Optimality is the solver's claim (HiGHS with zero gap, one thread, fixed seed, version
  in the award). The tests compare it with brute-force enumeration over all integer allocations on 160 random
  rounds (all five rule types fire among them) and on the example.
- Ties between equally cheap awards are broken by the solver, reproducibly for the same
  input and version, but not by a published rule yet.

## Open

- Scenario constraints (§4.2) and price feedback (§4.2.1).
- Sealed submission (commit-reveal) and a published tie-breaking rule.
