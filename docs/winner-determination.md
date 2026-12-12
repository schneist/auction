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

## Clearing an exchange (`auction/exchange.py`, state 2026-12-06)

With `workflows` in the announcement both sides bid: suppliers in LESS on the stages, buyers with
orders (`docs/bid-language.md`). `close-orders AUCTION ORDERS OUT` collects the confirmed orders,
`clear AUCTION ROUND ORDERSROUND OUT` decides which orders are done and which supplier does which
stage of each, `check-clearing` checks such an award without the solver.

    maximise  worth of the accepted orders − payments to the suppliers − what waiting costs the buyers

| | |
|---|---|
| z_o | 0/1, order o is done; cost −value |
| a_o,i,s | 0/1, stage i of order o goes to supplier s |
| Σ_s a_o,i,s = z_o | a stage of an accepted order goes to exactly one supplier |
| Σ_o a_o,i,s = x_is | what a supplier gets of an item is what is assigned to it; x_is enters its LESS price function as in the procurement auction, so a quantity rule is a discount over the stages of many orders |
| time of o | Σ a · milliseconds of the offer; with `untilAccepted` milliseconds × 1000000 / rate, rounded up |
| `waiting` | an integer number of started steps with per · steps ≥ time, cost `amount` each |
| `deadline` | a 0/1 flag that must be 1 when the time exceeds `max`, cost `lateCost` |
| `minSuccess` | Σ a · (−log rate) ≤ −log minSuccess |
| capacity | the `capacity` and `max` of the bids, as before |

There is no demand row: an order whose worth does not cover what it costs stays undone. A
capacity without `places` is a number of units, and nobody waits for anybody.

Where a bid states `places` on a capacity (state 2026-12-06), the clearing also decides the order
on each place, and the time of an order is when its last stage ends, counted from the start of the
round:

| | |
|---|---|
| S_o,i | when stage i of order o starts (continuous, in units of a thousandth of the longest possible round) |
| S_o,i+1 ≥ S_o,i + time of stage i | a stage starts when the one before it has ended |
| y_o,i,k | 0/1, the stage runs on place k; Σ_k y = a_o,i,s for the supplier s with the places |
| for two stages on the same place | one ends before the other starts (a 0/1 choice of which, switched off by a large constant unless both are on that place) |
| time of o | S of its last stage + the time of that stage |

The solver gives the order on each place; the starts are then computed anew in exact milliseconds
(every stage as early as its order and its place allow) and the award carries them: an accepted
order has `starts` (stage: milliseconds from the start of the round) and `places` (stage: number of
the place, for stages at a supplier with places). If the surplus from the exact times is not the
one the solver counted, the status is `inexact`, not `optimal`, and `check-clearing` refuses it.
`check-clearing` checks without the solver that a stage does not start before the one before it
has ended, that no two stages overlap on a place, and time, waiting and sums from the starts. The
number of 0/1 choices grows with the square of the stages that can go to a place; rounds of 12
orders with one to three places took under half a second here.

The award lists every order (`accepted`, and for an accepted one `stages`, `millis`, `waiting`,
`value`), the winners with quantities, rules and payment as in the procurement award, and `total`
(payments), `waiting`, `value`, `surplus`. Everything written is derived again in exact integers.
`check-clearing` recomputes times, waiting, rates, quantities, payments and sums; that no better
clearing exists is the solver's claim (status `optimal`, gap 0), as in the procurement auction.

A place can be busy at the start of the round (`busyUntil` in the bid, state 2026-12-07): a stage
on place k then starts at the earliest when the place is free, S_o,i ≥ Σ_k busy_k · y_o,i,k; the
exact starts and `check-clearing` (`CapacityExceeded`) respect it. With this an exchange can clear
one round after the other: `exchange.busy_after` gives, for a clearing and a time later, how long
every place is still busy, which is the `busyUntil` of the bids of the next round. The suppliers'
rules count within one round only. In `tests/test_places.py`: one busy place by hand (354 instead
of 294), 40 random rounds with busy places against trying every way, the refusals.

Every clearing is solved twice (state 2026-12-07): as before and without the solver's presolve. If
the two objectives differ, a third run (no presolve, another seed) decides; the clearing is
`optimal` only if two runs reach the best value, otherwise `inexact`. With places the feasibility
tolerance is 1e-7 instead of 1e-9. Reason: in trial 34 the solver called two clearings optimal
that were not (14099 for 14100 with presolve, 21722 for 21732 without); both come out right at
1e-7 and 1e-6, with and without presolve, for three seeds. The first of them is a test
(`tests/data_presolve_case.json`, 14100 also by trying every way). The award's `solver` carries
`runs` and `agree`.

Places are checked in `tests/test_places.py`: two orders on one place by hand (the order with
the higher cost of waiting runs first; 294 against 444), and 40 random rounds, some with runs of
hours, against trying every assignment, every place and every order on it.

Checked against a second way (`tests/test_exchange.py`): the example by hand; 25 random rounds
against trying every assignment with prices from `less.best_price`; orders worth a lot with no
time value give the payments of the procurement auction with that demand. `solve` and
`check-award` are untouched, so a procurement auction runs as before.

## Settling an exchange (`auction/settle.py`, state 2026-12-06)

The clearing pays the suppliers their bids. `settle AUCTION ROUND ORDERSROUND AWARD OUT` adds what
each buyer pays, `check-settlement` checks such a file against the clearing. Rule `pivot`: a buyer
pays what its presence costs everybody else.

    payment_b = W_-b − (W − u_b)

W is the surplus of the clearing, u_b the buyer's part of it (worth − waiting of its accepted
orders), W_-b the surplus of a clearing of its own without the buyer's orders. That is the payment
of Vickrey, Clarke and Groves on the side of the buyers.

| field | |
|---|---|
| `buyers[]` | `buyer`, `hash`, `worth` (u_b), `surplusWithout` (W_-b), `payment` |
| `suppliers` | the payments to the suppliers of the clearing |
| `buyersPay`, `balance` | the sum of the payments of the buyers, and that sum − `suppliers`: what is left to the exchange |
| `payAsBidBalance` | for comparison: what would be left if every buyer paid all its orders are worth to it |

What holds, and how it was checked (`tests/test_settle.py`):

- The example by hand: kunde-a pays 6.60 USD, kunde-b 4.45 USD, the suppliers get 8.75 USD, 2.30 USD
  are left to the exchange.
- No other statement gains: in 12 random rounds with two or three buyers, 285 other statements of
  worth, cost of waiting, deadline or with an order left out; none leaves the buyer better off than
  its own, measured with its own worth. The search covers these fields, not `minSuccess` and
  `untilAccepted`, and not the suppliers, who are paid their bid and gain by asking for more.
- A buyer pays at most what its orders are worth to it; one with nothing done pays nothing.
- With prices that add up the exchange is never short: what a buyer's presence costs the others is
  at least what its own stages cost.
- With a discount it can be short, and a payment can be below nothing: a buyer whose stages bring a
  supplier over a threshold makes the stages of the others cheaper. One supplier at 100 a report
  and 60 off each from two on, two buyers with one report each: the reports cost 80, each buyer
  pays −20, the exchange is short 120. In 200 random rounds of the test's generator (seed 2026, 196
  with an award) a discount applied in 95 and the balance was negative in 45 of those, in none of
  the 101 others; no payment was below nothing there; the discounts drawn are 1 to 4 a unit.

So with economies of scale this rule does not pay for itself. That is the open point of the
exchange, not a defect of the programme. For one seller and one buyer it is known that no rule
gives the best outcome, true statements, voluntary taking part and a balance of at least nothing
all at once (Myerson and Satterthwaite 1983; cited from memory, not read for this). Which of them
gives way here is not decided. `check-settlement` checks that the payments follow from the stated surpluses and
that the sums add up; the surpluses W_-b themselves are the solver's claim.

