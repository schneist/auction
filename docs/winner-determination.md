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
| solve | `solve AUCTION ROUND OUT` | within a budget of 10 min: Benders where the round allows it (optimal only if proven and its bound confirmed by a second solve), otherwise the mixed-integer program on HiGHS. Not proven by then: the best award found, status `time-limit`, with `bound`, a proven lower bound of the optimum confirmed by HiGHS without presolve and SCIP; the report and the results page say how far above the optimum it can be at most. Then the independent check; an award that fails the check is not written |
| check | `check-award AUCTION ROUND AWARD` | again, as a separate fixed step |
| report | `report AUCTION ROUND AWARD [OUT]` | the result in plain language |

## With the GUI

```
python3 gui/server.py --role auctioneer      # then open http://127.0.0.1:8765/
```

Four steps on one page, in English or German: (1) write the announcement in a form, checked
as you type, and download it for the suppliers; (2) add each supplier's bid as the zip their
GUI exported: the inbox shows every bid as accepted or rejected with the reason (for example
changed after confirmation), with its rules and price charts; (3) read the round procedure,
approve its hash once and run it; (4) read the award: winners with quantities, rules applied
and payments, spend per supplier, demand covered per item, solver, round hash, and whether
the independent check passed; download the report and award.json.

Once bids have arrived the announcement can no longer change; once the round has run, the
inbox and the award are frozen. A bid zip must hold exactly `<bidder>/bid.json` and
`<bidder>/confirm.txt`; the files are written to a folder named after the checked bidder id,
never after a name taken from the zip. The page computes nothing: it shows what
`bin/auction.py`'s package and the round flow produced, and runs `check-award` again each time
it shows an award.

## Publishing

`publish AUCTION ROUND AWARD OUT` (or "Publish results" in the auctioneer GUI, which writes
`public/<auction>/public.json`) puts together what may be public. `round.json` holds every bid
in full and stays with the auctioneer until sealed submission settles what bids may become
public. `public.json` carries only the announcement and its hash, the round hash, the hash of
every bid considered, the award (winners with quantities, ids of the rules applied, payments,
bid hashes), the solver, and that the independent check passed. Winners are named; a bid that
did not win appears only as its hash. Nothing is published if the award does not pass the
check, and the GUI never overwrites a different result published for the same auction.

The results page ([site/](../site), deployed by `.github/workflows/pages.yml` from `public/`)
shows this in German or English and recomputes what anyone can: payments add up to the total,
the demand of every item is covered. A supplier checks their own bid against it:

```
python3 bin/auction.py verify-own auction.json public.json bid.json
```

It confirms that the bid was considered, and if it won, that the published payment is what the
bid asks for the awarded quantities with the rules applied, and that the announcement is the one
they bid on. For a sealed round the page also shows each winner's place in the order of
submission ("1. of 3"; `award.ties` holds only the places of the winners and the number of bids,
since the full order would name the losers), the log of commitments with its head, and the
command `verify-receipt public.json receipt.json` for the receipt. Locally: `python3 site/build.py _site` and `python3 -m http.server -d _site`.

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
so the floating-point solver is not asked to compare cents against millions.

**Tighter formulation** (default; `solve(..., tight=False)` turns it off for comparisons). The
big-M rows above leave a weak LP relaxation: a fixed cost stated as a lump-sum markup is charged
only fractionally, a discount almost in full before its threshold. Two families of valid
inequalities close most of that gap without changing the integer solutions:

- per item and supplier, the rules local to that item (every condition a `MinQuantity` on this
  item alone, the effect on this item alone or a lump sum, in no exclusive group) give an exact
  price p(q) that is affine on a few ranges of q. One binary z_k and one quantity x_k per range,
  x = Σ x_k, lo_k z_k ≤ x_k ≤ hi_k z_k, Σ z_k ≤ 1, and the item's part of the objective
  ≥ Σ (a_k z_k + b_k x_k). This is the convex hull of the item's price function. Any fired set
  costs at least the cheapest one, so no integer solution is cut off. Items with a maximum
  above 20,000 units are left as they are (the ranges are found by evaluating p at every q);
- a markup that fires as soon as any of its items is bought (one `MinQuantity` condition,
  at least 1) gets c ≥ Σ z_k for each such item, or c ≥ x_i / max_i. Payment is
pay-as-bid: every winner receives p_s(x_s) of its own bid. If the bids cannot cover the
demand, the round is `infeasible` and nobody wins.

## Scenarios and price feedback

A scenario adds the side constraints of thesis §4.2 and is solved next to the official award,
which it never changes:

```json
{ "maxWinners": 2,
  "suppliers": { "acme": { "minQuantity": 5, "maxQuantity": 25, "minSpend": 100000, "maxSpend": 2000000,
                           "items": { "muc-vie": { "min": 0, "max": 10 } } } } }
```

(9) quantity of a supplier over all items, (10) per item, (11) spend with a supplier: base
prices with the per-unit discounts and markups applied, lump sums not counted, (12, 13) number
of winners. Every field is optional; `maxQuantity: 0` excludes a supplier. The award of a
scenario records the scenario; `check-award` then also checks every side constraint exactly.
`publish` refuses such an award: only the round's own award is published.

Price feedback (§4.2.1): the lump-sum discount a supplier would have needed for the buyer to
award it exactly the quantities it wants, i.e. the cheapest total with those quantities fixed
minus the cheapest total without.

```
python3 bin/auction.py scenario  auction.json round.json scenario.json scenario-award.json
python3 bin/auction.py ask-price auction.json round.json bora want.json     # want: {"muc-vie": 20}
```

In the auctioneer GUI (section 5) scenarios are entered as a form (number of winners; per
supplier exclude, quantity range, maximum spend), solved without ase (no model is involved and
nothing official changes), checked, kept in `round/scenarios/<n>.json` and listed with their
cost against the award. Example: at most one winner costs +920.00 EUR (+2.40 %); bora would
have needed a lump-sum discount of 1,400.00 EUR to win all 20 Munich–Vienna loads.

Tests: brute force over every quantity and every allowed choice of discounts (a spend limit can
make a dearer choice the only allowed one) on 200 random rounds with random scenarios, 114 of
them solvable and 86 not.

## Trust

- The award names the hash of `round.json`, and every winner the hash of its bid.
- `check-award` does not use the solver. For every winner it takes the quantities and the
  rules the award says were applied, and checks in exact integer arithmetic: quantities within
  the offer, every applied rule's conditions hold, every markup that applies is applied, no two
  rules of an exclusive group, and the payment equals the bid's price function. Then demand
  coverage and the total.
- Optimality is the solver's claim (HiGHS with zero gap, one thread, fixed seed, version
  in the award). An award with status `time-limit` claims only its `bound`; `check-award` checks
  everything else as above, that the bound is an amount between 0 and the total, and that it has
  no tie order (the tie rule needs a proven optimum). The bound is again the solvers' claim. The tests compare it with brute-force enumeration over all integer allocations on 160 random
  rounds (all five rule types fire among them) and on the example.
- Ties between equally cheap awards: in a sealed round by the rule below; otherwise by the
  solver, reproducibly for the same input and version.

## Sealed submission and ties

`commit` → `receive` (receipt with position) → `seal-log` at the deadline → reveal → `close ... LOG`
([auction/sealed.py](../auction/sealed.py)). The receipt log is a hash chain: entry n holds the
commitment and the hash of entry n−1, so moving, dropping or inserting an entry changes every
later hash and no earlier receipt matches any more. The commitment is sha256 of {auction, bidder,
bid hash, 32-byte nonce}: it hides the bid and binds it to the bidder. `close` accepts a revealed
bid only if its commitment is in the sealed log; the round records the log's head and the order
of submission. `publish` adds the log (commitments only, no names), and `verify-receipt` lets each
bidder check their position. What the log does not prove: when the auctioneer received a
commitment; it could delay one before writing it. A bidder who needs that sends the commitment
also to a time stamp of their own choice.

**Tie rule** (sealed rounds, `winner._break_ties`): among the awards of the optimal total, the
earliest bidder wins if any of them lets it win (at least one unit); given that, the second; and
so on. Bidders are decided in order: one that wins in the current award stays a winner; for one
that does not, an award of the same total is sought in which it and every winner decided so far
win, without those decided not to. Where Benders applies: the bound of its final master rules out
most bidders at once (with a charge per supplier); else Benders with these suppliers fixed decides;
if its set holds a bidder that delivers nothing (possible only without a charge), the items decide
(`benders.forced_cover`: with the set fixed the items are independent, each bidder of the
condition is assigned to an item whose cheapest cover stays the same when it must deliver there;
exact when no allowed supplier has a charge). Only what none of these decides goes to the MIP with
the row total ≤ optimum (not HiGHS' `objective_bound`, with which HiGHS 1.16 called a dearer award
optimal). On six pilot rounds with 10 and 30 suppliers (order reversed) no check needed the MIP;
the tie stage took 0–105 s on top of the award. The award records the order under `ties`; `check-award` checks that it
lists every bidder once. Which quantities the winners get among equally cheap awards is still up
to the solver. With linear prices and no fixed charges every bidder can share an equally cheap
award, so all of them win in order; with a charge per supplier usually only the earliest.

In the auctioneer GUI the box "Sealed submission" in step 2 takes `commit.json` files and offers
each receipt for download; "Close deadline" seals the log. Before that no bid is accepted; after
it a bid zip must carry `nonce.txt` and match a commitment, and the inbox shows its place. The run
then uses `ase/round-sealed.flow.json` (close with the log), the award shows the order of the tie
rule, and publishing adds the commitments.

## Measured attributes

With measurements (`solve ... MEASURED`, [bid-language.md](bid-language.md)) the requirement rows use,
per bidder, item and attribute, the worse of the stated and the measured value (`auction/admit.py`).
The award carries the measurements under `measured`; `check_award` recomputes the counted values from
the bids and that field and checks every requirement on them in exact arithmetic. Nothing in the award
proves that a measurement is true: that rests on the auctioneer's log (for agents the record log of
agentic-step-engine). A bidder is not paid less for a worse measurement; it only wins less.

## Exceeding a requirement at a cost

A `sum` requirement with an `overCost` gets one integer variable k, the started steps above the bound:
Σ attribute x quantity − per·k ≤ bound, with `amount` per step in the objective. `check_award`
recomputes k exactly as the ceiling of the exceedance over `per` and compares it with `over` in the award.

## Counting until accepted

A `sum` requirement with `repeat` takes as coefficient of an offer ⌈attribute x 1000000 / rate⌉ in place
of the attribute: the mean over repetitions until the unit is accepted, when attempts are independent
and take the same time. The row stays linear, the rate is data of the bid. With a measured rate the
worse of claim and measurement is divided by. A minimum rate (`product`) is then no longer needed to
keep unreliable offers out: with an `overCost` their repetitions cost by time. What the row holds is the
expected value, so with a bound above zero the expected exceedance is understated (a run that needs a
repetition can be late although the mean is in time); with a bound of zero it is exact up to rounding.
