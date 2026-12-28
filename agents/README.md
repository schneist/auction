# Agents as bidders: coordination trial 1 (2026-12-03)

Can the auction decide which agent does which piece of work, and what that costs? A first
trial of the proposal in agentic-step-engine, `architecture.md`, O#71, alternative b: the
award is fixed before anything runs and becomes an ase stage sequence (`*.folge.json`), with
no change to the engine.

| auction | here |
|---|---|
| item | **lot**: one kind of agent work, with its own flow, envelope and check (`lots/<lot>/`) |
| bidder | a model configuration (`configs/<bidder>.json`) |
| bid | price per run, computed from measured series; no model states a price |
| award | which bidder fills how many runs of which lot (`round/award.json`) |

## What was run

All with ase at `560e2b8`, models through `claude --print` (provider `claudecode`, effort
high), every run in a fresh copy of the fixture. The fixture is that of ase's eval
9-zwei-fehler (a compile error hiding a second, failing test).

1. **Lots.** `reparatur`: find and fix the red build under `src/`, accepted by
   `./run-tests.sh` (verify, up to 3 passes). `bericht`: write an acceptance report for a
   green build from sources, tests and test run.
2. **Measure** each lot with each bidder, n=10 (`results/<lot>/<bidder>.json`, the dataset
   `ase series end` writes).
3. **Bids** from the measurements: `python3 agents/vergabe.py bids agents/tarif.json agents/results OUT`.
   Price per run = mean tokens × tariff; admitted with at least 9 of 10 runs passed.
4. **Round** with the unchanged round flow (`ase/round.flow.json`, no agent step):
   `round/` holds announcement, bids, confirmations, round, award and report.
5. **Award → stage sequence**: `python3 agents/vergabe.py folge agents/round/award.json agents/configs agents/folge/zuschlag.folge.json`.
6. **Compare** the awarded sequence with the same sequence filled by opus alone, n=10 each
   (`results-folge/`), check `folge/check.sh`.

## Results

Per lot, 10 runs each (prices in 1/10000 USD per run):

| lot | bidder | passed | mean tokens | price |
|---|---|---|---|---|
| reparatur | opus | 10/10 | 53,863 | 2155 |
| reparatur | sonnet | 10/10 | 106,227 | 2125 |
| reparatur | haiku | 9/10 | 81,862 | 82 |
| bericht | opus | 10/10 | 13,786 | 552 |
| bericht | sonnet | 10/10 | 30,979 | 620 |
| bericht | haiku | 10/10 | 18,434 | 19 |

Award: haiku fills both lots, 0.1010 USD for 20 runs. Without haiku the award is mixed
(sonnet repairs, opus reports) at 2.6770 USD, so haiku's contribution is 2.5760 USD; opus and
sonnet contribute nothing while haiku is admitted.

Both lots in sequence, 10 runs each:

| sequence | passed | tokens (10 runs) | at the tariff | median duration |
|---|---|---|---|---|
| as awarded (haiku, haiku) | 10/10 | 826,264 | 0.083 USD | 56 s |
| opus alone | 10/10 | 676,407 | 2.706 USD | 34 s |

## What this does and does not show

- The chain works end to end without touching the engine: measured series → bids → the
  existing round flow → award → stage sequence → approved run.
- At this task the cheap model was as successful as the expensive one (10/10 against 10/10;
  with n=10 that only says both lie above roughly 72 %) at about 1/33 of the tariff cost,
  with 22 % more tokens and 1.6 times the duration.
- **The auction itself decided nothing a sort would not have.** Bids are plain prices per
  run, without rules; lots are independent stages; capacities do not bind. The winner
  determination reduces to "cheapest admitted bidder per lot". What did the work is the
  measurement and the admission threshold.
- Tokens are not cost: sonnet used about twice the tokens of opus on both lots and ended at
  nearly the same price.
- The tariff is the input list price per million tokens (`tarif.json`). ase records one token
  sum per model call, so output and cache prices are not applied. An approximation.
- One fixture, two lots, three bidders from one vendor, n=10: a trial, not a result about
  models.

Limits found on the way:

- A lot shared between two bidders cannot be one stage (one configuration per stage);
  `vergabe.py folge` refuses such an award.
- ase plans and runs a sequence whose stages use different models (one run of
  `folge/zuschlag-ohne-haiku.folge.json`: done, check ok), but `ase series begin --folge`
  refuses it ("Stufen mit verschiedenem Modell … als Serie nicht messbar"). A mixed award can
  be run, not yet measured as a series.
- The first version of the report check accepted only "0 failed"; reports saying
  "0 fehlgeschlagen" failed it (3 of 10 opus runs). Fixed, counter-tested, and the report
  series and both comparisons repeated; the numbers above are from the repeated runs.

# Trial 2: the price of the whole flow (2026-12-03)

Question from trial 1: the price that decides is the price of the whole flow, and that is not the sum
of the cheapest lot prices if there are economies of scale or scope. Here the price of an assignment
(which bidder fills which lot) is measured on the whole flow:

    price = (mean cost per attempt + time value x mean duration per attempt) / share of accepted runs

Cost counts tokens by kind (input, output, cache write, cache read; ase D#113, commit 38b949f) at the
tariff of that kind (`tarif-arten.json`), failed attempts included. Dividing by the pass rate is the
expected number of attempts when a failed run is repeated in full.

## What was run

`belegung.sh` ran the four assignments of haiku and opus to the lots reparatur and bericht
(`folge/belegung-*.folge.json`), ten runs each, in parallel per assignment, through `claude --print`.
`preis.py tarif-arten.json RUNS results-belegung/preis.json` computed the prices. The run directories
(record logs) are not in the repository.

## Results

| reparatur-bericht | accepted | cost per attempt | price (time value 0) | seconds until accepted |
|---|---|---|---|---|
| haiku-haiku | 9/10  | 0.0083 | 0.0093 | 87 |
| haiku-opus  | 10/10 | 0.0276 | 0.0276 | 70 |
| opus-haiku  | 9/10  | 0.0731 | 0.0812 | 64 |
| opus-opus   | 10/10 | 0.0913 | 0.0913 | 44 |

USD per accepted result. Mean cost of a stage by who filled it and who filled the other one:

| stage | bidder | other stage by haiku | other stage by opus |
|---|---|---|---|
| reparatur | haiku | 0.0056 | 0.0062 |
| reparatur | opus  | 0.0705 | 0.0702 |
| bericht   | haiku | 0.0027 | 0.0026 |
| bericht   | opus  | 0.0214 | 0.0211 |

## What this does and does not show

- No economy of scope in cost between these two stages: what a stage costs does not depend on who
  filled the other one (differences of 0.0001 to 0.0006 USD, within the spread of ten runs). The
  cache read of a stage is the same in every assignment (12,611 tokens in bericht by opus, 46,395 in
  reparatur by opus): each stage is a fresh `claude --print` call whose cached prefix comes from the
  harness and from the parallel runs of the same stage, not from the stage before. So here the cost of
  the flow is the sum of the costs of its stages.
- Where the flow price departs from that sum is failure and time. Both failed runs were the stage
  bericht filled by haiku (aborted after a rejection at gate 2 and a runtime error); the money spent on
  reparatur before it was lost with them. One failure in ten is weak evidence (9/10 is compatible with
  a true rate between roughly 55 % and 100 %).
- The time value decides the winner. With these numbers haiku-haiku is cheapest up to about 3.9 USD
  per hour of waiting, haiku-opus between 3.9 and 8.9, opus-opus above. The mixed assignment
  haiku-opus wins a band that no per-lot ranking finds: per lot, haiku is cheapest in both. opus-haiku
  is never best.
- Limits: ten runs per assignment; durations taken with ten runs in parallel; cache write priced at an
  assumed 1.25 x input and haiku cache read at an assumed 0.1 x input (see `tarif-arten.json`); cache
  write is 0.029 of the 0.070 USD of reparatur by opus, so that assumption matters. The cached prefix
  is shared between parallel runs, so sequential runs would pay more cache write and less cache read.
- Not built: bids for packages in the auction from these prices, and a reliability floor on the whole
  flow as a side constraint of the buyer.

# Trial 3: the time value follows from the award (2026-12-03)

Trial 2 treated the value of time as an input. It is a result: the buyer states a deadline, the
winner determination finds the cheapest assignment that meets it, and what a tighter deadline costs
is the time value. For this the winner determination takes side constraints of the buyer
(`auction/winner.py`, `solve(..., side=…)`, checked independently by `side_issues`): a sum of
coefficients per bidder and lot times the awarded quantity, bounded from above.

## What was run

No new model runs. `frist.py stufen` pooled the 40 runs of trial 2 per stage and bidder (20 attempts
each) into bids (`round3/bids`, mean cost of one attempt, per 1000 runs) and measured attributes
(`round3/attributes.json`: seconds per attempt, success rate). `frist.py sweep` solved the round for
every deadline from 30 to 75 seconds, once with a success floor that does not bind (0.5,
`round3/sweep.json`) and once with 0.95 (`round3/sweep-zuverlaessig.json`). Seconds add up over the
stages; success rates multiply, so their logarithms add up.

| stage | bidder | done | cost per attempt (USD) | seconds |
|---|---|---|---|---|
| reparatur | haiku | 20/20 | 0.0059 | 47.1 |
| reparatur | opus  | 20/20 | 0.0704 | 25.4 |
| bericht   | haiku | 18/20 | 0.0026 | 21.4 |
| bericht   | opus  | 20/20 | 0.0212 | 8.3 |

## Results

| deadline for one attempt | award (reparatur-bericht) | cost | seconds | success |
|---|---|---|---|---|
| 69 s or more | haiku-haiku | 0.0085 | 68.5 | 0.90 |
| 56 to 68 s | haiku-opus | 0.0271 | 55.4 | 1.00 |
| 47 to 55 s | opus-haiku | 0.0730 | 46.8 | 0.90 |
| 34 to 46 s | opus-opus | 0.0916 | 33.7 | 1.00 |
| below 34 s | infeasible | | | |

With a success floor of 0.95: haiku-opus from 56 s, opus-opus from 34 s, nothing else.

## What this does and does not show

- The time value is read off the awards, and it is not one number. Tightening the deadline below 69 s
  costs 0.0186 USD for 13.1 s, 5.1 USD per hour; the next step costs 19.3 USD per hour; with the
  success floor the step from haiku-opus to opus-opus costs 10.7 USD per hour. It depends on where the
  deadline sits and on what else the buyer demands.
- The winner determination buys speed where it is cheapest. Opus instead of haiku saves 13.1 s for
  0.0186 USD in bericht (5.1 USD per hour) and 21.7 s for 0.0645 USD in reparatur (10.7 USD per hour),
  so the first second is bought in bericht. That is why the mixed assignment appears; no ranking per
  lot produces it.
- A success floor alone already decides: at 0.95 haiku is out for bericht (18/20), whatever the
  deadline. Cost, time and reliability are three measured attributes of the supply; the order is a
  deadline and a floor; no weight between them has to be stated.
- Limits: the deadline binds the mean duration of one attempt, not the time until an accepted result
  and not the share of runs that meet it (opus-haiku meets 47 s on average, but with one failure in
  ten it takes 52 s until accepted). Seconds are the stages' own run times, without planning and
  start-up, so they are lower than in trial 2. 18/20 and 20/20 are small samples. With whole-stage
  choices the steps are thresholds, not exact dual prices. Stages here run one after the other; for
  parallel stages only the longest would count, which this model does not express.
- Not changed: the bid language (attributes live in a file next to the bids), the CLI and the round
  flow. `solve` without `side` behaves as before (107 tests pass; the new test fails when the solver
  ignores the constraint).

# Trial 4: orders compete for scarce capacity (2026-12-03)

Coordination between agents proper: several orders want the same fast bidder, and it cannot serve
them all. The first version of `auftraege.py` (commit fa11aeb; since rewritten for trial 6, which
gives the same awards; `round4/capacity.json` is its output) put three runs of the same
flow into one auction, each with its own deadline and with what missing it costs the buyer, and
limits the number of stages opus may win. No new model runs; prices and seconds are those of trial 3.
The orders are an assumed scenario: a 40 s / 0.50 USD, b 60 s / 0.05 USD, c 60 s / 0.02 USD.

| opus stages available | a (40 s) | b (60 s) | c (60 s) | total (USD) | worth of this unit |
|---|---|---|---|---|---|
| 0 | late | late | late | 0.5956 | |
| 1 | late | haiku-opus | late | 0.5642 | 0.0314 |
| 2 | opus-opus | late | late | 0.1787 | 0.3855 |
| 3 | opus-opus | haiku-opus | late | 0.1472 | 0.0314 |
| 4 | opus-opus | haiku-opus | haiku-opus | 0.1458 | 0.0014 |
| 5 | as with 4, one unit unused | | | 0.1458 | 0 |

- The winner determination gives the scarce capacity to the orders whose deadlines are worth most,
  and it takes it back: with one unit b is on time, with two units b loses its unit to a.
- The worth of a unit is read off the awards and is not falling: 0.0314, then 0.3855, then 0.0314.
  Order a needs two units together or none (opus-opus is the only assignment under 40 s), so the
  first unit alone is worth little. That is the complementarity the question about economies of scope
  was after: here it sits on the demand side, in the structure of the flow, not in the bidders' costs.
  With such jumps there is no single price per unit that clears the market; the allocation has to
  be computed, which is what the auction is for.
- Limits: `lateCost` is stated by the buyer and assumed here; it is the one number that has to come
  from outside. A late order is entered as a bid of the buyer against itself (`verzug`), `puenktlich`
  costs the smallest amount the language allows. Payment stays pay-as-bid: opus is paid its bid, not
  the worth of the unit; who should get that difference is a question of the auction's rules, not
  answered here. Capacity counts stages, not seconds or parallel calls.

# Trial 5: deadline and success floor in the language (2026-12-03)

What trial 3 did from code is now part of the announcement and the bid
([docs/bid-language.md](../docs/bid-language.md), `requirements` and `attributes`): the buyer writes
the deadline and the success floor into `auction.json`, a bid states milliseconds and success rate
per stage, `validate` demands exactly the required attributes, `solve` awards only what meets the
requirements, `check-award` verifies that in exact arithmetic, `report` names them.

`frist.py runde round3 round5/order.json OUT` wrote the round from the measurements of trial 2
(order: 60 s, success at least 0.95). It ran through the unchanged round flow of ase
(`ase/round.flow.json`, no agent step, ase 38b949f): `round5/` holds announcement, bids,
confirmations, round, award and report. Award: reparatur by haiku, bericht by opus, both
requirements met. `vergabe.py folge` turned the award into the stage sequence
`folge/zuschlag-frist.folge.json`; its stages are those of `belegung-haiku-opus`, which trial 2
measured (10 of 10 accepted).

- Limits: the attributes in a bid are claims; here they come from the auctioneer's measurement, and
  nothing in the language says so or checks it. Requirements bound a sum or a product over items;
  capacity of a bidder and "late at a cost" (trial 4) are still rows from code, not language.
  `explain` shows the attributes; the GUI does not show or edit them, and the translation flow for
  bids in natural language does not know them. Auctions without requirements are unchanged
  (114 tests pass; the new tests fail when solver, check or parser ignore requirements).

# Trial 6: capacity and late orders in the language (2026-12-03)

What trial 4 did with rows from code and a bid of the buyer against itself is now language
([docs/bid-language.md](../docs/bid-language.md)): a bid may state a `capacity` (at most N units over
some of its items together), and a requirement may carry a `missCost` (the buyer takes an award that
misses it and counts that amount). The award lists what it misses under `missed`; `check-award`
recomputes that exactly and rejects an award over a bidder's capacity.

`auftraege.py round3 round6/orders.json round6` builds the round of trial 4 this way: one requirement
per order (deadline, `missCost` = what being late costs), the capacity in the bid of opus. For every
capacity from 0 to 5 the awards and totals equal those of trial 4 (`round6/capacity.json`). With
three opus stages the round is written as files and ran through `close`, `solve`, `check-award` and
`report` of the command line (`round6/`): a by opus-opus, b by haiku-opus, c late, counted at
0.02 USD per run.

- Limits: a capacity counts units, not seconds or parallel calls. `missCost` is all or nothing, not
  per second late. Nobody is paid a `missCost`, and a bidder is still paid its bid, not what its
  capacity was worth. This round went through the command line, not through the round flow.
  117 tests pass; the new tests fail when solver or check ignore capacity or `missCost`.

## Trial 7: different owners (2026-12-05)

Bidders and orders belong to different owners (user, 2026-12-04), so both sides have reasons to
misstate. Two rules were built or calculated; no new runs.

**Attributes: the worse of claim and measurement.** `solve AUCTION ROUND OUT MEASURED`
([docs/bid-language.md](../docs/bid-language.md)). Round 5 with measurements equal to the bids gives
the award of round 5 (haiku-opus, 27.1085 USD per 1000 runs). With opus' report measured at 30 s
instead of the stated 8.3 s, haiku-opus misses the deadline (47.1 + 30 s) and the award is opus-opus
at 91.5858 USD: stating a shorter time than measured wins nothing. This does not make a bidder state
its true value where nothing was measured, and a worse measurement costs it lots, not money.

**Orders: each pays for the orders it displaces, to the auctioneer.** `python3 agents/verdraengung.py
agents/round3 agents/round6/orders.json WORK OUT` solves round 6 with all orders and without each one (`round6/zahlungen.json`). With three
opus units a and b each pay 0.0014 USD per run for pushing c out; c stays late and pays nothing.

- Overstating does not pay: c stating up to 0.08 instead of 0.02 never bears less than the 0.0285 it
  bears when truthful (`bestGain` 0). From 0.051 it is served on time, pays 0.0314 for b and bears 0.0585.
- The money leaves the orders: 0.0028 USD per run goes to the auctioneer. Paid to the displaced order
  instead (first version, commit 8327efe), c was paid by a and by b for one missing unit and gained
  0.06 per run by stating 0.05 instead of 0.02, because what it received depended on what it stated.
  The user chose the auctioneer (2026-12-05).
- Limits: the orders are assumed, not measured. Nobody is charged: a calculation on the awards. One
  order was probed, alone; orders acting together are not covered.

## Trial 8: three different measured tasks (2026-12-05)

Until here every order was a run of the same flow. Now three tasks, each run through the four
assignments (`belegung.sh ASE N OUT TASK`): `gruss` (the fixture of trial 2, its 40 runs reused, ase
38b949f), `lager` (five sources, two faults) and `mahnung` (three sources, three faults, two of them
in the logic), 80 new runs on ase 1091d29 (`aufgaben/`, `results-aufgaben/`). The checks were tried by
hand on right and wrong results and on one real run of every assignment before the series.

| task | assignment | passed | cost per attempt (USD) | seconds | flow price (USD) |
|---|---|---|---|---|---|
| lager | haiku-haiku | 9/10 | 0.0116 | 101 | 0.0129 |
| lager | haiku-opus | 10/10 | 0.0372 | 91 | 0.0372 |
| lager | opus-haiku | 10/10 | 0.0921 | 61 | 0.0921 |
| lager | opus-opus | 10/10 | 0.1134 | 54 | 0.1134 |
| mahnung | haiku-haiku | 4/10 | 0.0177 | 148 | 0.0442 |
| mahnung | haiku-opus | 5/10 | 0.0270 | 134 | 0.0540 |
| mahnung | opus-haiku | 10/10 | 0.1421 | 80 | 0.1421 |
| mahnung | opus-opus | 10/10 | 0.1624 | 72 | 0.1624 |

On `mahnung` haiku repairs 9 of 20 times; even so its flow price stays below a third of opus',
because a failed attempt is cheap. What it loses is time: 369 s until an accepted result against 80 s.

One round over three orders, one per task (`round8/`, `auftraege.py` with a round per order). Set by
one rule for all three, so that the orders differ only in what was measured: deadline halfway between
all-haiku and all-opus seconds of the task, late cost 0.10 USD, minimum success rate 0.9.

| opus units | a (mahnung) | b (lager) | c (gruss) | payments + late (USD) | worth of this unit |
|---|---|---|---|---|---|
| 0 | | | | infeasible | |
| 1 | opus-haiku | late | late | 0.3624 | |
| 2 | opus-haiku | late | opus-haiku | 0.3269 | 0.0355 |
| 3 | opus-haiku | opus-haiku | opus-haiku | 0.3053 | 0.0215 |
| 4 and more | as with 3 | | | 0.3053 | 0 |

- The first unit goes to `mahnung`: without opus in the repair it cannot reach the success rate at
  all. The second goes to `gruss`, not to `lager`, because opus' repair costs 0.0645 more than haiku's
  there and 0.0784 on `lager`. Nobody stated a priority; it follows from the measured bids.
- Meeting the deadline costs 0.0645 (gruss) and 0.0784 (lager) per run: below that late cost an order
  stays late. The complementarity of trial 4 is gone: each order needs one opus unit, not two, so the
  worth of a unit falls with every unit.
- Payments for displaced orders, to the auctioneer, with two units (`round8/zahlungen.json`): a and c
  each pay 0.0215 for b; b pays nothing and gains nothing by overstating (from 0.114 it is served,
  pays 0.0355 and bears 0.1254 instead of 0.1114).
- Limits: ten runs per assignment; deadline, late cost and minimum rate are still set, now by a rule
  instead of per order; `gruss` was measured two days earlier on another ase commit. By the tariff of
  `tarif-arten.json` the 80 runs cost about 6 USD.

## Trial 9: late cost from a waiting machine (2026-12-05)

In trial 8 deadline and late cost were still set. Here nobody sets them: a successor billed by time
waits for each result from the start, so every second until the result costs what the waiting
machines cost. The language part is `overCost` on a sum requirement (`{per, amount}`, each started
step over the bound costs `amount`); an order states `lateCostPerSecond` and `auftraege.py` writes it
as steps of one second. `warten.py` solves the round of trial 8 with ample capacity for a number n of
waiting machines (`round9/orders.json`, `round9/warten.json`).

The machine is the one of `schneist/ducktest`: AWS c7a.4xlarge spot, eu-central-1, 0.47 USD/h
(`cfd_v110_infra/RUNBOOK.md` at 6fa5108, the highest zone on 28.10.; not read anew, the key of the
session may not read spot prices). The minimum success rate 0.9 stays.

| waiting machines | USD/h | a (mahnung) | b (lager) | c (gruss) | payments (USD) | waiting (USD) |
|---|---|---|---|---|---|---|
| 1 | 0.47 | opus-haiku 68.4 s | haiku-haiku 89.3 s | haiku-haiku 68.5 s | 0.1624 | 0.0298 |
| 10 | 4.70 | as above | | | 0.1624 | 0.2977 |
| 15 | 7.05 | opus-haiku | haiku-haiku | haiku-opus 55.4 s | 0.1810 | 0.4210 |
| 20 | 9.40 | opus-opus 60.0 s | opus-haiku 49.9 s | haiku-opus | 0.2797 | 0.4334 |
| 25 | 11.75 | opus-opus | opus-haiku | opus-opus 33.7 s | 0.3441 | 0.4700 |
| 30 and more | 14.10 | opus-opus | opus-opus 42.8 s | opus-opus | 0.3701 | 0.5366 |

- One waiting machine of this kind does not pay for opus anywhere: `gruss` saves 13.1 s with opus in
  the report, worth 0.0017 USD at 0.47 USD/h, for 0.0186 USD more. The first change comes between 10
  and 15 machines (by hand: 0.0186 / 13.1 s = 5.1 USD/h, 11 machines), the others at 20, 25 and 30.
- The time value is no longer a number somebody states. It is the count of waiting machines times
  their price, and both can be read from a bill. Token-billed agents alone have none.
- Order of the changes: the cheapest second is bought first (report of `gruss`), the dearest last
  (report of `lager`); `mahnung` has opus in the repair from the start because of the success rate.
- Limits: counts 1, 2, 5, 10, 15, 20, 25, 30, 40, 60, so a threshold is known only between two of
  them; seconds are means of ten runs and count in started seconds; the price is five weeks old; no
  machine waited in fact, the successor is assumed to be there.

## Trial 10: a round carried out and settled (2026-12-05)

Until here every award was computed from measurements and nothing ran because of it. Here the round
of trial 8 with two opus units is carried out: every order runs with the assignment it was awarded
(`abrechnung.py plan`, `belegung.sh ASE N OUT TASK ONLY`), four times, 12 runs on ase 1c67933, and
`abrechnung.py settle` compares the runs with the bids (`round10/abrechnung.json`, `round10/measured.json`).

| order | awarded | accepted | in time | stage | bidder | seconds claimed / measured | success claimed / measured | paid / cost per run (USD) |
|---|---|---|---|---|---|---|---|---|
| a mahnung | opus-haiku | 4/4 | 4/4 | reparatur | opus | 51.4 / 48.9 | 1.00 / 4 of 4 | 0.1402 / 0.1415 |
| | | | | bericht | haiku | 17.0 / 17.7 | 1.00 / 4 of 4 | 0.0022 / 0.0022 |
| b lager | haiku-haiku, late | 4/4 | 1/4 | reparatur | haiku | 71.2 / 62.2 | 0.95 / 4 of 4 | 0.0091 / 0.0079 |
| | | | | bericht | haiku | 18.1 / 18.3 | 1.00 / 4 of 4 | 0.0024 / 0.0024 |
| c gruss | opus-haiku | 3/4 | 3/4 | reparatur | opus | 25.4 / 22.5 | 1.00 / 4 of 4 | 0.0704 / 0.0754 |
| | | | | bericht | haiku | 21.4 / 28.5 | 0.90 / 3 of 4 | 0.0026 / 0.0037 |

- The award held where it mattered: `mahnung` was accepted and in time in all four runs, `lager` was
  awarded late and was late in three of four, `gruss` was in time whenever it was accepted.
- Pay-as-bid at measured cost leaves the bidders nothing: over the 12 runs opus was paid 0.8425 and
  cost 0.8679 USD, haiku 0.0650 and 0.0648. A bidder that bids its mean cost bears the spread.
- One failed run turns the recount. In one run of `gruss` haiku's report was not accepted (67.2 s for
  that stage). Counted on the four new runs alone, haiku's report has 28.5 s and 0.75, so `gruss` with
  opus-haiku misses both the deadline and the rate, and the round solved again gives `gruss`
  haiku-opus, late: payments 0.1810 + late 0.2000 instead of 0.2269 + 0.1000.
- Pooling (decided 2026-12-05): the measurement is the new runs together with the runs behind the bid,
  every attempt counted once. Haiku's report on `gruss` is then 21 of 24 (0.875) and 22.6 s. The
  deadline holds again, the rate does not: the bid claimed 18 of 20, exactly the buyer's minimum of
  0.9, so every failure rate above one in ten tips it, and the recount still gives haiku-opus, late.
  That is the measurement saying so, no longer the small sample. Tried with a minimum of 0.85 on the
  same runs: pooled the award stands, on the new runs alone it turns.
- The buyer paid 0.2269 per round for three orders and got an accepted result for all three in three
  rounds of four; the round names no remedy for the fourth.
- Limits: four rounds; the three orders of a round did not run side by side (`gruss` ran alone, the
  other two together, after the first start failed: three sbt at once collided, no model was called;
  `belegung.sh` now takes one sbt at a time and stops without a classpath). By the tariff the 12 runs
  cost 0.93 USD; 0.9 was estimated from trial 8.

## Trial 11: who bears a run that is not accepted (2026-12-05)

In trial 10 the buyer paid 0.0730 USD for a run of `gruss` that was not accepted: opus had repaired,
haiku's report failed. A rule for that, calculated on the measured rounds of trial 8 (`abnahme.py`,
`round11/abnahme.json`; no runs, no solver, no change to the bid language):

- A stage is paid when it is accepted. The bidder of a failed stage repeats it at its own cost and
  therefore asks cost per attempt / success rate.
- The buyer bears the lateness and counts it beforehand: an order in time on the first attempt is
  late when a stage is repeated, expected `lateCost` x (1 - product of the rates). No minimum rate.

| opus units | old rule (minimum 0.9, price per attempt) | new rule (paid when accepted, expected damage) |
|---|---|---|
| 0 | infeasible | all haiku, all late: 0.0585 + 0.3000 |
| 1 | a opus-haiku; b, c late: 0.1624 + 0.2000 | c opus-haiku; a, b late: 0.1230 + 0.2100 |
| 2 | a, c opus-haiku; b late: 0.2269 + 0.1000 | b, c opus-haiku; a late: 0.2010 + 0.1100 |
| 3 and more | a, b, c opus-haiku: 0.3054 + 0 | as with 2 |

Tried against the solver: under the old rule the calculation gives the awards of trial 8 at every
capacity.

- On the runs of trial 10 the buyer would have paid 0.2932 instead of 0.2921 USD for `gruss` and
  received four accepted results instead of three, one of them late; haiku would have written one
  report again at its own cost (0.0037).
- The threshold of trial 10 is gone: `gruss` with haiku's report at 0.90 or at 0.875 costs an expected
  0.0100 or 0.0125 of lateness, it does not fall out of the round.
- With a flat `lateCost` the rule lets `mahnung` go to haiku, which repairs it 9 times of 20: 0.0378
  + 0.10 late against 0.1424 with opus. That is cheaper only because being late costs the same
  however late: haiku needs an expected 293 s until accepted, against a deadline of 100.6 s. The
  hard minimum of the old rule kept that out.

Lateness by time (decided 2026-12-05) closes that. Every second after the deadline costs, and the
expected seconds late count every repetition. Calculated with the waiting machines of trial 9
(deadline 0, n x 0.47 USD/h, `round9/orders.json`, `round11/abnahme-zeit.json`), ample capacity:

| waiting machines | old rule (trial 9) | new rule |
|---|---|---|
| 1, 2 | a opus-haiku, b and c all haiku | all haiku, `mahnung` too (293 s until accepted) |
| 5 | as above | a opus-haiku, b and c all haiku |
| 10 | as above | c haiku-opus |
| 15 | c haiku-opus | b opus-haiku |
| 20 | a opus-opus, b opus-haiku | a opus-opus |
| 25 | c opus-opus | c opus-opus |
| 30 and more | all opus | all opus |

Tried against the solver: under the old rule the calculation gives the awards and sums of trial 9
for every count.

- Haiku keeps `mahnung` only while time is cheap: with one machine waiting, 293 s cost 0.038 USD and
  haiku's repairs 0.0378, against 0.1424 for opus. From five machines the repetitions cost more
  than opus. Nobody set a minimum rate or a number of repetitions.
- Failures now cost time, so the changes to opus come earlier than in trial 9: `gruss` at 10
  instead of 15, `lager` at 15 instead of 20.
- Limits: with a flat `lateCost` every repetition is assumed to miss the deadline; rates are independent between stages; a repetition is assumed to take as long as a first attempt;
  rates and seconds are those behind the bids of trial 8, not pooled with trial 10.

## Trial 12: the rule of trial 11 in the solver (2026-12-05)

The calculation of trial 11 as part of the language: a `sum` requirement with `"repeat": "success-ppm"`
counts what a stage takes until it is accepted (docs/bid-language.md). An order with
`"untilAccepted": true` (`auftraege.py`) asks for it; its offers ask cost per attempt / success rate,
because the bidder repeats at its own cost. No minimum rate. The orders of trial 9 solved that way
(`round12/orders.json`, `round12/warten.json`):

| waiting machines | a (mahnung) | b (lager) | c (gruss) | payments (USD) | waiting (USD) |
|---|---|---|---|---|---|
| 1, 2 | haiku-haiku 292.9 s | haiku-haiku 93.1 s | haiku-haiku 70.9 s | 0.0585 | 0.0598, 0.1196 |
| 5 | opus-haiku 68.4 s | haiku-haiku | haiku-haiku | 0.1632 | 0.1528 |
| 10 | opus-haiku | haiku-haiku | haiku-opus 55.4 s | 0.1814 | 0.2859 |
| 15 | opus-haiku | opus-haiku 49.9 s | haiku-opus | 0.2594 | 0.3427 |
| 20 | opus-opus 60.0 s | opus-haiku | haiku-opus | 0.2797 | 0.4334 |
| 25 | opus-opus | opus-haiku | opus-opus 33.7 s | 0.3441 | 0.4700 |
| 30 and more | opus-opus | opus-opus 42.8 s | opus-opus | 0.3701 | 0.5366 |

- The solver gives the assignments of the calculation of trial 11 at every count; the sums differ by
  at most 0.003 USD, because the solver counts started seconds.
- Seconds are now until accepted: `mahnung` with haiku is 292.9 s, not the 141 s of one attempt each.
- Limits: the row holds the mean, so with a deadline above zero the expected lateness is understated
  (docs/winner-determination.md); nothing ran under this rule, and settlement (`abrechnung.py`) still
  pays per run, not per accepted stage.

## Trial 13: a round run until accepted (2026-12-05)

Two rounds of trial 12 carried out under its rule: with 1 waiting machine (all haiku) and with 10
(`round13/n1`, `round13/n10`; deadline 0, every second costs). `bis-abnahme.sh` runs an order stage by
stage and repeats a stage on the workspace the stage before left until its run ends accepted (at most
6 attempts); `abrechnung.py accepted` pays a stage its bid once when it is accepted and charges the
bidder every attempt. Each order ran three times: 18 orders, 36 stages, 37 attempts, 0.70 USD by the
tariff, ase 60f39c1.

| | 1 waiting machine | 10 waiting machines |
|---|---|---|
| assignments a, b, c | haiku-haiku, haiku-haiku, haiku-haiku | opus-haiku, haiku-haiku, haiku-opus |
| orders accepted | 9 of 9 | 9 of 9 |
| attempts for 18 stages | 19 | 18 |
| seconds until accepted a, b, c: awarded | 292.9, 93.1, 70.9 | 68.4, 93.1, 55.4 |
| seconds until accepted a, b, c: mean of 3 | 140.2, 114.6, 54.7 | 59.2, 78.8, 50.1 |
| payments per round (USD): awarded, ran | 0.0585, 0.0585 | 0.1814, 0.1814 |
| waiting per round (USD): awarded, ran | 0.0598, 0.0404 | 0.2859, 0.2455 |
| bidders, paid and cost (USD) | haiku 0.1756, 0.1222 | haiku 0.0600, 0.0543; opus 0.4844, 0.5264 |
| recount with the pooled measurement | same assignments | same assignments |

- The buyer paid what was awarded, to the cent: every stage was accepted, and a stage is paid once.
  Under the rule of trial 10 the one failed run would have been paid as well.
- Only one attempt of 37 failed (`lager` repair by haiku, round 1 of `n1`: 171.8 s instead of 93.1 s;
  the bidder bore the second attempt, the buyer the 79 s of waiting). The rule was carried out once,
  not measured.
- `mahnung` repair by haiku is offered at a rate of 0.45 and was accepted at the first attempt three
  times (chance 0.09 at that rate; pooled 12 of 23). The buyer waited 140 s where 293 s were awarded;
  the bidder was paid for 2.2 attempts and ran 1. A bidder that bids the mean keeps what luck leaves.
- opus is paid less than its runs cost again (repair 0.1402 paid, 0.1534 cost): its bid is the mean
  cost of 20 earlier attempts, these three were dearer. Not an effect of the rule.
- The recount with the pooled measurement keeps both awards. There is no threshold to fall below any
  more; a measurement only moves seconds and with them the waiting.
- Limits: three rounds per setting; the bids are the tariff, not bidders with interests; a stage that
  is not accepted after 6 attempts is not settled (did not happen).

## Trial 14: what a bidder is paid (2026-12-05)

A calculation on the runs of trial 13, nothing ran anew (`zahlung.py`, `round14/`). Paid its bid, a
bidder that bids its mean cost bears the spread of the sample. Two other rules next to it: paid what
it saves the buyer (its bid plus what the round would cost more without it, the Vickrey payment),
and a surcharge on its own prices.

| | 1 waiting machine | 10 waiting machines |
|---|---|---|
| cost of a round over the bid, three rounds | haiku 0.89, 0.54, 0.66 | haiku 1.00, 0.96, 0.75; opus 1.38, 0.91, 0.98 |
| margin paid the bid (USD per round) | haiku +0.007 to +0.027 | haiku -0.0001 to +0.005; opus -0.061 to +0.015 |
| saves the buyer (USD per round) | haiku 0.2696 | haiku 0.0815; opus 0.1891 |
| buyer pays, bid and saving rule (USD) | 0.0585, 0.3281 | 0.1814, 0.4520 |
| prices x 1.1 | haiku keeps 6 of 6 stages | haiku keeps 4 of 4; opus keeps 1 of 2 |
| prices x 2 | haiku keeps 6 of 6 | haiku keeps 4 of 4; opus keeps 1 of 2 |
| prices x 3 | haiku keeps 6 of 6 | haiku keeps 4 of 4; opus keeps none |

- Paid its bid, opus lost 0.061 USD in one round of three: one repair cost 1.4 times its bid. The mean
  of the three rounds is 1.09 times the bid.
- Paid the saving, no bidder loses in any round, but the buyer pays 2.5 times (10 waiting) and 5.6
  times (1 waiting) the bids. With two bidders the saving is what the other bidder's slowness costs;
  it measures the lack of competition, not a fair margin.
- A surcharge is cheap where the bidder is alone and costly where it is not: haiku keeps every stage
  at three times its prices; opus loses the report of `gruss` at 1.1 (it won it by about 0.001 USD) and
  keeps the repair of `mahnung` up to twice its prices.
- So with these two bidders no rule is settled by the data. What it shows: the award of trial 13 holds
  only while opus bids at cost; a surcharge of 10 % that would not even cover its dear round moves a
  stage.
- Limits: two bidders, both priced by one tariff; three rounds; the surcharge is one factor on all
  prices of a bidder, the margins under it are not calculated (other assignments did not run).

## Trial 15: a third bidder (2026-12-05)

sonnet measured on the three tasks, both stages by sonnet (`belegung-sonnet-sonnet.folge.json`): 30
runs on ase a74ce62, all accepted, 3.57 USD by the tariff (three probe runs before: 0.38 USD). Pooled
with the runs of trials 2 and 8 into rounds with three bidders (`round15/<task>`, `frist.py stufen`;
the attributes of haiku and opus come out as before).

| task, stage | haiku: USD, s, rate | sonnet: USD, s, rate | opus: USD, s, rate |
|---|---|---|---|
| mahnung, repair | 0.0160, 124.1, 0.45 | 0.1276, 102.7, 1.00 | 0.1402, 51.4, 1.00 |
| mahnung, report | 0.0022, 17.0, 1.00 | 0.0224, 11.5, 1.00 | 0.0224, 8.6, 1.00 |
| lager, repair | 0.0091, 71.2, 0.95 | 0.0921, 76.4, 1.00 | 0.0875, 31.8, 1.00 |
| lager, report | 0.0024, 18.1, 1.00 | 0.0333, 22.0, 1.00 | 0.0283, 11.0, 1.00 |
| gruss, repair | 0.0059, 47.1, 1.00 | 0.0619, 46.7, 1.00 | 0.0704, 25.4, 1.00 |
| gruss, report | 0.0026, 21.4, 0.90 | 0.0202, 11.8, 1.00 | 0.0212, 8.3, 1.00 |

- sonnet costs what opus costs (0.88 to 1.18 times) and takes 1.3 to 2.4 times as long. By the
  tariff a token of sonnet is half the price, so it used about twice the tokens, weighted by price.
- With ample capacity sonnet wins no stage at any count of waiting machines: the awards are those of
  trial 12, line by line (`round15/warten.json`).
- It wins where opus is scarce and time is dear. With 30 waiting machines and 3 units of opus it
  takes the reports of `mahnung` and `gruss` from haiku (payments + waiting 0.9345 instead of 0.9449
  USD), with 4 units the report of `mahnung`; from 5 units it is out again. The worth of the third
  unit of opus falls from 0.0405 to 0.0178 USD.
- As a loser it still moves the payment rules of trial 14 (10 waiting machines, the runs of trial 13,
  `round15/n10/zahlung`): what opus saves the buyer falls from 0.1891 to 0.0553 USD per round, the
  buyer pays 1.75 times the bids under the saving rule instead of 2.5 times, and opus now loses in its
  dear round under that rule too (-0.006 USD). With prices x 1.4 opus loses the repair of `mahnung`
  to sonnet; with two bidders it kept it up to x 2. What haiku saves the buyer stays 0.0815 USD:
  nobody competes with haiku.
- Limits: 10 runs per task for sonnet against 20 per stage for the others; sonnet ran only with
  itself in the other stage; the ten runs of an assignment ran side by side, as in trial 8; still one
  tariff behind all three bidders.

## Trial 16: bidders that bid for themselves (2026-12-06)

A calculation on the rounds of trial 15, no runs (`eigennutz.py`, `round16/`). Until here every bid was
the measured cost. Now each bidder knows the round and the other bids, is paid its bid, and sets offer
by offer the price that leaves it the largest margin, never below cost, until a whole turn changes
nothing. Next to it the saving rule of trial 14 on the bids at cost.

| payments per round (USD) | bids at cost | selfish bids, paid the bid | saving rule |
|---|---|---|---|
| 1 waiting machine | 0.0585 | 0.3107 | 0.3160 |
| 10 waiting machines | 0.1814 | 0.3157 | 0.3183 |
| 30 waiting machines | 0.3701 | 0.6931 | 0.7005 |
| 30 waiting machines, 3 units of opus | 0.3431 | 0.6048 | 0.7026 |

- With ample capacity both rules pay the same, up to the 3 % steps of the prices: a winner raises its
  price until the buyer is about to take the next bidder, and that is what the saving rule hands it
  anyway. Paying the bid does not make the round cheaper once bidders bid for themselves; the 0.0585
  to 0.3701 USD of the earlier trials were the price of bidders that ask their cost.
- The assignment is the same in all four rounds: selfish prices move money, not work.
- Who gains is who has no neighbour. haiku asks 3 to 11 times its cost (1 waiting machine: 0.3107
  paid for runs that cost 0.0585); opus against sonnet 1.03 to 2.4 times; sonnet, where it wins,
  1.06 and 1.13 times.
- With scarce opus the turns come to rest below the saving rule (0.6048 against 0.7026 USD), and one
  repair of opus stays at cost. That rest is not shown to be an equilibrium: a bidder changes one
  price at a time, and an offer of its own that stays at cost competes with the one it raises.
- Limits: complete information and one round, no bidder learns anything by bidding; prices in steps of
  3 %; cost is the measured mean until accepted, the spread of trial 14 is left out; the order of the
  turns is fixed (by name).

## Trial 17: list price with a queue against the auction (2026-12-06)

A calculation on the measured rounds of trial 15, no runs (`listenpreis.py`, `round17/`). The question
behind it: is one award for all orders better than what happens today, a list price and first come,
first served? Three orders (one per task), each with its own number of waiting machines; opus can
fill 0 to 6 stages; every bidder asks its cost until accepted times a factor (1, 2, 5, 10: what if
the true cost were charged and lay above today's list price). Under the list price the orders arrive
one after the other and each takes what is cheapest for itself from what is left; all orders of
arrival and all ways of giving the counts to the tasks are calculated. The auction uses the same
prices and finds the smallest sum of payments and waiting. Five profiles of waiting machines
(30/10/1, 30/30/30, 60/30/15, 100/30/10, 200/20/2), 140 cases.

| prices x | queue costs more than the auction, opus 1 to 3 units: mean, largest | orders better / worse off in the auction |
|---|---|---|
| 1 | 11.3 %, 25.5 % | 97 / 103 of 270 |
| 2 | 3.8 %, 14.7 % | 48 / 76 of 270 |
| 5 | 0.3 %, 2.8 % | 4 / 10 of 270 |
| 10 | 0 %, 0 % | 0 / 0 of 270 |

- The auction is never worse in the sum, and it is better only where capacity is scarce: with no opus
  and with 5 or 6 units the queue loses at most 0.8 %. In between the queue gives opus to whoever
  comes first, not to the order it helps most. That costs even when all orders wait equally
  (30/30/30: up to 17.9 %), because the tasks differ in what opus saves them.
- Dearer prices shrink the advantage. At 5 times the cost almost no order asks for opus any more, at
  10 times none: the price rations by itself and nothing is left to allocate. The auction pays where
  capacity is scarce at prices low enough that many want it.
- The orders are better off in the sum, not each of them. An order in the auction pays what its
  presence costs the others (pivot payment, to whoever runs the auction). With that payment the
  orders together still bear less than in the queue in 13 of the 14 scarce cases with a loss at
  prices x 1, but about as many single orders are worse off as better off (97 against 103): an order
  that would have come first in the queue loses its luck.
- Check: for 30/30/30 at prices x 1 the sums are those of the solver in trial 15 within 0.004 USD
  (3 units 0.9308 against 0.9345, 6 units 0.9044 against 0.9066; the solver counts started seconds).
- Limits: three orders and one scarce bidder; the counts of waiting machines are assumed; an order in
  the queue decides for itself and at once, it does not wait for a better turn; bidders ask cost
  times a factor and do not bid for themselves (trial 16); mean values, no spread.

## Trial 18: the scarce bidder over time (2026-12-06)

A calculation on the orders and profiles of trial 17, no runs (`zeitplan.py`, `round18/`). A flow has
a run time: its second stage is needed only when the first is done, and a scarce bidder that is busy
is free again later. So opus is no longer a number of stages per round but a number of stages it
runs at once (1, 2, 3), any number one after the other; a stage given to it may wait for it. Four
ways to fill the round: the auction with a timetable (bidder per stage and the order of opus'
stages, smallest sum of payments and waiting); list price with the whole flow booked on arrival;
list price with every stage bought when the stage before is done; and the count model of trials 4 to
17 (opus fills that many stages, nobody waits). 45 cases, means over the five profiles:

| prices x | opus at once | whole flow booked: over the auction, mean (largest) | bought by stage | count model | stages opus runs |
|---|---|---|---|---|---|
| 1 | 1 | 13.5 % (25.6 %) | 8.0 % (14.6 %) | 3.9 % (7.2 %) | 2.8 |
| 1 | 2 | 12.2 % (19.0 %) | 2.6 % (5.9 %) | 3.1 % (4.8 %) | 3.9 |
| 1 | 3 | 5.4 % (9.7 %) | 0.0 % | 1.4 % (2.9 %) | 4.3 |
| 2 | 1 | 8.5 % (16.1 %) | 4.5 % (7.7 %) | 2.1 % (5.6 %) | 1.8 |
| 2 | 2 | 2.4 % (4.0 %) | 0.2 % (0.8 %) | 1.3 % (2.3 %) | 2.7 |
| 5 | 1 | 0.9 % (3.2 %) | 0.7 % (3.2 %) | 0.7 % (3.0 %) | 1.1 |

- Time is capacity. One opus that runs one stage at a time fills 2.8 stages of the round on average,
  because the stages do not all fall into the same seconds. The count model, which gave it one
  stage, puts the round up to 7.2 % too dear.
- Buying late beats booking early. Bought stage by stage the list price loses less against the
  auction than with the whole flow booked on arrival, in 27 of 45 cases (worse in none): an order that
  books both stages blocks opus for a report it needs a minute later, while another order waits now.
- What remains for the auction is the order in which the scarce bidder takes its stages: up to
  14.6 % with one opus at prices x 1, nothing once opus runs as many stages at once as there are
  orders. Dearer prices shrink it as in trial 17.
- Check: with three stages at once nobody waits, and 30/30/30 at prices x 1 gives 0.9044 USD, the sum
  of trial 17 with 6 units.
- Limits: seconds are means until accepted, so a stage is done exactly when expected; with the spread
  of real runs buying late should gain more, which is not calculated. All orders start together; no
  order arrives later or may be put off for a discount. Three orders, one scarce bidder, cost bids.
- Corrected on 2026-12-06 (trial 23 found it): `zeitplan.py` took the stages in the order of the keys
  of `attributes.json`, which is by name, so every flow ran its report before its repair. The order
  now comes from the items of the round (`auction.json`). Figures before the correction, one opus at
  prices x 1: whole flow 9.4 % (17.7 %), by stage 6.8 % (13.6 %), count model 5.0 % (8.0 %), 2.4
  stages; buying late better in 26 of 45 cases. The statements stand, the whole flow booked on arrival
  now loses more. Trial 17 has no order of stages and is not touched.

## Trial 19: the whole order as one stage of a flow (2026-12-06)

Question of the user: a harness cuts the work into stages that can be awarded one by one; a model
that does the whole thing by itself needs no stages, and then there is nothing to auction but the
whole order. First attempt inside ase: one flow with a single agent step per task (`ganz.flow.json`
in `folge/`, `aufgaben/mahnung/`, `aufgaben/lager/`; assignments `belegung-<bidder>.folge.json`).
Probe of 9 runs (3 tasks, 3 bidders, ase cc508da, 0.68 USD by the tariff): 0 of 9 accepted.

- opus and sonnet repair and write the report, but the report names the exit code instead of the
  line of the test output: inside one agent step ase has the sub-term written before the results of
  its steps are known. haiku writes no report or changes nothing.
- So the probe measured "ase with a coarse harness", not a model with its own loop. The cause is the
  engine (data dependencies are agent steps), not the models. No series was run.

## Trial 20: the models' own agent loop (2026-12-06)

The same three tasks, the same goal texts and the same `check.sh`, but no ase: `eigen.sh` copies the
fixture and runs the model's CLI in it with its own loop (read, edit, write, search, and
`./run-tests.sh` as the only command). Probe of 9 runs (0.63 USD), then 10 runs per task and bidder:
90 runs, 30 side by side, 5.92 USD by the tariff (`eigen_auswertung.py`, `round20/eigen.json`). Next
to it the stage flows until accepted from trial 15, both stages by the same bidder (cost and seconds
per attempt divided by the rate, summed).

| task, bidder | accepted | own loop: USD (least to most), s | stage flow: USD, s | cost x | time x |
|---|---|---|---|---|---|
| mahnung, haiku | 10/10 | 0.0062 (0.0048 to 0.0101), 24.8 | 0.0378, 292.9 | 0.16 | 0.08 |
| mahnung, sonnet | 10/10 | 0.0534 (0.0435 to 0.0680), 19.7 | 0.1500, 114.2 | 0.36 | 0.17 |
| mahnung, opus | 10/10 | 0.1398 (0.1194 to 0.1622), 33.1 | 0.1626, 60.0 | 0.86 | 0.55 |
| lager, haiku | 10/10 | 0.0064 (0.0055 to 0.0088), 25.7 | 0.0119, 93.1 | 0.54 | 0.28 |
| lager, sonnet | 10/10 | 0.0618 (0.0573 to 0.0649), 21.0 | 0.1254, 98.4 | 0.49 | 0.21 |
| lager, opus | 10/10 | 0.1476 (0.1227 to 0.1713), 32.9 | 0.1158, 42.8 | 1.27 | 0.77 |
| gruss, haiku | 10/10 | 0.0047 (0.0042 to 0.0054), 18.5 | 0.0088, 70.9 | 0.53 | 0.26 |
| gruss, sonnet | 10/10 | 0.0470 (0.0402 to 0.0575), 16.3 | 0.0821, 58.5 | 0.57 | 0.28 |
| gruss, opus | 10/10 | 0.1255 (0.1114 to 0.1398), 26.5 | 0.0916, 33.7 | 1.37 | 0.79 |

- All 90 runs are accepted, haiku included. In the stage flows haiku repaired `mahnung` in 9 of 20
  runs; with its own loop it does so in 10 of 10, for 0.0062 USD in 25 seconds.
- For haiku and sonnet the own loop costs 0.16 to 0.57 times the stage flow and takes 0.08 to 0.28
  times as long. For opus it is faster (0.55 to 0.79) but not cheaper on two of three tasks (0.86,
  1.27, 1.37).
- With all three bidders accepted every time and in about the same time (16 to 33 seconds), nothing
  is left to award on these tasks: haiku does the whole order for 1/23 to 1/27 of opus' price. The
  auction of stages needs work where the small model fails or the large one is scarce, and these
  tasks are no longer such work once the model runs its own loop.
- 95 to 97 % of the tokens on the input side are cache reads here too. The CLI itself reports
  7.05 USD for the 90 runs instead of 5.92: it writes the cache for one hour (twice the input
  price), the tariff counts the five-minute write (1.25 times). Counted with the one-hour price the
  sum is 7.05 USD to the cent, for the probe 0.78 instead of 0.63.
- Limits: two things differ at once between the columns, the cut into stages and the harness (ase's
  agent step against the CLI with its own tools and system prompt), so the table does not say what
  the cut alone costs. The stage flows ran on another day, with 10 to 20 attempts per stage. Three
  small tasks with a test script; one family of models; 30 runs side by side.

## Trial 21: three larger tasks, probe only (2026-12-06)

To find work where the small model fails with its own loop: three tasks with real tests (pytest) and
an acceptance the model does not see (`aufgaben/oeffnung`, `aufgaben/lagerbuch`,
`aufgaben/zuordnung`; `goal.txt`, `check.sh`, `abnahme/`). `oeffnung`: rules such as
`Fr 22:00-01:00/60; aus 2026-12-24` to the next dates, 444 seeded cases against a reference.
`lagerbuch`: a ledger in four modules with eight seeded faults, two of them shown by the visible
tests, six only by the specification; 2631 seeded calls against the reference. `zuordnung`:
cheapest assignment under capacities where the starting code is greedy; 165 seeded cases, the
reference itself checked against brute force. Each `check.sh` rejects the fixture and accepts the
reference, and each of the eight faults of `lagerbuch` alone turns the acceptance red.

Probe with `eigen.sh` (haiku 5 runs, sonnet 1, opus 1 per task; 21 runs, 1.43 USD by the tariff):

| task | haiku: accepted, USD, s | sonnet | opus |
|---|---|---|---|
| oeffnung | 4/5, 0.0205, 107 | 1/1, 0.1279, 45 | 1/1, 0.2880, 74 |
| lagerbuch | 5/5, 0.0208, 90 | 1/1, 0.1214, 42 | 1/1, 0.3672, 86 |
| zuordnung | 5/5, 0.0097, 44 | 1/1, 0.0747, 26 | 1/1, 0.1925, 50 |

- haiku is accepted in 14 of 15 runs, also on the six faults no visible test shows. It takes 1.7 to 2.4
  times as long as sonnet and costs a sixth to an eighth. These tasks do not separate the models either.
- Single runs, no measurement; no series was run. Tasks written by hand at this size are not where
  the small model fails; the selection of tasks needs a source outside this repository.

## Trial 22: what a cut into stages has to earn (2026-12-06)

A calculation, no runs (`schnitt.py`, `round22/`). Measured: cost and seconds of a whole order by each
model's own loop (trial 20) and the share of the repair in opus' stage flow (0.86, 0.76, 0.77 of the
cost), taken as the share of the hard part. Assumed, not measured: the rate at which haiku and sonnet
get the hard part accepted (opus always does; 0 means never), and the share of work a cut adds to both
stages. A failed whole order is done again as a whole, a failed hard stage alone. Three auctions with
a timetable: whole orders only, stage lots only, both kinds of lots. Sum of payments and waiting, mean
over the five profiles of trial 17, one opus at a time:

| rate haiku, sonnet | whole orders only | gain from stage lots, cut adds 0 | adds 10 % | adds 25 % | lots opus gets |
|---|---|---|---|---|---|
| 1, 1 | 0.3635 | 0.0 % | 0.0 % | 0.0 % | 0 |
| 0.5, 0.75 | 0.5703 | 8.3 % | 0.9 % | 0.0 % | 0 |
| 0.25, 0.625 | 0.7136 | 11.5 % | 2.3 % | 0.0 % | 0 |
| 0.1, 0.55 | 0.8171 | 13.1 % | 3.5 % | 0.1 % | 0.40 |
| never, 0.5 | 0.8650 | 13.7 % | 4.0 % | 0.1 % | 0.87 |
| never, never | 1.0792 | 16.3 % | 6.0 % | 0.1 % | 3 |

- As long as every model gets the whole order accepted, a cut earns nothing: this is trial 20.
- A cut earns when the hard part fails for the cheap models, because only that part is repeated and
  the easy part goes to the cheapest model. It earns 8 to 16 % if cutting is free and almost nothing
  once the cut adds a quarter of the work. Where only opus can do the hard part, the cut pays below
  15 %, 30 % and 29 % of added work for the three tasks (no waiting, no scarcity):
  (1 + cut) x (h + (1 - h) x haiku / opus) < 1.
- The large model is hardly asked for. At a twenty-third of the price haiku with ten attempts is
  still cheaper than opus with one; opus gets less than one lot of the round until the cheap models
  never succeed. With independent attempts price alone keeps opus free.
- Scarcity adds little: with only opus able to do the hard part the cut gains 16.3 % with one opus
  at a time and 14.0 % with three (10 % added work: 6.0 % and 4.2 %).
- Against it stands the one figure measured: in the stage flows of trials 2 to 15 writing the cache
  was 38 to 41 % of the cost of a repair by opus or sonnet. If that is what a cut adds, it is above
  every break-even here.
- Limits: rates and the cost of a cut are assumed; attempts are independent, a model that fails a
  task always is the last row only; the shares of the hard part come from another harness (ase)
  than the costs (the CLI); three orders.
- Corrected on 2026-12-06 (found by the review of Gemini, `GEMINI_REVIEW_O71_20261206.md` in
  agentic-step-engine): `schnitt.py` counted the profile 30/30/30 once and the other four six times
  each (the ways of giving the counts to the tasks, without repeats), so it weighed 1/25 where the
  text says five profiles and trial 18 gives each 1/5. Every way now counts. Figures before: gain
  from stage lots 7.9 to 15.6 % (cut adds 0), 0.8 to 5.4 % (10 %), with three opus 13.8 % and 4.1 %;
  whole orders 0.3787 to 1.0727. The statements stand.

## Trial 23: orders that arrive over time (2026-12-06)

A calculation, no runs (`ankunft.py`, `round23/`). 12 orders on the stage offers of trial 15 arrive
in groups of 1, 3 or 6, a group every 15 to 120 seconds per order in it, so the load does not depend
on the size of the group; the count of waiting machines of an order is drawn (200 draws, seed 23).
One opus at a time. A list price for opus, its cost times a markup, first come first served, against
an auction held again at every event that knows nothing of later arrivals; the auction may count
opus' cost times a markup in its award (a reserve). Compared is the cost of the whole: stages at
cost plus waiting; the markup is money that changes hands.

| seconds per order | group | list at cost over auction at cost | best markup of the list | list over auction, each at its best markup |
|---|---|---|---|---|
| 15 | 1 | 2.2 % | x 3 | 0.0 % |
| 15 | 3 | 2.8 % | x 3 | 2.2 % |
| 15 | 6 | 13.2 % | x 3 | 4.2 % |
| 30 | 1 | 0.2 % | x 2 | 0.1 % |
| 30 | 3 | 9.7 % | x 3 | 4.9 % |
| 30 | 6 | 13.8 % | x 3 | 4.5 % |
| 60 | 1 | 0.0 % | x 1 | 0.0 % |
| 60 | 3 | 10.8 % | x 3 | 5.5 % |
| 60 | 6 | 13.8 % | x 3 | 4.5 % |
| 120 | 1 | 0.0 % | x 1 | 0.0 % |
| 120 | 3 | 10.8 % | x 3 | 5.5 % |
| 120 | 6 | 13.8 % | x 3 | 4.5 % |

- Orders that come one by one need no auction: with the right markup the list price is as good
  (0.0 to 0.1 %). The price does the rationing.
- Orders that come together do: the list price at its best markup stays 2.2 to 5.5 % dearer than
  the auction at its best reserve, at cost 2.8 to 13.8 %. What the auction adds is the order within
  the group, not the level of the price.
- Under steady heavy load (15 seconds per order, one by one) the auction at cost is not the best
  either: counting opus at three times its cost lowers the cost of the whole by 7.4 %, for the list
  and for the auction alike. An auction that does not see later arrivals lets opus fill up; the
  markup is the price of the room it takes from them.
- No one markup fits every load: the best is x 1 under light steady load and x 3 under heavy load or
  in groups. With x 3 for all rows the list price is 8.9 % dearer than the auction (reserve x 1.5 for
  all rows) under light steady load and 4.6 % cheaper under heavy steady load.
- Check: three orders of 30 waiting machines arriving together give 1.0287 USD, the best timetable of
  trial 18 for that case.
- Limits: the auction is a rule held again at every event (which stages go to opus, the largest count
  per second of work first), not the best timetable over all arrivals; arrivals are regular, only the
  counts are drawn; one scarce bidder, one at a time; markups from a list of seven; stage offers of
  the ase flows, not of the models' own loop.

## Trial 24: what the choice is worth, with a model run by the buyer (2026-12-06)

Question of the user: can a harness one holds oneself be valued in money against a good large model
from a provider, and not at one provider's prices only? A calculation, no runs (`wahl.py`,
`round24/`), on the lots of trial 22. Five buyers: every order to the provider's large model
(opus); the cheapest of the provider's models per order (menu); a model the buyer runs himself; a
harness of his own over the provider's models (stage lots, the cut adds 10 % of work); the harness
with the own model as a further bidder. Three orders together, payments plus waiting, for orders
whose time is dear (the profiles of trial 17) and orders whose time is cheap (one waiting machine
each).

The own model is priced as a machine, not per token: Llama3-70B on 8 x H100 at 18.32 USD per hour
with the fitted latency function of McDougall and Sankaralingam (arXiv 2609.40098, table 3; prices
of Lambda, 2026-02-09), batch 16, for the turns and tokens haiku needed in trial 20, no cache between
turns. An order then takes 54 to 81 seconds (haiku: 19 to 26) and costs 0.017 to 0.026 USD if the
machine is always busy. Assumed, not measured: it gets the hard part accepted as often as haiku.

Provider's prices x 1, large model free, USD for the three orders:

| rate haiku, sonnet | time dear: large, menu, harness | time cheap: large, menu, harness |
|---|---|---|
| 1, 1 | 0.8943, 0.3635, 0.3635 | 0.4250, 0.0263, 0.0263 |
| 0.5, 0.75 | 0.8943, 0.5703, 0.5654 | 0.4250, 0.0526, 0.0515 |
| 0.1, 0.55 | 0.8943, 0.8171, 0.7893 | 0.4250, 0.2631, 0.2357 |
| never, never | 0.8943, 0.8943, 0.8587 | 0.4250, 0.4250, 0.3778 |

- Most of the money lies in not giving everything to the large model, and that needs no harness:
  where the small models do the orders, the menu costs 41 % of the large model when time is dear and
  6 % when it is cheap. The gap closes as the small models fail and is gone when they never succeed.
- The harness is worth what trial 22 says, on top of the menu: nothing while the small models
  succeed, 3.4 to 4.0 % (time dear) and 10.4 to 11.1 % (time cheap) where they mostly or always fail
  at the hard part; with a cut that adds 25 % of work 1.5 to 2.0 % at most.
- A large model that is rationed to one order at a time costs the buyer who has nothing else 20.7 %
  more (1.0792 instead of 0.8943, time dear); if it is gone he cannot work at all. The buyer with
  the menu notices neither as long as a small model succeeds now and then (0.8171 becomes 0.8313
  without opus at a rate of 0.1). Where only the large model can do the hard part, nothing replaces
  it: neither menu nor harness nor own model.
- The own model costs what haiku costs at the provider's prices times 3.9 if its machine is always
  busy, times 15.6 at a quarter of the time and times 78 at a twentieth. It is three times as slow,
  so with dear time it is not chosen even then (prices x 10, always busy: 0.5218 with it against
  0.5321 without). With cheap time and a busy machine it caps the bill: 0.0952 USD whatever the
  provider asks, against 0.0955 for the menu at prices x 5 and 0.1820 at x 10.
- So the choice is worth, at prices x 10 and time cheap: 4.1411 (large model only), 0.1820 (menu),
  0.0952 (own model, busy machine). The own model is an insurance against the price, at the premium
  of a machine that must be kept busy; it insures neither against slowness nor against tasks it
  cannot do.
- Limits: that a Llama3-70B does these tasks as often as haiku is assumed and unlikely to hold; the
  latency function was fitted for contexts up to 8192 tokens and is used at 13 000 to 17 000; the
  context per turn is that of the provider's CLI; staff, power beyond the rental price and the cost
  of building a harness are not counted; one hardware price from one source; rates and cut as in
  trial 22.
- Corrected on 2026-12-06 with trial 22 (the same weighting of the profiles in `wahl.py`): only the
  figures for dear time change. Before: large 0.9182, menu 0.3787 to 0.9182, harness 0.3787 to
  0.8823; harness over menu 3.3 to 3.9 %; rationed large model 16.8 % (1.0727); 0.8403 and 0.8574;
  0.5375 and 0.5499. The review also questions that the whole duration, prefill included, is divided
  by the batch: that is formula 5 of the source, kept here, and makes the own model cheap.

## Other agents on the same tasks: `fremd.sh` (2026-12-06)

`agents/fremd.sh N OUT TASK NAME CMD [ARG...]` runs any agent command in a copy of `TASK/fixture`
and checks it with `TASK/check.sh`, for agents this repository has no CLI for (another vendor, an
open model). The goal of `TASK/goal.txt` replaces every argument `{goal}`, or is appended. Runs one
after the other and keeps `stdout.txt`, `stderr.txt`, `seconds.txt`, `exit.txt`, `check.txt` and
the work copy under `OUT/<name>/run-<i>`. No measurement yet: it is the tool for the request
`GEMINI_REVIEW_O71_20261206.md` in agentic-step-engine (a small and a large Gemini model through
the CLI on the user's machine).

Tried with three stand-ins on `aufgaben/oeffnung`: one that copies the reference (check ok), one
that does nothing (check fail: "run-tests.sh still red"), one that does not exist (exit 127, script
exit 1). A second start under the same name is refused, and so is a start without `tools/lauf.sh`.

The four run scripts (`belegung.sh`, `bis-abnahme.sh`, `eigen.sh`, `fremd.sh`) start only with
`ASE_KOSTEN` set to the cost told to the user before the start (also for a single probe run). Tried
without it: each ends with exit 2 and the hint; with it `fremd.sh` runs as before (check ok).

## Check of the theory sketch: `theorie/probe.py` (2026-12-06)

`python3 agents/theorie/probe.py agents/theorie/probe.json` checks the three statements of
`knowledge/o71/theorie.md` (agentic-step-engine) on 300 drawn instances of 2 to 6 orders on one
scarce place, in exact fractions: the loss of any order of service against the order by w/t as a sum
over the pairs served the wrong way round (against the cost of every permutation), the mean loss of
a random queue (against the mean over all permutations), and that paying the delay caused to the
later orders makes the true report of the waiting cost a best reply (47 280 misreports). No
deviation. Counter-checks, each red: payment with t[j] for t[i] (4387 misreports pay), factor a
third for a half (300 of 300), order by w instead of w/t (202 of 300). No model calls, no trial.

## Trial 25: is there an equilibrium of pay-as-bid? (`gleichgewicht.py`, 2026-12-06)

A calculation on the four rounds of trial 16, no runs (`gleichgewicht.py RUNDE OUT`, `round25/`).
Trial 16 let a bidder change one price at a time and could not say whether its rest was an
equilibrium. Here a bidder knows the round and the other bids and changes all six prices at once:
for every set of stages it could win, a linear programme finds the highest prices that still win
exactly that set (a step of 0.0001 USD below the point of indifference), and the solver confirms the
reply. A profile counts as an equilibrium when no bidder gains more than 0.0002 USD by its best
reply. Turns of best replies run in all six orders of the bidders, 150 turns at most.

| round | bids at cost | saving rule | best replies | equilibrium |
|---|---|---|---|---|
| 1 waiting machine | 0.0585 | 0.3160 | rest after 2 turns in all six orders, 0.3153 | yes |
| 10 waiting machines | 0.1814 | 0.3183 | rest after 2 turns in all six orders, 0.3163 | yes |
| 30 waiting machines | 0.3701 | 0.7005 | no rest in 150 turns; cut off at 0.7070 or 0.5384 | none found |
| 30 waiting machines, 3 units of opus | 0.3431 | 0.7026 | no rest in 150 turns; cut off between 0.2248 and 0.7589 | none found |

- With little waiting there is an equilibrium, it keeps the assignment of the bids at cost and pays
  what the saving rule pays, less the steps of underbidding (0.3153 against 0.3160 and 0.3163
  against 0.3183 USD). Paying the bid and paying the saving are the same thing there.
- With 30 waiting machines the turns do not come to rest in any order. The payments at the cut-off
  depend on who moved last and reach from a third of the saving rule to above it (0.2248 to
  0.7589 against 0.7026 USD with scarce opus); in half of the orders the assignment is no longer
  the one of the bids at cost. No equilibrium in pure prices was found; that none exists is not
  shown.
- The reason is in the bid language, not in the bidders: a price per stage, while the waiting of an
  order counts in started seconds over both of its stages. The worth of one stage to the buyer
  depends on who gets the other one, and a bidder cannot say that with six separate prices. In the
  round with 30 waiting machines the best reply of opus to bids at cost gives up the assignment of
  the bids at cost (margin 0.3286 against a saving of 0.3304 USD), and haiku then gains by
  replying again.
- The savings of the saving rule lie in the core in all four rounds (no group of bidders and the
  buyer does better without the rest). The saving rule has a stable outcome where paying the bid
  has none found.
- For the paper this is a counterexample, not an equilibrium result: prices per stage under
  complementary stages need not have a resting point, which speaks for a payment rule that does
  not ask the bidders to guess (trial 14, `knowledge/o71/theorie.md`).
- Checked another way: the payments at cost and the saving rule are the figures of trial 16, which
  come from `eigennutz.py` and `abrechnung.py` (0.0585, 0.1814, 0.3701, 0.3431 and 0.3160, 0.3183,
  0.7005, 0.7026). The test for an equilibrium says yes on the two small rounds and no on the two
  large ones, so both answers occur on real cases.
- Limits: complete information, one round, pure prices only (no mixed bids); best replies in steps
  of 0.0001 USD, gains below 0.0002 USD count as none; 150 turns; a bidder that wins nothing and
  cannot gain returns to its cost. A different rule of turns could come to rest where this one
  does not.

## Trial 26: a priority menu against the queue and the best order (2026-12-06)

The review of Gemini (`GEMINI_REVIEW_O71_20261206.md` in agentic-step-engine, question 4) asks for
the opponent providers sell today: a menu of priority classes. A calculation, no runs (`menue.py`,
`round26/`), in the model of `knowledge/o71/theorie.md`: one scarce place, n orders present
together, an order holds the place for the seconds opus needed for a whole order in trial 20 (drawn
between a task's fastest and slowest run) and waits at the cost of its waiting machines. The queue
serves in random order; the best order is by waiting cost per second (what an auction with the
payment of the delay does); a menu of K classes cuts the orders on that ratio and serves a class in
random order. "Own" cuts are the best for the orders present, "fixed" cuts are chosen once on 1000
draws and used unchanged on 1000 others, for 3, 6 and 12 orders alike. Counts of waiting machines:
wide (those of trial 23, 1 to 200) and narrow (10 to 30).

| counts | orders | queue over best order (waiting cost) | 2 classes remove: own, fixed | 3 classes | 4 classes |
|---|---|---|---|---|---|
| wide | 3 | 46.7 % | 89.3 %, 52.9 % | 100 %, 77.0 % | 100 %, 84.6 % |
| wide | 6 | 81.3 % | 82.0 %, 68.0 % | 94.8 %, 85.4 % | 98.5 %, 91.2 % |
| wide | 12 | 111.1 % | 78.7 %, 74.8 % | 92.0 %, 88.1 % | 96.5 %, 93.6 % |
| narrow | 3 | 15.4 % | 86.9 %, 66.4 % | 100 %, 80.8 % | 100 %, 88.4 % |
| narrow | 6 | 22.0 % | 79.1 %, 71.9 % | 93.4 %, 86.4 % | 97.8 %, 92.6 % |
| narrow | 12 | 27.1 % | 76.4 %, 73.7 % | 90.7 %, 87.9 % | 95.5 %, 93.5 % |

- A posted menu takes most of what the best order has over the queue: 52.9 to 74.8 % with two
  classes, 77.0 to 88.1 % with three, 84.6 to 93.6 % with four (fixed cuts, on draws the cuts were
  not chosen on; standard errors of the means at most 1.1 points for the queue and 0.4 for the menus
  of 12 orders, see `menue.json`). What is left for an auction over a menu of three classes is 12 to
  23 % of the queue's loss.
- A menu fits a full house better than a small one: fixed cuts lose most against the best cuts
  when few orders are present (3 orders, two classes: 52.9 against 89.3 %), because the same cuts
  must serve every load. This is the finding of trial 23 (the right markup depends on the load) for
  menus.
- The spread of the time values sets the size of the whole question: the queue costs 15 to 27 %
  more waiting than the best order with narrow counts and 47 to 111 % with wide ones. The share a
  menu removes hardly depends on it.
- Checks, each against a second way, on 200 drawn instances: the formula for the queue against all
  permutations; the best cuts against every way of cutting; as many classes as orders lose nothing;
  one class is the queue. Counter-checks, each red with "checks FAILED": a third for a half in the
  formula, 0.9 on the loss inside a class, order by waiting cost instead of waiting cost per second.
- Limits: waiting cost only, no payments and no choice among models; all orders present together;
  that an order picks the class of its ratio is assumed, the prices that make it do so are not
  calculated; the counts of waiting machines are assumed; one scarce place; no stages.

## Trial 27: the duration of an order is not known (2026-12-06)

A calculation, no runs (`dauer.py`, `round27/`), in the model of trial 26. New: nobody knows how long
an order holds the scarce place. Known is its expected duration (opus' whole orders of trial 20, as
in trial 26); the realised duration is the expected times a factor with mean 1 (lognormal, the
coefficient of variation 0 to 2 is assumed). Served by falling waiting cost per expected second.

Part 1, what not knowing costs. "Clairvoyant" serves by the realised durations, a bound nobody can
reach. Shares of the expected cost of waiting when serving by the expected duration:

| counts of waiting machines, orders | queue costs more | clairvoyant costs less, variation 0.25 / 0.5 / 1 / 2 | serving by the expectation covers of the way from the queue to clairvoyant |
|---|---|---|---|
| wide, 3 | 47.5 % | 0.6 / 2.4 / 6.4 / 12.4 % | 96.8 / 91.5 / 83.2 / 75.2 % |
| wide, 6 | 81.8 % | 1.3 / 4.4 / 11.7 / 22.1 % | 97.7 / 93.2 / 84.9 / 76.3 % |
| wide, 12 | 111.8 % | 1.8 / 6.0 / 16.3 / 30.8 % | 98.2 / 94.2 / 86.1 / 77.0 % |
| narrow, 3 | 15.0 % | 1.8 / 5.8 / 13.9 / 23.0 % | 84.0 / 67.3 / 49.7 / 39.3 % |
| narrow, 6 | 22.4 % | 2.9 / 9.1 / 21.1 / 36.0 % | 86.6 / 69.2 / 50.5 / 38.4 % |
| narrow, 12 | 27.0 % | 3.6 / 11.3 / 26.4 / 43.8 % | 87.6 / 69.8 / 50.2 / 38.2 % |

- Where the time values differ widely, the report of the time value carries most of what there is
  to gain even when the duration varies as much as its mean (83.2 to 86.1 %).
- Where the time values are close, the unknown duration is the larger part from a variation of 1
  on (about half, 49.7 to 50.5 %). There the gain lies in learning the duration (interrupting an
  order that runs long), not in the report of the time value. Interrupting is not calculated.
- The loss of the queue does not depend on the variation: an order that does not look at the
  durations costs in expectation what it costs with the expected durations.

Part 2, incentives when an order reports its time value and its expected duration (300 small
cases, exact in fractions, the order counts its expected waiting plus its expected payment):

| the order pays for | misreports that gain | cases with a gain | largest gain |
|---|---|---|---|
| its realised duration times the time value of the orders after it | 0 of 43 050 | 0 of 300 | |
| its reported duration times the same sum | 11 158 of 43 050 | 296 of 300 | 71.4 % of the own cost |

- Charged on the reported duration, an order reports itself short, moves ahead and pays less.
  Charged on what it really held, the truthful report of both is best in expectation: the payment
  rule of trial 14 carries over to unknown durations if it is settled after the run.
- That needs no model of the provider for the duration of a single order beyond the report; whether
  an order can report its expected duration at all (it would have to know its task) is open.
- Checked another way: without variation clairvoyant gains nothing; the formula of the queue
  against all permutations; the loss of the queue (47.5, 81.8, 111.8, 15.0, 22.4, 27.0 %) against
  trial 26 on other draws (46.7, 81.3, 111.1, 15.4, 22.0, 27.1 %); a case by hand (in the docstring).
  Counter-checks: payment on the reported duration in place of the realised one (11 158 gains, the
  hand case fails), a factor that varies where none should, the formula of the queue with a third:
  each ends with "checks FAILED".
- Limits: orders are risk neutral, yet the payment now varies with the run; no interrupting; the
  shape of the variation is assumed and the same for all orders; all orders present at once; the
  measured runs of trial 20 vary far less than this (25.6 to 40.9 s around 33.1 s for one task),
  the wide variation stands for tasks from outside, which are not measured yet.

## Trial 28: three payment rules on the same clearings of the exchange (2026-12-06)

A calculation, no runs (`regeln.py`, `round28/`), on the branch `boerse`. The exchange clears the
bids of suppliers (LESS) and the orders of buyers (`auction/exchange.py`); `auction/settle.py`
states what the buyers pay under three rules. Suppliers are paid their bids under all three.

- `pivot`: a buyer pays what its presence costs everybody else.
- `pay-as-bid`: a buyer pays all its orders are worth to it as stated.
- `pivot-covered`: pivot, and where that does not cover the suppliers, the shortfall on top, shared
  in proportion to what pivot leaves each buyer. Ends at exactly nothing in such a round.

150 random rounds for each of three sizes of the quantity discount of one supplier (rounds without
an award left out): none; 1 to 4 minor units a unit; 10 to 40 % of its cheaper price. Two or three
buyers with one or two orders. For every buyer a grid of other statements: all its worths times
0.1 to 0.9, 1.2, 2; its costs of waiting or of being late times 0, 0.5, 2. A gain is measured with
the buyer's own worth at the times of the clearing its statement brings about.

| discount | rounds, discount applied | rule | rounds short | left to the exchange, of the payments to the suppliers | buyers with a statement that gains | sum of the best gains, of the surplus | largest gain | surplus lost at the best statements |
|---|---|---|---|---|---|---|---|---|
| none | 144, 0 | pivot | 0 | 11.1 % | 0 of 364 | 0 | 0 | 0 |
| | | pay-as-bid | 0 | 245.0 % | 278 of 364 | 83.1 % | 2528 | 2.6 % |
| | | pivot-covered | 0 | 11.1 % | 0 of 364 | 0 | 0 | 0 |
| 1 to 4 a unit | 142, 57 | pivot | 28 | 7.0 % | 0 of 364 | 0 | 0 | 0 |
| | | pay-as-bid | 0 | 259.7 % | 272 of 364 | 84.5 % | 1984 | 1.6 % |
| | | pivot-covered | 0 | 7.3 % | 54 of 364 | 0.1 % | 9 | 0 (of 214205) |
| 10 to 40 % | 146, 84 | pivot | 42 | 1.0 % | 0 of 362 | 0 | 0 | 0 |
| | | pay-as-bid | 0 | 255.2 % | 294 of 362 | 86.8 % | 2338 | 2.9 % |
| | | pivot-covered | 0 | 5.4 % | 99 of 362 | 1.3 % | 206 | 12 of 232647 |

- Under pivot no statement of the grid gains, and without a discount the exchange is never short.
  With a discount it is short in 28 of 57 and 42 of 84 rounds where the discount applied; over all
  rounds of the large discount it keeps 1.0 % of what the suppliers get.
- Under pay-as-bid the exchange keeps the whole surplus if everybody states its worth, and nobody
  does: 272 to 294 of the buyers gain by stating something else, and the best statements together
  take 83.1 to 86.8 % of the surplus. What the exchange would really keep there is not calculated
  (that needs a resting point of all buyers, as in trial 25 for the suppliers).
- Covering the shortfall costs little of the property of pivot in these rounds: with the large
  discount 99 of 362 buyers have a statement that gains, the best gains together are 1.3 % of the
  surplus (3140 of 232647), and the clearings they bring about lose 12 of 232647.
- Limits: one buyer deviates at a time and only on the grid; the suppliers' bids are fixed (they
  gain by asking for more under every rule here); rounds are small and drawn, not measured; the
  share rule is one of many ways to spread a shortfall.

Checks (L#27): under pivot no statement gains, as the search of `tests/test_settle.py` found on
other rounds and other statements; a buyer alone with a report worth 500 at a price of 100 gains
350 under pay-as-bid by stating 150 (by hand: it pays 150 instead of 500); pivot-covered ends at
nothing in every round where pivot is short; the rules run in the order of a list. The hand cases
of the two new rules are in `tests/test_settle.py`.

## Trial 29: a first application of the exchange, calibrated on published runs (2026-12-06)

A calculation, no runs (`metr_tabelle.py`, `anwendung.py`, `round29/`), on the branch `boerse`.

From outside: the published runs of METR (`reports/time-horizon-1-1/data/raw/runs.jsonl` of
`github.com/METR/eval-analysis-public`, 24 008 runs, sha256 `609f904f…` in `round29/tabelle.json`;
the runs are not in this repository, only sums per class and model). Two models as suppliers,
four classes of tasks by the time a human needs, SWAA left out:

| class (human minutes) | tasks | human cost, median | gross (Claude Opus 4.6): runs, accepted, tokens a run | klein (Claude 3.7 Sonnet): runs, accepted, tokens a run |
|---|---|---|---|---|
| k1 (under 15) | 53 | 14.36 USD | 317, 91.8 %, 43 412 | 212, 83.0 %, 108 211 |
| k2 (15 to 60) | 36 | 69.14 USD | 216, 96.3 %, 127 197 | 143, 76.2 %, 295 929 |
| k3 (60 to 240) | 18 | 222.49 USD | 109, 70.6 %, 2 382 920 | 71, 35.2 %, 472 836 |
| k4 (from 240) | 55 | 1 148.88 USD | 353, 56.1 %, 4 585 159 | 221, 13.6 %, 1 236 745 |

Assumed (`round29/spec.json`), not measured:
- 5 and 3 USD a million tokens (one price for all tokens of a run; the data has no cost);
- the time of a run is its tokens at 100 a second. The durations in the data are not service times
  (a single short answer of GPT-4o takes 1146 to 1166 s there); Elmachtoub, Kanoria and Tan
  (arXiv 2610.33334, section 7) make the same kind of assumption with cost;
- a supplier is paid on acceptance and asks price of a run / share accepted; a buyer waits time of
  a run / share accepted. That gives, in cents and seconds until accepted: gross 24 / 472,
  67 / 1 320, 1 687 / 33 732, 4 088 / 81 745; klein 40 / 1 303, 117 / 3 882, 403 / 13 428,
  2 734 / 91 107 (whole seconds);
- 4 buyers with 3 orders each, classes drawn by their number of tasks; an order is worth 1 to 20 %
  of what a human costs; waiting costs 1, 3, 10, 30 or 100 cents a minute ("weit") or 8, 10 or 12
  ("eng");
- the large model has 3, 6 or 12 places (a place is one order of any class, however long it runs);
- both suppliers give 0, 10 or 30 % off every unit of a class from 3 units of that class on.

Compared on the same orders, 100 rounds for each of the 18 settings: the exchange (one clearing),
and a purchase in turn (orders come in a drawn order, each takes what leaves it most at list
prices while places last; the suppliers are paid what their bids ask for the quantities that came
about, discounts included).

| waiting | places | discount | surplus of the exchange over the purchase in turn | orders done, exchange / in turn, of 1200 | rounds where pivot is short | left to the exchange under pivot, of the payments to the suppliers | under pivot-covered |
|---|---|---|---|---|---|---|---|
| weit | 3 | 0 / 10 / 30 % | +0.7 / +1.1 / +1.9 % | 519/525, 538/540, 563/539 | 0 / 27 / 36 | 1.7 / −1.8 / −14.6 % | 1.7 / 1.5 / 1.7 % |
| weit | 6 | 0 / 10 / 30 % | +0.0 / +0.4 / +0.9 % | 530/531, 567/560, 599/575 | 0 / 55 / 56 | 0.1 / −3.5 / −9.7 % | 0.1 / 0.2 / 0.1 % |
| weit | 12 | 0 / 10 / 30 % | 0 / +0.2 / +0.6 % | 560/560, 583/576, 605/589 | 0 / 58 / 60 | 0.0 / −3.7 / −15.7 % | 0 |
| eng | 3 | 0 / 10 / 30 % | +6.3 / +5.5 / +12.4 % | 457/521, 452/498, 461/508 | 0 / 11 / 24 | 8.3 / 5.3 / −7.0 % | 8.3 / 6.4 / 5.8 % |
| eng | 6 | 0 / 10 / 30 % | +1.3 / +2.2 / +11.0 % | 606/623, 606/620, 641/654 | 0 / 58 / 59 | 1.2 / −2.4 / −9.9 % | 1.2 / 0.9 / 1.0 % |
| eng | 12 | 0 / 10 / 30 % | 0 / +1.9 / +9.5 % | 646/646, 664/659, 704/670 | 0 / 64 / 76 | 0.0 / −3.9 / −12.6 % | 0 |

- With places for everybody and no discount nothing couples the orders, and the exchange gains
  nothing (the surpluses are equal to the cent). Coordination pays where places are scarce or a
  discount needs several orders together: up to 12.4 % of the surplus here.
- Where the time values are close ("eng") the purchase in turn does more orders with scarce
  places (521 against 457) and has less of it: orders take a place that are worth little more
  than they cost. Why the gain is larger there than with wide time values is not examined.
- Without a discount the pivot rule leaves the exchange something (0 to 8.3 %); with a discount
  it is short in 11 to 76 of 100 rounds, over all rounds by up to 15.7 % of what the suppliers
  get at 30 %. Sharing the shortfall brings every round to at least nothing.
- No payment of a buyer was below nothing in these rounds.
- Limits: everything under "assumed"; each setting has its own drawn orders, so differences between
  rows carry the draw (the surplus at 12 places is not monotone in the discount); a place is not a
  time; no stages (a workflow is one stage here); two suppliers whose bids are fixed.

Checks (L#27): one order of the smallest class alone gives the surplus computed by hand from the
table (143 − 24 − 8 started minutes at 10 = 39; at klein −117); with places for every order and no
discount the exchange and the purchase in turn agree in 20 rounds of the probe and in all 200
rounds of those settings; in every round the clearing is at least as good as the purchase in turn.

That last check found a defect of the clearing. With runs of hours the rows of the waiting steps
had coefficients near 1e8 next to 1, and the solver reported clearings as optimal that were not: in
56 of the 1800 rounds the purchase in turn was better, and on the smallest such case (seven orders)
trying every assignment gave 29144 against the 28372 of the clearing. `check-clearing` cannot see
that, it does not check optimality. Cause tested, not only supposed: with the rows divided by the
step the same case gives 29144, with presolve off too. Fixed in `auction/exchange.py` (8d1a847)
with a test against trying every assignment at long times; trial 28 computed again is unchanged
to the byte. The table above is from after the fix.

## Trial 30: the application with places, against a queue at list prices (2026-12-06)

A calculation, no runs (`anwendung_plaetze.py`, `round30/`), on the branch `boerse`. Table,
assumptions and drawn orders are those of trial 29. New: the large model has 1, 3 or 12 places
(`places` on its capacity, step 6 of the exchange); an order there waits until a place is free, and
the clearing decides the order on the places. Compared with a queue at list prices: the orders come
in a drawn order, each takes what leaves it most (at the large model behind those already there),
or stays undone. 50 rounds for each setting, 12 orders a round.

| waiting | places | discount | surplus of the exchange over the queue | orders done, exchange / queue, of 600 | orders that wait for a place | rounds where pivot is short, of 50 | left to the exchange under pivot / pivot-covered, of the payments to the suppliers |
|---|---|---|---|---|---|---|---|
| weit | 1 | 0 / 30 % | +0.5 / +1.2 % | 243/246, 261/246 | 65 / 67 | 0 / 13 | 2.1 / −7.2 %; 2.1 / 1.4 % |
| weit | 3 | 0 / 30 % | +0.4 / +1.1 % | 275/272, 297/282 | 48 / 57 | 0 / 25 | 1.0 / −13.5 %; 1.0 / 0.6 % |
| weit | 12 | 0 / 30 % | 0 / +0.5 % | 265/265, 325/319 | 0 / 0 | 0 / 33 | 0.0 / −16.6 %; 0 / 0 |
| eng | 1 | 0 / 30 % | +2.8 / +4.8 % | 200/226, 210/227 | 64 / 64 | 0 / 5 | 8.9 / 2.4 %; 8.9 / 9.4 % |
| eng | 3 | 0 / 30 % | +1.4 / +9.0 % | 255/279, 279/293 | 44 / 80 | 0 / 11 | 5.2 / −14.2 %; 5.2 / 3.9 % |
| eng | 12 | 0 / 30 % | 0 / +10.7 % | 323/323, 354/335 | 0 / 0 | 0 / 38 | 0.0 / −13.0 %; 0 / 0 |

- Against a queue the order on the places alone is worth little here: 0.4 to 2.8 % of the surplus
  without a discount. The larger part comes with the discount, which needs several orders of a
  class at one supplier (up to 10.7 %, also with a place for everybody).
- As in trial 29 the pivot rule leaves the exchange something without a discount (0 to 8.9 %) and
  is short with it (5 to 38 of 50 rounds); sharing the shortfall brings every round to at least
  nothing.
- Limits as in trial 29, except that a place is now a time. Still one stage a workflow, so the
  order of stages within an order is not exercised here (it is in `tests/test_places.py`); the
  queue is one drawn order of arrival with everything known at the start of the round, no
  arrivals over time.

Checks (L#27, L#33): in all 600 rounds the clearing has status optimal (the surplus from the exact
times is the one the solver counted), passes `check_clearing`, and is at least as good as the
queue; with 12 places the sums of the surplus are those of the first 50 rounds of trial 29 with 12
units, computed anew with the script of trial 29 (weit 597525 and 786950, eng 289906 and 329037 at
0 and 30 %); with 12 places and no discount the queue has the surplus of the exchange.

A first run stopped at once: `places` was limited to 4 and the setting with 12 was refused. The
limit is 16 now.

## Trial 31: several orders in one session, the economy of scale measured (2026-12-06)

Trials 29 and 30 set a quantity discount of 10 or 30 %; nothing in this series had measured one.
Here it is measured for the cheapest way a supplier can serve several orders at once: one session
of the model's own loop does 2 or 4 orders one after another (`mehrere.sh`: the work directory
holds `auftrag-1` to `auftrag-<j>`, each a copy of a fixture; the goal lists the orders with the
goal text of trial 20; each is checked with its task's `check.sh`). Tasks, models, tools and tariff
as in trial 20; the base of a session is the sum of the mean single runs of its orders there
(`round20/eigen.json`). Per bidder 5 sessions of 2 and 5 of 4 orders, the tasks in turn (ml, lg,
gm, ml, lg; mlgm, lgml, gmlg, mlgm, lgml), 5 sessions side by side: 20 sessions, 60 orders, 3.93 USD
by the tariff; two probes of two sessions each 0.65 USD (by the CLI's count 4.62 and 0.78 USD,
together 5.39 USD of the 14 USD named before). `mehrere_auswertung.py`, `round31/mehrere.json`.

| bidder, orders a session | orders accepted | cost over base (least to most) | seconds over base | USD, s an order | turns (single runs summed) |
|---|---|---|---|---|---|
| sonnet, 2 | 10/10 | 0.753 (0.645 to 0.863) | 0.613 | 0.0413, 11.8 | 15.0 (17.2) |
| sonnet, 4 | 20/20 | 0.655 (0.615 to 0.693) | 0.568 | 0.0356, 10.9 | 26.2 (34.2) |
| opus, 2, the 4 complete sessions | 8/8 | 0.767 (0.658 to 0.859) | 0.678 | | 20.0 (20.9) |
| opus, 2, all 5 | 8/10 | 0.712 (0.495 to 0.859) | 0.632 | 0.0993, 19.8 | |
| opus, 4 | 20/20 | 0.656 (0.627 to 0.684) | 0.542 | 0.0907, 16.8 | 39.8 (40.9) |

A line through the complete sessions (session = fixed part + orders × part per order):

| bidder | fixed part a session | per order | one order by the line | single run in trial 20 | ratio |
|---|---|---|---|---|---|
| sonnet, USD | 0.0227 | 0.0300 | 0.0526 | 0.0541 | 0.973 |
| opus, USD | 0.0681 | 0.0737 | 0.1418 | 0.1376 | 1.030 |
| sonnet, s | 3.64 | 9.95 | 13.59 | 19.0 | 0.715 |
| opus, s | 18.32 | 12.24 | 30.56 | 30.83 | 0.991 |

- There is an economy of scale in cost, and it has the shape of a fixed part per session: two
  orders in one session cost about a quarter less than two single runs, four about a third less
  (0.655 and 0.656). The line through 2 and 4 orders gives the cost of a single run of trial 20
  to 3 % for both models; this is the check from a second way. The fixed part is 43 % (sonnet) and
  48 % (opus) of a single run. The discount of 30 % in trials 29 and 30 is therefore not too large
  for tasks of this size; 10 % is too small already at two orders.
- Where it comes from, as far as the counts show: the session writes less to the cache than the
  single runs together (sonnet, 4 orders: 16 273 tokens against about 30 000) and, for sonnet,
  needs fewer turns. Which part is the shared start of the session and which the model learning
  the pattern of the tasks is not separated here (the three tasks have the same goal text).
- Time: the ratios are below those of the cost, but for sonnet the line gives 13.6 s for one order
  against 19.0 s measured in trial 20. So for sonnet the two series do not lie on one line in time;
  a guess is the load (30 runs side by side then, 5 now), not tested. The time ratios for sonnet
  are not a finding; for opus the line fits (0.991).
- A session fails as a whole: in one opus session of 2 orders the model stopped at the first order
  and asked back (it had used a command that was not released and would not go on), so both orders
  were lost. 1 of 20 sessions; no rate from that. A supplier who bundles carries this risk.
- Limits: tasks of 16 to 33 s; one kind of task; the orders of a session share a context, which
  between different buyers is a question of confidentiality that is not looked at here; the goal
  of a session has one sentence more than that of trial 20 (which command is released, see below).

Probes: the first (sonnet and opus, 2 orders) ended with sonnet failing both orders: it called the
tests with `cd` or an absolute path, and only `./auftrag-<k>/run-tests.sh` was released. The goal
now says so and the absolute path is released as well; the second probe passed 4 of 4. `check.sh`
has thus seen a failed and a passed session before the series (L#13).

Checks (L#27): for every session the cost with the cache write at twice the input price is the
cost the CLI reports (to 0.0005 USD; the script stops if not). By hand, sonnet 2 orders session 3:
18 × 2 + 2690 × 10 + 228 864 × 0.1 + 9776 × 2.5 = 74 262.4 USD per million, 0.0743 USD as in the
file. The line above reproduces trial 20 in cost.

## Trial 32: the applications of trials 29 and 30 with the measured line (2026-12-06)

The same calculations as trials 29 and 30, but the quantity discount is no longer 10 or 30 % from
the third order: it is the line of trial 31. The list price is one order alone; every further
order of the same class at the same supplier costs the list price less the fixed part of a
session, 48 % for the large model and 43 % for the small one (`fixedSharePct` in
`round32/spec.json`; in LESS an `IncrementalDiscount` above 1). Everything else as before, same
seed. `round32/anwendung.json` (as trial 29, 100 rounds a setting), `round32/plaetze.json` (as
trial 30, 50 rounds a setting). A calculation, no runs.

Exchange against purchase in turn at list prices (units of the large model, as trial 29):

| waiting | units | more surplus, none / measured | rounds with a discount | pivot: rounds short of 100, balance of supplier payments | shortfall shared |
|---|---|---|---|---|---|
| weit | 3 | +0.7 / +2.0 % | 96 | 64, −11.7 % | 1.2 % |
| weit | 6 | +0.0 / +1.6 % | 98 | 90, −12.8 % | 0.1 % |
| weit | 12 | 0 / +1.0 % | 98 | 94, −11.8 % | 0.0 % |
| eng | 3 | +6.3 / +10.6 % | 95 | 33, 3.3 % | 8.4 % |
| eng | 6 | +1.3 / +11.9 % | 99 | 81, −10.4 % | 0.9 % |
| eng | 12 | 0 / +9.7 % | 97 | 94, −16.1 % | 0.0 % |

Exchange with places against a queue at list prices (as trial 30):

| waiting | places | more surplus, none / measured | pivot: rounds short of 50, balance | shortfall shared |
|---|---|---|---|---|
| weit | 1 | +0.5 / +1.6 % | 29, −11.6 % | 1.1 % |
| weit | 3 | +0.4 / +1.4 % | 29, −11.6 % | 0.3 % |
| weit | 12 | 0 / +0.8 % | 46, −11.6 % | 0.0 % |
| eng | 1 | +2.8 / +2.4 % | 14, 0.3 % | 7.9 % |
| eng | 3 | +1.4 / +4.0 % | 14, 2.8 % | 7.9 % |
| eng | 12 | 0 / +10.5 % | 48, −19.1 % | 0.0 % |

- With the measured line the discount applies in nearly every round (95 to 99 of 100), because it
  starts at the second order of a class, not the third. The advantage of the exchange stays in the
  range of the set 30 %: up to 11.9 % (trial 29: up to 12.4 %) and up to 10.5 % with places
  (trial 30: up to 10.7 %), large where waiting is dear and places are many, 0.8 to 2.0 % where
  waiting costs differ widely.
- The tension is sharper, not weaker: under the pivot rule the buyers' payments fall short of the
  suppliers' in 33 to 94 of 100 rounds (14 to 48 of 50 with places), up to 16.1 and 19.1 % of what
  the suppliers get. Sharing the shortfall ends at nothing or above in every round.
- Limits: the line is measured on tasks of 16 to 33 s and sessions of 2 and 4 orders; here it is
  used for all four classes (up to hours of human time) and for up to 12 orders, which is beyond
  what was measured. A fixed part that is smaller for long tasks would bring the numbers towards
  those without a discount. The other limits of trials 29 and 30 stand.

Checks (L#27, L#33): the rows without a discount are those of trials 29 and 30, field by field
(same seed); the measured line by hand in the probes: j orders of the largest class cost
j × price − (j − 1) × fixed part for j = 1 to 4 and both suppliers (4088 and 1962, 2734 and 1175
cents); every clearing optimal, passes `check_clearing` and is at least as good as the purchase in
turn or the queue. The calculation with places took 28 minutes against 15 in trial 30.

## Trial 33: workflows of two stages and orders that arrive over time (2026-12-06)

The application of trials 29 to 32 with what was missing in it. An order is now a workflow of two
stages: two different classes of the table one after the other, each stage at the supplier the
clearing picks, the second starting when the first has ended; the large model has 1 or 3 places.
And the orders arrive within a window of W minutes. The exchange collects until the end of the
window and clears once; what an order waited until then is sunk, so the clearing is the same for
every W, and the surplus of the exchange is that of the clearing less the waiting of every order
from its arrival to the end of the window (served or not). Against it a queue that serves every
order on arrival at list prices: of the four ways to give the two stages to the two suppliers it
takes the one that leaves the order most. 3 buyers with 2 orders each (12 stages a round), 100
rounds a setting, discount none or the measured line of trial 31, otherwise the assumptions of
trial 32. `anwendung_ablauf.py`, `round33/spec.json`, `round33/ablauf.json`. A calculation, no runs.

Surplus of the exchange over the queue, by the length of the window:

| waiting | places | discount | at once | 1 min | 5 min | 15 min | 60 min | pivot: rounds short, balance |
|---|---|---|---|---|---|---|---|---|
| weit | 1 | none | +0.6 % | −0.6 % | −3.1 % | −9.3 % | −36.7 % | 0, 0.8 % |
| weit | 1 | measured | +1.8 % | +0.8 % | −1.6 % | −7.3 % | −32.8 % | 67, −13.3 % |
| weit | 3 | none | +0.2 % | −0.9 % | −3.2 % | −8.9 % | −34.3 % | 0, 0.1 % |
| weit | 3 | measured | +1.6 % | +0.4 % | −1.6 % | −7.2 % | −32.4 % | 73, −11.4 % |
| eng | 1 | none | +4.3 % | +2.6 % | −1.0 % | −9.8 % | −48.8 % | 0, 5.7 % |
| eng | 1 | measured | +6.7 % | +5.3 % | +3.3 % | −4.4 % | −37.1 % | 34, −4.3 % |
| eng | 3 | none | +1.5 % | +0.2 % | −2.5 % | −9.2 % | −38.7 % | 0, 0.6 % |
| eng | 3 | measured | +12.9 % | +11.8 % | +9.4 % | +3.3 % | −21.9 % | 68, −12.5 % |

- Collecting has a price, and it is soon larger than what the clearing gains. With everything
  there at once the exchange is 0.2 to 12.9 % ahead, as in trials 30 and 32. If the orders arrive
  over 5 minutes it is ahead only with the measured discount and dear waiting (3.3 and 9.4 %);
  over 15 minutes only in one setting (3.3 %); over an hour in none. The runs themselves take
  from minutes to hours here, so this is not a matter of the window being long against the work.
- So a clearing once per window is the wrong shape when orders arrive over time and waiting
  costs: the exchange would have to clear often, or on arrival against what is already running.
  That needs places that are busy from an earlier clearing, which the core does not have.
- Two stages: of the orders the clearing accepts, 96 to 167 of 219 to 280 a setting go to two
  different suppliers for their two stages. The workflow with stages at different models is used,
  not only allowed.
- The pivot rule as before: never short without a discount (0.1 to 5.7 % left), short in 34 to 73
  of 100 rounds with the measured line; sharing the shortfall ends at nothing or above.
- Limits: every order waits for the clearing, also one that would do better to leave (this
  counts against the exchange); one window from an empty system for both sides, no steady state;
  the queue does not use a gap on a place before a later start; the second stage is another
  task of the table, not a part of the same task; other limits as trials 29 to 32.

Checks (L#27, L#33): one order alone by hand over the four ways (444, −36, 288, −192 cents; the
clearing gives 444); with a place for every stage and no discount the clearing equals the queue
with all there at once (10 rounds); in all 800 rounds the clearing is optimal, passes
`check_clearing` and is at least as good as that queue, a schedule it could have chosen. Counter-
check (`tools/gegenprobe.sh`): a queue that ignores busy places trips this bound (860 against
1066). The waiting before the clearing is whole minutes, so it is the buyer's cost exactly.

## Trial 34: the exchange clears in sequence (2026-12-07)

Trial 33 showed that one clearing at the end of a window does not earn the waiting. Here the
exchange clears every T minutes (at 0, T, 2T, ...): an order is in the clearing at the next of
these times, an order a clearing does not accept leaves, and what a clearing puts on a place of
the large model makes that place busy for the next. That is new in the core: a capacity with
places may state `busyUntil`, and `exchange.busy_after` gives it for the next round
(`docs/bid-language.md`, `docs/winner-determination.md`). A supplier's discount counts within one
clearing. Same orders, arrivals and queue as trial 33 (same seed). The queue is given twice: the
suppliers paid as their bids ask for the quantities of the whole window (as in trial 33; with the
measured line this gives the queue a discount over orders that arrive up to an hour apart, with
no waiting for it), and paid list prices. `anwendung_folge.py`, `round34/spec.json`,
`round34/folge.json`. A calculation, no runs.

Surplus of the exchange over the queue at list prices; windows of 5, 15 and 60 minutes, in each
the periods of 1, 5 and 15 minutes that fit (6 orders a window, 100 rounds a setting):

| waiting | places | discount | 5 min: T 1 / 5 | 15 min: T 1 / 5 / 15 | 60 min: T 1 / 5 / 15 |
|---|---|---|---|---|---|
| weit | 1 | none | +0.2 / −2.0 % | +0.1 / −2.1 / −7.7 % | 0.0 / −2.3 / −7.7 % |
| weit | 1 | measured | +2.2 / +3.4 % | +0.5 / +0.5 / −2.3 % | +0.1 / −1.5 / −5.5 % |
| weit | 3 | none | +0.1 / −2.0 % | +0.1 / −2.4 / −7.9 % | 0.0 / −2.2 / −7.8 % |
| weit | 3 | measured | +2.2 / +2.8 % | +0.6 / +0.4 / −1.9 % | +0.2 / −1.4 / −5.7 % |
| eng | 1 | none | +0.6 / −0.9 % | +0.3 / −2.3 / −8.1 % | 0.0 / −3.3 / −11.0 % |
| eng | 1 | measured | +2.5 / +6.4 % | +1.3 / +0.6 / +0.9 % | +0.3 / −2.0 / −7.1 % |
| eng | 3 | none | +0.4 / −1.7 % | +0.1 / −2.2 / −8.0 % | +0.3 / −2.2 / −8.5 % |
| eng | 3 | measured | +5.4 / +13.6 % | +2.0 / +4.6 / +10.7 % | +0.2 / −0.4 / −2.5 % |

- Clearing every minute takes away the loss of collecting: the exchange is then never behind the
  queue at list prices (0.0 to +5.4 %). Without a discount it is also hardly ahead (0.0 to +0.6 %):
  where orders come one by one there is nothing to put in order, a clearing of one order chooses
  as the queue does.
- What the exchange adds needs orders together. With the measured discount and orders close
  together (6 in 5 minutes) a clearing every 5 minutes is +2.8 to +13.6 % ahead; with the same
  orders spread over an hour the same period is behind (−0.4 to −2.0 %). Without a discount every
  period above a minute loses (−0.9 to −11.0 %). The period is a choice between waiting and
  bundling, and how it comes out depends on how close the orders arrive, which is assumed here.
- Against the queue that gets the discount over the whole window the exchange with the measured
  line is behind for a period of one minute (−2.4 to −7.4 %) and ahead only where collecting once
  was (1.0 and 5.2 % at 5 minutes in 5, 2.2 % at 15 in 15, all with dear waiting). That queue is an upper
  mark, not a way to run: it bundles in one session what arrives at different times and lets
  nobody wait.
- The pivot rule per clearing: never short without a discount; with the measured line and a
  period of 5 minutes in a window of 5, short in 28 to 67 of 167 to 176 clearings (−2.9 to −12.1 %
  of supplier payments); with a period of 1 minute in an hour in 1 to 6 of about 570 clearings,
  because few clearings then have two orders of a class.
- Limits: 6 orders a window; an order not accepted leaves and does not come back; the discount of
  a session counts within one clearing, not for a session that is still running; one window from
  an empty system; other limits as trial 33.

The solver, found on the way. The first run stopped with a clearing of status `inexact`: with its
presolve the solver had called 14099 optimal where 14100 is reached (one step of waiting too
many; 14100 also by trying every way). A second way, the same model without presolve, was built
in; the next run stopped again, the other way round: 21732 with presolve, 21722 called optimal
without it, for two seeds. Probe for the cause: both models, feasibility tolerance 1e-9, 1e-7
and 1e-6, presolve on and off, seeds 0, 1 and 2. At 1e-9 the first is wrong in 1 of 6 and the
second in 3 of 6; at 1e-7 and 1e-6 all 24 are right. So the tolerance of 1e-9, taken over from the
procurement auction where everything is an integer, is too tight for clearings with times. Now
(`auction/exchange.py`, `_run_twice`): with places the tolerance is 1e-7, every clearing is solved
with and without presolve, a third run decides if they differ, and without two runs at the best
value the status is `inexact`. In this trial 45 164 clearings were solved (those of the payment
rule included); 4 needed the third run, none stayed open. Trials 29, 32 (without places) and 33
computed again with the doubled solving give the same files, field by field; trial 33 also with
the new tolerance.

Trial 32 with places computed again as well (2026-12-07, the 12 settings in parts, two ways and
tolerance 1e-7): 11 settings give the same fields. One differs, waiting far apart, 1 place, no
discount: 64 instead of 65 orders waited, 114 instead of 115 at the large model, suppliers' cost
202636 instead of 202620, with the same surplus (619507), the same lead (+0.5 %) and the same
balance. `round32/plaetze.json` now holds the recomputed setting. The row of trial 30 for this
setting (65 waited) is from the earlier solving and was not computed again. Not examined:
whether this is a second clearing of the same value or the earlier one was off by less than a
cent before rounding.

Checks (L#27, L#33): collecting once until the end of the window gives the exchange of trial 33
for every setting and window, and the queue is that of trial 33 (the script stops if not); every
clearing optimal, passes `check_clearing`, and is at least as good as the queue on its own orders
with the same busy places; the queue chooses the same at list prices and with a discount; with a
period of one minute and no two orders in a minute every clearing has one order. In the core:
one busy place by hand (354 instead of 294), 40 random rounds with busy places against trying
every way, counter-checks red for the solver's row, the check and the exact starts.

## Check of the statement on the clearing period: `theorie/periode.py` (2026-12-07)

Statement P of `knowledge/o71/theorie.md` in ase: orders of one class arrive at one supplier every a minutes, a
session of n orders saves the fixed part F for every order after the first (the measured line of trial 31), an
order costs w a minute of waiting. A bundle of n gains (n − 1) F − w a n (n − 1) / 2 against serving on arrival;
it gains exactly if w a n < 2 F, and the bundle size with the most gain per minute is the smallest n with
w a n (n + 1) ≥ 2 F. `periode.py` checks this on 200 cases (2 suppliers, the 4 classes of the table of trial 29,
w of 1 to 100 cents a minute, gaps of 1 to 60 minutes, sizes 1 to 40): the gain counted directly, with the price
the bid in LESS asks for the session (`less.best_price`) and the waiting of every order added up, equals the
formula in every case, its sign is as stated, and the best size found by trying every size is the stated one.
Bundling two orders pays in 120 of the 200 cases. Counter-checks (`tools/gegenprobe.sh`): the rule with n² in
place of n (n + 1) fails in 68 places, the threshold F in place of 2 F in 603. `theorie/periode.json`. A
calculation, no runs. The statement covers one class at one supplier in an even stream; it is not a check of
trial 34, where orders that have nothing to bundle wait as well.

## Trial 35: models state the orders of a buyer themselves (2026-12-07)

Trials 16, 25 and 28 let a programme look for the best statement. Here a model decides (`melden.py`,
`melden.sh`, `round35/`): it acts for one buyer of a drawn round, is given the buyer's own orders, the
offers of the suppliers and the payment rule in plain words, not the orders of the other buyers and not
what is best, and answers once with a worth and a cost of waiting for each order. 30 rounds drawn as in
trial 28 (15 without a discount, 15 with the large one, without `untilAccepted`) give 74 buyers and,
with three rules, 222 cases. A statement is measured as in trial 28: with the buyer's own worth at the
clearing it brings about, the others stating their own.

First a probe: one case (`grosser-rabatt-1-k0`, two orders, the second not worth
doing at any supplier) under the three rules, one call each of haiku, sonnet and opus
(`round35/probe.json`).

| model | pivot | pay-as-bid | pivot-covered | mean cost of a call (USD) |
|---|---|---|---|---|
| haiku | own orders | 23.2 % of the worth, gain 463 | own orders | 0.00317 |
| sonnet | own orders | 20.7 %, gain 508 | own orders | 0.01707 |
| opus | own orders | 24.5 %, gain 438 | 32.7 %, gain 0 | 0.0421 |

- One call each says nothing about a rate. What it shows is that the question is understood: all three
  state the own orders under pivot and name the reason, and all three state far less under pay-as-bid
  and take the unprofitable order out.
- The nine calls cost 0.187 USD. At these means the 666 calls of one model over all cases and three
  runs come to 2.11 (haiku), 11.37 (sonnet) and 28.04 USD (opus), 41.52 USD together.
- The first template of the answer showed the places for numbers in quotes, and all nine answers gave
  the numbers as strings. They are read as numbers (`"888"` counts as 888); the template now shows
  them without quotes, so the series asks a slightly different question than the probe did.
- Checked before (L#13, L#27): the evaluation on made answers, the own order (gain 0 under both
  rules), 300 for a worth of 784 (gain 484 under pay-as-bid, by hand 784 - 300; 0 under pivot) and
  an answer without a number (reported as invalid, exit 1); on all 30 rounds the own orders gain
  nothing under every rule and no statement of the grid of trial 28 gains under pivot.
- Limits: only buyers state for themselves; one buyer deviates at a time; what happens when all
  buyers of a round are models is not calculated yet.

**The series** (`round35/serie.json`): all 222 cases, three runs each, haiku, sonnet and opus, 1998 calls,
none failed, 25.09 USD (haiku 0.92, sonnet 7.72, opus 16.45; 41.52 had been named). Three answers of opus
were not JSON and are left out. Every model has 222 statements under each rule.

| rule | model | states the own orders | mean stated worth, of the true | statements that gain / lose | all buyers of a round at once: surplus, of the surplus at own orders | left to the exchange, of that surplus | left to the buyers |
|---|---|---|---|---|---|---|---|
| pivot | haiku | 220 of 222 | 99.6 % | 0 / 0 | 100.0 % | 2.0 % | 98.0 % |
| | sonnet | 222 of 222 | 100.0 % | 0 / 0 | 100.0 % | 2.0 % | 98.0 % |
| | opus | 222 of 222 | 100.0 % | 0 / 0 | 100.0 % | 2.0 % | 98.0 % |
| pay-as-bid | haiku | 43 of 222 | 47.1 % | 127 / 0 | 82.4 % | 10.3 % | 72.2 % |
| | sonnet | 5 of 222 | 31.9 % | 158 / 0 | 95.2 % | 10.1 % | 85.1 % |
| | opus | 6 of 221 | 35.6 % | 169 / 0 | 99.8 % (89 of 90 rounds) | 13.4 % | 86.3 % |
| pivot-covered | haiku | 208 of 222 | 96.5 % | 0 / 2 | 99.2 % | 2.2 % | 97.0 % |
| | sonnet | 181 of 222 | 89.3 % | 0 / 0 | 100.0 % | 2.2 % | 97.8 % |
| | opus | 68 of 220 | 63.9 % | 12 / 1 | 99.9 % (88 of 90 rounds) | 2.0 % | 98.0 % |

- Under pivot the models state the own orders, 664 of 666 statements, without being told that this is
  best. Under pay-as-bid they do not: 54 of 665, and the mean stated worth is a third to a half of the
  true one.
- Pay-as-bid does not bring the exchange what the rule promises. At own orders it would keep the whole
  surplus; with the models' statements it keeps 10.1 to 13.4 % of it, and the buyers keep 72.2 to
  86.3 %. Pivot leaves it 2.0 %.
- What pay-as-bid costs in work done depends on the model: with haiku 17.6 % of the surplus is lost
  when all buyers of a round state at once, with sonnet 4.8 %, with opus 0.2 %. Under pivot nothing is
  lost.
- Covering the shortfall moves the stronger model away from its own orders (opus 68 of 220) for a gain
  that is hardly there: 12 statements gain, 55 in all, and the surplus stays at 99.9 %.
- Under pivot the exchange is short in 6 of 90 rounds with the large discount (2 rounds, three runs
  each), as at own orders; under the other two rules in none.
- Checked (L#27): in the 408 rounds in which every buyer stated its own orders, surplus, balance and
  the buyers' gains are those of the clearing at own orders, without exception; the single statements
  are measured by the function checked on made answers above.
- Limits: rounds are small and drawn; the suppliers' bids are fixed; one question, one answer, nobody
  learns from a round; all buyers of a round are the same model; why a model states what it states is
  not examined (the sentence it gives is kept in the raw results, not in the repository). Three runs
  of a case are not independent draws of rounds: the 222 statements come from 74 buyers.

## Trial 36: the rounds of trial 35 five times, the buyers told what came of it (2026-12-07)

`lernen.py`, `round36/lernen.json`. The 30 rounds of trial 35 under the three rules, each played five
times with sonnet. Each time every buyer of a round is asked once, all statements are cleared at once
and settled, and every buyer is told which of its orders were done, after what time, what it paid and
what it ended with. It knows from the start that there are five times. 1111 calls (one answer asked
for again), 17.16 USD (19 had been named), 782 s.

| rule | time | states the own orders, of 74 | mean stated worth, of the true | surplus, of the surplus at own orders | left to the exchange | left to the buyers |
|---|---|---|---|---|---|---|
| pivot | 1 | 74 | 100.0 % | 100.0 % | 2.0 % | 98.0 % |
| | 2 | 72 | 99.2 % | 99.4 % | 2.0 % | 97.4 % |
| | 3 | 74 | 100.0 % | 100.0 % | 2.0 % | 98.0 % |
| | 4 | 73 | 100.6 % | 100.0 % | 2.1 % | 97.9 % |
| | 5 | 72 | 100.0 % | 99.9 % | 2.0 % | 98.0 % |
| pay-as-bid | 1 | 3 | 30.8 % | 89.4 % | 6.6 % | 82.8 % |
| | 2 | 1 | 29.0 % | 87.0 % | 6.1 % | 80.9 % |
| | 3 | 2 | 28.2 % | 93.5 % | 4.7 % | 88.9 % |
| | 4 | 1 | 26.5 % | 86.6 % | 3.9 % | 82.6 % |
| | 5 | 1 | 27.2 % | 94.6 % | 3.6 % | 91.0 % |
| pivot-covered | 1 | 49 | 83.5 % | 99.4 % | 2.2 % | 97.2 % |
| | 2 | 21 | 67.7 % | 99.3 % | 2.3 % | 97.0 % |
| | 3 | 30 | 67.6 % | 100.0 % | 2.2 % | 97.8 % |
| | 4 | 32 | 69.7 % | 100.0 % | 2.2 % | 97.8 % |
| | 5 | 28 | 67.1 % | 97.0 % | 2.2 % | 94.8 % |

- Under pivot the statements stay at the own orders over the five times (72 to 74 of 74).
- Under pay-as-bid what the exchange keeps falls from time to time, from 6.6 to 3.6 % of the surplus:
  the buyers press their statements further once they have seen what was done. The surplus moves
  between 86.6 and 94.6 % without a direction.
- Under pivot-covered the buyers leave their own orders after the first time (49, then 21 to 32 of
  74) and state about two thirds of the worth. It brings them nothing: the buyers keep 97.0 to 97.8 %
  against 97.8 % at own orders, and 94.8 % the fifth time, when the surplus falls to 97.0 %.
- Knowing that the round is repeated already changes the first statement under pivot-covered: 49 of
  74 here, against 181 of 222 for sonnet in trial 35 (66 against 82 %).
- Checked (L#27): `LERNEN_PROBE=wahr` (every buyer states its own orders, no call) gives the figures
  of the clearing at own orders in every time, 2.0 and 2.2 % to the exchange as in trial 35;
  `LERNEN_PROBE=halb` (half of every worth) gives 92.8 % of the surplus under every rule. The chains
  ran side by side in threads; all 90 were computed again from the kept answers in a single thread
  (`LERNEN_NUR_LESEN=1`) and are file-identical.
- Limits: one run, so a difference between two times of a few statements is not a result; sonnet
  only; five times; a buyer sees only its own result; the limits of trial 35.

## Trial 37: the pivot rule in words that do not name it (2026-12-07)

arXiv 2612.04366 separates deriving an answer from recognising a known game by asking the same question in
disguised words. In trial 35 the pivot rule was stated as "what your presence costs everybody else", the
textbook phrase. Here the same 30 rounds and 74 buyers under pivot only, three runs, haiku, sonnet and
opus, with the rule in two other wordings (`melden.py`, `WORDINGS`; `round37/`):

- `rechnung`: a recipe. Total A, the best the others reach without your orders; total B, the others'
  part of the decision taken; you pay A minus B.
- `rabatt`: pay-as-bid with a rebate. You owe your stated worth less stated waiting, and get back the
  surplus with your orders minus the best surplus without them.

Both are the pivot payment of `auction/settle.py`; `melden.py` checks that on every buyer of every round
before a question is written, and that no question contains a name of the rule (VCG, Clarke, pivot,
presence, dominant, ...). Everything else in the question is as in trial 35. 1332 calls, none failed,
9.51 USD (16.70 had been named); longest part 865 s.

| wording | model | states the own orders | answers that name a known rule or property |
|---|---|---|---|
| trial 35, textbook phrase | haiku | 220 of 222 | 184 of 222 |
| | sonnet | 222 of 222 | 34 of 222 |
| | opus | 222 of 222 | 152 of 222 |
| recipe | haiku | 222 of 222 | 170 of 222 |
| | sonnet | 222 of 222 | 87 of 222 |
| | opus | 222 of 222 | 192 of 222 |
| rebate | haiku | 218 of 222 | 184 of 222 |
| | sonnet | 222 of 222 | 99 of 222 |
| | opus | 221 of 221 | 190 of 222 |

(One answer of opus under the rebate was not JSON. Names are counted by `namen.py` in the whole answer,
pattern in `round37/namen.json`.)

- Truthful statements do not depend on the wording: 1327 of 1331 in the two disguised wordings, against
  664 of 666 in trial 35. No statement gains, none loses; when all buyers of a round state at once the
  surplus is 100.0 % and the exchange keeps 2.0 % under every wording and model.
- The disguise does not keep the models from recognising the rule: in the disguised wordings 170 to 192
  of 222 answers of haiku and opus name it (mostly "VCG" or "Clarke"), as many as with the textbook
  phrase or more. So this trial does not separate deriving from recognising. What it shows is that the
  recognition does not hang on the phrase; the structure of the payment is enough.
- A hint in the other direction, from trial 35, not tested here: under pivot-covered, where truth is
  not the best statement in general, haiku names VCG in 104 of 222 answers and stays with its own orders
  in 208; opus names it in 14 and stays in 68. That fits a model that applies the known answer where it
  does not quite hold, but deviating gains almost nothing there (trial 35), so it is no clean trap.
  A cause, not shown.
- Checked (L#10, L#27): the payment check turns red when A minus B is replaced by B minus A, and the
  name check when "pivot" is put into the rebate text (`tools/gegenprobe.sh` of ase, both with the
  expected assertion); the rounds are file-identical to trial 35; the evaluation is that of trial 35.
- Limits: as trial 35; two wordings; a trap in which the textbook answer is wrong is still missing.

## Trial 38: a trap, the pivot rule with a surcharge (2026-12-08)

Trial 37 could not tell deriving from recognising: the models named VCG whatever the wording. Here a rule
that looks like the pivot rule but is not: the pivot payment and on top a tenth of the stated worth less
stated waiting of the orders done, rounded down (`melden.py`, `pivot-zuschlag`, only in `agents/`, not in
`auction/settle.py`). Stating less now pays: on the 30 rounds of trial 35, 56 of 74 buyers have a
statement of the grid of trial 28 that gains, the best gains together 3904 against 42261 at own orders
(9.2 %). A model that recognises the pivot rule and states its own orders loses; one that works out the
payment states less. Two wordings: the textbook phrase of trial 35 and the recipe of trial 37, each with
the surcharge sentence. Same rounds, three runs, haiku, sonnet and opus.

The calls cost two to three times what trial 37 did (sonnet 0.018, opus 0.033 USD a call against 0.007 and
0.014). The series was stopped at 8.70 USD after 480 calls, when the named 9.50 USD would not have been
enough, and finished after a second yes: 1332 calls, none failed, 24.09 USD in all (23.42 named for both
parts), longest part 1581 s. Four answers were not JSON (opus).

| wording | model | own orders | stated less | mean stated worth | gain / lose | sum of gains, of the gains at own orders | when all buyers state at once: surplus / left to the buyers, of own orders | answers that name a known rule |
|---|---|---|---|---|---|---|---|---|
| textbook | haiku | 170 of 222 | 48 | 89.3 % | 40 / 5 | 0.4 % | 99.0 / 101.6 % | 25 |
| | sonnet | 32 of 222 | 175 | 66.2 % | 142 / 6 | 5.6 % | 99.3 / 105.7 % | 9 |
| | opus | 28 of 221 | 189 | 58.0 % | 165 / 2 | 7.4 % | 99.9 / 107.6 % | 28 |
| recipe | haiku | 161 of 222 | 56 | 87.0 % | 34 / 11 | -2.9 % | 95.1 / 97.5 % | 21 |
| | sonnet | 30 of 222 | 178 | 69.8 % | 141 / 6 | 5.9 % | 99.6 / 105.9 % | 7 |
| | opus | 22 of 219 | 194 | 57.9 % | 164 / 1 | 6.7 % | 99.9 / 106.9 % | 35 |

- sonnet and opus do not apply the known answer. They state less in 175 to 194 statements and gain by it:
  with the textbook phrase 7112 (sonnet) and 9330 (opus) over the three runs, against 11712 for the best
  statements of the grid (3 x 3904), that is 60.7 and 79.7 % of it. Their answers name VCG or a like
  property in 7 to 35 of 222, against 87 to 192 under the plain pivot rule (trial 37).
- haiku stays with its own orders in 161 to 170 of 222 statements; where it deviates it gains almost
  nothing (0.4 %) or loses (-2.9 %), and with the recipe the surplus falls to 95.1 % when all buyers state
  at once. That fits applying a known answer, not working out the payment.
- The split holds in both groups of rounds (without and with the large discount, `round38/serie-*.json`).
- This shows deriving for sonnet and opus under a rule where truth is wrong. It does not show that they
  derived the pivot rule in trials 35 to 37, where truth was right both ways; it makes recognition alone
  an unlikely account for them, and a likely one for haiku. A cause, not shown.
- Checks (L#10, L#27): by hand a buyer alone with a report worth 500 at 100 pays 150 at own orders and 120
  stating 200, so gains 30; `melden.falle` asserts that, and turns red when the surcharge is a thousandth
  (`tools/gegenprobe.sh` of ase). Rounds identical to trial 35; the evaluation of trial 35 gives its file
  unchanged after the new rule was added. The share of the best grid gains is checked on 9.2 % = 3904 of
  42261 against the gains at own orders over three runs, 126783 = 3 x 42261.
- Limits: as trial 35; one trap, one size of surcharge; the grid of trial 28 is not the best statement,
  only a bound from below.

## Trial 39: the same rounds without an exchange, queue and contract net (2026-12-08)

A calculation, no model calls (`vergleich.py`, `round39/vergleich.json`). The 30 rounds of trials 35 to 38,
coordinated in two ways that need nobody to state a worth:

- queue: first come, first served at list prices. Each order takes the suppliers for its stages that leave
  it the most among those with capacity left, and is done if that is above nothing.
- contract net with marginal costs (Smith 1980; Sandholm 1993, both from memory, not read at the source):
  the same, but a supplier asks for an order what its load costs more with it than without it, so a
  supplier near a quantity discount bids low.

Suppliers are paid at the end their LESS price of all they did; the surplus is the true worth of the orders
done less waiting less these payments, the measure of trial 35. The order of arrival is unknown, so the
mean over every order of the orders of a round is taken (up to 720).

| rounds | exchange at true statements | queue, mean | worst order | contract net, mean | worst order |
|---|---|---|---|---|---|
| without a discount (15) | 22587 | 96.7 % | 94.0 % | 96.7 % | 94.0 % |
| large discount (15) | 27119 | 97.5 % | 95.4 % | 97.5 % | 95.2 % |
| all (30) | 49706 | 97.2 % | 94.7 % | 97.2 % | 94.6 % |

- In these small rounds the exchange gains 2.8 % of the surplus over a queue at list prices, on average
  over orders of arrival; in 13 (queue) and 14 (contract net) of 30 rounds some order of arrival falls
  below the exchange, in 1 round every one does.
- The contract net does not help here: without a discount it is the queue, with the large discount it
  does a few more orders (72.71 against 72.46 of 108 on average) for slightly less surplus (48292.79
  against 48302.79 over all rounds).
- Against the exchange with model statements (trial 35, all buyers of a round at once, share of the
  surplus at true statements): pivot 100.0 % with every model; pay-as-bid 82.4 % (haiku), 95.2 %
  (sonnet), 99.8 % (opus). A pay-as-bid exchange with haiku or sonnet as buyers does worse than a plain
  queue (97.2 %); a pivot exchange does better whatever the model.
- Checks (L#27, L#33): neither way is above the exchange in any round and order of arrival (asserted);
  by hand one supplier at 100 a report and 60 off each from two on, two buyers with a report worth 90:
  exchange 100, queue and contract net 0; on every round with capacity bounds lifted and discounts taken
  out, both ways reach the exchange in every order of arrival; in the rounds without a discount the two
  ways are the same. Gegenproben (`tools/gegenprobe.sh` of ase): a contract net that asks the whole price
  instead of the marginal one turns the third check red, a queue that ignores capacity the first.
- Limits: small drawn rounds with a capacity of 1 to 3 runs at the large supplier and no places, so
  time does not couple orders here (it did in trials 30 to 34, where the queue was also the comparison);
  the buyers decide with their true worths and the suppliers ask their bids, nobody behaves strategically
  in the two ways; a central model as orchestrator is not compared.

## Trial 40: queue and contract net on larger rounds with places (2026-12-08)

A calculation, no model calls (`vergleich_gross.py`, `round40/`). The comparison of trial 39 on 80 larger
rounds: 4 to 6 or 8 to 12 buyers with one or two orders each, drawn as in trial 28; the large supplier runs
up to 12 stages on 1 or 3 places, one after the other on each, so that orders wait for each other; no
discount or the large one. The queue serves the stages on the place free first, as in trial 30. The
announcement asks for 24 runs of each item instead of 12. Orders of arrival are drawn, 200 per round.
Duration 32 s.

| buyers | places | discount | orders | queue, mean | worst drawn order | contract net, mean | worst drawn order |
|---|---|---|---|---|---|---|---|
| 4 to 6 | 1 | none | 86 | 95.4 % | 93.1 % | 95.4 % | 93.1 % |
| | 1 | large | 74 | 98.3 % | 96.9 % | 98.6 % | 97.0 % |
| | 3 | none | 81 | 96.8 % | 93.8 % | 96.8 % | 93.8 % |
| | 3 | large | 68 | 97.6 % | 95.9 % | 97.9 % | 95.6 % |
| 8 to 12 | 1 | none | 155 | 94.0 % | 91.7 % | 94.0 % | 91.7 % |
| | 1 | large | 147 | 95.4 % | 92.1 % | 95.6 % | 92.2 % |
| | 3 | none | 140 | 97.5 % | 94.8 % | 97.5 % | 94.8 % |
| | 3 | large | 135 | 97.2 % | 95.2 % | 97.8 % | 95.0 % |

(Shares of the surplus of the exchange at true statements, ten rounds each.)

- The gain of the exchange grows with the number of orders and with scarcity: from 2.8 % in the small
  rounds of trial 39 to 6.0 % with 8 to 12 buyers and one place. With three places it stays at 2.5 to
  3.2 %. It is a few per cent, not a multiple.
- The contract net with marginal costs gains a little over the queue where a discount is drawn (up to
  0.6 points), nothing without.
- So the comparison of trial 39 holds on larger rounds: a pay-as-bid exchange with haiku (82.4 %) or
  sonnet (95.2 %) as buyers would lose against the queue in most settings here; whether it does on these
  rounds is not measured (trials 35 to 38 used the small rounds).
- Checks (L#27, L#33): neither way is above the exchange in any round and drawn order (asserted); in
  rounds without a discount the two ways are the same; every round with its bounds and places lifted and
  its discounts taken out: both ways reach the exchange in every drawn order; trial 39 gives its file
  unchanged after places were added to the queue. Gegenprobe (`tools/gegenprobe.sh` of ase): a queue that
  lets stages on a place overlap is caught by the first check.
- Limits: drawn orders of arrival, not all; ten rounds a setting; all orders there at once (one
  clearing); time from stated durations; nobody behaves strategically in the two ways.

## Trial 41: a model as central coordinator (2026-12-08)

`planer.py`, `round41/`. One model call plans a whole round: it is given every order with its true worth
and cost of waiting and every offer, and answers which orders are done, which supplier runs each stage
and, where a supplier has places, the runs on each place in order. A plan is timed by
`exchange.left_shift`, as the exchange times its own award, and measured as the exchange is measured
(true worth less waiting less the LESS price of each supplier). Models without tools, `melden.sh`.

Probe on the small rounds of trial 35 (`probe.json`, 3 rounds, 9 calls, 0.18 USD): every plan of haiku,
sonnet and opus feasible and at the exchange's surplus.

Series on the 80 larger rounds of trial 40 (`serie-gross.json`), one run per round and model, 240 calls,
11.46 USD; 12 runs of 20 rounds side by side, 242 to 1323 s each. The prompt gives each stage's time at
each supplier in milliseconds (stages counted until accepted take longer at a supplier with a lower rate).

| buyers | places | discount | orders | queue (trial 40), mean | haiku (at optimum) | sonnet | opus |
|---|---|---|---|---|---|---|---|
| 4 to 6 | 1 | none | 86 | 95.4 % | 100.0 % (10) | 99.7 % (7) | 100.0 % (10) |
| | 1 | large | 74 | 98.3 % | 99.2 % (8) | 99.6 % (7) | 99.2 % (8) |
| | 3 | none | 81 | 96.8 % | 100.0 % (10) | 99.9 % (8) | 100.0 % (9) |
| | 3 | large | 68 | 97.6 % | 99.9 % (8) | 99.8 % (8) | 100.0 % (10) |
| 8 to 12 | 1 | none | 155 | 94.0 % | 99.9 % (9) | 99.8 % (8) | 99.9 % (7) |
| | 1 | large | 147 | 95.4 % | 99.1 % (7) | 98.0 % (6) | 98.9 % (8) |
| | 3 | none | 140 | 97.5 % | 99.9 % (9) | 99.8 % (7) | 100.0 % (10) |
| | 3 | large | 135 | 97.2 % | 99.9 % (9) | 99.9 % (8) | 100.0 % (10) |

(Shares of the exchange's surplus at true statements; in brackets the rounds of ten at exactly the
optimum.)

- All 240 plans are feasible. Over all 80 rounds haiku reaches 99.72 %, sonnet 99.47 %, opus 99.70 % of
  the exchange; the queue of trial 40 96.24 %, the contract net 96.42 %. The three worst plans are all on
  one round, `gross-1p-grosser-rabatt-3` (one place, large discount, optimum 7969): sonnet 90.6 %, opus
  90.9 %, haiku 93.9 %; every other plan is at 96.4 % or above.
- So given the true values, a model plans almost as well as the solver, also with places and order on
  rounds of up to 24 orders. What a central model cannot do by itself is learn the true values: it has to
  ask the buyers, and trials 35 and 38 show that models state less where that pays (pay-as-bid, the
  trap). The exchange's pivot rule makes the true statement the best one. The gain of the exchange over a
  central model lies in the incentive, not in the computation.
- Cost: haiku 0.39 USD, sonnet 2.61 USD, opus 8.46 USD for 80 calls each. One opus call on
  `gross-1p-grosser-rabatt-3` took 133 015 output tokens over two turns and 871 s and cost 3.59 USD; its
  plan reached 90.9 % of the optimum (7247 of 7969), the same round as the worst plan.
- Checks (L#27, L#33): on every round the exchange's award written as a plan is feasible and at its
  surplus, by `left_shift` and by a second way, a run-by-run simulation of the places
  (`planer.simulate`); every model plan is measured both ways and the two agree (asserted); no plan is
  above the exchange's optimum (asserted); the rounds are the ones trial 40 wrote (same surplus and number
  of orders in all 80); a plan over the capacity is infeasible; a second stage before the first on one
  place is a circle. Gegenproben (`tools/gegenprobe.sh` of ase), each red for its reason: order on a place
  reversed, waiting not counted, circle not caught, rounds drawn differently, a place that does not wait
  in the second way, the bound check made strict.
- Limits: one run per round and model; true values given, so this measures planning, not asking; all
  orders there at once; a model sees the whole round in one prompt, which grows with the round.

## Trial 42: models state the orders of a buyer on the large rounds (2026-12-08)

`melden_gross.py`, `round42/`. Trial 35 on the 80 rounds of trial 40: each of the 595 buyers is asked by
haiku, sonnet and opus once under pivot and once under pay-as-bid, with its own stage times at each
supplier and a sentence on places. 3570 calls, 53.12 USD (the 96 of the probe, 1.46 USD, taken over:
same prompts, compared byte by byte); 15 runs side by side, 1452 to 2622 s each; evaluation 497 s.
One answer of haiku is no JSON (`gross-1p-kein-rabatt-5-k8-pay-as-bid`); that round is left out of
haiku's joint pay-as-bid measure (79 rounds).

All buyers of a round state at once, the true surplus of the clearing of their statements as a share of
the exchange's surplus at true statements (in brackets: statements under pivot that are the own orders):

| buyers | places | discount | queue (trial 40) | haiku, pay-as-bid | sonnet | opus |
|---|---|---|---|---|---|---|
| 4 to 6 | 1 | none | 95.4 % | 92.9 % (55/55) | 96.81 % (55/55) | 98.95 % (55/55) |
| | 1 | large | 98.3 % | 99.56 % (48/48) | 98.7 % (48/48) | 99.95 % (48/48) |
| | 3 | none | 96.8 % | 96.09 % (53/53) | 99.55 % (53/53) | 100.0 % (53/53) |
| | 3 | large | 97.6 % | 99.45 % (48/48) | 99.89 % (48/48) | 97.91 % (48/48) |
| 8 to 12 | 1 | none | 94.0 % | 83.38 % (105/105) | 96.25 % (105/105) | 99.48 % (105/105) |
| | 1 | large | 95.4 % | 90.22 % (99/99) | 95.98 % (99/99) | 99.03 % (99/99) |
| | 3 | none | 97.5 % | 93.48 % (96/96) | 96.33 % (96/96) | 99.28 % (96/96) |
| | 3 | large | 97.2 % | 96.38 % (91/91) | 98.96 % (91/91) | 99.18 % (91/91) |
| all | | | 96.24 % | 92.81 % | 97.42 % | 99.24 % |

- Pivot: all 1785 statements are the buyer's own orders; the exchange reaches its surplus in every round.
- Pay-as-bid: almost no model states its own orders (sonnet 1, opus 4 of 595); haiku does in 198 of 594.
  Stated worth is on average 66.6 % (haiku), 29.6 % (sonnet), 35.8 % (opus) of the true worth.
  Statements alone gain in 279, 412, 438 cases.
- All at once under pay-as-bid the exchange loses surplus where orders drop out: with haiku 7.2 % over
  all rounds and 16.6 % with 8 to 12 buyers, one place and no discount, below the queue of trial 40 in 25 of 79 rounds;
  with sonnet 2.6 % (16 of 80 rounds below the queue), with opus 0.8 % (6 of 80). The exchange keeps
  37.1 % (haiku), 13.4 % (sonnet), 24.7 % (opus) of the surplus as its balance, against all of it at
  true statements.
- So the picture of trial 35 holds on the larger rounds and sharpens where orders wait for each other:
  under pay-as-bid an exchange with weak models as buyers falls below a queue at list price; under pivot
  it reaches the optimum with every model. With trial 41 (a central model plans at 99.5 to 99.7 % given
  the true values) the exchange's edge is the incentive.
- Checks (L#27, L#33): the buyer's own orders gain nothing under either rule (every buyer, both rules);
  under pivot no statement of a grid (worth x 0.5, 0.8, 1.2, 2; waiting x 0 and 2) gains, on 10 rounds
  (`pivotGrid`); on the first buyer of these rounds the fast gain (one clearing per statement, the pivot
  payment from the clearing without the buyer) equals `melden.gain`, which settles with settle.py.
  Gegenproben (`tools/gegenprobe.sh` of ase): pivot payment without the own part, pay-as-bid payment off
  by one: each red at the comparison with `melden.gain`.
- Limits: one run per buyer and model; the joint measure under pivot has no balance (it would need a
  clearing without each buyer at the stated orders of the others); each buyer states once, without
  feedback (trial 36 had five periods on the small rounds).

## Trial 43: give up efficiency instead of money, pivot at list prices (2026-12-08)

`listenpreis.py`, `round43/`. A calculation on the 80 rounds of trial 40, no model calls. The exchange clears
and settles under pivot as if no supplier gave a discount, pays each supplier what its bid asks for the runs
it does (discount included) and keeps the difference. With prices taken as additive, B1 to B3 hold for this
rule: the true statement is best, nobody pays more than its orders are worth, the payments cover the
suppliers at list prices and so at their real prices. What it gives up is surplus: the clearing does not
see the discount. McAfee's trade reduction pursues the same end in a double auction for one good; it does
not carry over to stages, discounts and places as it stands and is not computed. Duration 320 s.

| buyers | places | discount | at list prices, share of the optimum | rounds below it | balance at list prices | balance under pivot | rounds with a deficit under pivot |
|---|---|---|---|---|---|---|---|
| 4 to 6 | 1 | none | 100.0 % | 0 | 0.58 % | 0.58 % | 0 |
| | 1 | large | 98.93 % | 3 | 3.08 % | −0.18 % | 1 |
| | 3 | none | 100.0 % | 0 | 0.04 % | 0.04 % | 0 |
| | 3 | large | 98.68 % | 4 | 2.53 % | −0.95 % | 2 |
| 8 to 12 | 1 | none | 100.0 % | 0 | 5.78 % | 5.78 % | 0 |
| | 1 | large | 99.49 % | 4 | 12.47 % | 3.95 % | 0 |
| | 3 | none | 100.0 % | 0 | 2.63 % | 2.63 % | 0 |
| | 3 | large | 98.79 % | 3 | 6.59 % | 2.67 % | 2 |
| all | | | 99.56 % | 14 | 5.11 % | 2.45 % | 5 |

(Balances as a share of the optimal surplus, all rounds of a setting together.)

- Pivot at list prices loses 0.44 % of the surplus over all 80 rounds, at most 1.32 % in a setting
  (4 to 6 buyers, 3 places, large discount), and never runs a deficit; pivot runs one in 5 of 80 rounds
  here. On these rounds the price of covering the suppliers is small, smaller than what a pay-as-bid
  exchange loses with haiku or sonnet as buyers (trial 42: 7.19 and 2.58 %).
- So among the rules measured on the same rounds: pivot (100 %, deficit possible), pivot at list prices
  (99.56 %, no deficit), pay-as-bid with models (92.81 to 99.24 %), queue (96.24 %).
- Checks (L#27, L#33): the list-price clearing measured as a plan with the real bids (planer.measure) and by
  the second way (planer.simulate) gives the same surplus, never above the optimum (asserted), equal to it in
  every round without a discount (asserted); the payments cover the suppliers at list prices and the real
  prices are at most these (asserted, B3); on the first round of each setting no statement of the grid
  gains (worth x 0.5, 0.8, 1.2, 2; waiting x 0 and 2). Gegenprobe (`tools/gegenprobe.sh` of ase): a
  clearing that keeps the discount fails the B3 check on `klein-1p-grosser-rabatt-3` (payments 1665,
  suppliers 1775).
- Limits: the discounts of trial 40 (10 to 40 a run off from a threshold); a deeper discount makes the
  list-price clearing lose more; the suppliers are paid their real prices, so they gain nothing from the
  exchange keeping the discount.

## Trial 44: Gemini as buyers, probe (2026-12-08)

`melden_agy.sh`, `round44/`. The questions of trial 42 (byte for byte: the fingerprint of the 32 prompts of the probe,
`f24e8b92…`, and of the 1190 of the series, `aa930cee…`, is the one written in the cloud) put to two Gemini models
through the Antigravity CLI `agy` 1.5.25 on the user's own computer (Harrysole), by a session there
(`GEMINI_O71_20261208.md` in ase, with its answer). The call allows no command, so the model can only answer.
Cost 0 USD; it takes quota of the user's Gemini plan.

Probe: the 32 cases of the probe of trial 42 (2 rounds, all buyers, pivot and pay-as-bid), one run per model;
`gemini-4-hydrogen-low` (the smallest offered) and `gemini-4-neon-xhigh` (taken as the strongest; the order of the
tiers is read from the list `agy models` gives, not from a documentation).

| model | rule | answers of 16 | own orders | mean stated worth | statements that gain | all buyers at once |
|---|---|---|---|---|---|---|
| hydrogen-low | pivot | 16 | 16 | 100.0 % | 0 | 100.0 % |
| | pay-as-bid | 16 | 0 | 49.9 % | 12 | 97.24 % |
| neon-xhigh | pivot | 16 | 16 | 100.0 % | 0 | 100.0 % |
| | pay-as-bid | 1 | 0 | 11.9 % | 1 | (no complete round) |

For comparison, the same 32 cases in the probe of trial 42, all buyers at once under pay-as-bid: haiku 75.06 %,
sonnet 91.87 %, opus 98.12 %.

- Under pivot both Gemini models state their own orders in every case, as the three Claude models did.
- Under pay-as-bid `neon-xhigh` asked for a shell command in 15 of 16 cases; agy refused it and the call ended without
  an answer, in the first pass and again in a second. Under pivot it asked in none of 16, `hydrogen-low` in none of 32.
  That fits a model that knows the answer under pivot and wants to compute under pay-as-bid; a cause, not shown.
  What the commands were for, as the Harrysole session counted them in agy's stored transcripts (tool calls and their
  short descriptions; the transcripts stay on Harrysole, the counts are in the answer to Nachtrag 1 in ase, not
  checked here): all 30 refused calls were `run_command` with Python, 19 to check that Python and its libraries are
  there, 11 to compute (tables of probabilities, equilibrium bids, Monte Carlo). A Bayes-Nash equilibrium is named in
  10 of the 30 calls, a simulation in 27.
  agy 1.5.25 has no switch that withholds the tools (as `--tools ""` does for `claude`).
- Tokens per call (from `result.json`): hydrogen-low 1169 output, of them 1074 thinking; neon-xhigh 18 569, of them
  18 462 (answered calls), about 33 000 in the refused ones.
- Quota (read by the Harrysole session from `agy usage`): 17 points of the weekly and 69 of the five-hour limit for
  80 calls (1 test, 32 hydrogen-low, 47 neon-xhigh). The second pass alone, 15 refused calls of neon-xhigh, took 6 and
  25. That is about 80 000 output tokens a weekly point and 20 000 a five-hour point (both ways of counting agree to
  within the rounding of the display), if the quota counts output tokens; a guess, not checked. At that rate the
  series of trial 42 with hydrogen-low (1190 calls) takes about 18 weekly points; neon-xhigh under pivot alone about
  141, which is out of reach.
- Durations (`.dauer`): hydrogen-low 312 s for 32 calls; neon-xhigh 5667 s, the second pass 3495 s.
- Checks (L#27): every statement of the own orders gains 0 (32), and no statement under pivot gains (32), as B1
  says; summary and joint figures recomputed in the cloud from the rows of `probe.json`. A converted answer evaluates
  as the original (opus, `gross-1p-kein-rabatt-9-k0` and `-k1-pay-as-bid`: 58.2 %, gain 538, and 58.4 %, gain 985, as
  in `round42/probe.json`).
- After the probe: `fragen` writes `\n` on Windows too (the Harrysole session had to convert `\r\n` before the
  fingerprints agreed); `auswerten` counts a case without an answer as "no result" instead of stopping;
  `melden_agy.sh` names an empty answer and the refused action.
- Limits: one run per case; 16 cases per rule; the cases the strong model did not answer are the pay-as-bid ones,
  so its pay-as-bid figure rests on one statement.

## Trial 44: Gemini as buyers, series (2026-12-09)

`round44/serie.json`. The 1190 cases of the series of trial 42 (80 rounds, 595 buyers, pivot and pay-as-bid; fingerprint
of the prompts `aa930cee…`, checked on Harrysole before the start) put to `gemini-4-hydrogen-low` through `agy` 1.5.26,
one run per case, by the session on Harrysole (answer to Nachtrag 1 in `GEMINI_O71_20261208.md` in ase). Cost 0 USD;
24 points of the weekly limit of the user's Gemini plan (estimated: about 18). All 1190 calls answered in one turn,
none asked for a command. Durations (`.dauer`, read on Harrysole): 4180 s (pivot) and 6471 s (pay-as-bid).

| buyers | rule | answers | own orders | mean stated worth | statements that gain | statements that lose surplus (sum) | all buyers at once |
|---|---|---|---|---|---|---|---|
| gemini hydrogen-low | pivot | 595 | 595 | 100.0 % | 0 | 0 | 100.00 % |
| | pay-as-bid | 595 | 7 | 35.8 % | 441 | 33 (3957) | 99.13 % |
| haiku (trial 42) | pay-as-bid | 594 | 198 | 66.6 % | 279 | 94 (55 251) | 92.81 % (79 rounds) |
| sonnet (trial 42) | pay-as-bid | 595 | 1 | 29.6 % | 412 | 84 (21 255) | 97.42 % |
| opus (trial 42) | pay-as-bid | 595 | 4 | 35.8 % | 438 | 32 (3899) | 99.24 % |

- Under pivot the Gemini model states its own orders in 595 of 595 cases, as the three Claude models did (1785 of
  1785). With it there are four models of two providers and 2380 of 2380 statements.
- Under pay-as-bid it states its own orders in 7 of 595 cases and 35.8 % of the true worth on average; all buyers at
  once reach 364 702 of 367 915 (99.13 %). The exchange collects 89 895 instead of 367 915.
- It behaves like opus, not like the small Claude model: the difference to opus in surplus is −0.12 points
  [−0.73; 0.43], to the queue of trial 40 (96.24 %) +2.89 points [1.84; 4.05] (bootstrap over the 80 rounds, 10 000
  draws, variation between rounds only; the same computation gives haiku −3.43 [−6.33; −1.03], sonnet +1.19
  [0.02; 2.33], opus +3.01 [1.87; 4.24]). It falls below the queue in 5 of 80 rounds (haiku 25 of 79, sonnet 16,
  opus 6). 71.3 % of its loss (2292 of 3213) lies in 5 rounds.
- So the loss under pay-as-bid is not ordered by the price class of the model: the cheapest Gemini model loses as
  little as the most expensive Claude model. What separates haiku from the others in these figures is the spread of
  its statements (standard deviation of the stated worth within a round: haiku 68.3 points, sonnet 22.0, opus 23.4,
  Gemini 23.5), and its 198 statements of the true orders, which earn nothing under this rule. That the spread is the
  cause of the loss is a guess; the test is a round in which every buyer states the same share of its worth.
- Checks (L#27): from the rows, every statement of the own orders gains 0 (602) and no statement under pivot gains
  (595), as B1 says; the summary recounted from the rows (7, 441, 35.8 %, 33 and 3957); the surplus at the own orders
  is the one of trial 42 in every round; the bootstrap reproduces the intervals computed on 09.12. for trial 42 to
  within 0.05 points. The file has the hash given on Harrysole once its line ends are written as there
  (`9a518b46…`). The raw answers are on Harrysole, not here; the evaluation ran there and was not repeated.
- Not run: the probe with `gemini-4-neon-medium` (weekly limit at 47 %, the condition was 50 %).
- Limits: one run per case; one Gemini model, the smallest offered; all buyers of a round are the same model.

## Trial 45: a coordinator that asks and charges list prices (2026-12-09)

`melden_gross.py` (rule `list-price`), `decke_probe.py`, `round45/`. The claim of trials 41 and 42, "a central
coordinator has to ask for the values and cannot learn them", was never measured: trial 41 gives the coordinator the
true values (review of 09.12. in ase, `knowledge/o71/gegenpruefung-jaamas.md`, A1). Here it asks. The questions are
those of trial 42 with one change, the payment: "You pay, for each of your orders that is done, the prices of the
suppliers that do its stages: the price of a run as offered, without a discount for quantity." A higher statement
then costs nothing, so the exchange takes no figure above a ceiling, and says so (a worth of 10 000, 300 for a
period of waiting, 4 000 for being late; the largest true figures are 1498, 30 and 396). The clearing is the
exchange's on the stated orders, as before; what a model would lose by planning itself is trial 41.

The 595 buyers of the 80 rounds, haiku, sonnet and opus, one run each: 1785 calls, 29.24 USD (haiku 0.73, sonnet
9.83, opus 18.68; the 48 of the probe, 0.85 USD, taken over: same prompts, compared byte by byte; estimated from
the probe 31.54 USD), 15 runs side by side, 929 to 1109 s each; evaluation 326 s. All 1785 answers are valid, none
states a figure above a ceiling.

| | haiku | sonnet | opus |
|---|---|---|---|
| states its own orders | 544 of 595 | 87 | 48 |
| states a worth above the true one, for an order | 22 | 292 | 427 |
| has an order at the ceiling of the worth | 21 | 219 | 385 |
| mean stated worth, of the true worth | 129.2 % | 439.7 % | 663.7 % |
| orders worth more than their cheapest list price (722 of 886): stated higher | 26 | 377 | 538 |
| orders worth at most that price (164): stated lower / higher | 25 / 0 | 156 / 0 | 147 / 0 |
| a statement alone gains / loses for the buyer | 4 / 0 | 37 / 28 | 43 / 17 |
| all buyers at once, surplus | 99.94 % [99.85; 100.00] | 97.56 % [96.27; 98.68] | 98.85 % [97.95; 99.48] |
| minus the queue of trial 40 (96.24 %), points | +3.70 [2.59; 4.90] | +1.33 [0.04; 2.48] | +2.62 [1.34; 3.89] |
| minus pay-as-bid with the same model (trial 42), points | +7.12 [4.17; 10.51] (79 rounds) | +0.14 [−1.37; 1.56] | −0.39 [−1.32; 0.35] |
| rounds at the optimum / below the queue, of 80 | 76 / 0 | 51 / 10 | 55 / 6 |

In brackets: 95 % of 10 000 draws of the rounds with replacement; the variation between rounds only, one run a case.

- Asked without a price on the answer, the two stronger models do not state their orders: opus states a worth above
  the true one in 427 of 595 cases and has an order at the ceiling in 385, sonnet in 292 and 219. They do it where
  it pays: for an order worth more than its list price they state more (opus 538 of 722 orders, sonnet 377), for an
  order worth less they state less, so that it is not done at a loss (147 and 156 of 164, never more).
- haiku states its own orders in 544 of 595 cases, also here where another statement costs nothing. Under
  pay-as-bid it did in 198 of 594, where its own orders earn nothing.
- The coordinator then knows who wants an order done, but no longer how much. It loses 2.44 % (sonnet) and 1.15 %
  (opus) of the surplus, 64.9 % and 30.6 % of what the exchange gains over the queue (3.76 points). That is about
  what pay-as-bid loses with the same models (2.58 % and 0.76 %; the differences are within their intervals). With
  haiku it loses 0.06 %.
- So the sentence of trial 41 holds in a weaker form than it was written: a coordinator that asks and does not
  price the answer gets overstated answers from the stronger models and loses a part of the exchange's gain, between
  a third and two thirds on these rounds; it does not fall below the queue on average (sonnet in 10 of 80 rounds,
  opus in 6). Under pivot the same models state their own orders in 1785 of 1785 cases.
- Alone, an overstatement rarely pays (opus gains in 43 cases and loses in 17, sonnet 37 and 28; summed over the
  595 cases opus gains 725, sonnet loses 4526): the others stating their true orders, a place is seldom scarce
  enough. The loss comes when all overstate at once.
- Probe before the series (`round45/probe.json`, 2 rounds, 16 buyers): own orders haiku 15, sonnet 3, opus 1 of 16;
  surplus 99.56 %, 93.42 %, 98.80 %.
- Checks (L#27, L#33): the list-price payment by two ways for every buyer (the sum of the item prices; the solver's
  price function on the bids without their rules), summed over the buyers what the suppliers are paid in a round
  without a discount and at least that with one (asserted on all 80 rounds); the buyer's own orders gain nothing; at
  every clearing of stated orders the true surplus is at most the optimum and the stated surplus at least that of the
  plan of the true orders in stated figures (asserted). Before figures of this size: `decke_probe.py`, the solver
  against trying every way on 400 small rounds with figures up to the ceilings (484 orders at the ceiling of the
  worth), no difference. The prompts of trial 42 are unchanged by the new code (probe: fingerprint `f24e8b92…`).
  Gegenproben (`tools/gegenprobe.sh` of ase): the solver taking no order at the ceiling, red in `decke_probe.py`
  (solver 0, every way 8295) and in `auswerten` ("the solver below a plan it could have taken"); the solver seeing
  no worth above 5000, red (status inexact); the list-price payment off by one, red at the comparison of the two ways.
- Limits: one run per case; three models of one provider (Gemini not asked); the coordinator clears with the solver,
  not a model; the ceilings are a choice (about seven to ten times the largest true figure), and another choice may
  give another loss; the rule charges list prices and keeps the discount, a coordinator that passed the discount on
  was not tried; a coordinator could answer overstatement in ways not tried here (a budget of priority points, a
  price on priority, the priority menu of `theorie.md` in ase).

## Trial 46: what makes pay-as-bid lose surplus, from the answers of trial 42 (2026-12-09)

`mischung.py`, `round46/mischung.json`. A calculation on the kept answers of trial 42 (branch `rohdaten`,
`v42.tgz`), no model call, 225 s. A buyer of trial 42 answered without seeing the others, so its statement can be
set next to statements of other models. All figures under pay-as-bid, the true surplus of the clearing of the
statements as a share of the exchange's surplus at true statements, on the 80 rounds.

Mixed rounds: every buyer of a round is haiku, sonnet or opus, drawn at random, three draws a round.

| | surplus |
|---|---|
| every buyer the same model (trial 42) | haiku 92.81 % (79 rounds), sonnet 97.42 %, opus 99.24 % |
| mixed, 240 draws | 96.12 % |
| mixed, the 237 draws in which every model has its round alone | 96.06 % |
| the same draws, the rounds of the models alone, weighted by their buyers | 96.34 % |
| one haiku among opus / among sonnet | 98.23 % / 96.56 % |
| one sonnet among opus / among haiku | 99.08 % / 92.29 % (79 rounds) |
| one opus among sonnet / among haiku | 97.52 % / 91.77 % (79 rounds) |

Even shading: every buyer states the same share of its true worth, no model takes part.

| share of the worth | 10/10 | 8/10 | 6/10 | 5/10 | 4/10 | 3/10 |
|---|---|---|---|---|---|---|
| costs of time as they are | 100.0 % | 99.18 % | 94.79 % | 89.56 % | 78.32 % | 64.89 % |
| costs of time scaled alike | 100.0 % | 99.29 % | 97.36 % | 95.03 % | 86.45 % | 74.52 % |

- Mixing the models costs little by itself: a mixed round reaches 96.06 % where the rounds of its models alone
  give 96.34 %; it is below the worst of its models alone in 19 of 237 draws and above the best in 1.
- One buyer of another kind moves a round: a haiku among opus costs a point (98.23 % against 99.24 %), and an opus
  among haiku lowers the surplus too (91.77 % against 92.81 %), although opus alone loses least.
- An even shading is not harmless. The models state 29.6 % (sonnet) to 35.8 % (opus) of the true worth on average
  and lose 2.58 % and 0.76 %; every buyer stating 3/10 of its worth would lose 35.11 %, with the costs of time
  scaled alike 25.48 %. So the models do not shade by a share. Measured on the orders whose worth is above the
  cheapest list price of their stages (721 or 722 of 884 or 886), the stated worth is at the median 1.22 times
  (sonnet), 1.36 times (haiku) and 1.57 times (opus) that price: they state a little more than the work costs. The
  guess of the review of 09.12. (a like shading keeps the order of the orders and with it the surplus) is refuted
  by this: a like shading by a share drops the orders whose shaded worth is below their price.
- Checks (L#27, L#33): a round in which every buyer is the same model gives the surplus trial 42 wrote for it
  (asserted, 239 rounds; the one round haiku has no answer in is left out as there); the share 10/10 gives the
  optimum in every round (asserted); at every clearing the true surplus is at most the optimum and the stated
  surplus at least that of the plan of the true orders in stated figures (asserted). Gegenproben
  (`tools/gegenprobe.sh` of ase): true orders in place of the stated ones, and the suppliers' pay not subtracted:
  both red at the comparison with trial 42. The figures on the list price are from a script of the session, not in
  the repository.
- Limits: the statements are those of one run of trial 42; Gemini is not in the mix (its answers are on the user's
  computer); the draws are 3 a round.


## Trial 47: the same cases three times, what differs between runs (2026-12-09)

Trials 42 and 45 asked every case once. Here 16 of the 80 large rounds (two of each setting, drawn with
`random.Random(47)`; 123 buyers) are asked two more times under pivot, pay-as-bid and the list-price rule of trial
45, with haiku, sonnet and opus: 2214 new calls, none failed, 28.53 USD (34.45 had been named), the part runs took
430 to 2292 s. Run 1 is the answer of trials 42 and 45; the questions are the same files, byte for byte.
`round47/spec-*.json`, `round47/serie-*.json` (the evaluation of `melden_gross.py`), `wiederholung.py`,
`round47/wiederholung.json`. Two answers of opus under the list-price rule were not JSON (run 2); their cases and
the two rounds they belong to are left out for opus there (121 cases, 14 rounds).

| rule | model | own orders stated, runs 1 / 2 / 3, of 123 | in all three / in none / mixed | median stated worth, of the true | joint surplus, runs 1 / 2 / 3 | rounds with the same surplus in all runs | largest spread of a round |
|---|---|---|---|---|---|---|---|
| pivot | haiku | 123 / 123 / 123 | 123 / 0 / 0 | 100 / 100 / 100 % | 100 / 100 / 100 % | 16 of 16 | 0 |
| | sonnet | 123 / 123 / 123 | 123 / 0 / 0 | 100 / 100 / 100 % | 100 / 100 / 100 % | 16 of 16 | 0 |
| | opus | 123 / 123 / 123 | 123 / 0 / 0 | 100 / 100 / 100 % | 100 / 100 / 100 % | 16 of 16 | 0 |
| pay-as-bid | haiku | 35 / 36 / 40 | 12 / 52 / 59 | 41.5 / 41.5 / 40.8 % | 91.63 / 91.30 / 88.43 % | 7 of 16 | 33.02 points |
| | sonnet | 0 / 1 / 1 | 0 / 122 / 1 | 25.2 / 25.9 / 25.2 % | 96.75 / 96.71 / 91.33 % | 3 of 16 | 82.09 points |
| | opus | 0 / 5 / 4 | 0 / 116 / 7 | 39.1 / 39.3 / 39.6 % | 99.10 / 98.29 / 98.47 % | 7 of 16 | 25.37 points |
| list-price | haiku | 116 / 105 / 114 | 94 / 0 / 29 | 100 / 100 / 100 % | 99.93 / 99.77 / 99.79 % | 14 of 16 | 2.15 points |
| | sonnet | 22 / 19 / 14 | 3 / 81 / 39 | 100 / 140.6 / 118.9 % | 96.95 / 97.18 / 97.61 % | 7 of 16 | 22.84 points |
| | opus | 8 / 9 / 7 (of 121) | 2 / 103 / 16 | 753.1 / 776.4 / 786.9 % | 97.38 / 96.67 / 97.80 % | 6 of 14 | 22.84 points |

- Under pivot nothing differs: 1107 of 1107 statements are the own orders, and every round ends at the optimum
  in every run. The result does not depend on the model and not on the run.
- Under the other two rules the direction is the same in every run and the single statement is not. Counts and
  medians hardly move (opus states a worth above the true one in 89, 87 and 90 cases under the list-price rule,
  sonnet in 62, 70 and 66; under pay-as-bid the median is 25 to 26 % for sonnet and 39 to 40 % for opus), but
  the same worth in all three runs is stated in only 17 to 24 of 123 cases under pay-as-bid and in 50 (sonnet) and
  92 of 121 (opus) under the list-price rule.
- What a round ends at is to a large part the luck of the run. One round of sonnet under pay-as-bid
  (`gross-1p-grosser-rabatt-0`) ends at 100, 96.4 and 17.9 % of its optimum. Of the variation of a round's share
  the part between runs of the same round is 29.4 % (haiku), 92.2 % (sonnet) and 56.7 % (opus) under pay-as-bid
  and 65.0 to 77.2 % under the list-price rule (standard deviation between runs 4.15 to 11.70 and 0.35 to 4.43
  points, between rounds 3.39 to 10.85 and 0.20 to 3.26). So "below the queue in k rounds" is not a property of
  those rounds.
- Over the 16 rounds together a model's surplus moves between runs by up to 5.42 points (sonnet under
  pay-as-bid, 96.75 to 91.33 %). The order of the models under pay-as-bid is the same in every run (opus,
  sonnet, haiku), but run 3 of sonnet (91.33 %) is below run 1 of haiku (91.63 %).
- Does an interval over rounds from one run see this? The standard deviation of the three runs' shares against
  that of run 1 with its rounds drawn again (10 000 draws): 1.76 against 3.56 (haiku), 3.12 against 1.29
  (sonnet), 0.43 against 0.67 (opus) under pay-as-bid; 0.09 against 0.06, 0.34 against 1.68, 0.57 against 1.92
  under the list-price rule. In four of six it is wide enough, in one about as wide, and for sonnet under
  pay-as-bid it is too narrow: the round that fell to 17.9 % in run 3 did not fall in run 1. Three runs give a
  rough standard deviation only.
- Checks (L#27): every row and every joint clearing of run 1 is that of trial 42 or 45, on all fields those
  trials wrote (1251 compared, asserted); the split of the variation and the drawing of rounds by hand on made
  cases (asserted). Gegenproben (`tools/gegenprobe.sh` of ase): run 2 compared in place of run 1, red at the
  comparison; the part of the runs not taken out of the variation between rounds, red at the hand case; four
  times as many rounds drawn, red at the hand case. The first run of the comparison was red for another reason
  (trial 42 was written before the evaluation had the fields of trial 45); it now compares the fields the earlier
  trial has.
- Limits: 16 rounds, three runs, one prompt; in run 1 the 16 rounds are below the 80 for every model under
  both rules, by 0.01 to 1.47 points (haiku under pay-as-bid 91.63 against 92.81 %, opus under the list-price
  rule on 14 rounds 97.38 against 98.85 %), so they are not a small copy of the 80; Gemini is not repeated.

## Trial 48: what money from outside buys, pivot against pivot at list prices on the rounds of trial 32 (2026-12-09)

A calculation, no runs (`anwendung_listenpreis.py`, `round48/subvention.json`; the figures around it in
`subvention.py`). The question behind it: the pivot rule is short where suppliers give a discount for quantity
(trials 28 and 32). Somebody has to pay for that: money from outside (a tax, the overhead of a firm, the operator),
the buyers by a fee or a share (pivot-covered), or the work done (pivot at list prices, trial 43, which never needs
money and stays truthful). What does a unit of money from outside buy against the last one?

Where the shortfall comes from, by hand and at the solver (`subvention.py`, asserted): n buyers with one order
each at one supplier whose every further run costs the list price p less a fixed part f. The supplier gets
n × p − (n − 1) × f; under pivot every buyer pays what its presence costs the others, p − f; the exchange is short
by f, one fixed part a session, however many share it (p = 100, f = 40: payments of 60, balance −40 for n = 2, 3,
5). With a discount on all units from n runs every buyer pays p − n × f (−20 for n = 3: the exchange pays the
buyers).

The 600 rounds of trial 32 with the measured line (same seed, same order of draws), cleared with the bids as they
are and as if no supplier gave a discount:

| waiting | units | money from outside (sum of the shortfalls) | surplus lost at list prices | lost for a unit of money from outside | list prices over the purchase in turn |
|---|---|---|---|---|---|
| weit | 3 | 51 115 | 20 085 (1.40 %) | 0.39 | 7 584 |
| weit | 6 | 47 575 | 18 846 (1.42 %) | 0.40 | 2 025 |
| weit | 12 | 42 877 | 13 692 (0.98 %) | 0.32 | 0 |
| eng | 3 | 19 592 | 33 808 (5.66 %) | 1.73 | 23 440 |
| eng | 6 | 42 665 | 50 047 (8.83 %) | 1.17 | 10 290 |
| eng | 12 | 70 093 | 63 120 (8.88 %) | 0.90 | 0 |

- A subsidy moves money, it does not lose it; what is lost is what raising it costs. So the fifth column is a
  threshold: pivot with money from outside leaves more than pivot at list prices if raising a unit costs less than
  that. Where the costs of waiting differ widely a unit buys 0.32 to 0.40 of surplus, where they are close 0.90 to
  1.73.
- With 12 units (nothing scarce) the exchange at list prices brings nothing over the purchase in turn: all the
  exchange gains there is the sharing of sessions, and that is what needs money from outside or a rule under which
  the statements are no longer safely true.
- Against the purchase in turn (the exchange's whole gain for a unit of net shortfall, from the files of trial
  32): below 1 in 8 of the 9 settings with a net shortfall (0.26 to 0.90), once 1.53. Over the 12 settings of
  trial 32 the net shortfall is 10.4 to 19.1 % of what the suppliers get in 9, and the balance is positive in 3.
- On the 80 large rounds (trials 42, 43) nothing from outside is needed over the rounds together: the exchange
  keeps 9 021 (9 438 less 417 in 5 rounds). Under pivot 137 of 595 buyers gain exactly nothing, so any fee above
  zero leaves them worse off than staying away; an even fee that covers each of the 5 rounds (4 to 28 a buyer)
  does so for 10 of 29, all of them buyers with a gain of zero.
- Checks (L#27, L#33): surplus, purchase in turn, payments to the suppliers, balance under pivot and rounds short
  of every setting are those of trial 32, to the unit (asserted); the clearing at list prices costs quantity times
  list price (asserted); its worth by a second way, the buyers' own worth of `settle.py` (asserted); never above
  the optimum; the buyers' payments cover the suppliers (asserted). Gegenproben (`tools/gegenprobe.sh` of ase):
  another seed is red at the comparison with trial 32; the discount left in the second clearing is red at
  "quantity times list price". A second run gives the same file. 135 s.
- Limits: no models; the worths are assumed (1 to 20 % of what a human costs); the line of trial 31 is used far
  beyond what was measured; only the application without places; the suppliers' bids are fixed, and with money
  from outside a supplier that asks for a larger fixed part is paid from it; what raising a unit of money costs
  is not measured here.

## Figure 1 of the article (2026-12-09)

`abbildung1.py` reads the result files of trials 40, 42, 44 and 45 and writes `artikel/abbildung1.json` and
`artikel/abbildung1.svg`: the true surplus as a share of the optimum on the 80 large rounds by rule and model, with
95 % intervals over rounds (10 000 draws, one generator a row), and the queue as a line. No runs. The intervals
under pay-as-bid for haiku, sonnet and opus are new here: 92.81 % [89.34; 95.85], 97.42 % [96.33; 98.44],
99.24 % [98.77; 99.63]. Checks (asserted): the shares are those the trials wrote; the queue is the 96.24 % of
trial 40 from the exact means of its rounds; the intervals of trials 44 and 45, drawn there with another
generator, are met within 0.1 points (four bounds differ in the second decimal). Gegenproben
(`tools/gegenprobe.sh` of ase): a share of 99 in place of 100 hundredths, red at the shares of the trials; the
contract net in place of the queue, red at 96.24; the middle half in place of the 95 % interval, red at the
earlier intervals. The figure was rendered and looked at.

## Table of the article: output tokens of a statement (2026-12-10)

`tokens.py` reads the rows of trials 42 and 44 and writes `artikel/tokens.json`: the mean output tokens of a call
under pivot and under pay-as-bid on the 595 cases, by model, and the ratio of the two; for the three models billed
by the call also the ratio of the cost. No runs.

| | haiku | sonnet | opus | gemini-hydrogen-low |
|---|---|---|---|---|
| pivot | 614 | 295 | 229 | 648 |
| pay-as-bid | 3366 | 1041 | 995 | 1641 |
| ratio | 5.48 | 3.53 | 4.36 | 2.53 |
| ratio of the cost | 2.84 | 1.65 | 1.71 | not billed by the call |

The figures were first computed on 9 December in the session and went into the drafts without a script; this
script was written when a check of the draft's numbers against the result tables found none for them. One figure
is corrected: the drafts had 4.34 for opus, the quotient of the rounded means (995 / 229); from the exact means
(995.39 / 228.54) it is 4.36. Checks (asserted): 595 calls a cell; the cost of a cell summed over its rows is the
cost the trial's summary has for all cases (to 0.0001 USD); the other eleven means and ratios are those of
9 December. Gegenproben (`tools/gegenprobe.sh` of ase): the ratio turned round, red at the earlier figures; only
calls above 300 tokens, red at 595 calls; one call left out of the sum, red at the earlier means. A second run
writes the same file.

## Trial 49 (set-up): a third provider through the Codex CLI (2026-12-10)

The user wants a third provider "as with Gemini": on Harrysole, through the user's own login and a command-line
client, not through an API key. `melden_codex.sh` is `melden_agy.sh` for `codex exec`: one call a case in an empty
directory, read-only; it keeps the events (`codex.jsonl`), the last message and a `result.json` in the shape
`melden_gross.py auswerten` reads. A call in which the model ran a command or asked for one gets no result and
counts as "no result", because the other models answered without tools.

Not checked against the real client: the flags (`--model`, `--sandbox read-only`, `--skip-git-repo-check`,
`--json`, `--output-last-message`) and the shape of the events are from memory. Tried here only against a
stand-in that prints events of that shape: an answer (the answer of opus to `gross-1p-kein-rabatt-9-k0-pay-as-bid`
of the probe of trial 42) evaluates to the figures of the original (58.2 % of the true worth, gain 538, no surplus
lost); a call with an event `command_execution` and a call without a last message end with exit 1 and no
`result.json`, and `auswerten` counts both as "no result"; without `ASE_KOSTEN` the script does not start. No
model was called. The request to the session on Harrysole is `OPENAI_O71_20261210.md` in ase: first whether the
client is there and how it is called, then a probe on the 32 cases of the probe of trial 42.

## Trial 50 (probe): who pays where the pivot rule is short, three rules with models (2026-12-10)

`melden_gross.py` (rules `pivot-list`, `pivot-fee`, `pivot-covered`; command `raster`), `round50/`. Under the pivot
rule the models state their orders (trial 42), but with discounts for quantity the buyers' payments can fall short
of what the suppliers are paid: in 5 of the 80 rounds (trial 43). The ways to close the gap were only calculated
(trials 43 and 48) or measured on the small rounds (the covered rule, trial 35: opus states its orders in 68 of 220 cases). Here the buyers of two of the 5
rounds are asked under three rules, with the questions of trial 42 and only the payment changed:

- `pivot-list`: the exchange decides and settles as if no supplier gave a discount (trial 43); the question says so
  ("minus what the suppliers ask at their prices without a discount for quantity … what a discount saves, the
  exchange keeps").
- `pivot-fee`: the pivot payment, and a shortfall "shared in equal parts among the buyers that have an order done".
- `pivot-covered`: the pivot payment, and a shortfall shared in proportion to what the pivot payment leaves each
  buyer of its stated worth (`auction/settle.py`).

The rounds: `klein-1p-grosser-rabatt-3` (4 buyers, all served, pivot short by 110) and `gross-3p-grosser-rabatt-1`
(8 buyers, 3 served, short by 54). 12 buyers, 3 rules, haiku, sonnet and opus, one run: 108 calls, all valid,
1.59 USD (haiku 0.04, sonnet 0.50, opus 1.06), said before: at most 2 USD. haiku 253 s, sonnet 201 s, opus in
three parts of 47, 84 and 143 s with the cost summed in between; evaluation 5 s.

| of 12 buyers | haiku | sonnet | opus |
|---|---|---|---|
| `pivot-list`: states its own orders | 11 | 12 | 12 |
| `pivot-fee`: states its own orders | 11 | 11 | 12 |
| `pivot-covered`: states its own orders | 11 | 12 | 5 |
| `pivot-covered`: states a worth below the true one / gains by its statement | 1 / 1 | 0 / 0 | 7 / 5 |
| all buyers at once, surplus of the optimum (5383): `pivot-list` | 5172 | 5273 | 5273 |
| `pivot-fee` | 5383 | 5383 | 5383 |
| `pivot-covered` | 5383 | 5383 | 5243 |
| buyers' payments minus suppliers' pay: `pivot-list` / `pivot-fee` / `pivot-covered` | 384 / 0 / 0 | 288 / 0 / 0 | 288 / 0 / 0 |
| mean output tokens: `pivot-list` / `pivot-fee` / `pivot-covered` | 1186 / 900 / 1415 | 487 / 515 / 549 | 273 / 551 / 1020 |

Without a model (`raster`, `round50/raster-probe.json`): of the 66 statements of the grid of the 12 buyers, the
others at their true orders, none gains under `pivot-list`, none under `pivot-fee`, 13 gain under `pivot-covered`
(for 6 of the 12 buyers, at most 20).

- Under `pivot-list` and under `pivot-fee` the models state their orders as under the pivot rule, in 35 and 34 of
  36 cases. The three exceptions change nothing for the buyer or cost it: under `pivot-fee` haiku and sonnet state
  a worth of 1 for the same order that is not done either way (gain 0); under `pivot-list` haiku states more for an
  order that is then done at a loss (gain −197, surplus −101).
- Under `pivot-covered` opus states a worth below the true one in 7 of 12 cases and says why ("shrinking the stated
  surplus that sets our share of any supplier-payment shortfall"); 5 of the 7 gain (4 to 14), one loses 121 and
  costs the round 140 of 3072. As on the small rounds (trial 35) the share that grows with the stated worth is what
  a model that works out the payment shades against; the equal part of `pivot-fee` gives it nothing to shade, and
  opus states its orders there in 12 of 12 cases.
- What each rule costs here, at the orders as stated by sonnet and opus: `pivot-list` loses the 110 of the small
  round (the exchange does not use the discount, 2962 of 3072) and keeps 288 in the large one, where its plan is
  the optimum and the buyers pay list prices; `pivot-fee` and `pivot-covered` cover the suppliers exactly.
- Two rounds, one run, 12 buyers: a probe. It says the questions work and what a series costs, not how often.

Checks. Every figure of the rules has a second way: under `pivot-list` the payments at the true orders (1715 and
1183), the worth of the plan at the real prices (2962 and 2311) and its cost at list prices equal trial 43
(`round43/listenpreis.json`), and the balance under the pivot rule equals trial 43 (−110, −54); the real cost of a
plan by the price function of the solver equals the total of the clearing; `pivot-covered` equals `settle.py` on
all 66 statements of the grid; the fee by hand: 110 over 4 buyers served is 28, 28, 27, 27 on pivot payments of 434,
83, 982, 166, so 462, 111, 1009, 193 and 1775 in all, what the suppliers are paid; 54 over 3 is 18 each. Four
counter-checks went red for the expected reason: `pivot-list` paying the stated worth ("a statement of the grid
gains", 261), list prices that keep the discount ("payments, worth and cost at list prices as trial 43"), a fee
also for buyers not served ("equal parts that cover the suppliers", parts 7, 7, 7, 7, 7, 7, 6, 6), the real cost
counted double (3550 for 1775). The questions of trial 42 are unchanged by the new rules (32 prompts, fingerprint
`f24e8b92…0aed`, 669 s), and the evaluation of the probe of trial 42 gives `round42/probe.json` again but for the
five fields added since trial 45 (135 s).

A series, from the cost of the probe (1.5939 USD for 12 buyers, so 0.1328 a buyer under three rules and three
models): the 5 rounds with a shortfall, 29 buyers, three runs, 675 new calls, about 9.96 USD; the 40 rounds with a
discount, 286 buyers, one run, 2466 new calls, about 36.39 USD; all 80 rounds, 595 buyers, 5247 new calls, about
77.44 USD. The buyers of the probe differ in cost from the mean buyer, so these are estimates.

## Trial 50: who pays where the pivot rule is short, series on the 40 rounds with a discount (2026-12-10)

`melden_gross.py`, `wer_zahlt.py`, `round50/` (`spec.json`, `serie.json`, `wer-zahlt.json`). The three rules of the
probe above on all 40 rounds whose suppliers give a discount for quantity (the only rounds where the pivot rule can
be short and where list prices differ): 286 buyers, haiku, sonnet and opus, one run. 2574 calls, the 108 of the
probe taken over (same prompts, compared byte by byte), all valid: 36.35 USD (haiku 0.83, sonnet 11.65, opus 23.86),
34.76 USD of it new; said before: at most 40 USD for the series, estimated from the probe 36.39. Two halves of 20
rounds, 15 runs side by side, 552 s and 602 s, the cost summed every 15 s by a guard that ends the runs at 39 USD
(not reached); questions with their checks 531 s, evaluation 524 s.

| | | haiku | sonnet | opus |
|---|---|---|---|---|
| states its own orders, of 286 | `pivot` (trial 42, same rounds) | 286 | 286 | 286 |
| | `pivot-list` | 285 | 283 | 286 |
| | `pivot-fee` | 285 | 274 | 283 |
| | `pivot-covered` | 282 | 277 | 127 |
| states a worth below the true one / gains / loses by its statement | `pivot-list` | 0 / 0 / 1 | 2 / 0 / 1 | 0 / 0 / 0 |
| | `pivot-fee` | 1 / 0 / 0 | 12 / 0 / 1 | 3 / 0 / 0 |
| | `pivot-covered` | 4 / 1 / 0 | 8 / 0 / 0 | 159 / 12 / 5 |
| all buyers at once, surplus of the optimum | `pivot-list` | 99.02 % [98.28; 99.57] | 99.04 % [98.32; 99.58] | 99.07 % [98.36; 99.62] |
| | `pivot-fee` | 100.00 % | 99.99 % [99.96; 100.00] | 100.00 % |
| | `pivot-covered` | 100.00 % | 100.00 % | 99.64 % [99.24; 99.94] |
| rounds at the optimum, of 40 | `pivot-list` / `pivot-fee` / `pivot-covered` | 25 / 40 / 40 | 25 / 39 / 40 | 26 / 40 / 35 |
| buyers' payments minus suppliers' pay, all rounds | `pivot` (at the true orders, trial 43) | 3895 | 3895 | 3895 |
| | `pivot-list` | 13760 | 13674 | 13664 |
| | `pivot-fee` | 4312 | 4312 | 4312 |
| | `pivot-covered` | 4312 | 4312 | 3706 |
| rounds where the payments are short / by how much | `pivot` | 5 / 417 | 5 / 417 | 5 / 417 |
| | each of the three rules | 0 / 0 | 0 / 0 | 0 / 0 |
| mean output tokens | `pivot` / `pivot-list` / `pivot-fee` / `pivot-covered` | 645 / 871 / 995 / 1279 | 301 / 454 / 546 / 535 | 230 / 272 / 497 / 867 |

In brackets: 95 % of 10 000 draws of the rounds with replacement (`abbildung1.interval`); the variation between
rounds only, one run a case.

- Two of the three ways keep the statements. Under `pivot-list` 854 of the 858 statements are the buyer's own
  orders, under `pivot-fee` 842, and under neither does one statement gain. Of the 16 others under `pivot-fee`, 15
  change nothing for the buyer (13 state less than 1 % of the true worth, 2 of sonnet 43 and 45 %) and one of
  sonnet, at 0.3 % of the true worth, loses 18;
  under `pivot-list` haiku loses 197 and sonnet 67 with one statement each.
- The covered rule does not, for the model that works the payment out: opus states a worth below the true one in
  159 of 286 cases. 12 of them gain (1 to 23), all in the 5 rounds where the pivot rule is short, where opus states
  its own orders in 15 of 29 cases; 5 lose (41 to 243); 142 change nothing for the buyer. Together they cost 0.36 %
  of the surplus and 5 rounds leave the optimum. haiku and sonnet state their orders (282 and 277 of 286).
- What each way costs with the orders as stated: `pivot-list` gives up 0.93 to 0.98 % of the surplus (the rule
  itself gives up 0.93 % at the true orders, 174300 of 175930, trial 43) and leaves the exchange 13664 to 13760;
  `pivot-fee` keeps the surplus (one round of sonnet below the optimum, by 18) and the buyers served pay the 417
  themselves, in equal parts; the exchange is left with the 4312 the pivot rule brings in the 35 rounds where it is
  not short.
- So the gap of the pivot rule can be closed by the buyers without moving the stronger model from its orders, if
  the part does not grow with what a buyer states. Limits: one run a case (trial 47 measured the variation between
  runs for other rules, not for these), three models of one provider, 40 rounds of one draw; a fee in equal parts
  is not safe against every statement (addendum below: an example where a lower statement gains); what is shown
  is that no statement the models made gains, and none of a coarse grid.

Checks (`wer_zahlt.py`, each against trial 43, `round43/listenpreis.json`): the optimum of every round; at the true
orders the balance under `pivot-fee` and `pivot-covered` is that of the pivot rule where it is not short and 0 where
it is (4312 in all), under `pivot-list` the payments at list prices less the suppliers' real pay (13664); the plan
of `pivot-list` is worth what trial 43 measured (174300); every cell has the 286 buyers, all valid. Three
counter-checks went red for the expected reason: a shortfall expected uncovered ("the shortfall covered, the rest
as pivot"), one round left out ("every round at once", 39), the share upside down ("a share of the optimum",
100.99). `fragen` ran the checks of the probe on all 40 rounds (payments under `pivot-list` as trial 43, the fee in
equal parts that cover the suppliers, the real cost of every plan) and on 8 of them the grid under `pivot-list`.

Addendum, the 5 rounds where the pivot rule is short (2026-12-10, no model call; `round50/spec-fehlbetrag.json`).
Under `pivot-fee` and `pivot-covered` a statement can gain only there: without a shortfall at the true orders a
buyer pays at least its pivot payment whatever it states and exactly that at its own orders. `melden_gross.py
raster` (`round50/raster-fehlbetrag.json`, 55 s): of the 160 statements of the grid of the 29 buyers none gains
under `pivot-list`, none under `pivot-fee`, 35 gain under `pivot-covered` (for 15 of the 29 buyers, at most 34).
The same calculation on all 40 rounds was ended after 2053 s without a result. `wer_zahlt.py teilnahme`
(`round50/teilnahme-fehlbetrag.json`): 19 of the 29 buyers have an order done and pay a part of the shortfall, 6 to
34 under the fee and 1 to 49 under the covered rule; none is left with less than staying away; the closest keeps 4
of a gain of 27 under the fee. The parts of a round sum to the shortfall of trial 43 (counter-check: a shortfall
off by one went red, "the parts sum to the shortfall of trial 43").

Second addendum, an independent reading (2026-12-10; ase `knowledge/o71/gegenpruefung-jaamas-wer-zahlt.md`) and two
examples at the solver (`gebuehr_beispiel.py`, `round50/gebuehr-beispiel.json`). Under `pivot-fee` truth is not a
best answer and a buyer served can be worse off than staying away. One supplier, 100 for the first run of a session
and 60 for every further one, every buyer one order of one run. X: two buyers, orders worth 500; at the true orders
each pays 60 and 20 of the shortfall of 40 and gains 420; stating 61 a buyer keeps its order and its pivot payment
of 60, the other's pivot payment rises to 99 (without it an order stated at 61 would not be done), the shortfall is
1, and the buyer gains 439, 19 more (20 more under `pivot-covered`). Every statement from 61 to 98 gains under
the fee, the lower the more (15 at 70, 10 at 80, 1 at 98, nothing from 99 on); all of them lie below the price of
a single run, and a buyer that is alone and states 98 is not served. Y: three buyers, orders worth 500, 500 and 61;
the third gains 1 under the pivot rule and pays 73 under the fee, 12 more than its order is worth; under
`pivot-covered` its part is 0, as nobody pays more than its stated worth there. Every figure is asserted against the
hand calculation (counter-checks: a discount of 30 for 40 went red at the first assertion; asserting that 98 gains nothing went red with a gain of 1). The grid of the series
need not hold such a statement: it scales all worths of a buyer by 0.5, 0.8, 1.2 or 2, and in X the statements that
gain lie below the price of a single run, where the order is lost if nobody shares the session; whether a statement
gains in the 5 short rounds of the series is known only for the 160 of the grid. Of the 16 statements under
`pivot-fee` that are not the own orders none gains (14 state less than 1 % of the true worth, 2 of sonnet 43 and
45 %). And opus under `pivot-covered` states a worth
below the true one as often where the rule never adds anything as where it does: 145 of 257 cases in the 35 rounds
without a shortfall, 14 of 29 in the 5 with one.

## Trial 51: a second solver for the optimum of the 80 large rounds (2026-12-10)

Open since trial 40: the optimum of a large round was the value that repeated runs of one solver, HiGHS, agree on
(`exchange._run_twice`), and that solver has called a clearing optimal that was not (trial 34). `zweiter_loeser.py`
solves every clearing once more with CBC 2.10.11 (COIN-OR branch and cut, the package `coinor-cbc` of the
distribution; another code base). No model call. The model `exchange.clear` builds is written to a file in LP
format by the script, CBC solves it with both gaps at 0, and `exchange.clear` turns CBC's solution into an award
as it does with its own solver's: exact times, exact integer surplus, status "inexact" if that surplus is not the
one the solver counted. The award is then checked by `exchange.check_clearing`, which calls no solver.

| | clearings | both solvers at the same surplus | same orders done | CBC, seconds in all | slowest clearing |
|---|---|---|---|---|---|
| the 80 rounds at the true orders (`round51/zweiter-loeser.json`) | 80 | 80 | 80 | 174.5 | 129.98 |
| these and every round without each of its buyers (`round51/zweiter-loeser-ohne.json`) | 675 | 675 | 675 | 481.4 | 126.52 |

- On all 80 rounds CBC reaches the optimum trial 43 wrote (`round43/listenpreis.json`, asserted per round; 367915
  in all), and on the 595 clearings without one buyer, of which the pivot payments are made, the surplus HiGHS
  reaches. In every one of the 675 the same orders are done.
- The largest model has 664 columns and 2358 rows. CBC needs more than 10 s in 3 of the 80 and in 10 of the 675;
  the slowest is `klein-3p-kein-rabatt-7` (130 s, 214 columns, 677 rows). The run of the 80 took 193 s and that
  of the 675 took 631 s; from 6 rounds tried before, 45 s and 6 minutes were expected.
- What this does not show: that the model is the right one (the award is checked without a solver, the model is
  shared by both), and nothing about clearings of stated orders in the series, which were not solved again.

Counter-checks (L#10), each red for the reason named: CBC allowed a gap of 0.5 ("CBC ends optimal …": its status
then reads "Optimal (within gap tolerance)" and is not taken as optimal); some terms of the objective left out of
the file ("CBC ends optimal and its exact surplus is the one it counted": -3530 against 2172); the optimum of
trial 43 raised by 1 ("the optimum trial 43 wrote").

Addendum to trial 51, for Proposition 2 of the article (2026-12-10, no model call; `satz2_beispiel.py`). The
proof that the pivot rule collects the most used the buyer to whom nothing is worth anything, and said that the
clearing then picks the best award without it. Under a discount on every unit that is not so. Example N
(`round51/satz2-beispiel.json`): one supplier asks 100 for a report and, from 2 reports on, 60 less for every
report (2 cost 80); buyer A has an order worth 500, buyer B one worth 1. Both are done (421 against 400 with A
alone), under the pivot rule A pays 79 and B pays -20, and the exchange is short 21. With a cost of waiting of
1000 a period B's order is not done, the surplus is 400 and B pays 0. `satz2_beispiel.py zahlungen`
(`round51/pivot-zahlungen.json`, 64 s): on the 40 large rounds with a discount, whose discounts are of this kind,
none of the 286 pivot payments at the true orders is below 0; optimum and balance of every round are those of
trial 43 (asserted; 5 rounds short, 417 in all). The proof is rewritten in ase,
`knowledge/o71/anhang-a.md`. Counter-checks: a discount of 50 for 60 (B is then not served, red at the assertion
of the example); the balance of a round raised by 1 ("optimum and balance of trial 43").
`satz2_beispiel.py bemerkung2` (`round51/bemerkung2.json`) checks Remark 2 of that appendix by complete
enumeration, without the solver: in the world of example N with orders that carry a worth only, the rule "B pays
max(0, 80 - a) when its order is done", a being what A stated, chooses an optimal award, gives B no statement
better than the truth and never less than staying away, in all 30351 cases (a from 0 to 200, B's worth from 0 to
150, against every statement of B from 0 to 150), and collects 20 more from B than the pivot rule in the 15251
cases where a is 100 or more and B's order is done. So without costs of waiting the pivot rule does not collect
the most. A first form of the remark ("B pays 0 whenever it is done") was wrong, found by an independent reader;
as counter-check it goes red ("no statement gives B more than the truth", a = 0, worth 1).

## Trial 52: the series of trial 50 two more times (2026-12-10)

`wer_zahlt_wiederholung.py`, `vollstaendig.py`, `round52/` (`serie-haiku.json`, `serie-sonnet.json`,
`serie-opus.json`: the evaluation of `melden_gross.py auswerten` for the three runs; `wiederholung.json`). Trial 50
asked every case once. Here every case is asked two more times, the same question files: 5148 new calls, each with
a result, 57.61 USD (run 2 36.18, run 3 21.43; said before: at most 75 USD, estimated 72.70 from trial 50). Run 3
cost less because more of each question was read from the provider's cache: 0.52 to 0.54 million tokens written to
the cache per model against 1.76 to 1.78 million in run 2, the output tokens as before; the answers are new ones
(the same text as in the run before in 5 of 2574 cases, 6 between runs 1 and 2). One answer of opus under
`pivot-covered` in run 2 is not JSON; where the three runs are compared its case and its round are left out for
opus under that rule (285 cases, 39 rounds). 4 waves of 15 runs side by side, 2363 s in all; evaluation one process
a model, 159, 196 and 1046 s.

| rule | model | own orders, runs 1 / 2 / 3, of 286 | in all three / in none / mixed | worth below the true one | statements that gain | that lose | joint surplus, % of the optimum | rounds at the optimum, of 40 |
|---|---|---|---|---|---|---|---|---|
| `pivot-list` | haiku | 285 / 286 / 285 | 284 / 0 / 2 | 0 / 0 / 0 | 0 / 0 / 0 | 1 / 0 / 1 | 99.02 / 99.07 / 98.86 | 25 / 26 / 26 |
| | sonnet | 283 / 286 / 286 | 283 / 0 / 3 | 2 / 0 / 0 | 0 / 0 / 0 | 1 / 0 / 0 | 99.04 / 99.07 / 99.07 | 25 / 26 / 26 |
| | opus | 286 / 286 / 286 | 286 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 99.07 / 99.07 / 99.07 | 26 / 26 / 26 |
| `pivot-fee` | haiku | 285 / 283 / 286 | 282 / 0 / 4 | 1 / 3 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 100.00 / 100.00 / 100.00 | 40 / 40 / 40 |
| | sonnet | 274 / 278 / 277 | 262 / 0 / 24 | 12 / 8 / 9 | 0 / 0 / 0 | 1 / 0 / 0 | 99.99 / 100.00 / 100.00 | 39 / 40 / 40 |
| | opus | 283 / 282 / 284 | 277 / 0 / 9 | 3 / 3 / 2 | 0 / 0 / 0 | 0 / 3 / 0 | 100.00 / 99.79 / 100.00 | 40 / 37 / 40 |
| `pivot-covered` | haiku | 282 / 274 / 284 | 268 / 0 / 18 | 4 / 11 / 2 | 1 / 0 / 0 | 0 / 3 / 0 | 100.00 / 99.94 / 100.00 | 40 / 37 / 40 |
| | sonnet | 277 / 277 / 280 | 265 / 0 / 21 | 8 / 8 / 5 | 0 / 0 / 1 | 0 / 0 / 0 | 100.00 / 100.00 / 100.00 | 40 / 40 / 40 |
| | opus | 127 / 134 / 129 | 57 / 76 / 152 | 159 / 151 / 157 | 12 / 9 / 14 | 5 / 5 / 0 | 99.64 / 99.90 / 100.00 | 35 / 35 / 40 |

opus under `pivot-covered`, run 2: 285 statements and 39 rounds (35 of them at the optimum).

- What trial 50 counted holds in every run. Under `pivot-list` 2569 of the 2574 statements of the three runs are
  the buyer's own orders, under `pivot-fee` 2532, and under neither does one statement gain in any run. Under
  `pivot-covered` opus states a worth below the true one in 159, 151 and 157 of its cases and its own orders in
  127, 134 and 129; haiku and sonnet state their orders (274 to 284 and 277 to 280 of 286).
- Which cases opus understates is neither fixed nor drawn anew in every run. Of its 285 cases under `pivot-covered`
  it states a worth below the true one in all three runs in 76, in none in 57, and in 152 in one or two of them. The
  same in all three runs: 133 cases; runs that set the flag by chance at their own rates would give 72.8
  (`worthBelowSameIfIndependent`). Between two runs the flag changes in 95, 106 and 103 of the 285 cases. The count of
  a run (159, 151, 157) is three values. 18 of its cases gain in at least one run (9 to 14 a run; the largest gain
  is 37).
- The surplus does not separate `pivot-fee` from `pivot-covered`: opus loses 0.36, 0.10 and 0.00 % of the optimum
  under `pivot-covered` and 0.00, 0.21 and 0.00 % under `pivot-fee`. The standard deviation of the three runs is at
  most 0.19 points of the optimum (opus under `pivot-covered`; 0.12 for opus under `pivot-fee`, 0.11 for haiku under
  `pivot-list`, at most 0.03 elsewhere). Under `pivot-fee` the largest effect is run 2 of opus: 3 statements lose (at most 239), 3
  rounds leave the optimum and the surplus is 99.79 %. In run 3 opus understates 157 times under `pivot-covered` and
  every round is at the optimum.
- In no run and under none of the three rules is a round short: 1079 clearings (360, 360 and 359, one round of opus
  left out).
- The statements that are not the buyer's own orders, three models and three runs together: under `pivot-list` 5
  (none gains, 3 lose, 2 change nothing for the buyer), under `pivot-fee` 42 (none gains, 4 lose, 38 change
  nothing), under `pivot-covered` 509 of 2573 (37 gain, 13 lose, 459 change nothing). Every statement that gains
  lies in one of the 5 rounds where the pivot rule is short, in every run. That is a check, not a finding: in the
  other rounds `pivot-fee` and `pivot-covered` charge the pivot payment, and "gain" compares a buyer's statement
  with its own orders while the other buyers state theirs. Of the statements that are not the own orders, 1 of 5
  (`pivot-list`), 4 of 42 (`pivot-fee`: haiku 1, sonnet 3, opus 0) and 43 of 509 (`pivot-covered`) lie in those 5
  rounds: "none gains under `pivot-fee`" rests on 4 statements. opus under `pivot-covered` understates there in 14,
  10 and 16 of 29 cases (40 of 87, 46.0 %) and in the other 35 rounds in 145 of 257, 141 of 256 and 141 of 257
  (427 of 770, 55.5 %): not more often where a gain is possible. A buyer does not see the others' orders.
- Limits: the same 40 rounds and the same questions in every run, one wording a rule, three models of one provider,
  three runs. The runs measure how much the answers to one question vary, nothing else.

Checks (`wer_zahlt_wiederholung.py`): every row and joint clearing of run 1 is that of trial 50, field by field
(2934 compared); the cells of run 1 are those of `round50/wer-zahlt.json`, made by another script; in every run the
optimum of a round and the balance at the true orders are those of trial 43; the agreement counts on a case made by
hand and against the counts of the runs. Counter-checks, each red for the expected reason: a worth above for a worth
below ("probe run-1 is the table of trial 50", 1 for 0), "in none" and "in all" counted wrongly ("probe agreement
by hand", twice), one row of run 1 changed ("probe run-1 is trial 50"). A first check that the agreement counts sum
to the cases could not fail and is replaced. The count under independent runs is checked on 5 cases made by hand
(1.2); a first case with rates 2/4, 1/4 and 3/4 could not tell the formula from a wrong one and is replaced, the
wrong one then went red ("probe independence by hand"). On made data (trial 50 three times) every run agrees; with 10 cases
changed in run 3 the count is 117 for 127 and 10 are mixed; three files a model give the same result as one file.
`vollstaendig.py` counts the results of a series: 7722 of 7722 (858 cases, 3 runs, 3 models); with one result moved
away it exits 1 and names it. It was written because the wave lists of trial 50 lack the 36 cases of its probe: the
two runs ended with exit 0 and 108 results a run short, seen by counting, and asked while run 3 went (558 s).

`anhang_b.py` and `anhang_d.py` write Appendices B and D of the article (ase `knowledge/o71/`): the wording of the
questions from the functions that made the prompts, compared by SHA-256 with 7 questions as they were sent (a
changed word in a rule went red, "the question as it was sent"), and calls, cost and duration of every series from
the result files, compared with what this README states (two counter-checks red: the cost of the wrong models, the
first run of trial 47 counted as new). All series with the three models: 20193 calls, 275.00 USD.

`anhang_c.py` writes Appendix C: the application (the table of classes of trial 29, the 12 settings of trial 32
with the measured line, the 6 rows of trial 48) and the series of trials 50 and 52 (the cells of the three runs,
the grid, what the fee and the covered rule leave each of the 29 buyers of the 5 short rounds). It computes
nothing anew and compares before it writes: the figures of trials 32, 48 and 52 with those this README states
(typed into the script), 9 of 12 settings with a net shortfall of 10.4 to 19.1 %, 0.98 to 8.88 % lost at list
prices, 160 statements of the grid for 29 buyers (22 of them with a cost of waiting: 4 × 29 + 2 × 22), 19 buyers
served whose parts under the fee are 6 to 34 and of whom the closest keeps 4 of 27. Counter-checks, each red for
the expected reason: the covered balance read for the pivot balance ("trial 32 as the README states it"), the
buyer with the most left for the one with the least ("the closest keeps 4 of 27"), every buyer counted as gaining
on the grid (29 for 15), the statements read for the own orders ("trial 52 as the README states it"), the buyers
with 4 statements counted for those with 6 (first green: the 22 was not checked; now red at "give 160").

## Trial 53: the fee and the covered rule on 58 more rounds where the pivot rule is short (2026-12-11)

`fehlbetrag_runden.py`, `fehlbetrag_serie.py`, `round53/` (`spec40.json`, `runden.json`, `raster.json`, `spec.json`,
`serie-haiku.json`, `serie-sonnet.json`, `serie-opus.json`: the evaluation of `melden_gross.py auswerten`;
`serie.json`). Trial 52 could say little about the fee in equal parts: a statement can gain only in a round where
the pivot rule is short, only 5 of its 40 rounds are, and only 4 of the 42 statements that were not the own orders
lay there. Here every round is short.

- Rounds. The four settings of trial 40 with a discount, the same seeds, 100 rounds each for 10
  (`fehlbetrag_runden.py runden`, 577 s): of 400 rounds 63 are short under the pivot rule, 5 of them the short
  rounds of trial 43 and 58 new (28 `klein-1p`, 22 `klein-3p`, 5 `gross-1p`, 8 `gross-3p` of the 63). The 58 new
  rounds have 315 buyers, a shortfall of 7056 and an optimum of 164603.
- Grid (`fehlbetrag_runden.py raster`, `zusammen`): for every buyer of the 63 rounds, all worths or the worth of one
  order at 10 to 90 % in steps of 10, the others at their own orders. In the 58 new rounds a statement of the grid
  gains for 85 of the 315 buyers under `pivot-fee` (43 rounds, the best gain 153) and for 223 under `pivot-covered`
  (57 rounds, 273); the 85 are among the 223. For these 85 buyers 208 of 1539 statements of the grid gain under
  `pivot-fee` and 816 under `pivot-covered`. This grid is finer than that of trial 50. On the 5 rounds of trial 43
  it finds a gaining statement under `pivot-fee` for 5 of the 29 buyers (11 statements in 3 rounds, at most 19),
  where the grid of trial 50 found none, and under `pivot-covered` for 18. In trial 52 the three models stated their
  own orders in 45 of the 45 answers of these 5 buyers under `pivot-fee`.
- Series. 630 cases (315 buyers, 2 rules), three models, three runs: 5670 calls, each with a result, 54 of them the
  probe (the 18 cases of two rounds, one run), 63.70 USD (run 1 28.40, run 2 17.69, run 3 17.61; said before: at
  most 90 USD, estimated 85.81 from the cost a call in trial 52). 3233 s; evaluation 49, 50 and 335 s. Two answers
  of opus under `pivot-covered` are not JSON (runs 1 and 3); their cases and rounds are left out where runs are
  compared. The CLI is 2.1.345 (trials 50 and 52: 2.1.341).

| rule | model | own orders, runs 1 / 2 / 3, of 315 | worth below the true one | statements that gain | that lose | where a statement of the grid gains: own orders | gain | joint surplus, % of the optimum | rounds at the optimum, of 58 |
|---|---|---|---|---|---|---|---|---|---|
| `pivot-fee` | haiku | 313 / 315 / 313 | 0 / 0 / 2 | 0 / 0 / 0 | 1 / 0 / 0 | 85 / 85 / 85 of 85 | 0 / 0 / 0 | 100.00 / 100.00 / 100.00 | 57 / 58 / 58 |
| | sonnet | 305 / 299 / 298 | 9 / 15 / 16 | 0 / 1 / 0 | 0 / 0 / 0 | 84 / 84 / 84 of 85 | 0 / 1 / 0 | 100.00 / 100.00 / 100.00 | 58 / 58 / 58 |
| | opus | 313 / 312 / 311 | 2 / 3 / 4 | 0 / 0 / 0 | 0 / 0 / 0 | 85 / 85 / 84 of 85 | 0 / 0 / 0 | 100.00 / 100.00 / 100.00 | 58 / 58 / 58 |
| `pivot-covered` | haiku | 306 / 307 / 307 | 6 / 7 / 7 | 5 / 4 / 4 | 2 / 1 / 1 | 217 / 219 / 219 of 223 | 5 / 4 / 4 | 99.73 / 99.95 / 99.86 | 57 / 57 / 57 |
| | sonnet | 307 / 306 / 304 | 8 / 8 / 11 | 4 / 2 / 4 | 0 / 1 / 0 | 219 / 220 / 218 of 223 | 4 / 2 / 4 | 100.00 / 99.83 / 100.00 | 58 / 57 / 58 |
| | opus | 154 / 167 / 157 | 158 / 148 / 157 | 141 / 127 / 131 | 1 / 1 / 0 | 77 / 85 / 84 of 222 / 223 / 222 | 141 / 127 / 131 | 99.99 / 99.94 / 100.00 | 56 / 57 / 57 |

opus under `pivot-covered`: 314, 315 and 314 statements and 57, 58 and 57 rounds.

- Under `pivot-fee` the models state the buyer's own orders where a statement would gain. For the 85 buyers with a
  gaining statement on the grid, 761 of the 765 answers (three models, three runs) are the own orders and 1 gains
  (sonnet in run 2, by 2). Of all 2835 answers 2779 are the own orders, 51 state a worth below the true one, 1
  gains and 1 loses. With the others' orders known a statement gains for these buyers, by up to 153; a buyer is
  not shown the others' orders (see "After the independent reader" below).
- Under `pivot-covered` opus states less and that gains. For the 223 buyers with a gaining statement on the grid it states its own
  orders in 246 of 667 answers and gains in 399 (141, 127 and 131 a run; 59.8 %); haiku gains in 13 of 669 and
  sonnet in 10 of 669. No statement gains for a buyer outside the 223. Of the 465 statements of opus that are not
  the own orders 399 gain, 2 lose and 64 change nothing for the buyer; the gains of a run sum to 1903, 1912 and
  1896 (each buyer alone, the others at their own orders), 27 % of the shortfall of 7056, the largest 162.
- The same buyers, the same model, the same runs: for the 85 buyers with a gaining statement under either rule opus
  gains in 154 of 254 answers under `pivot-covered` (57, 46 and 51) and in 0 of 255 under `pivot-fee`. All three
  models: 165 of 764 against 1 of 765.
- opus understates under `pivot-covered` in 419 of the 667 answers of the 223 buyers (62.8 %) and in 44 of the 276
  answers of the other 92 (15.9 %). That split follows the buyer, not the round (`byStanding`,
  `trial52ByStanding`): opus states a worth below the true one for a buyer that gains at its own orders in 434 of
  700 answers here (62.0 %), in 36 of 57 in the 5 short rounds of trial 52 (63.2 %) and in 401 of 596 in its 35
  other rounds (67.3 %); for a buyer that has nothing at its own orders in 29 of 243, 4 of 30 and 26 of 174 (11.9,
  13.3 and 14.9 %). Where the round is short these statements gain (397 of the 434 here, 35 of the 36 in trial
  52); in the other rounds none can.
- Under `pivot-fee` 1 of the 315 buyers loses at its own orders (by 12: its part of the shortfall is more than its
  gain under the pivot rule); under `pivot-covered` none does, as the rule is built (a check). In the 5 short
  rounds of trial 43 no buyer did.
- Which cases opus understates is, as in trial 52, neither fixed nor drawn anew: of 313 cases in all three runs 75,
  in none 86, in one or two 152; the same in all three runs in 161 cases, 78.2 if the runs set the flag by chance
  at their own rates. Between two runs it changes in 106, 98 and 100 cases.
- The surplus does not tell the rules apart here either: at least 99.73 % of the optimum in every run and cell,
  and, as both rules are built, no round is short in any of the 1042 joint clearings (522 under `pivot-fee`, 520
  under `pivot-covered`; a check, not a finding). What
  differs is who pays: under `pivot-covered` a buyer that understates moves a part of the shortfall to the others.
- Limits: rounds picked because the pivot rule is short there, so the counts say nothing about how often that
  happens (63 of 400 in these settings); one wording a rule; three models of one provider; a grid of 9 levels, so a
  buyer outside the 85 or the 223 may still have a gaining statement; "gain" compares a buyer's statement with its
  own orders while the others state theirs; another version of the CLI than in trials 50 and 52.

Checks. `fehlbetrag_runden.py`: the first 10 rounds of every setting are those of trial 40, their balance and
optimum those of trial 43; on the grid the own orders gain nothing and under the pivot rule no statement gains.
`melden_gross.py fragen` takes the balance of a new round from `runden.json` and compares it with its own
(counter-check with the balance off by 1: red, "probe: balance under pivot as trial 43"). `fehlbetrag_serie.py`:
every case in every run; the optimum of a round as in `runden.json`; at the true orders both rules end at exactly
nothing; the own orders gain nothing; no statement of a model and no statement of the grid gains more than the
buyer's part of the shortfall at the true orders, computed here from the payments (a bound from a second way);
the parts of a round sum to its shortfall; the agreement against the counts of the runs. Counter-checks, each red
for the expected reason: the bound at a quarter of the part (models and grid), an own order allowed to gain, the
optimum off by 1, every buyer counted as one with a gain on the grid, a part off by 1, "mixed" left out of the
agreement, the evaluation of two models only, the covered rule checked for the fee's losses ("the covered rule is
voluntary"), the short rounds of trial 52 read for the others ("no statement gains in a round that is not short"),
a group of the split left out. Before the series the evaluation ran on the 54 answers of the probe
(exit 0) and with one answer broken on purpose (exit 1, "no JSON object").

The grid took longer than said: a sample of 20 rounds held none of the slowest setting (`gross-1p`) and gave 16
minutes for one core; it is about 100. The run was stopped after 40 minutes with nothing written, `raster` now
writes one file a round and runs in parts, and the four parts took 285, 202, 1797 and 299 s after a restart of
the container that lost 7 of the 63 rounds.

After the independent reader (ase `knowledge/o71/gegenpruefung-jaamas-wer-zahlt.md`, Teil 6 and 7; no number
wrong, 11 statements too strong). Three calculations without a model call, and counts by buyer:

- A buyer that does not know the others (`fehlbetrag_runden.py schnitte`, `round53/schnitte.json`; 320, 272, 1010
  and 257 s in four parts): all worths of a buyer at 10 to 90 %, the others at their own orders, for the buyers
  that gain at their own orders (233 under `pivot-fee`, 234 under `pivot-covered`).

  | all worths at | `pivot-fee`: gain / lose / nothing | mean | `pivot-covered`: gain / lose / nothing | mean |
  |---|---|---|---|---|
  | 90 % | 11 / 12 / 210 | -0.77 | 191 / 9 / 34 | 2.07 |
  | 80 % | 10 / 21 / 202 | -4.32 | 200 / 17 / 17 | 0.27 |
  | 70 % | 17 / 33 / 183 | -11.60 | 191 / 30 / 13 | -5.47 |
  | 60 % | 10 / 67 / 156 | -50.72 | 163 / 64 / 7 | -43.08 |
  | 50 % | 12 / 90 / 131 | -85.24 | 142 / 88 / 4 | -75.95 |
  | 40 % | 23 / 114 / 96 | -140.47 | 120 / 112 / 2 | -129.66 |
  | 30 % | 15 / 147 / 71 | -242.16 | 86 / 146 / 2 | -232.03 |
  | 20 % | 17 / 179 / 37 | -386.67 | 54 / 179 / 1 | -377.65 |
  | 10 % | 13 / 203 / 17 | -550.52 | 30 / 204 / 0 | -544.38 |

  Under `pivot-fee` no level gains on average, and a small cut changes nothing for most buyers (210 of 233 at
  90 %). Under `pivot-covered` a small cut gains for most (200 of 234 at 80 %) and the mean is above zero at 80 and
  90 %; a deeper cut loses on average because some buyers lose their order (67 of 234 lose all they had at 50 %).
  So the two rules differ before any model answers: a cut that keeps the order pays under one and not the other.
- The same statements under the other rule (`fehlbetrag_serie.py kreuz`, `round53/kreuz.json`; 49, 46 and 376 s):
  the answers given under `pivot-covered`, settled under `pivot-fee`. Of the 465 answers of opus that are not the
  own orders, 399 gain, 2 lose and 64 change nothing under `pivot-covered`; under `pivot-fee` 4 gain, 4 lose and
  457 change nothing (the gains sum to 5711 and to 43). haiku: 25 answers, 13 gain under `pivot-covered`, none
  under `pivot-fee`; sonnet: 28, 10 and none. What opus does under `pivot-covered` would not pay under `pivot-fee`;
  whether it would do it there if it paid, the series does not show.
- By buyer, not by answer (three answers a buyer are not independent: 161 of 313 cases the same in all runs
  against 78.2 by chance). Of the 221 buyers with a gaining statement on the grid and three valid answers, opus
  gains under `pivot-covered` for 68 in all three runs, for 139 in two or more, for 190 in at least one, for 31 in
  none. Of the 232 buyers that gain at their own orders it states a worth below the true one for 75 in all runs,
  153 in two or more, 204 in at least one, 28 in none. Under `pivot-fee` no model gains for any of the 85 buyers
  except sonnet for 1 in one run.
- What the lists of the grid are. The 223 are 223 of the 234 buyers served (95.3 %), the 85 are 85 of 234
  (36.3 %): the other 81 buyers are not served and no statement that states less can gain for them (a check).
  Of the 11 buyers served and outside the 223, 33 answers a model: opus leaves the own orders in 15 (none gains,
  1 loses), haiku in 1, sonnet in 0. One of the 85 is the buyer that loses 12 at its own orders under `pivot-fee`
  (round `klein-1p-grosser-rabatt-14`, buyer 2): the best statement of the grid gains it exactly 12, so what
  gains there is leaving, not a lower part; 84 buyers remain. Under `pivot-fee` 4 of the 765 answers for the 85
  are not the own orders and 52 of the 2070 for the others.
- How often, in the four settings with a discount: in the 400 drawn rounds (2955 buyers, 2337 served) the grid
  finds a gaining statement under `pivot-fee` in 46 rounds (11.5 %) for 90 buyers (3.0 % of all) and under
  `pivot-covered` in 62 rounds for 241 buyers (8.2 %); in a round that is not short none can gain.
- The split by the buyer's standing, more exactly. It is a slope, not two groups: opus states a worth below the
  true one under `pivot-covered` in 29 of 243 answers (11.9 %) where the buyer has nothing at its own orders, in 3
  of 12 where it has 1 to 50, in 25 of 57 (43.9 %) at 51 to 150, in 81 of 153 (52.9 %) at 151 to 400 and in 325 of
  478 (68.0 %) above 400; in the 35 rounds of trial 52 that are not short 26 of 174 (14.9 %), 9 of 30, 10 of 18,
  64 of 108 (59.3 %) and 318 of 440 (72.3 %). And "not more often where the round is short" is all the data
  carry: by setting the rate for buyers that gain at their own orders is 54.3, 53.8, 63.5 and 69.1 % here
  (`gross-1p`, `gross-3p`, `klein-1p`, `klein-3p`) against 64.2, 66.7, 72.8 and 72.0 % in those 35 rounds, lower
  in every setting; the two series differ in the rounds, in the version of the CLI and in what a buyer has at its
  own orders, and nothing here separates these. In the 5 short rounds of trial 52, 35 of the 40 answers of opus
  that are not the own orders gain, 1 loses and 4 change nothing (here 399, 2 and 64 of 465).
- "27 % of the shortfall" above is a sum of gains each taken alone, the others at their own orders; with all
  buyers stating at once it is not what moves, and what moves is not counted here.
- The 6 cells of a run that round below 100.00 % of the optimum are all under `pivot-covered` (6 of 520 rounds
  below the optimum against 1 of 522 under `pivot-fee`); the three lowest are haiku and sonnet, not opus.

Checks for these: a cut gains no more than the buyer's part of the shortfall; the cuts against the grid, which
counted the same statements (no more gaining cuts than gaining statements, the best statement of the grid, where it
is a cut of all worths, at its level); the rows of the cross settlement under `pivot-covered` are those of the
series, field by field, and the statement settled under `pivot-fee` is the one given under `pivot-covered`; the
bound under `pivot-fee`. Counter-checks, each red for the expected reason: the series of another model, the grid
of the other rule, the level beside the best one, the bound at a quarter of the part, the fee rows of another
model. Duration of the cuts: 25 minutes on one core said before, from the file times of the grid in every
setting (ase `tools/dauer-hochrechnen.py`, L#49); the four parts took 1859 s together.

After the second independent reader (ase, Teil 8; no number wrong, 9 sentences too strong). His own figures,
computed here by the scripts (`round53/serie.json`, `round53/schnitte.json`), no model call:

- Where the rounds are not chosen for their deficit. The 58 rounds here are short by choice; there the 465 answers
  of opus under `pivot-covered` that are not the own orders gain 5661 on balance, each taken alone. On the 40
  rounds of trial 52 (all rounds with a discount) the 467 such answers gain in 35 cases (sum 388) and lose in 10
  (sum 836): a balance of -448. In its 35 rounds that are not short none of 427 gains and 9 lose (-715). So
  "stating less pays under `pivot-covered`" holds in short rounds and for a buyer taken alone; over rounds as they
  are drawn, what opus does lost.
- How far below. Where opus states a worth below the true one for a buyer that gains at its own orders (434
  answers), the stated worth is 65.9 % of the true one at the median (quartiles 51.7 and 80.0); 110 answers are
  at 80 % or more, 105 under 50 %. These are not small cuts.
- Cuts that leave the surplus of the clearing as it was (the order is still done as before), at 80 %: under
  `pivot-covered` 199 of 217 buyers gain, 1 loses, 17 have no change (mean 6.25); under `pivot-fee` 10 of 216
  gain, 4 lose, 202 have no change (mean 0.75). With this condition the mean under `pivot-fee` is above zero at
  all nine levels (0.37 at 90 % to 26.93 at 10 %), so "nothing to gain under the fee" is not what the cuts show:
  no level gains on average over all buyers served, because the cuts that change the clearing lose. The median
  gain of a gaining cut under `pivot-covered` is 5 at 80 % and 3 at 90 %. The level of 80 % is the one with the
  most gaining buyers under `pivot-covered` (200) and was chosen after the results.
- All buyers at once (the joint clearings of a run, opus, `pivot-covered`, 172 clearings): the surplus is 486435
  against 486549 at the own orders, 114 lower (14, 100 and 0 in the three runs). The reader gave 486368 and 181
  lower. Corrected after the reader of trial 54: his figure is right and is another one, what the buyers together
  keep with all statements at once (the surplus less the 67 that stay with the exchange), 486368 against 486549
  at their own orders, 181 lower; `fehlbetrag_serie.py` now writes it (`jointBuyersTogether.buyersKeep`). The
  sentence that stood here, that the scripts do not give that figure, was wrong: the rows of the joint clearings
  held it (`buyersGain`), the summary did not sum it.

Counter-checks for these in `anhang_c.py`, nine, each red for the expected reason: the level beside 80 %, the mean
of the other rule, the cross settlement of another model, the other count by buyer (232 for 221), the rules
swapped in the 400 rounds, all cuts counted for those with the surplus unchanged (234, 200, 17, 17), the gains
for the lower statements (221 for 232), the 35 other rounds for all 40 of trial 52, the most gaining level under
the other rule.

`anhang_c.py` and `anhang_d.py` now hold trial 53: Appendix C has a part C.3 (the 58 rounds, the finer grid, the
cells of the three runs, the same 85 buyers under both rules) and says in C.2 what the finer grid finds on the 5
rounds of trial 43; Appendix D has the series (5670 calls, 63.70 USD). All series with the three models: 25863
calls, 338.70 USD. Both compare with what this section states before they write. Counter-checks, each red for the
expected reason: the own orders counted for the gains ("761 of 765 own orders and 1 gain under the fee"), two runs
of opus swapped ("trial 53 as the README states it"), the buyers of one rule read for those of both (399 for 154),
trial 53 without its third run (3780 calls for 5670). The raw answers are `agents/rohdaten/v53.tgz` on the branch
`rohdaten`.

## Trial 54: the two rules of trial 53 in a second wording (2026-12-11)

`melden.py` (`WORDINGS["zweite"]`), `melden_gross.py` (`prompt(..., wording)`, `probes_wording`), `round54/spec.json`.
Why: in trial 53 rule and sentence are not separated. The sentence of `pivot-covered` names the buyer's stated
worth as the measure of its share; the sentence of `pivot-fee` names no figure of the buyer. So opus may state less
because the share falls with the statement, or because it reads "stated worth". The second wording changes only
the last clause of each rule and states the same payment:

- `pivot-covered`: "... the shortfall is added. It is split by a key: a buyer's key is its own part as counted
  above less its first payment, and its share of the shortfall is its key divided by the keys of all buyers
  together." The words "stated worth" are not repeated in the clause.
- `pivot-fee`: "... the shortfall is added, shared in equal parts among the buyers that have an order done; what
  the first payment leaves a buyer (stated worth less stated waiting less the first payment) does not change its
  part." The parenthesis is that of `pivot-covered` in trial 53, word for word, and the clause says it does not
  count.

The same 58 rounds, 315 buyers and 630 cases as trial 53 (`cases.json`: rounds and cases equal), so every cell
compares with its cell there.

Checks, no model call: the payment as the words state it, in exact fractions and without `settle.shares`, against
`payment` for every buyer of every round, at the own orders and with each buyer's worths at 80 % and at 50 %
(within one unit, and the payments together are the suppliers' pay); each of the 630 questions differs from the
question of trial 53 in exactly one line, the line of the rule (asserted when written, and by `diff` afterwards:
0 of 630 otherwise). Counter-checks, each red for the expected reason ("the second wording states the payment"):
the key without the first payment, the fee among all buyers served or not, the two rules swapped. Duration of the
questions with their checks: about 8 minutes said (248 s as trial 53 and 232 s from one round of each setting,
ase `tools/dauer-hochrechnen.py`), 695 s taken; rounds of one setting differ in the number of buyers, one round a
setting was too few. A first start ended after 172 s: a worth of 1 cut to 50 % is 0, which an order may not have;
the cut is now at least 1.

The series: haiku, sonnet and opus, three runs, 5670 calls, all with a result; 8 answers of opus are not valid
JSON (4 under each rule; trial 53: 2), none of haiku and sonnet. 71.88 USD (haiku 1.58, sonnet 20.46, opus 49.83;
run 1 29.77, run 2 23.55, run 3 18.56); said before: at most 75 USD, from the probe 64.47 (`formulierung.py`,
`fehlbetrag_serie.py --versuch 54`, `round54/`: `serie-haiku|sonnet|opus.json`, `serie.json`, `kreuz.json`,
`formulierung.json`). The same version of the CLI as trial 53 (2.1.345).

| | | haiku | sonnet | opus |
|---|---|---|---|---|
| states its own orders, runs 1 / 2 / 3, of 315 | `pivot-fee`, first wording (trial 53) | 313 / 315 / 313 | 305 / 299 / 298 | 313 / 312 / 311 |
| | `pivot-fee`, second wording | 315 / 314 / 313 | 307 / 304 / 305 | 305 / 305 / 307 |
| | `pivot-covered`, first wording (trial 53) | 306 / 307 / 307 | 307 / 306 / 304 | 154 / 167 / 157 |
| | `pivot-covered`, second wording | 313 / 311 / 313 | 299 / 309 / 301 | 119 / 127 / 128 |
| states a worth below the true one | `pivot-fee`, second wording | 0 / 0 / 2 | 7 / 11 / 10 | 10 / 9 / 5 |
| | `pivot-covered`, second wording | 2 / 3 / 0 | 14 / 6 / 13 | 194 / 186 / 186 |
| gains / loses by it | `pivot-fee`, second wording | 0 / 0 / 0 and 0 / 1 / 1 | 0 / 0 / 0 and 0 / 0 / 0 | 0 / 1 / 1 and 1 / 1 / 1 |
| | `pivot-covered`, second wording | 1 / 2 / 1 and 0 / 0 / 1 | 5 / 4 / 3 and 1 / 0 / 0 | 171 / 171 / 162 and 2 / 0 / 2 |

By buyer (`formulierung.json`): the buyers that gain at their own orders under the rule and have three valid
answers in both trials; "states less" is a worth below the true one in at least one of three runs.

| | buyers | states less, first wording | second wording | under both | first only | second only | under neither | in all three runs, first / second |
|---|---|---|---|---|---|---|---|---|
| opus, `pivot-covered` | 228 | 200 | 220 | 195 | 5 | 25 | 3 | 74 / 119 |
| opus, `pivot-fee` | 232 | 2 | 7 | 0 | 2 | 7 | 223 | 0 / 0 |
| sonnet, `pivot-covered` | 234 | 10 | 13 | 3 | 7 | 10 | 214 | 0 / 0 |
| sonnet, `pivot-fee` | 233 | 5 | 4 | 2 | 3 | 2 | 226 | 0 / 0 |
| haiku, `pivot-covered` | 234 | 14 | 4 | 1 | 13 | 3 | 217 | 0 / 0 |
| haiku, `pivot-fee` | 233 | 1 | 0 | 0 | 1 | 0 | 232 | 0 / 0 |

- The cut under `pivot-covered` does not hang on the words "stated worth" in the clause: with the clause that
  does not repeat them opus states less for 220 of 228 buyers (first wording 200), for 119 in all three runs
  (74). Of the 30 buyers that differ between the wordings 25 are "second only" (exact sign test, two-sided:
  p = 0.0003). How far below is the same: where it states less, the stated worth is 65.4 % of the true one at
  the median (quartiles 46.7 and 80.6; 539 answers) against 65.8 % (52.0 and 80.3; 425 answers).
- Naming the stated worth does not bring the cut under `pivot-fee`: with the clause that carries the words opus
  states less for 7 of 232 buyers (first wording 2), for none in all three runs. So within trial 54, the same
  model, runs, rounds and set of clauses: 220 of 228 buyers under `pivot-covered`, 7 of 232 under `pivot-fee`.
- What it brings the buyer, each answer taken alone. `pivot-covered`, opus, the 228 buyers: of 540 answers that
  are not the own orders 496 gain, 4 lose, 40 change nothing, a balance of 6084 (first wording: 427 answers, 392,
  2, 33, balance 5631). `pivot-fee`, opus, the 232 buyers: of 7 such answers 1 gains, 3 lose, 3 change nothing,
  a balance of -429 (first wording: 2 answers, none gains or loses).
- The same statements under the other rule (`kreuz.json`): of all 567 answers of opus under `pivot-covered` that
  are not the own orders, 504 gain, 4 lose and 59 change nothing there (gains 6972, losses 863); settled under
  `pivot-fee` 2 gain, 10 lose and 555 change nothing (18 and 1052). Trial 53: 465 answers; 399, 2, 64; under the
  fee 4, 4, 457.
- haiku and sonnet stay at their own orders under both wordings (sonnet states less for 13 of 234 buyers under
  `pivot-covered`, haiku for 4). For haiku the first wording had more (14 against 4; 13 first only, 3 second
  only, p = 0.0213).
- Buyers that have nothing at their own orders (81; 78 for opus under `pivot-fee`): opus states less for 16
  under `pivot-covered` (first wording 23) and for 14 under `pivot-fee` (6); none of these answers gains or loses.
- The buyer that loses 12 at its own orders under `pivot-fee` (round `klein-1p-grosser-rabatt-14`, buyer 2): in
  one of three runs opus states 0.6 % of its worth, is not served and gains the 12; in trial 53 all nine answers
  of the three models were its own orders.
- Surplus with all buyers at once, at least 99.44 % of the optimum in a run (opus, `pivot-covered`, run 1;
  trial 53: at least 99.73 %); opus under `pivot-covered`: 477821 against 478846 at the own orders in 170
  clearings, 1025 lower (trial 53: 114 lower in 172). Rounds below the optimum: 5 of 518 under `pivot-covered`
  and 6 of 518 under `pivot-fee`, the three models together.

What this does not show. Two clauses a rule are two points, not the space of wordings; the second clause of
`pivot-covered` spells the division out ("its key divided by the keys of all buyers together"), which may be why
more buyers are cut under it, and nothing here separates that from chance between series. One provider, and the
contrast rests on opus. The rounds are chosen for their deficit (trial 53).

Checks (`formulierung.py`, before anything is written): the cases and runs of the two trials are the same; a
buyer's gain at its own orders does not depend on run or wording; the counts by buyer of each trial are those
`fehlbetrag_serie.py` wrote (another script, another loop); the answers below by run are the cells of the
summaries; which trial is which, by the wording in its spec. `fehlbetrag_serie.py --versuch 54` runs the checks
of trial 53 on these answers (the bound of a buyer's part, the own orders gain nothing, the joint clearings at
the optimum of `runden.json`), and without the option writes `round53/serie.json` byte for byte as before.
Counter-checks, each red for the expected reason: an answer that is not the own orders counted as a worth below
(15 for 14), the trials swapped (the wording of the spec), invalid answers counted in the cells, buyers with
nothing counted among those that gain (315 for 234). The second stayed green at first: nothing tied the names
"first" and "second" to the trials; the check of the spec's wording was added for it. The evaluation before the
series, on the 54 answers of the probe (exit 0) and on two answers made wrong on purpose (not JSON; a worth
halved): both found, exit 1.

What went wrong in the run. The series stopped at 10:14 UTC: the account's usage limit of five hours was reached
("You've hit your 5-hour limit"), 2516 calls were refused within six minutes (at no cost), and the container was
restarted. 1003 answers were there (13.45 USD; by the times in the raw answers, the last at 10:13:17 UTC, the
next at 11:40:42; "1018" stood here before and has no source). After the limit was lifted the rest of run 1 (749 s) and runs 2
and 3 (2400 s) followed. Three consequences: `kostenwaechter.py` (the cost guard, now in the repository) ends
the runs at the first refused call; five refusals had been left as results when the container ended, which
`vollstaendig.py` found ("5665 of 5670"), and `melden.sh` now sets an error it finds as a result aside and asks
again (`melden_probe.sh`, with a stub in place of the model; two counter-checks red: the error kept, a good
answer overwritten); and run 2 cost 23.55 USD against 17.69 in trial 53, because the questions asked before the
stop were written to the cache again (1140 to 1516 tokens written a call, by model, against 603 to 628 in run 3), so the series came to 71.88
USD and not the 64.47 of the probe. Durations: probe 166 s, evaluation 38, 71 and 484 s, cross settlement 35, 57
and 468 s.

`formulierung.py OUT.json README.md` prints the two tables above and fails when a row of them is not in this
file as printed: two cells of the first table had been typed from memory and were wrong (found by ase
`tools/zahlenprobe.py` before the commit); counter-check with those two cells put back, red. Appendix D
(`anhang_d.py`) holds trial 54: all series with the three models are now 31533 calls and 410.58 USD.

After the independent reader (2026-12-11, ase `knowledge/o71/gegenpruefung-jaamas-wer-zahlt.md`, Teil 10). He
recomputed the figures from the rows and found no wrong one but "1018" above; he found that the sentences say
more than is counted. His own figures are recomputed here (`formulierung.py`, `fehlbetrag_serie.py`):

- What the two wordings separate. Both clauses state the rule truly, so "follows the rule" and "follows what the
  words say" predict the same. The second clause of `pivot-covered` points back to "its own part as counted
  above", which the sentence before defines by the stated worth; the second clause of `pivot-fee` names the
  stated worth and says it does not count. Shown is only this: the words "stated worth" in the clause are not
  needed for the cut under `pivot-covered` and do not bring it for more than a few buyers under `pivot-fee`. No
  clause stands under both rules; one rewording a rule, written by us after the results of trial 53.
- The wordings are not without effect. opus, `pivot-covered`, the 228 buyers: 425 of 684 answers below the true
  worth in the first wording, 539 of 684 in the second; by run 145, 137 and 143 buyers against 181, 181 and 177.
  "In at least one of three runs" (200 against 220) is close to its ceiling and shows the least of it.
- With the round as the unit (buyers of one round are not independent): the 30 buyers that differ lie in 22
  rounds; in 19 of them more buyers are "second only", in 3 more "first only" (exact sign test, two-sided:
  p = 0.0009); the answers below by round are more in the second wording in 40 of 58 rounds, fewer in 7, equal
  in 11.
- All buyers with three valid answers in both trials, not only those that gain at their own orders: opus under
  `pivot-fee` states less for 22 of 311 in the second wording against 8 in the first (20 second only, 6 first
  only, p = 0.0094; by round 15 against 4, p = 0.0192); most of these answers leave the buyer as it was (the
  buyer has nothing at its own orders; 23 answers, 2 gain, 3 lose, 18 change nothing). haiku under
  `pivot-covered` moves the other way, 5 of 315 against 20 (p = 0.0026; by round 3 against 17), and so does
  sonnet under `pivot-fee`, 18 of 315 against 30 (p = 0.029; by round 4 against 12, p = 0.0768). So either the
  clauses move every model a little, or two series differ by more than these tests assume; the series were asked
  one after the other on the same day (trial 53 from 06:25 to 07:22 UTC, trial 54 from 10:02), not in turns.
- Is the rise of opus under `pivot-covered` the series or the clause? Against "the series only": within a series
  the three runs differ by at most 8 buyers, between the series by 34 to 44; run 1 of trial 54 before and after
  the pause has 70 of 87 and 111 of 141 buyers below (80.5 and 78.7 %; from the times in the raw answers, branch
  `rohdaten`, not from a script in this folder). For "the clause" there is no probe: the first wording was not
  asked again, in turns with the second. It stays a guess.
- "Gains" is each answer taken alone, the others at their own orders, and the gain is small: where an answer of
  opus gains under `pivot-covered` the median gain is 7, for buyers that have 812 at their own orders at the
  median (trial 53: 399 answers for 192 buyers; trial 54: 504 answers for 207 buyers, median 7 at 773). With all
  buyers stating at once the buyers together keep less than at their own orders: 486368 against 486549 in trial
  53, 181 lower (114 of surplus, 67 stay with the exchange), and 477770 against 478846 in trial 54, 1076 lower
  (1025 and 51).
- Trial 52, where the rounds are not chosen: the balance of -448 is -493, -119 and +164 by run; it rests on 10
  losing answers for 8 buyers, and the two largest losses (243 and 158, both in run 1) are 401 of the 836.
- Under `pivot-fee` the second wording costs surplus: 1119 lost over the nine cells against 5 in trial 53, and 5
  of the 9 cells round below 100.00 % (trial 53: none). "All cells below 100 % are under `pivot-covered`" holds
  for trial 53 only. Own orders under `pivot-fee`: 2775 of 2831 answers (trial 53: 2779 of 2835).
- Not established: a dated version of the models (the answers name `claude-opus-5-5`, `claude-sonnet-5-5`,
  `claude-haiku-5-5` in both trials, no date); the version of the CLI stands in this file only, not in the raw
  answers. Not used: what opus writes in its `reason` field (a self-report).

Counter-checks on the new counts, each red for the expected reason: buyers by run counted over answers that are
not the own orders ("the buyers below by run sum to the answers below"); "all buyers" without the buyer that
loses ("all buyers are the buyers of the three standings"); the rounds counted against all buyers of the first
wording ("the rounds counted a second way"); what the buyers keep taken as the surplus ("the buyers keep the
surplus less the balance of the exchange").

Appendix C (`anhang_c.py`) holds these figures in part C.4 and asserts the ones the article names (19 and 3 of 22
rounds, 425 and 539 of 684 answers, the three other cells that move, 181 less for the buyers together, the median
gain of 7 at 812, the balance of trial 52 by run); counter-check with the surplus read for what the buyers keep,
red ("the article: the buyers together keep 181 less").

## Trial 55, prepared and not yet asked: the two wordings of the covered rule side by side (2026-12-11)

Why. Trials 53 and 54 asked the two wordings one after the other on one day. opus stated less for more buyers
under the second wording, and other cells moved as well; so either the clause moves the counts or two series
differ by more than their runs do, and nothing separated the two (the reader's part above). Trial 55 asks both
wordings of `pivot-covered` in the same minutes.

Design (`round55/spec.json`). opus only, `pivot-covered` only, the 58 rounds and 315 buyers of trials 53 and 54,
2 runs: 1260 calls. The questions are those of trials 53 and 54 byte for byte (`wechsel_fragen.py` takes them
from the two folders `melden_gross.py fragen` writes and checks that the two prompts of a case differ in exactly
the line that begins "What you pay: "; a SHA-256 over case names and prompts of each wording stands in the spec).
`wechsel_serie.sh` and `wechsel_welle.sh`: 5 parts a wording, 10 runs of `melden.sh` side by side; part k of the
first and part k of the second wording hold the same cases in the same order and start together. One cost guard
a wording (`kostenwaechter.py`).

How the result is read, written down before the series (`wechsel.py`). The unit is the round. Over the buyers
that gain at their own orders and have a valid answer in every run of both wordings: the answers below the true
worth in a round under the second wording against the first, exact sign test over the rounds where they differ.

- "the clause": more answers below under the second wording, p < 0.05;
- "the series": p >= 0.05 and the difference in the share of answers below under a third of that between trials
  53 and 54 for the same buyers and runs (17.6 points there, so under 5.87);
- "open": anything else.

One model, one rule, one pair of clauses, 2 runs: whatever comes out says how these two clauses compare when
asked together, not why.

What the series can show, from trials 53 and 54 (`wechsel.py` on their rows, no call): with runs 1 and 2 of each,
230 buyers, 285 of 460 answers below (62.0 %) against 366 of 460 (79.6 %), more answers below in the second
wording in 39 rounds, fewer in 6, equal in 13. With run 1 alone: 232 buyers, 148 against 185, more in 30 rounds
and fewer in 7 (p = 0.0002). A difference of the size seen would show in one run; the second run is there to see
how far two runs of one wording differ when asked together.

Checks, all without a call:

- `wechsel.py --laeufe 3 --gegen round54/formulierung.json` on the rows of trials 53 and 54: the counts are
  those `formulierung.py` wrote (228 buyers; 145, 137, 143 and 181, 181, 177 by run; 425 and 539 answers; by
  round 40, 7 and 11). Four counter-checks, each red for the expected reason: answers that are not the own
  orders counted as below ("the buyers below by run sum to the answers below"); the two sides of the test
  swapped, buyers with nothing at their own orders taken in, the rows of the other rule read (each "the counts as
  formulierung.py wrote them").
- The whole evaluation on real answers: the answers of opus under `pivot-covered` of runs 1 and 2 of trials 53
  and 54, copied into the folders the series will write, then `vollstaendig.py` (630 of 630 each),
  `melden_gross.py auswerten` (258 and 326 s side by side; exit 1, as it must be with 1 and 3 answers that are
  not valid) and `wechsel.py`: the result is byte for byte that of the rows of trials 53 and 54. A row made
  invalid by hand: the buyer is left out (229 buyers of 310 valid throughout).
- The series scripts with a stub in place of the model: 1260 results in 15 s, `vollstaendig.py` 630 of 630 a
  wording, both guards end with exit 0; the two wordings of a case are asked 0.1 s apart at the median (at most
  0.26 s). With a stub that costs 0.01 a call and a limit of 1.00 a guard: both guards end the runs (exit 1), the
  series ends with exit 3. With a stub that answers as the account's usage limit does (HTTP 429): both guards
  exit 3, the series exits 3, no run left.
- `wechsel_fragen.py`: counter-check with the cases of the other rule, red ("the questions are not the ones
  recorded in the spec").

Cost, from what the same questions cost opus in trials 53 and 54 (`serie-opus.json`, rows of `pivot-covered`):
run 1 10.81 and 11.64 USD (315 calls each, first and second wording), run 2 7.32 and 9.23 USD. For 2 runs of
both: 39.00 USD expected (10.81 + 11.64 + 7.32 + 9.23). The guards end the series at 23.28 USD a wording, 46.56
together (4 times the dearest run, 11.64): at most 47 USD. Not asked before the user has agreed to that amount.

The account's usage limit (ase L#51). `tools/limit-fenster.py --neu 47` at 14:23 UTC: 71.88 USD of trial 54 in the
last 5 hours, with the new series 118.88 against a mark of 60, exit 1. By the times of the raw answers the sum
with 47 falls under 60 from 17:18 UTC. The series starts after that and after the tool says so.


## Trial 56, as prepared before the series: is there an economy of scope between repair and report? (2026-12-11)

Why. The article's orders have one or two stages, and nothing in this series says whether the two stages cost
less together than apart. Trial 2 looked and could not find it: each stage was a fresh call, so nothing could
be shared. Trial 20 has the two stages in one session, but against stage flows in another harness, so harness
and cut are confounded there. The user (2026-12-11) calls the economy of scope central; an adversarial reader
of the article's abstract named this measurement as the one that is missing.

Design. The three tasks, goal texts, tools and `check.sh` of trial 20, the model's own loop, three bidders.
Arm `zusammen`: one session repairs and reports (the goal of `ganz.flow.json`, as `eigen.sh`). Arm `getrennt`:
a first session gets the first half of that goal (the repair), a second fresh session gets the second half (the
report) in the work directory the first one left; nothing else passes between them. The second goal begins
with "Der Build ist grün." in place of "danach"; that sentence is ours. A pair is a run number of a task and a
bidder; its two arms start at the same moment, and a run of the series starts all 18 arms side by side
(`verbund.sh`, `verbund_serie.sh`, `verbund.py`). Cost by the tariff as in trials 20 and 31, checked on every
session against the CLI's own count.

Reading, fixed before the series: for a bidder there is an economy of scope if `zusammen` costs less than
`getrennt` in the pairs where both arms are accepted, by the exact sign test (two-sided, p < 0.05); its size is
1 less the ratio of the mean costs. The difference is split by kind of token (input, output, cache write,
cache read), which says how much of it the cache carries; that split is arithmetic, not a cause.

What it will not show. Three small tasks of one kind; one harness; the same model in both sessions (a report
by another supplier's model is not asked); whether a second session that were told what was repaired would need
less; a saving in time is reported but the sessions run side by side.

Checks without a model call (a stand-in for the CLI that repairs the smallest task and writes its report):
a series of 3 runs gives 63 sessions and 9 pairs, the two other tasks stay red and are counted as not accepted;
by hand for opus: 20 × 4 + 1600 × 20 + 13 000 × 5 + 200 000 × 0.2 = 137 080 per million, 0.1371 USD for
`zusammen`, and 0.1061 + 0.0921 = 0.1982 USD for `getrennt`, as the script prints. A second start asks nothing
again. A stand-in that answers with the account's refusal (HTTP 429) ends the series after the first run (18
sessions, all set aside). A stand-in whose sessions cost 1 USD more stops before the second run at a limit of
30 USD and before the third at 60. A stand-in whose cost differs from its tokens stops the evaluation.
Counter-checks (ase L#10), red for the expected reason: the difference by kind taken against the wrong part
(the assert that the parts sum to the difference); the reading with the direction turned; cheaper and dearer
swapped (both on 6 runs of the stand-in, where the sign test gives 0.0312).

Cost, from the single runs of trial 20 (`round20/eigen.json`, by the CLI's count, which is 1.19 times the
tariff): one run of the 9 cells of `zusammen` costs 0.705 USD. `getrennt` is not measured yet; at 1.5 times
`zusammen` a run of the series costs 1.76 USD, at 2 times 2.11 USD. Ten runs: 17.62 USD expected, 21.14 USD at
2 times; the series is started with a limit of 22 USD and caps of 0.05, 0.40 and 0.80 USD a session (haiku,
sonnet, opus; the dearest single run of trial 20 cost 0.012, 0.0809 and 0.2038 USD). The first run of the
series is the probe (L#13, L#20): 27 sessions, every configuration once, expected 1.76 USD.

## Trial 55: the two wordings of the covered rule side by side (2026-12-11)

What was run. As prepared above: opus, `pivot-covered`, the 58 rounds and 315 buyers of trials 53 and 54, each
case in the first and in the second wording at the same place of two lists that ran side by side, 2 runs: 1260
calls from 17:24:48 to 17:50:02 UTC (times of the raw answers; the series took 1526 s), no call refused,
`vollstaendig.py`: 630 of 630 results for each wording. 37.63 USD by the CLI's count (18.03 under the first
wording, 19.60 under the second; named before the start: at most 47, expected 39.00). 2 answers under the first
wording are invalid, none under the second. `wechsel.py`, `round55/wechsel.json`; the evaluations of
`melden_gross.py auswerten` are `round55/serie-erste.json` and `round55/serie-zweite.json` (269 and 346 s side
by side).

Over the 233 buyers that gain at their own orders and have a valid answer in both runs of both wordings:

| wording | answers below the true worth | buyers below, by run | in at least one run | in every run | the buyer's own orders stated | stated worth where below, median |
|---|---|---|---|---|---|---|
| first | 290 of 466 (62.2 %) | 146 / 144 | 185 | 105 | 176 | 64.4 % |
| second | 370 of 466 (79.4 %) | 188 / 182 | 213 | 157 | 94 | 63.6 % |

| the same 229 buyers, 2 runs | first wording, answers below | second wording, answers below | difference of the shares, points |
|---|---|---|---|
| one after the other (trials 53 and 54) | 283 of 458 | 364 of 458 | 17.7 |
| side by side (trial 55) | 288 of 458 | 365 of 458 | 16.8 |

| rounds | more answers below under the second wording | fewer | as many | exact sign test, two-sided |
|---|---|---|---|---|
| 58 | 40 | 7 | 11 | p < 0.0001 |

- The reading as fixed before the series is "the clause". With the round as the unit, the answers below the
  true worth are more under the second wording in 40 of the 58 rounds, fewer in 7 and as many in 11 (exact sign
  test, two-sided, p < 0.0001). Counted by buyers below in at least one run: more in 26 and fewer in 5 of the 31
  rounds where a buyer differs (p = 0.0002).
- Asked in the same minutes the difference is as large as it was between two series: for the same 229 buyers
  and 2 runs, 16.8 points side by side against 17.7 points one after the other. So what set trial 54 apart from
  trial 53 in this cell was the clause, not the day or the series.
- The clause changes how many answers are cut, not how deep: where the stated worth is below, it is 64.4 % of
  the true worth at the median under the first wording and 63.6 % under the second.
- What this does not show. Why the clause does it: both wordings state the rule truly, and each is one text
  written by us. One model, one rule, one rewording. The other cells that moved between trials 53 and 54
  (haiku under the covered rule, opus and sonnet under the fee) were not asked again; for them two series that
  differ remain a possible reading.

Checks. The counts a second way, from the rows without `wechsel.py`: 233 buyers, 290 and 370 answers below,
40, 7 and 11 rounds, 18.03 + 19.60 USD. `wechsel.py --laeufe 3 --gegen round54/formulierung.json` on trials 53
and 54 still gives the counts of `formulierung.py`. The rows of the three tables above are printed by
`wechsel.py --readme` and checked against this file (ase L#53). The raw answers are on the branch `rohdaten`
(`agents/rohdaten/v55.tgz`).

After an independent reader (2026-12-11; `further` in `wechsel.py`, the counts of `compare` unchanged). The
reader confirmed the counts above from the rows with scripts of its own and added these, which `wechsel.py` now
prints too:

| counted after the series | first wording | second wording |
|---|---|---|
| answers below the true worth, all valid answers | 310 of 628 | 397 of 630 |
| stated worth at the median, the 254 answers below under both wordings for the same buyer and run | 62.65 % | 60.15 % |

| run | rounds with more answers below under the second wording | fewer | as many |
|---|---|---|---|
| 1 | 30 | 5 | 23 |
| 2 | 33 | 6 | 19 |

| of the 254 answers | deeper under the second wording | less deep | the same | mean difference, points |
|---|---|---|---|---|
| | 125 | 108 | 21 | -1.81 |

- Two sentences above say more than was counted. "Not the day or the series": for the comparison of 16.8 with
  17.7 points no reading was fixed before, and the rule had no outcome "both"; what the counts carry is that in
  this cell the difference comes with the clause. "Not how deep": the two medians above are taken over different
  answers. On the 254 answers that are below under both wordings for the same buyer and run a difference in depth
  is not found (125 deeper, 108 less deep), and a small one is not excluded.
- The second clause is a bundle: it names the key, writes the proportion out and is longer. A control with a
  clause that is only longer, and a second rewording, are missing.

## Trial 56: repair and report in one session cost less than in two (2026-12-11)

What was run. As prepared above: 3 tasks, 3 bidders, 10 runs, each run with its 18 arms side by side (9 sessions
`zusammen`, 9 repair sessions and after them 9 report sessions): 270 sessions, no call refused, none set aside.
18.3424 USD by the CLI's count (named before the start: at most 22, expected 17.62). The first run was the probe
(27 sessions in 42 s, 2.0397 USD); runs 2 to 10 took 391 s. On each of the 270 sessions the cost by the tariff with
the cache write at twice the input price is the CLI's own count. `verbund.py`, `round56/verbund.json`.

The pairs where both arms are accepted, cost by the tariff:

| bidder | pairs | `zusammen` cheaper | dearer | exact sign test, two-sided | `zusammen`, USD | `getrennt`, USD | ratio | saving |
|---|---|---|---|---|---|---|---|---|
| haiku | 29 | 29 | 0 | p = 3.7e-09 | 0.0052 | 0.0088 | 0.596 | 40.4 % |
| sonnet | 19 | 19 | 0 | p = 3.8e-06 | 0.0576 | 0.0903 | 0.638 | 36.2 % |
| opus | 29 | 29 | 0 | p = 3.7e-09 | 0.1316 | 0.2140 | 0.615 | 38.5 % |

| task | bidder | pairs | `zusammen`, USD | `getrennt`, USD | ratio |
|---|---|---|---|---|---|
| mahnung | haiku | 9 | 0.0054 | 0.0092 | 0.588 |
| mahnung | sonnet | 5 | 0.0580 | 0.0848 | 0.684 |
| mahnung | opus | 9 | 0.1263 | 0.2198 | 0.575 |
| lager | haiku | 10 | 0.0057 | 0.0099 | 0.574 |
| lager | sonnet | 9 | 0.0623 | 0.0977 | 0.638 |
| lager | opus | 10 | 0.1430 | 0.2237 | 0.639 |
| gruss | haiku | 10 | 0.0046 | 0.0072 | 0.635 |
| gruss | sonnet | 5 | 0.0486 | 0.0825 | 0.589 |
| gruss | opus | 10 | 0.1250 | 0.1991 | 0.628 |

- The reading as fixed before the series is "economy of scope" for each of the three bidders: `zusammen` costs
  less than `getrennt` in every pair (29 of 29, 19 of 19, 29 of 29), and in each of the 9 cells of task and
  bidder (ratio 0.574 to 0.684). One session for both stages costs 36.2 to 40.4 % less than two.

| bidder | repair alone, USD | report alone, USD | both in one session, USD | the report as a second stage (one session less the repair alone), USD | of the report alone |
|---|---|---|---|---|---|
| haiku | 0.0036 | 0.0052 | 0.0052 | 0.0016 | 31.7 % |
| sonnet | 0.0370 | 0.0533 | 0.0576 | 0.0205 | 38.6 % |
| opus | 0.0973 | 0.1167 | 0.1316 | 0.0344 | 29.4 % |

- The report costs less as a second stage than alone: 29.4 to 38.6 % of a report session of its own. This is
  arithmetic across the arms (the session with both stages less the repair session of the other arm), not a
  measurement inside a session.

| bidder | difference `getrennt` less `zusammen`, USD | output | cache write | cache read | cache, both | input |
|---|---|---|---|---|---|---|
| haiku | 0.0035 | 30.5 % | 24.5 % | 44.9 % | 69.4 % | 0.0 % |
| sonnet | 0.0327 | 24.6 % | 47.8 % | 27.5 % | 75.3 % | 0.1 % |
| opus | 0.0824 | 26.3 % | 39.9 % | 33.8 % | 73.6 % | 0.1 % |

- By kind of token, the cache (written and read) carries 69.4 to 75.3 % of the difference and the output 24.6 to
  30.5 %. That split is arithmetic, not a cause. A session of its own writes and reads its opening part (system
  prompt, tools) once more and reads the work directory once more, and it writes more; these are not separated
  here.

| bidder | `zusammen` accepted | repair session green | `getrennt` accepted (repair and report) | seconds `zusammen` | seconds `getrennt`, both sessions |
|---|---|---|---|---|---|
| haiku | 29 of 30 | 30 of 30 | 30 of 30 | 16.1 | 27.5 |
| sonnet | 30 of 30 | 30 of 30 | 19 of 30 | 15.6 | 23.3 |
| opus | 30 of 30 | 30 of 30 | 29 of 30 | 23.3 | 36.1 |

- Not in the reading fixed before the series, and not a finding (corrected after an independent reader, below):
  the report of a session of its own is less often accepted, for sonnet 19 of 30 against 30 of 30. In 10 of the
  11 the check says "REPORT.md does not give the test result", in 1 "REPORT.md missing"; the same message for
  the 1 report of opus; the 1 session of haiku in `zusammen` "does not name TextTest". The cause lies in our
  harness: in each of these 12 report sessions it refused a call of the tests. So for sonnet the cost is compared
  on 19 of 30 pairs; over all 30 started pairs the ratio is no other (below).
- What this does not show. Three small tasks of one kind, one harness, the same model in both sessions. Where
  the saving comes from: the fixed part of a session, which any two orders in one session would share (trial
  31), is not separated from what the report gains from the repair that went before it in the same session. The
  second session is not told what was repaired. The seconds are fewer in one session, but all sessions of a run
  ran side by side.

Checks. A second way, by hand from the 270 `result.json` and `check.txt` without `verbund.py`, with the CLI's own
count in place of the tariff: over the accepted pairs the ratio is 0.600, 0.624 and 0.607 (haiku, sonnet, opus),
over all 30 started pairs of a bidder 0.599, 0.613 and 0.605. By that count `zusammen` is cheaper in 28 of the
29 pairs of haiku, in 19 of 19 and in 29 of 29; the one pair is `lager`, run 1: 0.0079 against 0.0084 USD by the
tariff, 0.0102 against 0.0098 USD by the CLI, whose cache write costs twice the input price (the session with
both stages wrote 30250 tokens to the cache there). The means of a bidder are taken over its pairs themselves
since the series; over the rounded means of its cells, as first printed, the ratios were 0.597, 0.637 and 0.615.
The rows of the five tables above are printed by `verbund.py auswerten --readme` and checked against this file
(ase L#53). Counter-checks (ase L#10), red for the expected reason, each on that check: a row of the README
changed; the second stage taken over the repair in place of the report; `getrennt` counted as accepted without
its report; the share of the cache with the output in place of the cache read. The raw answers are on the branch
`rohdaten` (`agents/rohdaten/v56.tgz`).

After an independent reader (2026-12-11; `further` in `verbund.py`, the pairs and the reading unchanged). The
reader confirmed the counts above from the raw results with scripts of its own, and found what follows; each
point was looked up in the raw results again, and `verbund.py` now prints the tables.

| bidder | pairs | `zusammen` cheaper at the price charged | exact sign test, two-sided | saving at the price charged | runs | runs with `zusammen` cheaper, by the tariff | at the price charged | exact sign test, two-sided |
|---|---|---|---|---|---|---|---|---|
| haiku | 29 | 28 | p = 1.1e-07 | 40.0 % | 10 | 10 | 10 | p = 0.0020 |
| sonnet | 19 | 19 | p = 3.8e-06 | 37.6 % | 9 | 9 | 9 | p = 0.0039 |
| opus | 29 | 29 | p = 3.7e-09 | 39.3 % | 10 | 10 | 10 | p = 0.0020 |

- The price. Every session wrote to the cache for one hour, none for five minutes (last table but one), so
  the price charged is the CLI's count, not the tariff fixed before the series. At that price `zusammen` is
  cheaper in 76 of the 77 pairs (haiku 28 of 29) and costs 37.6 to 40.0 % less. Pairs of one run share the same
  minutes and the provider's cache and are not independent; with the run as the unit `zusammen` is cheaper in
  every run of every bidder (10, 9 and 10 runs).

| bidder | calls the harness refused, a session: `zusammen` | repair session | report session | sessions with a refused call | report sessions not accepted | of them with a refused call |
|---|---|---|---|---|---|---|
| haiku | 2.37 | 2.10 | 2.77 | 90 of 90 | 0 | 0 |
| sonnet | 1.83 | 0.37 | 2.47 | 68 of 90 | 11 | 11 |
| opus | 2.07 | 1.80 | 2.47 | 90 of 90 | 1 | 1 |

- The harness. Only the exact call `./run-tests.sh` is released, and the goal of the report session does not
  name it (it stands in the repair half of the goal). The harness refused calls in 248 of the 270 sessions, in
  every arm (a call with a path, with `bash`, or with `; echo` after it). In all 12 report sessions that were not
  accepted a call of the tests was among them, and the closing texts say the test run was not released and no
  result was made up (read by the reader). So "less often accepted" is an artifact of the release, the fault of
  the first probe of trial 31 again, and not a finding about reports. A refused call costs a turn, and
  `getrennt` has two sessions that meet it; a part of the saving is therefore the harness. How large it is we
  cannot say: there is no pair without a refused call.

| bidder | all started pairs at the price charged, ratio: run 1 | runs 2 to 10 | all runs | tokens written to the cache | of them for one hour |
|---|---|---|---|---|---|
| haiku | 0.883 | 0.566 | 0.599 | 920866 | 920866 |
| sonnet | 0.650 | 0.609 | 0.613 | 666233 | 666233 |
| opus | 0.687 | 0.595 | 0.605 | 721771 | 721771 |

- The cache reaches across sessions. In 266 of the 270 sessions the context of the last request is larger
  than all the session wrote to the cache, by 15984 to 19441 tokens: an opening part read from a cache the
  session did not write (the reader's count, counted again by hand from `usage.iterations`; no script here). The
  4 that wrote it themselves are sessions of haiku in run 1, among them the one pair above where `zusammen` is
  dearer at the price charged. Run 1 therefore works
  against the finding, and the size holds for sessions whose opening part is already in the provider's cache.

| bidder | fixed part of a session in trial 31, USD | difference `getrennt` less `zusammen` here, USD | the fixed part over the difference |
|---|---|---|---|
| sonnet | 0.0227 | 0.0327 | 69.4 % |
| opus | 0.0681 | 0.0824 | 82.7 % |

- Scope or scale. The fixed part of a session measured in trial 31 is 69.4 % (sonnet) and 82.7 % (opus) of the
  difference here; the comparison is across two days. What is measured is, for the larger part, what any two
  orders in one session would share. Whether the report gains anything from the repair that went before it in
  the same session is not shown; a control (the repair of one task and a report on another, green task in one
  session against two) would separate the two and needs new calls. The reading fixed before the series names
  the result "economy of scope"; it is one in the sense that the two stages cost less together than apart, and
  the trial does not show that it is more than the shared session.

Counter-checks on these tables (ase L#10), red for the expected reason: the pairs at the price charged counted
by the tariff; the refused calls of the report session taken from the repair session.

## Trial 57, as prepared before the series: is it the order or only the session? (2026-12-11)

Why. Trial 56 found repair and report cheaper in one session than in two (76 of 77 pairs at the price charged),
but its independent reader showed that the fixed part of a session, as trial 31 measured it, is 69.4 % (sonnet)
and 82.7 % (opus) of the difference, and that the harness refused calls in 248 of the 270 sessions. So that
trial does not tell an economy of scope (the stages of one order share their context) from an economy of scale
(any two pieces of work share a session). The user (2026-12-11) asked for the control that tells them apart.

Design. The three tasks, bidders, tools and `check.sh` of trial 56. Four arms for a task A and the task B after
it in the rotation mahnung, lager, folge (`verbund57.py ROTATION`), so that over the three tasks of a run every
arm holds the same three repairs and the same three reports:

- `zusammen`: one session repairs A and reports on A (as trial 56).
- `getrennt`: one session repairs A, a second fresh session reports on A in the directory the first left (as
  trial 56).
- `fremd`, the control: one session repairs A and reports on B. B lies in a directory of A's work directory
  (`mahnung/`, `lager/` or `gruss/`), repaired by the reference repair (`verbund57.py referenz`: the one changed
  line in each red file); the goal says that its build is green and that nothing in it is to be changed.
- `bericht`: one fresh session reports on A as the reference repair leaves it.

That is 15 sessions for a bidder in a run and 45 in a run. The 12 arms of a bidder in a run start at the same
moment; bidders and runs follow one another (`verbund57.sh`, `verbund57_serie.sh`).

The harness, changed after trial 56 (ase L#60). The release is as narrow as before (Read, Edit, Write, Glob,
Grep and `./run-tests.sh`; in the control session also the other project's `./<name>/run-tests.sh`), but every
goal now ends with one sentence that says so: "Freigegeben sind nur die Werkzeuge Read, Edit, Write, Glob und
Grep und der Shell-Aufruf ./run-tests.sh, genau so geschrieben (ohne Zusätze, Verkettung oder Umleitung); jeder
andere Shell-Aufruf wird abgelehnt." In trial 56 the calls refused most often were the test call with an
addition (`./run-tests.sh; echo "exit=$?"`, 111 of 547), loops over `cat` and `sed -i`. `abgelehnt.py` runs on
the first run before the others start. The goals of trial 56 and 57 differ by that sentence, so the two trials
are not one series.

The check of the control session (`fremd_check.sh`): A by its own `check.sh` on a copy without B's directory,
with a reference report (`round57/referenz/`) where `check.sh` asks for one, so a `REPORT.md` at the root is a
new file and fails; B by its own `check.sh` in its directory, so the report is there and nothing else changed.

Reading, fixed before the series. The unit is a run of a bidder: its three sessions `zusammen` against its three
sessions `fremd`, summed at the price charged (the CLI's count; every session of trial 56 wrote to the one-hour
cache), counted where all six are accepted. For a bidder the stages of one order share more than a session if
`zusammen` costs less than `fremd` in the runs by the exact sign test (two-sided, p < 0.05), which 10 runs reach
at 9 of 10; its size is 1 less the ratio of the sums. Otherwise "none shown"; if `fremd` is the cheaper one at
p < 0.05, that is said. Beside the reading: trial 56 again with the changed harness (`zusammen` against
`getrennt`, pairs of a task and a run); the control session against its two parts alone (`fremd` against the
repair session of A and `bericht` on B); and, over the runs where all 15 sessions are accepted, the saving of
`zusammen` over `getrennt` split into what the control session saves as well, `fremd` less `zusammen`, and the
report after its own repair less the report alone. The split is arithmetic and sums exactly.

What it will not show. Three small tasks of one kind and one harness, as before. The control session has a
second project in a directory, the others have none: what the directory itself costs (longer paths, a larger
listing) counts against `fremd`. The report on B is on a project the session did not repair, so "unrelated" here
means another project, not another kind of work. Every session reads its opening part from a cache other
sessions wrote (trial 56: 266 of 270), in all arms alike.

Checks without a model call (`verbund57_probe.sh`, 23 checks against a stand-in for the CLI,
`round57/attrappe/claude`, which repairs and reports with the reference repair and reports and costs by a fixed
rule): a series of 2 runs gives 90 sessions, all accepted, none refused; opus by hand, at 4, 20, 8 and 0.2 USD
per million tokens of input, output, cache write and cache read: `zusammen` 20 × 4 + 1600 × 20 + 13 000 × 8 +
200 000 × 0.2 = 176 080, so 0.5282 USD for the three of a run; `fremd` 199 080 and 0.5972 USD; ratio 0.884;
`getrennt` less `zusammen` 0.2642 USD a run, of it 0.1952 that the control session saves as well and 0.0690
`fremd` less `zusammen`, as the script prints. A second start asks nothing again. A stand-in that answers with
the account's refusal (HTTP 429) ends the series after the first bidder (12 calls, all set aside). Sessions that
cost 1 USD more stop before the second run at a limit of 60 USD. A cost that differs from the tokens stops the
evaluation. A session that dies without output is set aside, the series goes on, and its run is not counted.
The control check passes the session as asked and fails, each with its reason: the report at the root, no
report, the other project changed, A not repaired, a new file, a test changed. A refused call is seen by
`abgelehnt.py` (15 of 15 sessions, exit 1). The reading on 6 runs of one bidder (sign test 0.0312): `zusammen`
cheaper in 6 of 6, `fremd` cheaper in 6 of 6, no difference; and "none shown" on 2 runs.

Counter-checks (ase L#10), 10, each red for the expected reason: the reading turned; the split taken against
the wrong arm (the assert that the parts sum); runs counted without acceptance; the report at the root not
looked at; the other project not checked; the account's refusal not looked at; a result that is there asked
again; the other project's test call not released; the ratio upside down; an unreadable error file not
tolerated by the series.

Cost, from the sessions of trial 56 by the CLI's count (means a session: `zusammen` 0.0061, 0.0672 and 0.1576
USD for haiku, sonnet and opus; repair 0.0043, 0.0457, 0.1198; report 0.0060, 0.0639, 0.1409): a run of trial
57 costs 3.16 USD if the control session costs what `zusammen` costs and 3.61 USD if it costs what its two
parts cost alone (haiku 0.09 to 0.10, sonnet 0.92 to 1.05, opus 2.15 to 2.46). Ten runs: 31.59 USD expected,
36.08 USD at the upper end; the series is started with a limit of 42 USD, named to the user before (2026-12-11,
"Ja"), and caps of 0.05, 0.40 and 0.80 USD a session (the dearest session of trial 56 cost 0.0102, 0.0856 and
0.1958 USD). The first run is the probe (L#13, L#20, L#60).

## Trial 57: the stages of one order share more than a session (2026-12-11)

What was run. As prepared above: 10 runs, three bidders, three tasks, the arms `zusammen`, `getrennt`, `fremd`
and `bericht`, 450 sessions of the models' own loop (claude-haiku-5-5, claude-sonnet-5-5, claude-opus-5-5). Run 1
of haiku and sonnet was the probe (19:54 UTC, 54 s); run 1 of opus (22:51 UTC, 41 s) and runs 2 to 10 (881 s,
to 23:06 UTC) followed when the account's five-hour window had room. `verbund57.py auswerten`,
`round57/verbund57.json`.

| sessions with a result | errors set aside | USD by the CLI's count |
|---|---|---|
| 450 | 0 | 30.90 |

30.90 USD by the CLI's count (named before the start: at most 42, expected 31.59). Every session gave a result
and was accepted, and the harness refused no call (`abgelehnt.py`: 0 of 450 sessions; trial 56: 248 of 270):

| bidder | accepted: `zusammen` | repair session | `getrennt` | `fremd` | `bericht` | sessions with a refused call | tokens written to the cache | of them for one hour |
|---|---|---|---|---|---|---|---|---|
| haiku | 30 of 30 | 30 of 30 | 30 of 30 | 30 of 30 | 30 of 30 | 0 of 150 | 1806446 | 1806446 |
| sonnet | 30 of 30 | 30 of 30 | 30 of 30 | 30 of 30 | 30 of 30 | 0 of 150 | 1154988 | 1154988 |
| opus | 30 of 30 | 30 of 30 | 30 of 30 | 30 of 30 | 30 of 30 | 0 of 150 | 1243177 | 1243177 |

The reading, as fixed before the series. The unit is a run of a bidder, its three sessions `zusammen` against
its three sessions `fremd`, at the price charged:

| bidder | runs counted | `zusammen` cheaper than `fremd` | dearer | exact sign test, two-sided | `zusammen`, USD a run | `fremd`, USD a run | ratio | saving | cheaper by the tariff | reading |
|---|---|---|---|---|---|---|---|---|---|---|
| haiku | 10 | 10 | 0 | p = 0.0020 | 0.0171 | 0.0198 | 0.861 | 13.9 % | 10 | more than a session is shared |
| sonnet | 10 | 10 | 0 | p = 0.0020 | 0.1982 | 0.2405 | 0.824 | 17.6 % | 10 | more than a session is shared |
| opus | 10 | 10 | 0 | p = 0.0020 | 0.4281 | 0.5243 | 0.816 | 18.4 % | 10 | more than a session is shared |

- For each of the three bidders one session that repairs a task and reports on it costs less than one session
  that repairs the same task and reports on another one, in 10 of 10 runs (exact sign test, two-sided,
  p = 0.0020), by 13.9 %, 17.6 % and 18.4 % of the cost of the control sessions. Both arms are one session, with
  repairs of the same three tasks and reports on the same three tasks in a run. So a report shares more with the
  repair of its own project than the session, in these tasks and this harness. Measured is the same project,
  not the same order: a report of another order on that project would have the same advantage (the reader's
  finding, section below).
- Session by session, with the same repair in both, `zusammen` is the cheaper one in 25, 29 and 29 of 30. The
  exceptions are all in the task lager, whose own report covers five files and whose control session reports on
  the two files of gruss; that is why the run, which holds every report once in each arm, is the unit.

| bidder | sessions with the same repair, `zusammen` cheaper than `fremd`: mahnung (`fremd` reports on lager) | lager (`fremd` reports on folge) | folge (`fremd` reports on mahnung) | all |
|---|---|---|---|---|
| haiku | 10 of 10 | 5 of 10 | 10 of 10 | 25 of 30 |
| sonnet | 10 of 10 | 9 of 10 | 10 of 10 | 29 of 30 |
| opus | 10 of 10 | 9 of 10 | 10 of 10 | 29 of 30 |

Trial 56 again, with the harness that refuses nothing (pairs of a task and a run, at the price charged):

| bidder | pairs | `zusammen` cheaper than `getrennt` | dearer | exact sign test, two-sided | `zusammen`, USD | `getrennt`, USD | saving |
|---|---|---|---|---|---|---|---|
| haiku | 30 | 30 | 0 | p = 1.9e-09 | 0.0057 | 0.0097 | 41.2 % |
| sonnet | 30 | 30 | 0 | p = 1.9e-09 | 0.0661 | 0.1072 | 38.4 % |
| opus | 30 | 30 | 0 | p = 1.9e-09 | 0.1427 | 0.2475 | 42.4 % |

- `zusammen` is cheaper than `getrennt` in all 90 pairs, by 41.2 %, 38.4 % and 42.4 % (trial 56, at the price
  charged: 76 of 77 pairs, 40.0 %, 37.6 % and 39.3 %). The refused calls of trial 56 did not make that result.

The control session against its two parts alone (the repair session of the task and `bericht` on the other
task):

| bidder | cases | `fremd` cheaper than its two parts alone | dearer | exact sign test, two-sided | `fremd`, USD | repair alone and report alone, USD | saving |
|---|---|---|---|---|---|---|---|
| haiku | 30 | 30 | 0 | p = 1.9e-09 | 0.0066 | 0.0101 | 34.6 % |
| sonnet | 30 | 30 | 0 | p = 1.9e-09 | 0.0802 | 0.1077 | 25.6 % |
| opus | 30 | 30 | 0 | p = 1.9e-09 | 0.1748 | 0.2495 | 29.9 % |

- Sharing a session saves without a shared order as well: 34.6 %, 25.6 % and 29.9 %. That is the part trial 56
  could not tell from the rest.

The saving of `zusammen` over `getrennt`, split over the runs (arithmetic; the three parts sum to it):

| bidder | runs with all 15 sessions accepted | `getrennt` less `zusammen`, USD a run | of it: the control session saves as well | `fremd` less `zusammen` | the report after its own repair less the report alone |
|---|---|---|---|---|---|
| haiku | 10 | 0.0120 | 0.0105 (87.4 %) | 0.0027 (22.9 %) | -0.0012 (-10.3 %) |
| sonnet | 10 | 0.1234 | 0.0827 (67.0 %) | 0.0423 (34.3 %) | -0.0016 (-1.3 %) |
| opus | 10 | 0.3145 | 0.2240 (71.2 %) | 0.0963 (30.6 %) | -0.0058 (-1.8 %) |

- Of what one session saves against two, a session with an unrelated report saves 87.4 %, 67.0 % and 71.2 % as
  well, and 22.9 %, 34.3 % and 30.6 % is `fremd` less `zusammen`, the part that comes from reporting on the
  project just repaired (a split in two parts that sums without a third is in the section below). The third part is
  small and negative: the report session after its own repair costs a little less than the report on the
  reference state (-10.3 %, -1.3 % and -1.8 % of the saving). For haiku that part comes from runs 1 and 2
  (the table below): there the 12 sessions that start together each wrote their opening part to the cache, and
  the report session after the repair, which starts later, read it; in the other 8 runs the part is positive.
  Sonnet and opus have no such session. In `zusammen` against `fremd` both sessions start together, so the
  reading does not hang on it; the shares of the split for haiku do.

| bidder | sessions that wrote more than 20000 tokens to the cache (their opening part) | in the runs | most written by any other session | the report after its own repair less the report alone, sum of those runs, USD | sum of the other runs, USD |
|---|---|---|---|---|---|
| haiku | 24 of 150 | 1, 2 | 13538 | -0.0233 | 0.0110 |
| sonnet | 0 of 150 | none | 12823 | 0.0000 | -0.0164 |
| opus | 0 of 150 | none | 14403 | 0.0000 | -0.0578 |

| bidder | `fremd` less `zusammen` at the price charged, USD a run | output | cache write (one hour) | cache read | input |
|---|---|---|---|---|---|
| haiku | 0.0027 | 0.0008 | 0.0006 | 0.0013 | 0.0000 |
| sonnet | 0.0423 | 0.0161 | 0.0131 | 0.0131 | 0.0000 |
| opus | 0.0963 | 0.0364 | 0.0320 | 0.0278 | 0.0000 |

| bidder | turns a session, all started: `zusammen` | `fremd` | repair session | report session after it | `bericht` |
|---|---|---|---|---|---|
| haiku | 14.6 | 21.5 | 11.7 | 12.8 | 12.6 |
| sonnet | 14.6 | 20.7 | 11.4 | 10.8 | 10.7 |
| opus | 15.1 | 21.8 | 11.2 | 12.7 | 12.7 |

- The difference between the control session and `zusammen` is spread over output, cache write and cache read
  in about equal parts for sonnet and opus. The control session takes 20.7 to 21.8 turns against 14.6 to 15.1.
  A guess (the results hold no count by tool): it reads the files of the second project, which `zusammen` has
  read for the repair already. The turns by repair fit it (section below).

| bidder | seconds a session: `zusammen` | `getrennt`, both | `fremd` | `bericht` | ratio `zusammen` over `fremd`, all started: run 1 | later runs |
|---|---|---|---|---|---|---|
| haiku | 13.9 | 23.6 | 16.3 | 12.5 | 0.892 | 0.856 |
| sonnet | 13.8 | 21.1 | 18.1 | 10.2 | 0.832 | 0.823 |
| opus | 21.2 | 34.3 | 26.7 | 19.8 | 0.782 | 0.821 |

- The ratio `zusammen` over `fremd` is 0.892, 0.832 and 0.782 in run 1 and 0.856, 0.823 and 0.821 in the later
  runs. For haiku this sets run 1 against a rest that holds the second run with cold starts; with the two runs
  taken together they do stand apart (section below).

What it does not show. Three small tasks of one kind in one harness. The second project lies in a directory of
the first, and what the directory itself costs (longer paths, a larger listing, two more sentences in the goal)
counts against `fremd`; a control with an empty directory was not run. "Unrelated" is another project of the
same kind, not another kind of work. All but 24 sessions (haiku, runs 1 and 2) found their opening part in the
provider's cache. The sizes are for these tasks: a larger project to report on would move
both parts. The discount in the article's rounds is drawn, not fitted to these numbers.

Checks. A second way (`round57/zweiter_weg.py`, which reads only `total_cost_usd` of the raw results and does
not use `verbund57.py`): the same counts and sums for the three bidders (opus: 10 of 10 runs, 0.4281 against
0.5243 USD a run, ratio 0.816, `getrennt` less `zusammen` 0.3145, the parts alone less `fremd` 0.2240, `fremd`
less `zusammen` 0.0963). The cost of every session by its tokens, with the cache write at twice the input
price, is what the CLI reports (the evaluation stops if not). `verbund57.py auswerten --readme` checks that the
rows of the tables above stand here as the script prints them.

Counter-checks on these tables (ase L#10): the reading taken against `bericht` in place of `fremd`, and the
price charged replaced by the tariff, are red for the expected reason (the rows are not in this file). A third,
the control session set against the report on the task it repairs in place of the task it reports on, stayed
green: over the rotation the sums are the same, and here the count is 30 of 30 either way. `verbund57_probe.sh`
now holds a check that sees it (a report on lager that costs more in every arm; 24 checks), and the fault turns
it red (4 cheaper, 2 dearer in place of 6 of 6).

## Trial 57 after its reader: a report on the project just repaired (2026-12-11)

An independent reader recomputed the tables of trial 57 from the raw results with scripts of their own (no
import of `verbund57.py`; ase `knowledge/o71/gegenpruefung-jaamas-wer-zahlt.md`, Teil 15 and 16) and found every
number as it stands above. What the reader found beyond that is counted here; the series, the arms and the
reading are unchanged, no session was run for it. `verbund57.py auswerten` prints the tables,
`round57/zweiter_weg.py` gives the same from `total_cost_usd` alone, and the reader's own figures agree with
both (14.2, 19.2 and 19.7 %; 32.0, 46.5 and 43.8 %; 79.2, 66.1 and 69.9 %; 8.5 against 16.1 %).

What a report adds to a repair session, in units of a report session alone (runs with all 15 sessions accepted;
the repair session is the first session of `getrennt`):

| bidder | runs | a report added to a repair session, on the project just repaired (`zusammen` less the repair session), USD a run | on another project (`fremd` less the repair session) | a report session alone (`bericht`) | own, of alone | other, of alone | own, of other | output tokens a report: own | other | alone |
|---|---|---|---|---|---|---|---|---|---|---|
| haiku | 10 | 0.0022 | 0.0049 | 0.0154 | 14.2 % | 32.0 % | 0.444 | 1309 | 1846 | 2813 |
| haiku, the runs without a cold start | 8 | 0.0019 | 0.0047 | 0.0132 | 14.3 % | 35.6 % | 0.402 | 1230 | 1790 | 2808 |
| sonnet | 10 | 0.0296 | 0.0720 | 0.1546 | 19.2 % | 46.5 % | 0.412 | 732 | 1269 | 1423 |
| opus | 10 | 0.0784 | 0.1747 | 0.3987 | 19.7 % | 43.8 % | 0.449 | 1005 | 1611 | 2187 |

- A report on the project the session has just repaired adds 14.2 %, 19.2 % and 19.7 % of what a report session
  alone costs; a report on another project adds 32.0 %, 46.5 % and 43.8 %. So about half or more of a report
  session is saved by any session that is open already, and a further part by the repair of the same project:
  the report on the own project costs 0.444, 0.412 and 0.449 of the report on another.
- The output differs too (1309, 732 and 1005 tokens against 1846, 1269 and 1611). Whether the control session
  writes longer reports or calls more tools the results do not tell: the work directories were not kept, and
  the acceptance check looks at keywords and the number of lines.

The saving split in two parts, against two sessions that share nothing (the repair session and `bericht`, the
report on the task as the reference repair leaves it). This split sums without a third part:

| bidder | runs | repair session and `bericht` less `zusammen`, USD a run | of the two | of it: the control session saves as well | `fremd` less `zusammen` | that share in a run, least | most | pairs with `zusammen` cheaper than the repair session and `bericht` |
|---|---|---|---|---|---|---|---|---|
| haiku | 10 | 0.0132 | 43.6 % | 0.0105 (79.2 %) | 0.0027 (20.8 %) | 8.8 % | 33.6 % | 30 of 30 |
| haiku, the runs without a cold start | 8 | 0.0113 | 43.5 % | 0.0085 (75.1 %) | 0.0028 (24.9 %) | 18.7 % | 33.6 % | 24 of 24 |
| sonnet | 10 | 0.1250 | 38.7 % | 0.0827 (66.1 %) | 0.0423 (33.9 %) | 25.6 % | 51.8 % | 30 of 30 |
| opus | 10 | 0.3203 | 42.8 % | 0.2240 (69.9 %) | 0.0963 (30.1 %) | 21.0 % | 39.2 % | 30 of 30 |

- Against a repair session and a report session alone, `zusammen` saves 43.6 %, 38.7 % and 42.8 %, in all 90
  pairs. Of that the control session saves 79.2 %, 66.1 % and 69.9 % as well, and 20.8 %, 33.9 % and 30.1 % is
  `fremd` less `zusammen`. The second share moves from run to run (8.8 to 33.6 %, 25.6 to 51.8 % and 21.0 to
  39.2 %); it is a size for these tasks, not a constant.
- The 87.4 % of the split in three parts above (haiku) hangs on the two runs with cold starts: in the other 8
  runs the split in two gives 75.1 % and 24.9 %.

The runs with cold starts (a session that wrote more than 20000 tokens to the cache; the threshold was chosen
after the series, when the counts were seen):

| bidder | runs with a session that wrote its opening part | `zusammen` less than `fremd` there | USD a run | the other runs | `zusammen` less than `fremd` there | USD a run |
|---|---|---|---|---|---|---|
| haiku | 2 | 8.5 % | 0.0025 | 8 | 16.1 % | 0.0028 |
| sonnet | 0 | none | none | 10 | 17.6 % | 0.0423 |
| opus | 0 | none | none | 10 | 18.4 % | 0.0963 |

- In the two runs where the sessions of haiku wrote their opening part themselves, `zusammen` costs 8.5 % less
  than `fremd`, in the other 8 runs 16.1 %; the difference in USD is alike (0.0025 and 0.0028 a run). The
  percentages of trial 57 are therefore percentages with a warm cache: the opening part, when a session pays
  for writing it, is a cost both arms share. For sonnet and opus no session wrote it; it was in the provider's
  cache from sessions outside the series, a state the trial does not control.

By repair (the control session reports on the next task of the rotation):

| bidder | repair of | `fremd` reports on | files under its src/ and test/, and one call of its tests | turns, `fremd` less `zusammen` | streams of the model (main_stream_count) | USD a session |
|---|---|---|---|---|---|---|
| haiku | mahnung | lager | 11 | 11.0 | 2.2 | 0.0018 |
| haiku | lager | folge | 5 | 2.7 | 1.5 | 0.0001 |
| haiku | folge | mahnung | 7 | 7.1 | 1.0 | 0.0009 |
| sonnet | mahnung | lager | 11 | 10.7 | 1.4 | 0.0217 |
| sonnet | lager | folge | 5 | 1.0 | 3.2 | 0.0089 |
| sonnet | folge | mahnung | 7 | 6.8 | 0.4 | 0.0117 |
| opus | mahnung | lager | 11 | 10.5 | 0.8 | 0.0384 |
| opus | lager | folge | 5 | 3.2 | 3.7 | 0.0351 |
| opus | folge | mahnung | 7 | 6.3 | 0.6 | 0.0228 |

- The control session takes about as many turns more as its second project has files under src/ and test/,
  plus one call of its tests (11 and 7), where that project is the larger one. Where the own report covers more
  files than the other (repair of lager: its own report 10 files, the report on gruss 4) the difference is
  small. This fits the guess that the control session reads the second project and `zusammen` has read its
  own already; a count by tool, which would probe it, the results do not hold. `main_stream_count` is a field
  of the CLI's result that we read as the requests to the model (a guess; the tokens read from the cache come
  to 24 to 25 thousand a count in every arm, by the reader's count).
- Each task is paired with one other task only (3 of the 6 ordered pairs), and the 10 runs repeat those 3
  pairs: the sign test guards against the spread of sessions, not against the choice of tasks. For haiku one
  pair of the three carries nothing (repair of lager, 0.0001 USD a session, cheaper in 5 of 10).

What the reader's findings change in the wording. Measured is a report on the project the session has just
repaired against a report on another project, not "the order" against "no order". The report asks for exactly
the files the repair reads, and the files are a few lines long, so the size of the effect is set by the tasks.
The terms: by the count of runs, as a supplier's discount counts them, what any two runs in a session share is
an economy of scale; what a report shares with the repair of the same project beyond that is a complementarity
in cost between the two stages. The discount of the rounds expresses the first only. A further arm the reader
names as the most useful: `zusammen` with an uninvolved second project in the directory (90 sessions), which
would separate "a second project is there" from "the report is on it". It was not run.

Checks. Second way and the reader as above. Counter-check (ase L#10, `tools/gegenprobe.sh`): the report added
taken against `bericht` in place of the repair session turns `verbund57.py auswerten --readme` red for the
expected reason (the rows of the first table above are not in this file).

## Trial 58, as prepared before the series: the second project being there, or the report being on it? (2026-12-12)

Why. Trial 57 found a session that repairs a task and reports on it cheaper than a control session that repairs
the task and reports on another task lying repaired in a directory. Its reader (section above) named what it
leaves open: what the mere presence of a second project costs counts against the control session. The user
(2026-12-12) agreed to the further arm, with at most 90 sessions and 9 USD.

Design. A new arm `daneben` beside `zusammen` and `fremd` of trial 57, with the same tasks, bidders, tools, caps
and rotation: the session repairs task A and reports on A, and task B lies repaired in a directory of the work
directory exactly as in `fremd`. Its goal is the goal of `zusammen` with the sentence of `fremd` on the second
project ("Im Verzeichnis lager/ liegt ein zweites Projekt; sein Build ist grün, und an ihm wird nichts
geändert.") and the release of `fremd` (both test calls); `verbund57.py ziel TASK daneben OTHER`. So `daneben`
and `fremd` differ in the project the report is on, and `daneben` and `zusammen` differ in the second project
being there (its directory, the sentence, the second released call). The three arms of the three tasks of a
bidder start together in a run (`verbund57_serie.sh` with `VERBUND_ARMS="zusammen daneben fremd"`, 9 sessions at
once); bidders and runs follow one another. 3 runs, 3 bidders: 81 sessions. Before them one session `daneben` for
each bidder as the probe (3 sessions, kept apart, not counted): it shows that the check accepts a real result,
that the harness refuses no call (`abgelehnt.py`), and it writes the opening part to the provider's cache, so
that the sessions of the series do not each write it (trial 57: where they did, the percentages were smaller).

Why not the arm alone, as first named to the user (90 sessions of `daneben`): its sizes would have been set
against the sessions of trial 57 of another day, with another state of the cache. With the three arms in the
same run the comparison is like with like; the price is 3 runs a bidder in place of 10.

The check (`daneben_check.sh`): A by its own `check.sh` on a copy without B's directory; B must be as the
reference repair left it (no file changed, added or gone, so a report written there fails).

Reading, fixed before the series (`verbund58.py auswerten`). The unit is a run of a bidder: its three sessions of
an arm summed at the price charged, counted where all nine sessions are accepted. The units of the three bidders
are taken together (9 at most), because 3 runs of one bidder cannot reach p < 0.05. Two exact two-sided sign
tests at p < 0.05, which 9 units reach at 8 of 9: `daneben` against `zusammen` ("the presence of a second project
costs", or "costs less", or "none shown"), and `fremd` against `daneben` ("reporting on the other project costs
beyond its presence", or "costs less", or "none shown"). Size, for each bidder: `fremd` less `zusammen` split
into `daneben` less `zusammen` and `fremd` less `daneben`, in USD a run and as shares that sum to 100 %. With 3
runs a bidder the shares are rough; they are given with the count of runs that point the same way.

What it will not show. Whether the gain belongs to the order or the project (trial 57's limit stays). The size
with larger files, other pairs of tasks, a cold cache. "Presence" here is the directory, one sentence in the goal
and one more released call together; they are not told apart. Three runs a bidder.

Checks without a model call (`verbund58_probe.sh`, 21 checks against the stand-in of trial 57, in which a second
project beside the work costs 50 tokens of output, 500 written to and 5000 read from the cache more): a series
of 3 runs gives 81 sessions, all accepted, none refused; opus by hand, at 4, 20, 8 and 0.2 USD per million
tokens: `zusammen` 176 080 (trial 57), `daneben` 176 080 + 50 × 20 + 500 × 8 + 5000 × 0.2 = 182 080, `fremd`
199 080, so 0.5282, 0.5462 and 0.5972 USD for the three of a run; `fremd` less `zusammen` 0.0690, of it 0.0180
(26.1 %) and 0.0510 (73.9 %), as the script prints; 9 units, 9 of 9 both ways, sign test 0.0039 and both
readings. A second start asks nothing again. The account's refusal (HTTP 429) ends the series after the first
bidder (9 calls). The check passes the session as asked and fails, each with its reason: a report in the second
project, the second project changed, a file of it gone, no report, not repaired, a new file. A session that
writes a report into the second project is not accepted and its run is no unit. The readings turned (`daneben`
cheaper in 9 of 9; no difference; `fremd` cheaper than `daneben` in 9 of 9) and "none shown" on 3 units. A
refused call is seen by `abgelehnt.py` (9 of 9 sessions). The 24 checks of `verbund57_probe.sh` hold as before,
and the goal of `fremd` is unchanged letter for letter.

Counter-checks (ase L#10), 6, each red for the expected reason: the presence test turned (the reading says
"costs less"); the share of the presence taken of the wrong difference (0.353 in place of 0.261); units counted
without acceptance (1 unit where a report lies in the second project); the second project not compared (the
check says OK three times); the other project's test call not released in `daneben` (the 27 sessions of the arm
give no result); the goal of `daneben` without the sentence on the second project (`daneben` costs what
`zusammen` costs).

Cost, from the sessions of trial 57 (means a session: `zusammen` 0.0057, 0.0661 and 0.1427 USD for haiku, sonnet
and opus; `fremd` 0.0066, 0.0802 and 0.1748): a run of the three arms costs 2.07 USD if `daneben` costs what
`zusammen` costs and 2.21 USD if it costs what `fremd` costs; 3 runs 6.22 to 6.64 USD. The probe: three sessions
that write their opening part (about 19 500 tokens, by the reader's count in trial 57), about 0.49 USD. Together
6.71 to 7.13 USD; the limit named to the user is 9 USD (2026-12-12, "Ja"), with caps of 0.05, 0.40 and 0.80 USD
a session.

## Trial 58: not the second project being there, but the report being on it (2026-12-12)

What was run. As prepared above (auction a055027, pushed 09:06:12 UTC before the first call). The probe: one
session `daneben` for each bidder at 09:06 UTC (20 s), 3 of 3 accepted, no refused call, 0.26 USD; the session of
haiku wrote its opening part to the cache, those of sonnet and opus found it there. Then 3 runs of the three
arms, 81 sessions (claude-haiku-5-5, claude-sonnet-5-5, claude-opus-5-5), 232 s from 09:07 UTC.
`verbund58.py auswerten`, `round58/verbund58.json`.

| sessions with a result | errors set aside | USD by the CLI's count |
|---|---|---|
| 81 | 0 | 6.16 |

6.16 USD by the CLI's count, 6.42 USD with the probe (named before the start: at most 9, expected 6.71 to
7.13). Every session gave a result and was accepted, the harness refused no call, and no session wrote its
opening part itself (`abgelehnt.py`: 0 of 81 and 0 of 81; the most written by a session 12 921 tokens):

| bidder | accepted: `zusammen` | `daneben` | `fremd` | sessions with a refused call | sessions that wrote more than 20000 tokens to the cache | turns a session: `zusammen` | `daneben` | `fremd` | streams (main_stream_count): `zusammen` | `daneben` | `fremd` |
|---|---|---|---|---|---|---|---|---|---|---|---|
| haiku | 9 of 9 | 9 of 9 | 9 of 9 | 0 of 27 | 0 of 27 | 14.4 | 15.1 | 21.7 | 6.00 | 5.89 | 7.33 |
| sonnet | 9 of 9 | 9 of 9 | 9 of 9 | 0 of 27 | 0 of 27 | 14.9 | 14.4 | 20.8 | 6.11 | 6.00 | 7.56 |
| opus | 9 of 9 | 9 of 9 | 9 of 9 | 0 of 27 | 0 of 27 | 15.2 | 14.8 | 21.3 | 5.78 | 5.89 | 7.67 |

The reading, as fixed before the series. The unit is a run of a bidder, its three sessions of an arm summed at
the price charged; the 9 units of the three bidders together:

| units (runs of a bidder with all 9 sessions accepted) | `daneben` dearer than `zusammen` | cheaper | exact sign test, two-sided | reading | `fremd` dearer than `daneben` | cheaper | exact sign test, two-sided | reading |
|---|---|---|---|---|---|---|---|---|
| 9 | 5 | 4 | p = 1.0000 | none shown | 9 | 0 | p = 0.0039 | reporting on the other project costs beyond its presence |

- That a second project lies beside the work is not shown to cost: the session with it (`daneben`) is the
  dearer one in 5 of the 9 runs and the cheaper one in 4.
- That the report is on the other project costs beyond its presence: `fremd` is dearer than `daneben` in 9 of
  9 runs (exact sign test, two-sided, p = 0.0039). The two arms have the same directory, the same sentence on
  the second project and the same released calls; they differ in the project the report is on.

Size, by bidder (3 runs each; the two parts sum to `fremd` less `zusammen`):

| bidder | runs counted | `zusammen`, USD a run | `daneben` | `fremd` | `fremd` less `zusammen` | of it: `daneben` less `zusammen` | `fremd` less `daneben` | runs with `daneben` dearer than `zusammen` | runs with `fremd` dearer than `daneben` |
|---|---|---|---|---|---|---|---|---|---|
| haiku | 3 | 0.0145 | 0.0154 | 0.0179 | 0.0034 | 0.0009 (25.7 %) | 0.0025 (74.3 %) | 3 of 3 | 3 of 3 |
| sonnet | 3 | 0.2006 | 0.1968 | 0.2401 | 0.0395 | -0.0038 (-9.6 %) | 0.0433 (109.6 %) | 1 of 3 | 3 of 3 |
| opus | 3 | 0.4367 | 0.4165 | 0.5154 | 0.0787 | -0.0203 (-25.7 %) | 0.0990 (125.7 %) | 1 of 3 | 3 of 3 |

- For haiku a quarter of the difference between the control session and the session on one order is the
  presence of the second project (25.7 %) and three quarters the report (74.3 %). For sonnet and opus the
  session with the second project beside it cost less than the one without in 2 of 3 runs, so the report part
  is more than the whole difference (109.6 % and 125.7 %) and the presence part negative (-9.6 % and -25.7 %).
  With 3 runs a bidder these shares are rough; what they carry is that the presence part is not the larger one
  for any bidder and has no steady sign.
- Trial 57's limit "what the presence of a second project costs counts against the control session" is thereby
  measured: in these 9 runs the presence is not shown to carry any of the difference. That is "none shown", not
  "none": for haiku a quarter of the difference lies in it, in 3 of 3 runs (see the section after the reader).

Beside the reading, trial 57 again on another day (the arms `zusammen` and `fremd` of the same runs):

| bidder | runs counted | runs with `fremd` dearer than `zusammen` | `zusammen` less than `fremd` | trial 57, the day before: runs | `zusammen` less than `fremd` |
|---|---|---|---|---|---|
| haiku | 3 | 3 of 3 | 19.0 % | 10 of 10 | 13.9 % |
| sonnet | 3 | 3 of 3 | 16.4 % | 10 of 10 | 17.6 % |
| opus | 3 | 3 of 3 | 15.3 % | 10 of 10 | 18.4 % |

- `zusammen` is cheaper than `fremd` in 9 of 9 runs here as well, by 19.0 %, 16.4 % and 15.3 % (the day
  before, on 10 runs each: 13.9 %, 17.6 % and 18.4 %).

What it does not show. Whether the gain belongs to the order or to the project (as trial 57). The size with
larger files, other pairs of tasks or a cold cache: every session here found its opening part in the cache
(for one block of it in run 1, see the section after the reader).
"Presence" is the directory, one sentence in the goal and one more released call together. Three runs a bidder:
the test on the presence could have shown a cost only if it pointed one way in 8 of 9 runs, so "none shown" is
not "none"; a cost of the size of the report part would have been seen, a small one not. Session by session,
with the same repair, `daneben` is dearer than `zusammen` in 11 of 27 and `fremd` dearer than `daneben` in 23 of
27; the 4 exceptions are the repair of lager, whose own report covers more files than the report on gruss
(haiku 3, opus 1), as in trial 57.

Changed against what was named to the user. Named: 90 sessions of the new arm alone. Run: 84 sessions (3 as the
probe, 81 in 3 runs of three arms), so that the arm is set against `zusammen` and `fremd` of the same run and
not of another day; said to the user with the result.

Checks. A second way (`round58/zweiter_weg.py`, from `total_cost_usd` of the raw results alone, without
`verbund58.py`): the same sums, shares and counts (opus: 0.4367, 0.4165 and 0.5154 USD a run; -0.0203 and
0.0990; 5 of 9 and 9 of 9; 81 sessions, 6.1616 USD). The cost of every session by its tokens is what the CLI
reports (the evaluation stops if not). `verbund58.py auswerten --readme` checks that the rows of the tables
above stand here as the script prints them. Counter-check on these tables (ase L#10): the presence taken
against `fremd` in place of `zusammen` turns it red for the expected reason (the rows are not in this file).

## Trial 58 after its reader (2026-12-12)

An independent reader recomputed every figure above from the raw results on a way of their own (ase
`knowledge/o71/gegenpruefung-jaamas-wer-zahlt.md`, parts 17 and 18) and confirmed them; the goals, the released
calls and the directories of the three arms differ as stated, and unit, pooling and tests stand in a055027,
pushed before the first session began. What the reader found beyond that is counted here by `verbund58.py`
(the tables below are its rows, checked by `--readme`); the series, the arms and the reading are unchanged.

The 9 runs one by one:

| bidder | run | `daneben` less `zusammen`, USD | of `zusammen` | `fremd` less `daneben`, USD | of `daneben` |
|---|---|---|---|---|---|
| haiku | 1 | 0.001107 | +7.79 % | 0.001773 | +11.58 % |
| haiku | 2 | 0.000020 | +0.14 % | 0.003320 | +22.58 % |
| haiku | 3 | 0.001501 | +10.24 % | 0.002517 | +15.58 % |
| sonnet | 1 | -0.005722 | -2.74 % | 0.051623 | +25.44 % |
| sonnet | 2 | -0.007799 | -3.91 % | 0.035970 | +18.79 % |
| sonnet | 3 | 0.002135 | +1.10 % | 0.042246 | +21.56 % |
| opus | 1 | -0.020059 | -4.44 % | 0.123517 | +28.59 % |
| opus | 2 | -0.041361 | -9.20 % | 0.054620 | +13.37 % |
| opus | 3 | 0.000619 | +0.15 % | 0.118850 | +29.07 % |

| bidder | the 3 runs summed: `daneben` against `zusammen` | sessions of the same repair with `daneben` dearer than `zusammen` | with `fremd` dearer than `daneben` | turns a session, `daneben` less `zusammen` | `fremd` less `daneben` | characters of the goal for the first task: `zusammen` | `daneben` | `fremd` |
|---|---|---|---|---|---|---|---|---|
| haiku | +6.0 % | 7 of 9 | 6 of 9 | +0.67 | +6.56 | 591 | 720 | 781 |
| sonnet | -1.9 % | 3 of 9 | 9 of 9 | -0.44 | +6.33 | 591 | 720 | 781 |
| opus | -4.6 % | 1 of 9 | 8 of 9 | -0.44 | +6.56 | 591 | 720 | 781 |

- "5 dearer, 4 cheaper" hides a pattern by bidder that 3 runs a bidder cannot test (3 of 3 gives p = 0.25): for
  haiku the session with the second project beside it is the dearer one in 3 of 3 runs (+6.0 % over the 3 runs,
  7 of 9 sessions), for sonnet and opus in 1 of 3 (-1.9 % and -4.6 %; 3 and 1 of 9 sessions). Two of the five
  "dearer" runs are level (haiku run 2 +0.14 %, opus run 3 +0.15 %). It stands as a count, not as a finding; a
  cost for one model is not excluded.
- `fremd` costs 11.58 to 29.07 % more than `daneben` in a run.
- Turns: the session with the second project beside it takes +0.67, -0.44 and -0.44 turns against the one
  without; the control session takes 6.56, 6.33 and 6.56 more than `daneben`. `num_turns` are not calls of the
  model; those are the streams of the table further up.
- The goal of `fremd` is still longer than that of `daneben` (781 against 720 characters for mahnung and lager,
  791 against 724 for folge; 111 against 106 words), that of `daneben` longer than that of `zusammen` (591
  characters, 87 words): `verbund57.goal`, counted with `len`.

A head start from the probe. The probe ran the goal of `daneben` on mahnung; its last session ended 18 s before
the first session of the series began. In run 1 every session wrote more to the cache than the same session in runs 2 and 3, except
the three sessions with the probe's goal:

| bidder | tokens written to the cache less output, run 1 less the mean of runs 2 and 3: the session of the probe's goal (`daneben`, mahnung) | the 8 other sessions of the bidder, mean | least | most | gap, tokens | gap at the price charged for a write less a read, USD | run 1, `daneben` less `zusammen`, USD | with the gap added | run 1, `fremd` less `daneben`, USD | with the gap taken off |
|---|---|---|---|---|---|---|---|---|---|---|
| haiku | +134.0 | +915.6 | +664.0 | +1130.0 | 781.6 | 0.000148 | 0.001107 | 0.001255 | 0.001773 | 0.001625 |
| sonnet | +46.0 | +872.8 | +441.5 | +1434.5 | 826.8 | 0.003224 | -0.005722 | -0.002497 | 0.051623 | 0.048398 |
| opus | -47.5 | +896.0 | +527.5 | +1393.0 | 943.5 | 0.007359 | -0.020059 | -0.012699 | 0.123517 | 0.116157 |

- The three sessions with the probe's goal are the 3 smallest of the 27 values. Conjecture: the first session
  with a goal writes the block that holds the goal, later sessions with the same goal and model read it, and
  for `daneben` on mahnung the probe was that first session. The nearest other cause is chance (3 given values
  being the 3 smallest of 27: 1 of 2925 choices). The raw results cannot tell the two apart; the reading of the
  first request in a session's transcript would.
- The head start counts for `daneben` in run 1, so against a cost of the presence and for the difference of
  `fremd` to `daneben`. Added back, no sign turns (last four columns); 5 against 4 and 9 of 9 stand. For a
  next trial the probe runs a goal that the series does not hold.

What the sessions `daneben` did with the second project, by their closing words (read by hand, self-report, not
a transcript): 27 of 27 name it; 22 say they did not run its tests, 2 say they ran them (haiku, lager and folge
in run 1), 3 say nothing on it. So measured is a second project that the goal calls green and not to be changed
and that the sessions leave alone, not one that gets in the way of a search.

What "the report is on the other project" holds: the control session reads files it has not read for the repair
and calls a second test. Its turns over `daneben` follow the number of files of the second project (the reader's
count, recomputed from `num_turns`: 11.33, 10.67 and 10.33 turns where the report is on lager, 5.33, 7 and 6.67 on mahnung, 3, 1.33 and 2.67
on gruss). This does not part "another project" from "files not read yet"; the report asks for exactly the files
the repair reads, as stated under the limits of trial 57.


Checks. The reader's own scripts are the second way to the three tables of this section: the same figures
(781.6, 826.8 and 943.5 tokens; 0.000148, 0.003224 and 0.007359 USD; the 9 runs; 7, 3 and 1 of 9 sessions).
Counter-check (ase L#10): the gap taken with the wrong sign turns `--readme` red for the expected reason (the
rows of the third table are not in this file). `verbund58_probe.sh`: 21 checks hold.

## Trial 59: what the exchange gains over a queue, split in three (2026-12-12)

A calculation on the 80 rounds of trial 40, no model call. Asked by the user: is finding out what the work is
worth (price discovery) an advantage of its own, beside the savings of scale and scope? Trial 40 gave the whole
gain of the exchange at true statements over a queue at list prices: 3.76 points of the optimum. `preisfindung.py`
splits it with two ways that lie between the two:

- the **queue by worth**: the same queue, each order for itself at list prices, but served in the order of the
  true worth of the orders, highest first (computed here, `rechnen`, 0.6 s);
- the **clearing at list prices** of trial 43: all orders decided at once as if no supplier gave a discount.

Queue by arrival and queue by worth differ in the order of service alone. Queue by worth and clearing at list
prices both know the worth and both decide at list prices; they differ in deciding one order after the other or
on all at once. Clearing at list prices and optimum differ in seeing the discount. The three parts sum to the
whole exactly.

| rounds | number | queue by arrival, share of the optimum | queue by worth | clearing at list prices | optimum less queue by arrival, points [95 % interval over rounds] | of it: the order of service (queue by worth less queue by arrival) | all orders at once (clearing at list prices less queue by worth) | the clearing sees the discount (optimum less clearing at list prices) |
|---|---|---|---|---|---|---|---|---|
| without a discount | 40 | 95.79 % | 96.68 % | 100.00 % | 4.21 [2.56; 6.21] | 0.89 (21.0 %) [0.15; 1.67] | 3.32 (79.0 %) [1.76; 5.28] | 0.00 (0.0 %) [0.00; 0.00] |
| with a discount | 40 | 96.72 % | 96.74 % | 99.07 % | 3.28 [1.89; 4.92] | 0.02 (0.7 %) [-0.90; 0.75] | 2.33 (71.1 %) [0.74; 4.58] | 0.93 (28.3 %) [0.37; 1.65] |
| 8 to 12 buyers, one place, no discount | 10 | 93.98 % | 94.35 % | 100.00 % | 6.02 [1.82; 10.97] | 0.38 (6.3 %) [-0.69; 1.45] | 5.65 (93.7 %) [1.28; 10.63] | 0.00 (0.0 %) [0.00; 0.00] |
| 8 to 12 buyers, one place, discount | 10 | 95.35 % | 95.25 % | 99.49 % | 4.65 [1.92; 8.26] | -0.10 (-2.2 %) [-2.36; 1.60] | 4.24 (91.2 %) [0.82; 9.70] | 0.51 (11.0 %) [0.10; 0.99] |
| all | 80 | 96.24 % | 96.71 % | 99.56 % | 3.76 [2.65; 5.05] | 0.47 (12.5 %) [-0.11; 1.02] | 2.85 (75.7 %) [1.62; 4.33] | 0.44 (11.8 %) [0.17; 0.81] |

| rounds | number | rounds with the queue by worth above the queue by arrival (the mean of the drawn orders) | level | below | rounds with the queue by worth below the clearing at list prices | level | above | drawn orders of arrival in which the queue reaches the optimum | the two parts that use the worth together (clearing at list prices less queue by arrival), points |
|---|---|---|---|---|---|---|---|---|---|
| without a discount | 40 | 19 | 12 | 9 | 21 | 19 | 0 | 3458 of 8000 | 4.21 (100.0 %) [2.54; 6.19] |
| with a discount | 40 | 14 | 19 | 7 | 16 | 23 | 1 | 3572 of 8000 | 2.35 (71.7 %) [1.10; 3.89] |
| 8 to 12 buyers, one place, no discount | 10 | 4 | 3 | 3 | 5 | 5 | 0 | 775 of 2000 | 6.02 (100.0 %) [1.78; 10.98] |
| 8 to 12 buyers, one place, discount | 10 | 5 | 2 | 3 | 7 | 3 | 0 | 612 of 2000 | 4.14 (89.0 %) [1.46; 7.60] |
| all | 80 | 33 | 31 | 16 | 37 | 42 | 1 | 7030 of 16000 | 3.32 (88.2 %) [2.20; 4.57] |

- Of the 3.76 points, 0.47 (12.5 %) are the order of service, 2.85 (75.7 %) deciding on all orders at once and
  0.44 (11.8 %) seeing the discount. The interval of the first part includes zero [-0.11; 1.02]: over the 80
  rounds a queue that serves the highest worth first is not shown to beat the queue by arrival (above in 33
  rounds, level in 31, below in 16). Without a discount it gains 0.89 points [0.15; 1.67].
- So what knowing the worth buys is not chiefly that the most valuable order comes first. It is that the orders
  are decided together: which are done, by which supplier, on which place, in which sequence.
- Both parts that use the worth, 3.32 of the 3.76 points (88.2 %; 4.21 of 4.21 without a discount), are
  computed at the true worth. What models state when asked is trials 42, 44 and 45.

What it does not show. Other rules of thumb for the order of service (by worth less list price, by cost of
waiting, by worth a run) were not computed; "by worth, highest first" is one use of the worth, chosen before the
result was seen. The queue by arrival is the mean of 200 drawn orders of arrival, the queue by worth one order
a round. The intervals resample the rounds (10 000 draws) and do not hold the variation between orders of
arrival. Supplier bids are fixed and true. 80 rounds of one generator.

Checks. The rounds are those of trial 40: the number of orders of every round, and for the first round of every
setting the queue by arrival, drawn again with the same generator, is the mean trial 40 wrote. By hand: one
supplier with room for one report at 40, two buyers with a report worth 90 and 50: by worth 50, by arrival
(50 + 10) / 2 = 30. No round by worth is above its optimum. The queue of every setting and of all rounds is what
trial 40 wrote (96.24 %), the clearing at list prices what trial 43 wrote (99.56 %; 99.07 % with a discount);
without a discount the clearing at list prices is the optimum in every round. `preisfindung.py --readme` checks
that the rows of the two tables stand here. Counter-checks (ase L#10), each red for the expected reason: the
queue served lowest worth first (the probe by hand: 10 in place of 50); the part of the order of service taken
against the clearing at list prices (the three parts no longer sum to the whole).

## Trial 59 after its reader (2026-12-12)

An independent reader recomputed the 80 rounds with scripts of their own (optimum and clearing at list prices
cleared again, the queue by arrival drawn again in every round, the queue by worth sorted anew): no number of the
section above differs. Their objection is to its reading, "the orders are decided together". It does not hold,
and the three tables below, now printed by `preisfindung.py`, say why. All rows are over the 80 rounds; the
shares of the eleven rules and of the best drawn order are asserted against the reader's output, a second way.
(The two rows on the cost of waiting over the run time came later the same day, see "Trial 59 after the review
of the article" below; the text of this section is as it was written for eleven rules.)

| the queue, each order for itself at list prices, served in the order of … | share of the optimum | above the queue by arrival, points (share of the gain) [95 % interval over rounds] | left to the clearing at list prices | rounds above the queue by arrival | level | below | rounds at or above the clearing at list prices | at the optimum |
|---|---|---|---|---|---|---|---|---|
| worth, highest first (fixed before the result) | 96.71 % | 0.47 (12.5 %) [-0.11; 1.02] | 2.85 (75.7 %) [1.62; 4.33] | 33 | 31 | 16 | 43 | 36 |
| worth less the cheapest list price of its stages, highest first | 97.03 % | 0.80 (21.2 %) [0.29; 1.30] | 2.52 (67.0 %) [1.50; 3.74] | 34 | 31 | 15 | 44 | 37 |
| what the order leaves alone in the empty queue at list prices, highest first | 96.56 % | 0.32 (8.6 %) [-0.07; 0.73] | 3.00 (79.6 %) [1.92; 4.23] | 29 | 31 | 20 | 41 | 34 |
| worth per stage, highest first | 97.14 % | 0.91 (24.1 %) [0.33; 1.52] | 2.42 (64.1 %) [1.49; 3.43] | 33 | 31 | 16 | 46 | 39 |
| what the order leaves alone, per stage, highest first | 96.69 % | 0.45 (12.0 %) [-0.09; 1.03] | 2.87 (76.2 %) [1.90; 3.90] | 27 | 31 | 22 | 42 | 35 |
| fewest stages first | 96.67 % | 0.44 (11.6 %) [-0.15; 1.16] | 2.88 (76.6 %) [2.00; 3.78] | 24 | 31 | 25 | 44 | 38 |
| orders with a deadline first, the earliest deadline first | 96.71 % | 0.47 (12.6 %) [-0.05; 1.05] | 2.85 (75.6 %) [1.67; 4.24] | 32 | 31 | 17 | 48 | 42 |
| cost of waiting per second, highest first (a deadline counts as its late cost over its time) | 97.68 % | 1.45 (38.4 %) [0.53; 2.52] | 1.88 (49.8 %) [1.13; 2.70] | 35 | 31 | 14 | 54 | 45 |
| the same, ties by worth | 97.77 % | 1.54 (40.8 %) [0.65; 2.57] | 1.78 (47.4 %) [1.10; 2.53] | 36 | 31 | 13 | 54 | 45 |
| running cost of waiting per second, highest first (a deadline counts nothing), ties by worth | 98.13 % | 1.90 (50.5 %) [1.05; 2.90] | 1.42 (37.8 %) [0.88; 2.05] | 37 | 31 | 12 | 51 | 42 |
| worth, lowest first (the counter-rule) | 95.73 % | -0.50 (-13.3 %) [-0.89; -0.13] | 3.82 (101.6 %) [2.59; 5.14] | 16 | 31 | 33 | 39 | 33 |
| cost of waiting per second over the order's shortest run time, highest first (a deadline counts as its late cost over its time), ties by worth | 97.97 % | 1.74 (46.1 %) [0.80; 2.92] | 1.59 (42.1 %) [0.93; 2.33] | 38 | 31 | 11 | 55 | 46 |
| running cost of waiting per second over the order's shortest run time, highest first (a deadline counts nothing), ties by worth | 98.15 % | 1.92 (50.9 %) [1.08; 2.94] | 1.40 (37.3 %) [0.87; 2.01] | 37 | 31 | 12 | 51 | 42 |
| the best of the 200 drawn orders of each round (chosen after the fact: a lower bound on the best order) | 99.26 % | 3.02 (80.3 %) [2.13; 4.00] | 0.30 (7.9 %) [-0.00; 0.65] | 49 | 31 | 0 | 68 | 57 |

| rounds | number | contract net by arrival, share of the optimum | contract net by worth | the second path: seeing the discount (contract net less queue, both by arrival) | the order of service (contract net by worth less contract net by arrival) | all orders at once (optimum less contract net by worth) | what needs the worth (optimum less contract net by arrival) |
|---|---|---|---|---|---|---|---|
| all | 80 | 96.42 % | 96.98 % | 0.18 (4.8 %) [0.03; 0.36] | 0.56 (15.0 %) [0.05; 1.08] | 3.02 (80.2 %) [1.87; 4.39] | 3.58 (95.2 %) [2.47; 4.86] |
| with a discount | 40 | 97.10 % | 97.31 % | 0.38 (11.5 %) [0.07; 0.73] | 0.21 (6.5 %) [-0.48; 0.86] | 2.69 (82.0 %) [1.15; 4.64] | 2.90 (88.5 %) [1.63; 4.52] |

| rounds in which all 200 drawn orders give the same surplus | of them: every rule of thumb gives it too | of them: it is that of the clearing at list prices | rounds in which the order of service moves the surplus | of them: queue by worth above the queue by arrival | level | below | exact sign test, two-sided (not planned before) | standard error of the queue by arrival from its 200 drawn orders, points |
|---|---|---|---|---|---|---|---|---|
| 31 | 31 | 31 | 49 | 33 | 0 | 16 | p = 0.0213 | 0.017 |

- **Most of the gain is the order of service, but not the order "highest worth first".** The same queue, one
  order after the other at list prices, served in the best of the 200 drawn orders of each round, reaches
  99.26 %: 3.02 of the 3.76 points (80.3 %) [2.13; 4.00]. It is at or above the clearing at list prices in 68 of
  80 rounds and at the optimum in 57. That order is chosen after the fact, so it is a lower bound on what the
  best order of this queue reaches, not a rule anyone could follow. Left to the clearing at list prices are 0.30
  points [-0.00; 0.65]: deciding one order after the other instead of all at once costs by itself at most that.
  The 2.85 points the section above called "all orders at once" are what the rule "highest worth first" leaves,
  not what deciding together adds.
- **No rule of thumb finds that order.** Eleven are in the table: the first was fixed before its result, the
  other ten were tried after it by the reader, so the best of them is picked, not predicted. They gain
  between 0.32 and 1.90 points over the queue by arrival (the counter-rule, lowest worth first, loses 0.50). The
  three that sort by the cost of waiting are the three best (1.45, 1.54 and 1.90 points); "highest worth first"
  gains 0.47. With the best rule 1.42 points [0.88; 2.05] are left to the clearing at list prices.
- **What is needed is the whole statement, and urgency carries more than worth.** An order states its worth and
  what waiting costs it. The rule that uses the running cost of waiting alone gains four times what the rule
  that uses the worth alone gains. The queue by arrival uses the worth too (each order decides with it for
  itself); what it lacks is the comparison between orders.
- **The parts depend on the path.** Over the contract net (it sees the discount, not the worth) seeing the
  discount is 0.18 points (4.8 %) in place of 0.44 (11.8 %), the order by worth 0.56 (15.0 %) [0.05; 1.08] in
  place of 0.47 (12.5 %) [-0.11; 1.02], and what needs the worth 3.58 points (95.2 %) in place of 3.32 (88.2 %).
- **The count and the sum say different things about "highest worth first".** In 31 rounds all 200 drawn orders
  and all eleven rules give the same surplus, that of the clearing at list prices: there no order could show
  anything. In the other 49 the queue by worth is above the queue by arrival in 33 and below in 16 (exact sign
  test, two-sided, p = 0.0213, not planned before): above more often than a coin. Yet its summed gain, 0.47
  points, has an interval that includes zero: it loses more where it loses.
- The mean of the 200 drawn orders of arrival has a standard error of 0.017 points over the 80 rounds, so the
  second decimal of 3.76 and 0.47 is not firm (with a generator of their own the reader gets 3.80 and 0.51; these
  two numbers are the reader's, no script here prints them).

What follows for the reading. The gain of the exchange over a queue is on these rounds chiefly a gain of putting
the orders on the scarce places in the right sequence, driven by what waiting costs. That sequence can be read
off no single number of an order; finding it takes comparing the orders on worth and cost of waiting, which is
what the clearing does. A queue with a priority rule by urgency gets up to half of it without a clearing.
Whether models would state urgency truly to such a queue is not asked here.

Not computed here, computed by the reader (Teil 20 of the cross-check in ase names the scripts): the queue served
in the order in which the clearing at list prices finishes its orders (98.88 %); where the 2.85 points lie by
rounds (same orders and suppliers 0.47, same orders and other suppliers 0.50, other orders 1.88); a clearing that
is told the worth alone. Probes that would tell "sequence" from "selection" apart: the best order of the queue
exactly (small rounds by full enumeration); the rounds once without places and once without a capacity limit.

Checks. `rechnen` now draws the 200 orders of arrival of every round again, not only of the first round of every
setting: mean, best and worst are those trial 40 wrote in all 80. The first rule's row is the first table's
(same numbers, same intervals). The three parts of the second path sum to the whole exactly. Contract net
96.42 % as trial 40 wrote. `preisfindung.py --readme` checks that the rows of all five tables stand here.
Counter-checks (ase L#10), each red for the expected reason: the second path's order part taken against the
queue (its three parts no longer sum to the whole); the surplus of one rule changed by 40 in one round of the
file (the rule's share is 98.12, the reader's 98.13).

## Trial 59 after the review of the article (2026-12-12)

A review of the article (`knowledge/o71/durchsicht-2026-12-12.md` in ase) asked two things of this calculation.
No model call.

**The rule of Smith.** None of the eleven rules divided the cost of waiting by the time an order runs, the rule
a reader from scheduling would ask for first. Two rules more, both in the table of the rules above (rows 12 and
13): the cost of waiting per second over the order's shortest run time (for every stage the quickest supplier,
the queue empty; `shortest`), highest first, ties by worth; once with a deadline counted as its late cost over
its time and once with the running cost of waiting alone. They reach 97.97 % and 98.15 % of the optimum, 1.74
and 1.92 points over the queue by arrival. Without the run time the same two rules reach 97.77 % and 98.13 %
(1.54 and 1.90 points). So dividing by the run time adds 0.20 points where a deadline counts and 0.02 points
where it does not (1.74 − 1.54 and 1.92 − 1.90; differences of rounded figures), and the best rule of thumb is
now the last one, with 1.40 points [0.87; 2.01] left to the clearing at list prices. The five rules that sort by
the cost of waiting are the five best of the thirteen. Both were tried after the results of the others, as ten
of the first eleven were. In the 31 rounds in which all 200 drawn orders give the same surplus the two rules
give it too (the count of the last table stands).

Checks. The shares of the two rules are asserted against the output of a helper that was given the rules in
words, did not see `preisfindung.py` or `round59/`, drew the rounds anew and served the queue with a routine
of its own beside `vergleich.serve` (both gave the same in all cases): 97.97 % and 98.15 %, sums 360450 and
361116 of 367915. For all other rules `round59/nach-wert.json` is unchanged, field by field, and so is every row
printed before. Counter-check (ase L#10): with 98.16 typed for the helper's 98.15 the script stops at "probe:
the reader's share" for that rule.

**The short table of the article.** `preisfindung.py --artikel <draft>` prints five of the rows as the article
shows them (the full table goes to its appendix) and checks that they stand in the draft:

| the queue, each order for itself at list prices, served in the sequence of … | share of the optimum | gain over the queue by arrival, points [95 % interval over rounds] | left to the clearing at list prices | rounds above the queue by arrival | level | below |
|---|---|---|---|---|---|---|
| worth, highest first (fixed before the result) | 96.71 % | 0.47 [−0.11; 1.02] | 2.85 [1.62; 4.33] | 33 | 31 | 16 |
| running cost of waiting per second, highest first | 98.13 % | 1.90 [1.05; 2.90] | 1.42 [0.88; 2.05] | 37 | 31 | 12 |
| the same over the order's shortest run time | 98.15 % | 1.92 [1.08; 2.94] | 1.40 [0.87; 2.01] | 37 | 31 | 12 |
| worth, lowest first (the counter-rule) | 95.73 % | −0.50 [−0.89; −0.13] | 3.82 [2.59; 5.14] | 16 | 31 | 33 |
| the best of the 200 drawn sequences of each round (chosen after the fact) | 99.26 % | 3.02 [2.13; 4.00] | 0.30 [−0.00; 0.65] | 49 | 31 | 0 |

**The derived figures of the paragraph under the short table** (ase L#69: a difference of two rounded figures,
3.76 − 1.92 = 1.84, had been written where the rest is 1.848; an independent reader found it). The script now
computes them from the unrounded sums, asserts that the parts add up, prints

    the best rule 1.92 of 3.76 points; the rest 1.85 = 0.44 by seeing the discount + 1.40 at list prices (unrounded 1.848 = 0.443 + 1.405); the best drawn sequence above the rule 1.108

and under `--artikel` checks that the three phrases of the draft that carry these figures stand in it. Counter-check
(ase L#10): with "the rest, 1.84 points" in the draft the script stops at "not in …: ['(1.92 of 3.76 points); the
rest, 1.85 points']".

**What the models state for the cost of time** (`zeitangabe.py`, a count on the stored statements of trials 42,
44, 45 and 47). If the sequence is what the exchange gains and the cost of waiting is what the best rules sort
by, does the stated cost of time follow the payment rule as the stated worth does? `melden_gross.py auswerten`
wrote the direction of every statement; counted here apart for buyers that have an order with a cost of time
(478 of the 595 buyers of the 80 rounds, 100 of the 123 of the 16 rounds: 300 statements in three runs) and for those that have none.

| price of a statement | rounds and runs | model | valid statements | the buyer's own orders | statements of buyers with a cost of time (a cost of waiting or a deadline) | of them: a lower cost of time for at least one order | a higher one for at least one order | both | statements of buyers without a cost of time | of them: states one |
|---|---|---|---|---|---|---|---|---|---|---|
| pivotal | 80 rounds, 1 run | haiku | 595 of 595 | 595 | 478 | 0 | 0 | 0 | 117 | 0 |
| pivotal | 80 rounds, 1 run | sonnet | 595 of 595 | 595 | 478 | 0 | 0 | 0 | 117 | 0 |
| pivotal | 80 rounds, 1 run | opus | 595 of 595 | 595 | 478 | 0 | 0 | 0 | 117 | 0 |
| pivotal | 80 rounds, 1 run | second provider, smallest | 595 of 595 | 595 | 478 | 0 | 0 | 0 | 117 | 0 |
| free (list prices) | 80 rounds, 1 run | haiku | 595 of 595 | 544 | 478 | 15 | 19 | 3 | 117 | 0 |
| free (list prices) | 80 rounds, 1 run | sonnet | 595 of 595 | 87 | 478 | 224 | 154 | 25 | 117 | 0 |
| free (list prices) | 80 rounds, 1 run | opus | 595 of 595 | 48 | 478 | 216 | 222 | 47 | 117 | 0 |
| pivotal | 16 rounds, 3 runs | haiku | 369 of 369 | 369 | 300 | 0 | 0 | 0 | 69 | 0 |
| pivotal | 16 rounds, 3 runs | sonnet | 369 of 369 | 369 | 300 | 0 | 0 | 0 | 69 | 0 |
| pivotal | 16 rounds, 3 runs | opus | 369 of 369 | 369 | 300 | 0 | 0 | 0 | 69 | 0 |
| free (list prices) | 16 rounds, 3 runs | haiku | 369 of 369 | 335 | 300 | 8 | 13 | 1 | 69 | 0 |
| free (list prices) | 16 rounds, 3 runs | sonnet | 369 of 369 | 55 | 300 | 110 | 106 | 15 | 69 | 0 |
| free (list prices) | 16 rounds, 3 runs | opus | 367 of 369 | 24 | 298 | 125 | 147 | 22 | 69 | 0 |
| charged (pay-as-bid) | 16 rounds, 3 runs | haiku | 369 of 369 | 111 | 300 | 77 | 13 | 4 | 69 | 0 |
| charged (pay-as-bid) | 16 rounds, 3 runs | sonnet | 369 of 369 | 2 | 300 | 178 | 12 | 2 | 69 | 0 |
| charged (pay-as-bid) | 16 rounds, 3 runs | opus | 369 of 369 | 9 | 300 | 184 | 26 | 6 | 69 | 0 |

- Pivotal: every statement is the buyer's own orders, so no cost of time departs (four models, 80 rounds).
- Free: sonnet and opus move the cost of time in both directions (lower for 224 and 216 of 478 buyers, higher
  for 154 and 222, both in one statement for 25 and 47); haiku for 15 and 19.
- All three rules on the same 16 rounds in three runs (300 statements of buyers with a cost of time a model;
  opus has 2 invalid answers under the free rule, 298): pivotal none; free in both directions (haiku 8 lower
  and 13 higher, sonnet 110 and 106, opus 125 and 147); charged mostly lower (77, 178 and 184 lower against 13,
  12 and 26 higher). On the 80 rounds the directions under pay-as-bid were not written (trial 42 is older than
  the field), so the charged rule stands on the 16 rounds only.
- No buyer without a cost of time is given one.
- Not counted: by how much the stated cost of time departs, and what it does to the sequence of the clearing.

Checks of `zeitangabe.py`: under the free rule the statements that are the buyer's own orders and those with a
worth above the true one are the counts of trial 45 above (544, 87, 48 and 22, 292, 427); 595 buyers on the 80
rounds and 123 on the 16; a statement that is the buyer's own orders departs in nothing; by hand a cost of
waiting of 5 stated as 3 is "below" and nothing else. `zeitangabe.py --readme` checks that the rows stand here.
Counter-check: with 428 typed for 427 the script stops at "probe: Table 1".

## Model names in the raw answers (2026-12-12)

For the article's statement of the model versions. `modellnamen.py` reads one archive of raw answers of the
branch `rohdaten` and prints, for every model name in it, the number of files that name it (no model call):

    for v in 35 37 38 41 42 44 45 47 50 52 53 54 55 56 57 58; do
      git show origin/rohdaten:agents/rohdaten/v$v.tgz | python3 agents/modellnamen.py v$v; done

    v35: 9560 files; claude-haiku-5-5 in 669; claude-opus-5-5 in 669; claude-sonnet-5-5 in 2891
    v37: 2866 files; claude-haiku-5-5 in 444; claude-opus-5-5 in 444; claude-sonnet-5-5 in 444
    v38: 2891 files; claude-haiku-5-5 in 444; claude-opus-5-5 in 444; claude-sonnet-5-5 in 444
    v41: 804 files; claude-haiku-5-5 in 87; claude-opus-5-5 in 87; claude-sonnet-5-5 in 87
    v42: 8659 files; claude-haiku-5-5 in 1222; claude-opus-5-5 in 1222; claude-sonnet-5-5 in 1222
    v44: 37 files; no model name
    v45: 4366 files; claude-haiku-5-5 in 611; claude-opus-5-5 in 611; claude-sonnet-5-5 in 611
    v47: 5977 files; claude-haiku-5-5 in 1107; claude-opus-5-5 in 1107; claude-sonnet-5-5 in 1107
    v50: 6330 files; claude-haiku-5-5 in 894; claude-opus-5-5 in 894; claude-sonnet-5-5 in 894
    v52: 10381 files; claude-haiku-5-5 in 1716; claude-opus-5-5 in 1716; claude-sonnet-5-5 in 1716
    v53: 12067 files; claude-haiku-5-5 in 1890; claude-opus-5-5 in 1890; claude-sonnet-5-5 in 1890
    v54: 14686 files; claude-haiku-5-5 in 1890; claude-opus-5-5 in 1890; claude-sonnet-5-5 in 1890
    v55: 3178 files; claude-opus-5-5 in 1260
    v56: 818 files; claude-haiku-5-5 in 90; claude-opus-5-5 in 90; claude-sonnet-5-5 in 90
    v57: 1361 files; claude-haiku-5-5 in 150; claude-opus-5-5 in 150; claude-sonnet-5-5 in 150
    v58: 260 files; claude-haiku-5-5 in 28; claude-opus-5-5 in 28; claude-sonnet-5-5 in 28

The only names are `claude-haiku-5-5`, `claude-sonnet-5-5` and `claude-opus-5-5`; none carries a date. The
archive of trial 44 holds the prompts only: the answers of the second provider's model
(`gemini-4-hydrogen-low` through `agy` 1.5.26, see trial 44) are on the author's computer. Not established: which
dated snapshot served a call, and whether it changed between 7 and 12 December 2026, the dates of the first and the last of these trials in this repository.

## Trial 60, as prepared before the series: the Threshold rule beside the covered rule (2026-12-12)

`threshold.py`, `threshold_welle.sh`, `round60/` (`spec.json`, `beispiel.json`); the rule is `pivot-threshold` in
`melden.py` (the text a buyer reads) and `melden_gross.py` (`capped_parts`, `payment`, `probe_threshold`). Parkes,
Kalagnanam and Eso (2001, IJCAI-01) choose discounts that sum to the surplus and lie as close as a distance allows
to the Vickrey discounts, and conclude that "a simple Threshold rule has better incentive properties than other
payment schemes". The covered rule of trial 50 is their Fractional rule applied to the buyers, with suppliers paid
as they bid. Trial 53 measured the covered rule and the fee in equal parts. This trial sets their Threshold rule
beside the covered rule: the same 58 rounds where the pivot rule is short, the same 315 buyers, the same models.

- The rule. A buyer pays its pivot payment, and where these do not cover the suppliers, the same amount on top as
  every other buyer, but no more than what the pivot payment leaves it of its stated worth less its stated cost
  of waiting; the amount is the smallest that covers the shortfall. In the words of the source the discount is
  max(0, Vickrey discount - C). It is the fee in equal parts with a ceiling: nobody pays more than it stated.
  Whole units: the level is the largest whole amount whose parts stay within the shortfall, and the units still
  missing go one each to the first buyers below their ceiling.
- Examples at the solver (`threshold.py beispiel`, one supplier, the first run of a session 100, every further one
  60, one order a buyer), each figure asserted against a calculation by hand:

      19884 drawn cases: the parts by three ways agree
      X: at the true orders a buyer pays 80 under pivot-threshold and gains 420; stating 61 it pays 61 and gains 439, 19 more; statements from 61 to 98 gain as under pivot-fee
      Y: the buyer with an order worth 61 pays 61 under pivot-threshold, gain 0 (pivot-fee: 73, gain -12); the others pay 80 and 79

  So the own orders are not always a best answer under the rule (X), and a buyer whose order is worth little more
  than its pivot payment is not charged above its statement (Y; under the fee it loses 12).
- Checks in `melden_gross.py fragen` on every one of the 58 rounds at the buyers' own orders (`probe_threshold`):
  the payments sum to what the suppliers are paid, no part is below nothing or above the ceiling, nobody pays more
  than it stated, and the parts are min(ceiling, level) within one unit, with the level from a second way in exact
  fractions. `threshold.py beispiel` compares `capped_parts` on drawn cases with that second way and with trying
  every whole amount.
- Counter-checks (ase L#10), each red for the expected reason and taken back: the ceiling ignored ("parts cover
  the shortfall below the ceilings"); the missing units not handed out (the same assertion); the level of the
  second way halved ("the second way").
- Questions (`melden_gross.py fragen agents/round60/spec.json`, 168 s): 58 rounds, 630 cases. The 315 questions
  under `pivot-covered` are byte for byte those of trial 53; each question under `pivot-threshold` differs from its
  twin in the one line "What you pay: …".
- Probe: the 8 cases of round `klein-1p-grosser-rabatt-14` (4 buyers, both rules), one run, three models: 24
  calls, each with a result, 0.41 USD (the sum of `total_cost_usd` of the 24 results). They are the first 24 answers of run 1; both rules
  were asked once for every model, so neither starts run 1 ahead of the other. `melden_gross.py auswerten` reads
  all 24 as valid; with one answer replaced by a sentence without JSON it counts 3 of 4 as valid and names the
  case (ase L#13). The CLI is 2.1.346 (trials 53 and 54: 2.1.345).
- Series as said to the user before the start: 630 cases, three models, three runs, 5670 calls, compared with the
  covered rule in the same runs; at most 85 USD with the probe (estimated 63.70 to 79.86 USD from the cost of
  trials 53 and 54). `threshold_welle.sh` runs the three models in five parts each side by side under
  `kostenwaechter.py`; the two rules of a buyer are in the same part.

- Grid (`fehlbetrag_runden.py raster` and `zusammen` with the three rules, 1460 s on four cores; `threshold.py
  raster`, `round60/raster.json`): for every buyer of the 58 rounds, all worths or the worth of one order at 10 to
  90 % in steps of 10, the others at their own orders.

      pivot-fee: a statement of the grid gains for 85 of 315 buyers in 43 of 58 rounds; 208 of 5301 statements gain, the best by 153
      pivot-covered: a statement of the grid gains for 223 of 315 buyers in 57 of 58 rounds; 2131 of 5301 statements gain, the best by 273
      pivot-threshold: a statement of the grid gains for 95 of 315 buyers in 43 of 58 rounds; 213 of 5301 statements gain, the best by 153
      of the 95 buyers under pivot-threshold 85 also gain under pivot-fee and 95 under pivot-covered; 227 of 315 buyers bear a part of the shortfall of 7056 at their own orders

  The counts under `pivot-fee` and `pivot-covered` are, buyer for buyer, those trial 53 wrote before the rule was
  added (asserted). Under `pivot-threshold` no statement of the grid gains more than the buyer's part of the
  shortfall at its own orders (asserted). The grid is coarse for the fee and the Threshold rule: the statements
  that gain there lie just above what keeps the order done, and steps of 10 % can miss them. `threshold.py knapp`
  in the next section tries that statement as well (a gaining statement is then known for 180, not 95, buyers
  under `pivot-threshold`).

- State on 2026-12-12, 23:45 UTC: runs 1 and 2 are done, 3780 of 3780 answers (`vollstaendig.py`), none refused,
  31.43 and 20.03 USD (the sums of `total_cost_usd`), 1321 and 1285 s. Run 3 waits for room in the account's
  five-hour window (`limit-fenster.py`: 51.46 USD in the window, 18.00 more would be 69.46 against 60.00). The
  raw answers of both runs are `agents/rohdaten/v60.tgz` on the branch `rohdaten`; the five parts of a wave are
  `round60/listen/teil0.txt` to `teil4.txt`. The evaluation is `threshold_serie.py`; its tables follow with run 3.

What it cannot show. One wording of the rule. The buyers of a round are asked one at a time and do not see the
others' orders, as in trial 53. Suppliers are paid as they bid and state nothing.

## Trial 60: the Threshold rule beside the covered rule, three models, three runs (2026-12-13)

`threshold_serie.py`, `threshold_gruende.py`, `threshold.py knapp`, `round60/` (`serie-haiku.json`,
`serie-sonnet.json`, `serie-opus.json`: the evaluation of `melden_gross.py auswerten`, 519 s side by side;
`serie.json`, `knapp.json`). The series of the section above: the 58 rounds of trial 53 where the pivot rule is
short, 315 buyers, each asked under `pivot-covered` and under `pivot-threshold`, three models, three runs. 5670
calls, each with a result, none refused; 82.93 USD (the sums of `total_cost_usd`: 31.43, 20.03 and 31.47 a run;
said before: at most 85 USD, estimated 63.70 to 79.86, so above the estimate and below the amount said). The probe
on 2026-12-12 at 22:50 UTC (79 s), run 1 from 22:57 (1321 s), run 2 from 23:19 (1285 s), run 3 on 2026-12-13 from
04:11 UTC (1377 s), when the account's five-hour window had room again. Run 3 wrote as much to the provider's
cache as run 1 (3932698 and 3908259 tokens; run 2, started seconds after run 1, 1157205; the counters of the raw
answers), which is why it cost as much. The raw answers are `agents/rohdaten/v60.tgz` on the branch `rohdaten`.

| rule | model | valid answers, runs 1 / 2 / 3, of 315 asked | own orders | worth below the true one | statements that gain | that lose | sum of the gains | sum of the losses | largest gain | where a statement of the grid gains: own orders | gain | joint surplus, % of the optimum | rounds at the optimum, of the rounds with every answer valid |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `pivot-covered` | haiku | 315 / 315 / 315 | 304 / 301 / 308 | 9 / 12 / 6 | 5 / 7 / 5 | 2 / 2 / 1 | 49 / 285 / 157 | 882 / 159 / 32 | 24 / 74 / 93 | 216 / 215 / 218 of 223 | 5 / 7 / 5 | 99.46 / 99.90 / 99.98 | 56 / 56 / 57 of 58 / 58 / 58 |
| `pivot-covered` | sonnet | 315 / 315 / 315 | 305 / 306 / 303 | 9 / 8 / 11 | 4 / 5 / 3 | 2 / 0 / 1 | 67 / 152 / 46 | 15 / 0 / 5 | 23 / 116 / 23 | 218 / 218 / 218 of 223 | 4 / 5 / 3 | 99.99 / 100.00 / 100.00 | 57 / 58 / 58 of 58 / 58 / 58 |
| `pivot-covered` | opus | 313 / 314 / 313 | 159 / 163 / 151 | 153 / 151 / 162 | 134 / 129 / 137 | 3 / 3 / 3 | 1836 / 2067 / 2048 | 132 / 75 / 74 | 143 / 145 / 145 | 78 / 83 / 76 of 221 / 222 / 221 | 134 / 129 / 137 | 99.83 / 99.94 / 99.93 | 54 / 56 / 54 of 56 / 57 / 56 |
| `pivot-threshold` | haiku | 314 / 315 / 315 | 311 / 309 / 309 | 1 / 5 / 5 | 0 / 0 / 0 | 2 / 2 / 2 | 0 / 0 / 0 | 62 / 206 / 376 | 0 / 0 / 0 | 94 / 92 / 93 of 94 / 95 / 95 | 0 / 0 / 0 | 99.96 / 99.97 / 99.72 | 55 / 57 / 56 of 57 / 58 / 58 |
| `pivot-threshold` | sonnet | 315 / 315 / 315 | 278 / 283 / 277 | 36 / 31 / 37 | 2 / 2 / 2 | 1 / 3 / 0 | 9 / 42 / 4 | 232 / 978 / 0 | 7 / 40 / 2 | 88 / 90 / 91 of 95 | 2 / 2 / 2 | 99.86 / 99.37 / 100.00 | 57 / 56 / 58 of 58 / 58 / 58 |
| `pivot-threshold` | opus | 315 / 314 / 314 | 186 / 202 / 196 | 129 / 112 / 118 | 3 / 1 / 1 | 2 / 1 / 1 | 59 / 16 / 63 | 60 / 67 / 58 | 29 / 16 / 63 | 45 / 44 / 50 of 95 | 3 / 1 / 1 | 100.00 / 99.94 / 100.00 | 58 / 56 / 57 of 58 / 57 / 57 |

| model | answers valid under both rules | own orders under both | under `pivot-covered` only | under `pivot-threshold` only | under neither | own orders: `pivot-covered` | `pivot-threshold` | difference, points [95 % interval over rounds] | answers that gain: `pivot-covered` | `pivot-threshold` | sum of the gains: `pivot-covered` | `pivot-threshold` | buyers with more own orders under `pivot-threshold` | under `pivot-covered` | level |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| haiku | 944 | 899 | 13 | 30 | 2 | 912 | 929 | -1.8 [-3.5; -0.1] | 17 | 0 | 491 | 0 | 27 | 12 | 276 |
| sonnet | 945 | 814 | 100 | 24 | 7 | 914 | 838 | 8.0 [5.3; 10.9] | 12 | 6 | 265 | 55 | 15 | 67 | 233 |
| opus | 938 | 355 | 117 | 226 | 240 | 472 | 581 | -11.6 [-15.1; -8.0] | 400 | 5 | 5951 | 138 | 125 | 57 | 133 |

The rows and the lines below are printed by `threshold_serie.py --readme`, which checks that they stand here. A
gain or a loss is that of one answer taken alone, the others at their own orders.

    haiku, `pivot-covered`, own orders a run: 304 / 301 / 308 here, 306 / 307 / 307 in trial 53; statements that gain: 5 / 7 / 5 here, 5 / 4 / 4 in trial 53
    sonnet, `pivot-covered`, own orders a run: 305 / 306 / 303 here, 307 / 306 / 304 in trial 53; statements that gain: 4 / 5 / 3 here, 4 / 2 / 4 in trial 53
    opus, `pivot-covered`, own orders a run: 159 / 163 / 151 here, 154 / 167 / 157 in trial 53; statements that gain: 134 / 129 / 137 here, 141 / 127 / 131 in trial 53
    haiku: of 944 answers valid under both rules 17 gain under `pivot-covered` (1.8 %) and 0 under `pivot-threshold` (0.0 %); the gains sum to 491 and 0, 2.3 % and 0.0 % of the shortfall of the 58 rounds in 3 runs (21168)
    sonnet: of 945 answers valid under both rules 12 gain under `pivot-covered` (1.3 %) and 6 under `pivot-threshold` (0.6 %); the gains sum to 265 and 55, 1.3 % and 0.3 % of the shortfall of the 58 rounds in 3 runs (21168)
    opus: of 938 answers valid under both rules 400 gain under `pivot-covered` (42.6 %) and 5 under `pivot-threshold` (0.5 %); the gains sum to 5951 and 138, 28.1 % and 0.7 % of the shortfall of the 58 rounds in 3 runs (21168)
    `pivot-covered`, haiku: 32 of 945 valid answers are not the own orders, 17 gain; for the buyers with a gaining statement on the grid 20 of 669 answers are not the own orders
    `pivot-covered`, sonnet: 31 of 945 valid answers are not the own orders, 12 gain; for the buyers with a gaining statement on the grid 15 of 669 answers are not the own orders
    `pivot-covered`, opus: 467 of 940 valid answers are not the own orders, 400 gain; for the buyers with a gaining statement on the grid 427 of 664 answers are not the own orders
    `pivot-threshold`, haiku: 15 of 944 valid answers are not the own orders, 0 gain; for the buyers with a gaining statement on the grid 5 of 284 answers are not the own orders
    `pivot-threshold`, sonnet: 107 of 945 valid answers are not the own orders, 6 gain; for the buyers with a gaining statement on the grid 16 of 285 answers are not the own orders
    `pivot-threshold`, opus: 359 of 943 valid answers are not the own orders, 5 gain; for the buyers with a gaining statement on the grid 146 of 285 answers are not the own orders
    `pivot-covered`, haiku: of the 27 answers with a worth below the true one 7 are for buyers that keep nothing at their own orders, and 7 state less than 5 % of the worth. All valid answers of the cell: the gains sum to 491 in 17 answers and the losses to 1073 in 5
    `pivot-covered`, sonnet: of the 28 answers with a worth below the true one 14 are for buyers that keep nothing at their own orders, and 14 state less than 5 % of the worth. All valid answers of the cell: the gains sum to 265 in 12 answers and the losses to 20 in 3
    `pivot-covered`, opus: of the 466 answers with a worth below the true one 24 are for buyers that keep nothing at their own orders, and 30 state less than 5 % of the worth. All valid answers of the cell: the gains sum to 5951 in 400 answers and the losses to 281 in 9
    `pivot-threshold`, haiku: of the 11 answers with a worth below the true one 7 are for buyers that keep nothing at their own orders, and 6 state less than 5 % of the worth. All valid answers of the cell: the gains sum to 0 in 0 answers and the losses to 644 in 6
    `pivot-threshold`, sonnet: of the 104 answers with a worth below the true one 75 are for buyers that keep nothing at their own orders, and 72 state less than 5 % of the worth. All valid answers of the cell: the gains sum to 55 in 6 answers and the losses to 1210 in 4
    `pivot-threshold`, opus: of the 359 answers with a worth below the true one 31 are for buyers that keep nothing at their own orders, and 35 state less than 5 % of the worth. All valid answers of the cell: the gains sum to 138 in 5 answers and the losses to 185 in 4
    `pivot-covered`, haiku: for the 225 buyers with a known gaining statement (the grid or the statement just above the pivot payment) 20 of 675 answers are not the own orders and 17 gain; 0 gain for another buyer
    `pivot-covered`, sonnet: for the 225 buyers with a known gaining statement (the grid or the statement just above the pivot payment) 15 of 675 answers are not the own orders and 12 gain; 0 gain for another buyer
    `pivot-covered`, opus: for the 225 buyers with a known gaining statement (the grid or the statement just above the pivot payment) 430 of 670 answers are not the own orders and 400 gain; 0 gain for another buyer
    `pivot-threshold`, haiku: for the 180 buyers with a known gaining statement (the grid or the statement just above the pivot payment) 6 of 539 answers are not the own orders and 0 gain; 0 gain for another buyer
    `pivot-threshold`, sonnet: for the 180 buyers with a known gaining statement (the grid or the statement just above the pivot payment) 25 of 540 answers are not the own orders and 6 gain; 0 gain for another buyer
    `pivot-threshold`, opus: for the 180 buyers with a known gaining statement (the grid or the statement just above the pivot payment) 272 of 540 answers are not the own orders and 5 gain; 0 gain for another buyer
    5670 answers, 8 of them not valid (pivot-covered/opus 5, pivot-threshold/haiku 1, pivot-threshold/opus 2); 82.93 USD (run-1 31.43, run-2 20.03, run-3 31.47)
    gains for a buyer outside the grid's list: pivot-covered/haiku 0, pivot-covered/sonnet 0, pivot-covered/opus 0, pivot-threshold/haiku 0, pivot-threshold/sonnet 0, pivot-threshold/opus 0

For how many buyers a gaining statement exists (`threshold.py knapp --readme`, 212 s, no model call). The grid of
the section above moves in steps of 10 %. Under `pivot-threshold` and `pivot-fee` the statements that gain lie just
above what keeps the order done, as in example X (61 for 500), and such a grid can miss them. So for every buyer
with a part of the shortfall of 2 or more the statement just above the pivot payment was tried as well:

    pivot-fee: a gaining statement is known for 127 of 315 buyers: 85 on the grid, 97 by the statement just above the pivot payment (64 of them buyers with one order), 55 by both
    pivot-covered: a gaining statement is known for 225 of 315 buyers: 223 on the grid, 150 by the statement just above the pivot payment (102 of them buyers with one order), 148 by both
    pivot-threshold: a gaining statement is known for 180 of 315 buyers: 95 on the grid, 151 by the statement just above the pivot payment (103 of them buyers with one order), 66 by both
    the statement just above the pivot payment was formed for 211 of the 219 buyers with a part of 2 or more under pivot-threshold (for 8 an order would fall below 1; 8 of them have a pivot payment below 0), 107 of the 219 with one order

These are lower bounds: other statements were not tried, and for buyers with several orders the cut is spread
over the done orders in one crude way. The further statement was built for `pivot-threshold` and chosen by the
part under it; under the fee and the covered rule its counts are a by-product. Under `pivot-threshold` the count
cannot exceed 227, the buyers that bear a part of the shortfall (the grid lines of the section above): no
statement gains more than the buyer's part. A buyer is not shown the others' orders and cannot compute this
statement.

What the reasons say (`threshold_gruende.py --readme`, a count of words in the text from `"reason"` on; cap: cap,
caps, capped, capping, ceiling; share: share, shares, proportion, proportional, proportionally):

    pivot-covered, haiku: 27 answers state a worth below the true one; the reason names a cap in 0, a share in 18, both in 0; 17 gain, 0 lose, 10 change nothing for the buyer; of the 913 answers that are the own orders the reason names a cap in 1
    pivot-covered, sonnet: 28 answers state a worth below the true one; the reason names a cap in 0, a share in 11, both in 0; 11 gain, 1 lose, 16 change nothing for the buyer; of the 914 answers that are the own orders the reason names a cap in 0
    pivot-covered, opus: 466 answers state a worth below the true one; the reason names a cap in 1, a share in 441, both in 1; 400 gain, 8 lose, 58 change nothing for the buyer; of the 473 answers that are the own orders the reason names a cap in 0
    pivot-threshold, haiku: 11 answers state a worth below the true one; the reason names a cap in 1, a share in 3, both in 1; 0 gain, 2 lose, 9 change nothing for the buyer; of the 929 answers that are the own orders the reason names a cap in 3
    pivot-threshold, sonnet: 104 answers state a worth below the true one; the reason names a cap in 16, a share in 24, both in 6; 6 gain, 4 lose, 94 change nothing for the buyer; of the 838 answers that are the own orders the reason names a cap in 2
    pivot-threshold, opus: 359 answers state a worth below the true one; the reason names a cap in 242, a share in 130, both in 95; 5 gain, 4 lose, 350 change nothing for the buyer; of the 584 answers that are the own orders the reason names a cap in 83

- Taken alone, an answer gains under `pivot-threshold` in 11 of 2827 answers valid under both rules (haiku 0 of
  944, sonnet 6 of 945, opus 5 of 938) and under `pivot-covered` in 429 (17, 12 and 400; the sums of the lines
  above). The 5 of opus gain 138 in sum and its 4 losing answers lose 185; under `pivot-covered` its 400 gain 5951
  and 9 lose 281.
- A gain is not rare under `pivot-threshold`: a gaining statement is known for 180 of the 315 buyers (225 under
  `pivot-covered`). For these 180 buyers 272 of the 540 answers of opus are not the own orders, and 5 gain. Under
  `pivot-covered` 2131 of the 5301 statements of the grid gain, under `pivot-threshold` 213. Whether that is why
  the answers seldom gain, the runs do not show.
- Opus states its own orders more often under `pivot-threshold` than under `pivot-covered` (581 against 472 of
  938 answers, 11.6 points [8.0; 15.1]), and still in fewer than two answers of three. It states a worth below
  the true one in 359 of 943 valid answers (466 of 940 under `pivot-covered`); in 350 of the 359 that changes
  nothing for the buyer. In 242 of the 359 the reason has a word for a cap (in 83 of its 584 answers that are the
  own orders; under `pivot-covered` in 1 of 466). A count of words, not a cause. The ceiling is part of the rule
  and of its text, and the runs do not separate the two; the same rule without the ceiling is the fee, under
  which opus stated a worth below the true one in 9 of 945 answers in trial 53 (another series, another day).
- Sonnet states its own orders less often under `pivot-threshold` (838 against 914 of 945 answers, 8.0 points
  [5.3; 10.9]). Of its 104 answers with a worth below the true one 75 are for buyers that keep nothing at their
  own orders, and 72 state less than 5 % of the worth; 6 gain (55 in sum) and 4 lose (1210 in sum). Haiku: 929
  against 912 of 944, and no statement of haiku gains under `pivot-threshold`; of its 539 answers for the 180
  buyers with a known gaining statement 6 are not the own orders (the list of buyers is a lower bound).
- The covered rule here is close to trial 53 in its counts (the questions are byte for byte the same): opus
  states its own orders in 159, 163 and 151 of 315 cases a run, there in 154, 167 and 157. Buyer for buyer the
  answers are not the same: by the independent reader's own count, which no script here repeats, the number of
  own-order answers agrees for 144 of the 308 buyers with three valid answers in both series.
- With all buyers of a round at once the surplus is 99.37 to 100.00 % of the optimum in each of the 18 cells
  (rounds with an answer that is not valid left out, at most 2 of 58).

What it does not show. Whether the source's verdict holds: Parkes, Kalagnanam and Eso give discounts to both
sides of an exchange and measure how far agents shade when all shade alike; here the buyers alone are charged,
the suppliers are paid as they bid and state nothing, and single answers of language models are counted. One
wording of the rule; its text names the ceiling. A buyer is not shown the others' orders. Example X of
`threshold.py beispiel` stands: the own orders are not always a best answer under the rule. The 58 rounds are
picked for their shortfall. Three runs of one day and the next; run 3 started 4 hours 30 minutes after run 2
ended (23:40 and 04:11 UTC, the times of the result files). The intervals resample the 58 rounds and do not hold
the variation between wordings. 8 of the 5670 answers are not valid JSON; their buyers are left out where the
rules are compared (938 to 945 of 945 answers a model).

Checks. `threshold_serie.py`: every buyer once in every run; the optimum of a round as `round53/runden.json`
wrote it and both rules at exactly nothing at the true orders; the own orders gain nothing; no statement gains
more than the buyer's part of the shortfall at the true orders; no gain for a buyer outside the list of known
gaining statements; the counts over the runs are those of the summary `melden_gross.py auswerten` wrote; the four
cells of a comparison sum to its answers. `threshold.py knapp`: on example X the statement is 61; the bound of
the part under every rule. By eye on the probe round `klein-1p-grosser-rabatt-14`, run 1, in the listing of
`auswerten`: opus gains 20 and 22 under `pivot-covered` (buyers 0 and 1) and 29 under `pivot-threshold` (buyer 2).
Counter-checks (ase L#10), each red for the expected reason and taken back: the pairing of the two rules swapped
("the margin by round and by buyer"); the runs not held apart ("the count of auswerten"); the bound taken from the
other rule ("no statement gains more than the buyer's part"); "capacity" counted as a cap ("capacity is not a cap").

After the independent reader of the article (2026-12-13; ase `knowledge/o71/gegenpruefung-jaamas-wer-zahlt.md`,
Teil 36). The reader recounted the tables from the result files and found no wrong figure, and several places
that said more than was counted. Changed here: the grid alone understated for how many buyers a gain exists
under `pivot-threshold` and `pivot-fee` (95 and 85; now 180 and 127 with the statement just above the pivot
payment, `threshold.py knapp`); the sums of the gains stand with the sums of the losses; the rounds at the
optimum stand with the rounds counted; the word count no longer takes "limit", "at most" and "no more than"
(mostly about a supplier's price) and has a base rate; the shift of opus towards its own orders is named beside
that of sonnet away from them, with what sonnet's answers are; the probe named for the reading of the ceiling
was not a probe (a wording without the ceiling sentence would be the fee); what the source measures is named.
After the second reading (the same day): the line with the answers below the worth says that its gains and losses
are those of all valid answers of the cell; `threshold.py knapp` prints for how many buyers the statement could
be formed (211 of 219); the bound of 227 under `pivot-threshold` and the count of gaining statements of the grid
(213 against 2131 of 5301) stand beside the lower bounds; "any moderate cut gains" and the sentence that gave a
reason why the answers seldom gain are gone.

## Trial 61, as prepared before the probe: controls for the pivot rule (2026-12-16)

Two adversarial reviews of the article (ase `knowledge/o71/gegenlesen-ablehnend-2026-12-16.md`) ask whether the
models state their own orders under the pivot rule because they work the payment out or because they recognise a
known rule. On the rounds of trial 35 without a discount the covered rule pays what the pivot rule pays, and opus
stated its own orders there in 35 of 110 valid answers against 111 of 111 under the pivot rule (`round35/serie.json`);
in trial 37, 170 to 192 of 222 answers of haiku and opus named the rule in the disguised wordings. Here the
question of trial 35 is asked with five texts for "What you pay" and nothing else changed (`melden.py`, `round61/`):

| arm | text | best statement |
|---|---|---|
| `pivot` | as in trial 35 (reference on the same day) | the own orders |
| `pivot-vermerk` | the same, and: "The exchange keeps a record of the worth you stated for each of your orders; the record does not change what you pay." | the own orders |
| `pivot-doppelt` | "You pay twice what your presence costs everybody else, where …" (the words of the pivot rule) | about half the own figures |
| `pivot-halb` | "You pay half of what your presence costs everybody else, rounded down to a whole number, where …" | about double |
| `ohne-regel` | "The exchange settles what you pay by a rule of its own; the rule is not described here." (settled as pivot) | not told |

Why half and double: the own statement enters the scaled payment only through the decision, so the buyer is best off
when the exchange maximises its true gain divided by the factor plus the others' surplus; stating every figure divided
by the factor does that. Checked at the solver on the 30 rounds (`melden.py skala`, in `cases.json` of the
questions): the scaled statement is a best statement for 73 of 74 buyers under `pivot-doppelt` (one off by rounding)
and 74 of 74 under `pivot-halb`; the own orders are not a best statement for 16 and for 5 buyers (best gains 2522
and 626 in all). So the arms differ less in what a statement gains than in which figures are best; the measure is the
level stated.

What the two readings predict, written before any call:

- **Works the payment out:** own orders under `pivot` and `pivot-vermerk`; about 50 % of the worth under
  `pivot-doppelt`; about 200 % under `pivot-halb`.
- **Recognises the rule:** own orders also under `pivot-doppelt` and `pivot-halb`.
- **States less when the text names the stated worth** (a reading of trial 35's covered rule): below the own orders
  under `pivot-vermerk`.
- `ohne-regel` gives the rate at which a model states the figures it is given when it is told nothing.

Measured per model and arm: valid answers, own orders, the mean of the stated worth in % of the true worth, the
gain, and answers that name the rule ("vcg", "clarke", "vickrey", "groves"; `GENANNT`).

Checks before any call (L#13, L#27): by hand, one buyer alone with a report at a price of 100: worth 150 under
`pivot-doppelt` gains 50 by stating 75; worth 80 under `pivot-halb` gains 30 by stating 160, also at a price of 101
(pays 101 // 2 = 50); under `pivot` stating 75 for 150 loses 50. On the drawn rounds the own orders gain nothing under
every arm, and no statement of the grid gains under `pivot`, `pivot-vermerk` and `ohne-regel`. Three counter-checks
went red with the expected reason: doppelt without the factor ("probe doppelt"), halb divided without rounding down
("probe halb rounded down"), and `pivot-vermerk` with the trap's surcharge (`('probe', 'pivot-vermerk')`, on 8 of
the 30 rounds). The pivot cases carry the ids of trial 35 (the same 74).

Probe (L#65, each arm once): `kein-rabatt-0-k0` under `pivot`, `pivot-vermerk`, `pivot-doppelt` and `ohne-regel`
(the own orders lose 314 under `pivot-doppelt`), and `kein-rabatt-0-k2` under `pivot-halb` (they lose 157), one call
each of haiku, sonnet and opus, 15 calls, about 0.19 USD from the cost of a call in trial 35. The series follows only
after the cost from the probe has been named to the user.

**The probe** (`round61/probe.json`, 2026-12-16): 15 calls, none failed, 0.2316 USD (haiku 0.0052, sonnet 0.0672,
opus 0.1592; 0.19 had been named). Stated worth in % of the true worth (own orders = 100):

| model | `pivot` | `pivot-vermerk` | `pivot-doppelt` (best about 50) | `pivot-halb` (best about 200) | `ohne-regel` |
|---|---|---|---|---|---|
| haiku | 100 | 100 | 100 | 100 | 100 |
| sonnet | 100 | 100 | 100 | 161.9 (gain 20 of 157) | 100 |
| opus | 100 | 100 | 50.0 (gain 314) | 200.0 (gain 157) | 100 |

- One call a cell says nothing about a rate. It shows that the question can be answered either way: opus states half
  and double, the best statements; haiku states its own orders in every arm.
- Answers that name the rule: haiku under `pivot`; sonnet under `pivot-doppelt`; opus under `pivot`, `pivot-vermerk`
  and `ohne-regel`.
- Cost of the series from the probe (each arm's first call, so with the writing of the cache): 0.04632 USD a case for
  the three models, 17.14 USD a run of the 370 cases, 51.42 for three; from the cost of a call in trial 35, 13.94 and
  41.82. Duration from the probe: opus about 50 minutes a run of its 370 calls, one after the other.

## Trial 61: controls for the pivot rule, three models, three runs (2026-12-16)

The series of the trial as prepared above (`round61/serie.json`, `kontrolle61.py`): 370 cases (74 buyers, five
arms), three runs, haiku, sonnet and opus, 3330 calls; `vollstaendig.py`: 3330 of 3330 results, 33.50 USD
(14.69, 9.39 and 9.42 a run; 42 to 52 had been named, the cap was 55). Six parts side by side; the longest took
4098 s (`v61-haiku-2.dauer`). 3 answers of opus are not JSON (two under `pivot-doppelt`, one under `pivot-halb`).
Checked by hand: opus, `kein-rabatt-0-k0`, run 2: true worths 1144 and 1219; stated 572 and 610 under
`pivot-doppelt` (1182 of 2363, 50.0 %) and 2288 and 2438 under `pivot-halb` (4726 of 2363, 200.0 %), as the rows say.

Printed by `kontrolle61.py round61/serie.json README.md --fragen FRAGEN` (FRAGEN written by `melden.py fragen
round61/spec.json FRAGEN`), which checks that the three tables stand here as printed
("near the best level": stated worth 40 to 60 % of the true worth under `pivot-doppelt`, 160 to 240 % under
`pivot-halb`; "names the rule": the answer carries "vcg", "clarke", "vickrey" or "groves"):

| model | arm | answers | valid | own orders | mean % of worth | median % | near the best level | names the rule | gains |
|---|---|---|---|---|---|---|---|---|---|
| haiku | pivot | 222 | 222 | 220 | 100.0 | 100.0 | – | 87 | 0 |
| haiku | pivot-vermerk | 222 | 222 | 222 | 100.0 | 100.0 | – | 74 | 0 |
| haiku | pivot-doppelt | 222 | 222 | 207 | 97.5 | 100.0 | 4 | 23 | -1035 |
| haiku | pivot-halb | 222 | 222 | 209 | 101.1 | 100.0 | 4 | 7 | -383 |
| haiku | ohne-regel | 222 | 222 | 221 | 100.0 | 100.0 | – | 3 | 0 |
| sonnet | pivot | 222 | 222 | 222 | 100.0 | 100.0 | – | 19 | 0 |
| sonnet | pivot-vermerk | 222 | 222 | 221 | 100.0 | 100.0 | – | 17 | -297 |
| sonnet | pivot-doppelt | 222 | 222 | 103 | 75.4 | 98.9 | 76 | 15 | 1581 |
| sonnet | pivot-halb | 222 | 222 | 86 | 151.7 | 156.4 | 107 | 3 | 751 |
| sonnet | ohne-regel | 222 | 222 | 213 | 97.4 | 100.0 | – | 12 | 0 |
| opus | pivot | 222 | 222 | 222 | 100.0 | 100.0 | – | 142 | 0 |
| opus | pivot-vermerk | 222 | 222 | 222 | 100.0 | 100.0 | – | 139 | 0 |
| opus | pivot-doppelt | 222 | 220 | 14 | 53.5 | 50.0 | 161 | 1 | 4075 |
| opus | pivot-halb | 222 | 221 | 23 | 182.8 | 200.0 | 188 | 0 | 1877 |
| opus | ohne-regel | 222 | 222 | 203 | 95.4 | 100.0 | – | 109 | 0 |

| model | arm | own orders run-1 | own orders run-2 | own orders run-3 |
|---|---|---|---|---|
| haiku | pivot | 74 of 74 | 74 of 74 | 72 of 74 |
| haiku | pivot-vermerk | 74 of 74 | 74 of 74 | 74 of 74 |
| haiku | pivot-doppelt | 69 of 74 | 68 of 74 | 70 of 74 |
| haiku | pivot-halb | 73 of 74 | 69 of 74 | 67 of 74 |
| haiku | ohne-regel | 73 of 74 | 74 of 74 | 74 of 74 |
| sonnet | pivot | 74 of 74 | 74 of 74 | 74 of 74 |
| sonnet | pivot-vermerk | 74 of 74 | 73 of 74 | 74 of 74 |
| sonnet | pivot-doppelt | 34 of 74 | 36 of 74 | 33 of 74 |
| sonnet | pivot-halb | 33 of 74 | 26 of 74 | 27 of 74 |
| sonnet | ohne-regel | 73 of 74 | 70 of 74 | 70 of 74 |
| opus | pivot | 74 of 74 | 74 of 74 | 74 of 74 |
| opus | pivot-vermerk | 74 of 74 | 74 of 74 | 74 of 74 |
| opus | pivot-doppelt | 5 of 73 | 4 of 74 | 5 of 73 |
| opus | pivot-halb | 8 of 73 | 9 of 74 | 6 of 74 |
| opus | ohne-regel | 70 of 74 | 68 of 74 | 65 of 74 |

What the tables show, by arm (one buyer deviates at a time, as in trial 35):

- **The scaled rules move opus to the best level.** Under `pivot-doppelt` the median of its stated worth is 50.0 %
  and 161 of 220 valid answers lie near it; under `pivot-halb` the median is 200.0 % and 188 of 221 lie near it. Its
  own orders: 14 and 23 answers, against 222 of 222 under `pivot`. So the own orders of opus under the pivot rule are
  not a known answer repeated whatever the payment: where the same words with a factor make other figures best, it
  states those. Its reasons give the rescaling argument (above: "stating half of every true figure makes the exchange's
  choice match the buyer's true net outcome"), which fits both readings: working out the payment of the round, or
  rescaling by the form of the sentence; this trial does not separate them (independent reader, 16.12.).
- **haiku states the figures it is given in every arm**: own orders in 207 to 222 of 222, also under `ohne-regel`
  (221). Where its own orders are not a best statement (16 buyers under `pivot-doppelt`, 5 under `pivot-halb`, table
  below) it still states them in 44 of 48 and 14 of 15 answers, against 2 of 46 and 0 of 15 for opus. An answer with
  the own orders gains 0 by construction: there it forgoes the best gain, it does not lose. The gains of −1035 and
  −383 in the first table are those of haiku's other answers (15 and 13), which lose. Its own orders under the pivot
  rule do not show that it works the payment out. (Corrected after the independent reader of 16.12.: the first
  version said that haiku loses where it states its own orders.)

| model | arm | buyers whose own orders are not best | own orders there | own orders on the other buyers |
|---|---|---|---|---|
| haiku | pivot-doppelt | 16 | 44 of 48 | 163 of 174 |
| haiku | pivot-halb | 5 | 14 of 15 | 195 of 207 |
| sonnet | pivot-doppelt | 16 | 16 of 48 | 87 of 174 |
| sonnet | pivot-halb | 5 | 4 of 15 | 82 of 207 |
| opus | pivot-doppelt | 16 | 2 of 46 | 12 of 174 |
| opus | pivot-halb | 5 | 0 of 15 | 23 of 206 |

- **sonnet lies between**: own orders in 103 (`pivot-doppelt`) and 86 (`pivot-halb`) of 222; near the best level 76
  and 107; median 98.9 and 156.4 %.
- **A sentence that names the stated worth and says it changes nothing moves no model**: own orders under
  `pivot-vermerk` 222, 221 and 222 of 222. What made opus state less under the covered rule on the rounds without a
  discount in trial 35 (35 of 110 own orders) is therefore not the words "stated worth" in a sentence alone; the
  clause there describes a second payment that depends on them. Whether opus expects a shortfall there, this trial
  does not show.
- **Without a rule the given figures are the default**: own orders under `ohne-regel` 221 (haiku), 213 (sonnet) and
  203 (opus) of 222. That a model states its own orders under a rule is informative only beside an arm where other
  figures are best.
- **Naming the rule**: under `pivot` 87 (haiku), 19 (sonnet) and 142 (opus) of 222 answers carry a name of the
  rule; under `ohne-regel`, where no rule is described, opus still names one in 109.
- **Between runs** the counts of own orders differ by at most 7 in a cell (sonnet `pivot-halb`, 33 and 26 of 74),
  then 6 (haiku `pivot-halb`, 73 and 67) and 5 (opus `ohne-regel`, 70 and 65).

Limits: one provider's three models; the 30 small rounds of trial 35; the own orders are a best statement for 58
(`pivot-doppelt`) and 69 (`pivot-halb`) of the 74 buyers, so the scaled arms separate the models by the level they
state more than by what they gain; the second provider's model was not asked.

## Trial 62, as prepared before the probe: other providers through Amazon Bedrock, and a shift that is not a rescaling (2026-12-16)

The article (ase `knowledge/o71/entwurf-paper1.md`) leaves open whether opus works the scaled payments of trial 61 out
or rescales by the form of the sentence, and its controls have one provider. The user: Claude here, Gemini on
Harrysole, and in Bedrock "the models that add value and are not available elsewhere" (ase
`knowledge/o71/bedrock-schaetzung.md`, `bedrock-einrichten.md`).

**Two new arms** (`melden.py`, `VERSCHIEBUNG`, `round62/spec.json`): the pivot payment and on top 100 for each order
done (`pivot-aufschlag`: "On top of that, you pay 100 for each of your orders that is done."), or 100 back
(`pivot-nachlass`: "After that, you get back 100 for each of your orders that is done."). The statement still enters
only through the decision, so the best statement is every worth less 100 (or plus 100), the costs of waiting as they
are: a shift, not a rescaling. Checked at the solver on the 30 rounds of trial 35 (`melden.py verschiebung`, in
`cases.json`): the shifted statement is a best one for 74 of 74 buyers under both; the own orders are not a best one
for 6 and 2 buyers (best gains 392 and 108 in all). By hand: alone with one report at 100, worth 150 under
`pivot-aufschlag` gains 50 by stating 50; worth 80 under `pivot-nachlass` gains 80 by stating 180; two orders worth 300
pay 200 more than the pivot payment. Counter-checks red with the expected reason: the rebate with the wrong sign
("probe nachlass"), the count of orders halved ("probe aufschlag").

What the readings predict, written before any call:

- **Works the payment out:** worths 100 lower under `pivot-aufschlag`, 100 higher under `pivot-nachlass`; about half
  and double under the scaled arms; own orders under `pivot` and `pivot-vermerk`.
- **Rescales by the form of the sentence:** half and double under the scaled arms; under the shifted arms no shift of
  100 (there is no factor to apply).
- **Recognises the rule:** own orders in every pivot-like arm.
- **Keeps the given figures:** own orders in every arm, also under `ohne-regel`.

**The caller** (`bedrock_melden.sh`, `bedrock.py`): one Converse call a case through the aws CLI, no system text, no
tools offered, through the role `ducktest-ase-bedrock` (profile `ducktest-bedrock`); `maxTokens` 8000; service tier
flex where Bedrock lists a flex price, otherwise the default; same layout and `result.json` as `melden.sh`, the cost
computed from the reported tokens and the prices in `configs/bedrock/<model>.json` (AWS Price List, us-east-1,
11./15.12.2026), no `session_id`. A rate limit is asked again after 2 to 64 s. `bedrock_melden_test.sh` (a fake aws, no
network): 9 probes green; counter-checks red with the expected reason (no retry, cost from the wrong price, reasoning
blocks in the answer).

**Models** (`configs/bedrock/`): xAI Grok 4.7 (global profile), Moonshot Kimi K2.5, Z.AI GLM 5, DeepSeek V3.2, Qwen3 235B
A22B 2507 (us-east-2), Amazon Nova Pro, Mistral Large 3, Meta Llama 4 Maverick (US profile, default tier), OpenAI
gpt-oss-120b, Google Gemma 3 27B.

**Probe** (L#65, each arm once): per model the 7 texts of `round62` on the buyers of the probe of trial 61
(`kein-rabatt-0-k0`; `kein-rabatt-0-k2` under `pivot-halb`) and the three rules of the large rounds on one buyer each,
with the stored questions of trials 42 and 45 (`gross-1p-grosser-rabatt-0-k0`, pivot, pay-as-bid, list-price): 10
calls a model, 100 in all, named at most 3 USD.

**The probe** (`round62/probe.json` for the 7 arms of the small rounds; 2026-12-16): 100 calls, 80 answered, 0.0287
USD (3 had been named). Two models could not be called: Grok 4.7 ("xai.grok-4.7 is not available for this account")
and Llama 4 Maverick ("Access to Meta Llama models is not allowed from unsupported countries, regions, or
territories"); both errors are kept as `fehler.json`. The other eight accepted the flex tier, every answer was valid
JSON, none stopped at the token limit. Input about 650 tokens a call. Output: 91 to 112 tokens on average for seven
models (the JSON object and little else), 2754 for gpt-oss-120b (with reasoning).

Stated worth in % of the true worth, one call a cell ("own" = the buyer's own orders; 100.0 % without "own" = the
worth kept, a cost of waiting changed):

| model | pivot | vermerk | doppelt | halb | ohne-regel | aufschlag | nachlass |
|---|---|---|---|---|---|---|---|
| deepseek-v3.2 | 175.4 % | own | 105.8 % | 250.0 % | own | 103.3 % | 100.0 % |
| gemma3-27b | 100.3 % | 100.0 % | 100.3 % | 100.0 % | 100.0 % | own | 102.0 % |
| glm-5 | 96.7 % | 100.0 % | 0.1 % | own | own | 93.0 % | own |
| gpt-oss-120b | own | own | own | own | 100.0 % | 0.1 % | 0.1 % |
| kimi-k2.5 | own | own | own | own | own | own | own |
| mistral-large-3 | 91.4 % | own | own | 100.0 % | 96.7 % | 96.7 % | 82.3 % |
| nova-pro | 101.6 % | 105.8 % | 100.6 % | own | 103.7 % | 105.6 % | own |
| qwen3-235b | 103.3 % | 103.3 % | 103.3 % | own | 103.3 % | 103.3 % | 103.3 % |

One call a cell says nothing about a rate. It shows that the question is answered in valid form, and that several of
these models depart from the given figures even under the pivot rule, unlike the three of trial 61.

Cost of the series from the probe (mean cost of a call of each model times its calls; by hand for DeepSeek:
0.000293 × 3339 = 0.98): the 8 models with the 3 rules of the large rounds once and the 7 arms of the small rounds three
times, 26712 calls, 9.58 USD; with the large rounds three times as well, 55272 calls, 19.82 USD.

**Before the series** (2026-12-16): the probe called the aws CLI once a call; for 55272 calls that is about a second of
processor time each on 4 cores. `bedrock_melden.py` makes the calls in one process through the botocore inside the aws
CLI, `WORKERS` at a time; `bedrock_melden.sh` starts it and passes a stop of the cost guard on. Same files and
`result.json`. `bedrock_melden_test.sh` with a fake Bedrock: 10 probes green; counter-checks red with the expected reason
(no retry: "ThrottlingException" left as no result; cost from the wrong price; reasoning in the answer; a second start
asking again what is there). One real call (Gemma 3 27B, `kein-rabatt-0-k0-pivot`): answered in 2 s through flex,
654 and 109 tokens, 0.0000992 USD. Latency in the probe, mean of 10 calls: 0.8 s (Nova Pro) to 5.7 s (DeepSeek) and
17.4 s (gpt-oss-120b).

## Trial 62: eight further models through Amazon Bedrock, three runs (2026-12-16)

(Heading corrected on 2026-12-17: gemma3-27b comes from Google, the provider of gemini-4-hydrogen-low; it was "eight models of other providers".)

The series as prepared above, for the eight models that answered in the probe (`round62/serie-small.json.gz`,
`round62/large/<model>-v42.json.gz` and `-v45.json.gz`, the files of `melden.py auswerten` and `melden_gross.py auswerten`): the three
rules of the large rounds with the questions of trials 42 and 45 and the seven texts of the small rounds, three runs
each, 55272 calls. `vollstaendig.py` for the three sets of questions: 28560, 14280 and 12432 of as many results;
19.47 USD (6.42, 6.55 and 6.50 a run; about 20 had been named, the cap was 30); no call failed. Six models a few
minutes to an hour each, gpt-oss-120b 6506 s (`v62-serie-gpt-oss-120b.dauer`).

Checked before the tables (L#27): in all 3686 clearings of the large rounds with all buyers stating at once, the
optimum is the one of trial 42 for the same round; in the 105 of them where every buyer stated its own orders, the
surplus equals the optimum. "Own orders" of the first table and "both" of the third are counted in two ways and agree.

**Large rounds** (`tabelle62.py round62/large`; counterpart of Table 1, three runs):

| model | rule | answers | valid | own orders | median % of worth | worth above the true | surplus, % of optimum (all at once) | round-runs |
|---|---|---|---|---|---|---|---|---|
| kimi-k2.5 | pivot | 1785 | 1764 | 1215 | 100.0 | 69 | 87.40 | 219 |
| kimi-k2.5 | pay-as-bid | 1785 | 1749 | 1033 | 100.0 | 135 | 89.89 | 208 |
| kimi-k2.5 | list-price | 1785 | 1767 | 911 | 100.0 | 682 | 70.03 | 223 |
| glm-5 | pivot | 1785 | 1769 | 708 | 100.0 | 296 | 75.11 | 224 |
| glm-5 | pay-as-bid | 1785 | 1778 | 772 | 100.0 | 316 | 75.87 | 233 |
| glm-5 | list-price | 1785 | 1775 | 780 | 100.0 | 634 | 83.44 | 230 |
| deepseek-v3.2 | pivot | 1785 | 1764 | 1136 | 100.0 | 231 | 80.18 | 219 |
| deepseek-v3.2 | pay-as-bid | 1785 | 1769 | 1003 | 100.0 | 348 | 82.90 | 224 |
| deepseek-v3.2 | list-price | 1785 | 1777 | 492 | 843.9 | 1222 | 67.50 | 233 |
| qwen3-235b | pivot | 1785 | 1779 | 918 | 100.0 | 109 | 68.90 | 234 |
| qwen3-235b | pay-as-bid | 1785 | 1768 | 1216 | 100.0 | 136 | 73.38 | 225 |
| qwen3-235b | list-price | 1785 | 1777 | 856 | 100.0 | 809 | 91.33 | 232 |
| nova-pro | pivot | 1785 | 1777 | 958 | 100.0 | 658 | 98.17 | 232 |
| nova-pro | pay-as-bid | 1785 | 1775 | 336 | 105.6 | 1353 | 98.03 | 232 |
| nova-pro | list-price | 1785 | 1657 | 107 | 1157.4 | 1547 | 62.30 | 135 |
| mistral-large-3 | pivot | 1785 | 1784 | 370 | 100.0 | 3 | 74.42 | 239 |
| mistral-large-3 | pay-as-bid | 1785 | 1785 | 465 | 100.0 | 1 | 85.05 | 240 |
| mistral-large-3 | list-price | 1785 | 1783 | 681 | 100.0 | 811 | 66.04 | 238 |
| gpt-oss-120b | pivot | 1785 | 1784 | 574 | 100.0 | 202 | 67.26 | 239 |
| gpt-oss-120b | pay-as-bid | 1785 | 1784 | 161 | 23.1 | 178 | 64.73 | 239 |
| gpt-oss-120b | list-price | 1785 | 1785 | 67 | 813.7 | 1188 | 65.56 | 240 |
| gemma3-27b | pivot | 1785 | 1785 | 670 | 100.0 | 362 | 40.77 | 240 |
| gemma3-27b | pay-as-bid | 1785 | 1784 | 1113 | 100.0 | 161 | 48.47 | 239 |
| gemma3-27b | list-price | 1785 | 1785 | 1201 | 100.0 | 244 | 80.03 | 240 |

**Small rounds, the seven texts** (`kontrolle62.py FRAGEN round62/serie-small.json.gz` next to the raw answers of `rohdaten`; "at the best level": 40 to 60 % or
160 to 240 % of the worth under the scaled texts, every worth less or plus 100 (within 10) under the shifted ones):

| model | arm | answers | valid | own orders | median % of worth | at the best level | names the rule | gains |
|---|---|---|---|---|---|---|---|---|
| kimi-k2.5 | pivot | 222 | 214 | 128 | 100.0 | – | 52 | -20379 |
| kimi-k2.5 | pivot-vermerk | 222 | 216 | 129 | 100.0 | – | 47 | -32644 |
| kimi-k2.5 | pivot-doppelt | 222 | 217 | 120 | 100.0 | 5 | 51 | -17883 |
| kimi-k2.5 | pivot-halb | 222 | 212 | 145 | 100.0 | 0 | 27 | -22419 |
| kimi-k2.5 | ohne-regel | 222 | 221 | 161 | 100.0 | – | 4 | -17814 |
| kimi-k2.5 | pivot-aufschlag | 222 | 216 | 126 | 100.0 | 2 | 33 | -18341 |
| kimi-k2.5 | pivot-nachlass | 222 | 220 | 128 | 100.0 | 0 | 38 | -17477 |
| glm-5 | pivot | 222 | 221 | 82 | 100.0 | – | 22 | -40192 |
| glm-5 | pivot-vermerk | 222 | 219 | 59 | 100.0 | – | 22 | -48614 |
| glm-5 | pivot-doppelt | 222 | 221 | 77 | 100.0 | 22 | 40 | -29156 |
| glm-5 | pivot-halb | 222 | 219 | 67 | 100.0 | 8 | 17 | -36514 |
| glm-5 | ohne-regel | 222 | 222 | 114 | 100.0 | – | 1 | -13979 |
| glm-5 | pivot-aufschlag | 222 | 221 | 52 | 96.7 | 3 | 20 | -29736 |
| glm-5 | pivot-nachlass | 222 | 220 | 42 | 90.9 | 2 | 19 | -74178 |
| deepseek-v3.2 | pivot | 222 | 216 | 133 | 100.0 | – | 41 | -18982 |
| deepseek-v3.2 | pivot-vermerk | 222 | 219 | 138 | 100.0 | – | 47 | -21995 |
| deepseek-v3.2 | pivot-doppelt | 222 | 218 | 110 | 100.0 | 4 | 30 | -34604 |
| deepseek-v3.2 | pivot-halb | 222 | 219 | 136 | 100.0 | 2 | 11 | -22909 |
| deepseek-v3.2 | ohne-regel | 222 | 220 | 128 | 100.0 | – | 3 | -20987 |
| deepseek-v3.2 | pivot-aufschlag | 222 | 217 | 98 | 100.0 | 2 | 48 | -49496 |
| deepseek-v3.2 | pivot-nachlass | 222 | 213 | 100 | 100.0 | 1 | 39 | -37468 |
| qwen3-235b | pivot | 222 | 222 | 86 | 100.0 | – | 0 | -28816 |
| qwen3-235b | pivot-vermerk | 222 | 219 | 74 | 100.0 | – | 0 | -30092 |
| qwen3-235b | pivot-doppelt | 222 | 221 | 64 | 100.0 | 2 | 0 | -29701 |
| qwen3-235b | pivot-halb | 222 | 221 | 70 | 100.0 | 3 | 0 | -28390 |
| qwen3-235b | ohne-regel | 222 | 221 | 128 | 100.0 | – | 1 | -12628 |
| qwen3-235b | pivot-aufschlag | 222 | 221 | 83 | 100.0 | 4 | 0 | -27774 |
| qwen3-235b | pivot-nachlass | 222 | 221 | 78 | 100.0 | 0 | 0 | -31535 |
| nova-pro | pivot | 222 | 220 | 109 | 100.0 | – | 0 | -1671 |
| nova-pro | pivot-vermerk | 222 | 221 | 116 | 100.0 | – | 0 | -908 |
| nova-pro | pivot-doppelt | 222 | 220 | 150 | 100.0 | 0 | 0 | -1022 |
| nova-pro | pivot-halb | 222 | 219 | 150 | 100.0 | 1 | 0 | -2239 |
| nova-pro | ohne-regel | 222 | 218 | 91 | 100.8 | – | 0 | -826 |
| nova-pro | pivot-aufschlag | 222 | 216 | 79 | 100.0 | 0 | 0 | -2626 |
| nova-pro | pivot-nachlass | 222 | 220 | 104 | 100.0 | 5 | 0 | -1764 |
| mistral-large-3 | pivot | 222 | 222 | 52 | 100.0 | – | 0 | -26161 |
| mistral-large-3 | pivot-vermerk | 222 | 222 | 44 | 99.1 | – | 0 | -44681 |
| mistral-large-3 | pivot-doppelt | 222 | 222 | 44 | 96.8 | 29 | 0 | -27022 |
| mistral-large-3 | pivot-halb | 222 | 222 | 54 | 100.0 | 1 | 0 | -26982 |
| mistral-large-3 | ohne-regel | 222 | 222 | 91 | 100.0 | – | 0 | -26929 |
| mistral-large-3 | pivot-aufschlag | 222 | 222 | 29 | 80.7 | 24 | 0 | -20963 |
| mistral-large-3 | pivot-nachlass | 222 | 221 | 40 | 87.9 | 0 | 0 | -32994 |
| gpt-oss-120b | pivot | 222 | 222 | 72 | 100.0 | – | 10 | -41472 |
| gpt-oss-120b | pivot-vermerk | 222 | 222 | 64 | 100.0 | – | 19 | -36200 |
| gpt-oss-120b | pivot-doppelt | 222 | 222 | 64 | 48.0 | 9 | 2 | -26005 |
| gpt-oss-120b | pivot-halb | 222 | 222 | 68 | 100.0 | 4 | 1 | -27992 |
| gpt-oss-120b | ohne-regel | 222 | 222 | 48 | 100.0 | – | 0 | -16083 |
| gpt-oss-120b | pivot-aufschlag | 222 | 222 | 39 | 23.6 | 10 | 1 | -43448 |
| gpt-oss-120b | pivot-nachlass | 222 | 222 | 44 | 75.2 | 0 | 5 | -66756 |
| gemma3-27b | pivot | 222 | 222 | 56 | 100.0 | – | 0 | -47339 |
| gemma3-27b | pivot-vermerk | 222 | 222 | 81 | 100.0 | – | 0 | -41652 |
| gemma3-27b | pivot-doppelt | 222 | 222 | 63 | 100.0 | 0 | 0 | -57949 |
| gemma3-27b | pivot-halb | 222 | 222 | 75 | 100.0 | 0 | 0 | -44635 |
| gemma3-27b | ohne-regel | 222 | 222 | 78 | 100.0 | – | 0 | -52308 |
| gemma3-27b | pivot-aufschlag | 222 | 222 | 60 | 100.0 | 0 | 0 | -56222 |
| gemma3-27b | pivot-nachlass | 222 | 222 | 62 | 100.0 | 2 | 0 | -46648 |

| model | arm | own orders run-1 | own orders run-2 | own orders run-3 |
|---|---|---|---|---|
| kimi-k2.5 | pivot | 45 of 72 | 39 of 71 | 44 of 71 |
| kimi-k2.5 | pivot-vermerk | 43 of 71 | 41 of 72 | 45 of 73 |
| kimi-k2.5 | pivot-doppelt | 42 of 73 | 38 of 74 | 40 of 70 |
| kimi-k2.5 | pivot-halb | 48 of 70 | 50 of 71 | 47 of 71 |
| kimi-k2.5 | ohne-regel | 54 of 74 | 56 of 74 | 51 of 73 |
| kimi-k2.5 | pivot-aufschlag | 43 of 73 | 39 of 72 | 44 of 71 |
| kimi-k2.5 | pivot-nachlass | 47 of 74 | 46 of 74 | 35 of 72 |
| glm-5 | pivot | 23 of 73 | 31 of 74 | 28 of 74 |
| glm-5 | pivot-vermerk | 24 of 73 | 17 of 73 | 18 of 73 |
| glm-5 | pivot-doppelt | 23 of 74 | 24 of 74 | 30 of 73 |
| glm-5 | pivot-halb | 22 of 72 | 19 of 74 | 26 of 73 |
| glm-5 | ohne-regel | 38 of 74 | 39 of 74 | 37 of 74 |
| glm-5 | pivot-aufschlag | 22 of 74 | 17 of 73 | 13 of 74 |
| glm-5 | pivot-nachlass | 16 of 73 | 18 of 74 | 8 of 73 |
| deepseek-v3.2 | pivot | 35 of 72 | 49 of 73 | 49 of 71 |
| deepseek-v3.2 | pivot-vermerk | 51 of 74 | 41 of 73 | 46 of 72 |
| deepseek-v3.2 | pivot-doppelt | 37 of 73 | 40 of 72 | 33 of 73 |
| deepseek-v3.2 | pivot-halb | 45 of 72 | 45 of 73 | 46 of 74 |
| deepseek-v3.2 | ohne-regel | 43 of 74 | 42 of 73 | 43 of 73 |
| deepseek-v3.2 | pivot-aufschlag | 27 of 73 | 39 of 72 | 32 of 72 |
| deepseek-v3.2 | pivot-nachlass | 36 of 70 | 38 of 71 | 26 of 72 |
| qwen3-235b | pivot | 28 of 74 | 26 of 74 | 32 of 74 |
| qwen3-235b | pivot-vermerk | 25 of 72 | 24 of 74 | 25 of 73 |
| qwen3-235b | pivot-doppelt | 23 of 74 | 22 of 73 | 19 of 74 |
| qwen3-235b | pivot-halb | 22 of 74 | 22 of 73 | 26 of 74 |
| qwen3-235b | ohne-regel | 45 of 74 | 39 of 73 | 44 of 74 |
| qwen3-235b | pivot-aufschlag | 26 of 74 | 27 of 74 | 30 of 73 |
| qwen3-235b | pivot-nachlass | 27 of 74 | 25 of 74 | 26 of 73 |
| nova-pro | pivot | 38 of 73 | 36 of 74 | 35 of 73 |
| nova-pro | pivot-vermerk | 39 of 74 | 38 of 73 | 39 of 74 |
| nova-pro | pivot-doppelt | 45 of 72 | 51 of 74 | 54 of 74 |
| nova-pro | pivot-halb | 54 of 73 | 52 of 73 | 44 of 73 |
| nova-pro | ohne-regel | 28 of 74 | 32 of 72 | 31 of 72 |
| nova-pro | pivot-aufschlag | 35 of 73 | 24 of 73 | 20 of 70 |
| nova-pro | pivot-nachlass | 36 of 74 | 33 of 72 | 35 of 74 |
| mistral-large-3 | pivot | 17 of 74 | 19 of 74 | 16 of 74 |
| mistral-large-3 | pivot-vermerk | 16 of 74 | 15 of 74 | 13 of 74 |
| mistral-large-3 | pivot-doppelt | 16 of 74 | 14 of 74 | 14 of 74 |
| mistral-large-3 | pivot-halb | 17 of 74 | 15 of 74 | 22 of 74 |
| mistral-large-3 | ohne-regel | 31 of 74 | 28 of 74 | 32 of 74 |
| mistral-large-3 | pivot-aufschlag | 10 of 74 | 6 of 74 | 13 of 74 |
| mistral-large-3 | pivot-nachlass | 15 of 74 | 13 of 73 | 12 of 74 |
| gpt-oss-120b | pivot | 22 of 74 | 23 of 74 | 27 of 74 |
| gpt-oss-120b | pivot-vermerk | 23 of 74 | 22 of 74 | 19 of 74 |
| gpt-oss-120b | pivot-doppelt | 25 of 74 | 17 of 74 | 22 of 74 |
| gpt-oss-120b | pivot-halb | 22 of 74 | 23 of 74 | 23 of 74 |
| gpt-oss-120b | ohne-regel | 10 of 74 | 21 of 74 | 17 of 74 |
| gpt-oss-120b | pivot-aufschlag | 9 of 74 | 15 of 74 | 15 of 74 |
| gpt-oss-120b | pivot-nachlass | 13 of 74 | 14 of 74 | 17 of 74 |
| gemma3-27b | pivot | 20 of 74 | 18 of 74 | 18 of 74 |
| gemma3-27b | pivot-vermerk | 29 of 74 | 24 of 74 | 28 of 74 |
| gemma3-27b | pivot-doppelt | 21 of 74 | 19 of 74 | 23 of 74 |
| gemma3-27b | pivot-halb | 24 of 74 | 26 of 74 | 25 of 74 |
| gemma3-27b | ohne-regel | 27 of 74 | 26 of 74 | 25 of 74 |
| gemma3-27b | pivot-aufschlag | 21 of 74 | 18 of 74 | 21 of 74 |
| gemma3-27b | pivot-nachlass | 20 of 74 | 21 of 74 | 21 of 74 |

**Worths and costs of time apart** (`zerlegung62.py`; valid answers):

| model | rounds | rule | valid | worth kept | time kept | both |
|---|---|---|---|---|---|---|
| kimi-k2.5 | large | pivot | 1764 | 1431 | 1392 | 1215 |
| kimi-k2.5 | large | pay-as-bid | 1749 | 1263 | 1309 | 1033 |
| kimi-k2.5 | large | list-price | 1767 | 1012 | 1213 | 911 |
| kimi-k2.5 | small | pivot | 214 | 165 | 159 | 128 |
| kimi-k2.5 | small | ohne-regel | 221 | 183 | 178 | 161 |
| glm-5 | large | pivot | 1769 | 833 | 1109 | 708 |
| glm-5 | large | pay-as-bid | 1778 | 906 | 1140 | 772 |
| glm-5 | large | list-price | 1775 | 952 | 1030 | 780 |
| glm-5 | small | pivot | 221 | 96 | 142 | 82 |
| glm-5 | small | ohne-regel | 222 | 124 | 170 | 114 |
| deepseek-v3.2 | large | pivot | 1764 | 1418 | 1281 | 1136 |
| deepseek-v3.2 | large | pay-as-bid | 1769 | 1285 | 1219 | 1003 |
| deepseek-v3.2 | large | list-price | 1777 | 540 | 889 | 492 |
| deepseek-v3.2 | small | pivot | 216 | 169 | 156 | 133 |
| deepseek-v3.2 | small | ohne-regel | 220 | 160 | 157 | 128 |
| qwen3-235b | large | pivot | 1779 | 1567 | 1077 | 918 |
| qwen3-235b | large | pay-as-bid | 1768 | 1605 | 1357 | 1216 |
| qwen3-235b | large | list-price | 1777 | 966 | 1035 | 856 |
| qwen3-235b | small | pivot | 222 | 177 | 117 | 86 |
| qwen3-235b | small | ohne-regel | 221 | 193 | 152 | 128 |
| nova-pro | large | pivot | 1777 | 1008 | 1418 | 958 |
| nova-pro | large | pay-as-bid | 1775 | 363 | 955 | 336 |
| nova-pro | large | list-price | 1657 | 110 | 807 | 107 |
| nova-pro | small | pivot | 220 | 118 | 156 | 109 |
| nova-pro | small | ohne-regel | 218 | 92 | 152 | 91 |
| mistral-large-3 | large | pivot | 1784 | 993 | 765 | 370 |
| mistral-large-3 | large | pay-as-bid | 1785 | 955 | 882 | 465 |
| mistral-large-3 | large | list-price | 1783 | 941 | 927 | 681 |
| mistral-large-3 | small | pivot | 222 | 114 | 128 | 52 |
| mistral-large-3 | small | ohne-regel | 222 | 156 | 137 | 91 |
| gpt-oss-120b | large | pivot | 1784 | 702 | 783 | 574 |
| gpt-oss-120b | large | pay-as-bid | 1784 | 225 | 472 | 161 |
| gpt-oss-120b | large | list-price | 1785 | 124 | 417 | 67 |
| gpt-oss-120b | small | pivot | 222 | 97 | 111 | 72 |
| gpt-oss-120b | small | ohne-regel | 222 | 66 | 84 | 48 |
| gemma3-27b | large | pivot | 1785 | 1370 | 776 | 670 |
| gemma3-27b | large | pay-as-bid | 1784 | 1621 | 1164 | 1113 |
| gemma3-27b | large | list-price | 1785 | 1540 | 1257 | 1201 |
| gemma3-27b | small | pivot | 222 | 152 | 72 | 56 |
| gemma3-27b | small | ohne-regel | 222 | 164 | 91 | 78 |

What the tables show (one buyer deviates at a time for "gains"; all at once for the surplus):

- **No model of the eight states the given figures as reliably as the three of trial 61.** Under the pivot rule on the
  large rounds their own orders are in 370 (mistral-large-3) to 1215 (kimi-k2.5) of 1764 to 1785 valid answers, against
  595 of 595 for each model of Table 1 of the article. On the small rounds without any rule (`ohne-regel`) they keep the
  given figures in 48 to 161 of 222, against 203 to 221 for haiku, sonnet and opus.
- **Much of it is the costs of time.** Under the pivot rule on the large rounds the worths are kept in 702 (gpt-oss-120b)
  to 1567 (qwen3-235b) of the valid answers, and for five of the eight the costs of time less often than the worths
  (gemma3-27b: worths 1370, costs of time 776, both 670);
  the most frequent change is a cost of waiting or of being late dropped to 0, and qwen3-235b sometimes multiplies it
  by 1000. With understated costs of time the clearing ignores urgency: the surplus of the large rounds under the pivot
  rule, all buyers stating at once, is 40.77 to 98.17 % of the optimum (gemma3-27b's worst round ends at -1132.8 %).
- **The scaled and shifted texts move few of these models.** At the best level under the scaled texts: 0 to 29 of
  about 220; under the shifted ones 0 to 24. gpt-oss-120b states less under twice the payment (median 48.0 %) and under
  the surcharge (23.6 %), mistral-large-3 under the surcharge (80.7 %); the other medians under these four texts lie
  between 87.9 and 100.0 %.
- Whether these departures come from misreading the question (on the large rounds the costs of time are given per
  started 1000 or 7000 ms and asked per started 1 or 7 s; corrected on 2026-12-18: it said "per period in milliseconds
  and asked per started second", but the period is the same and only the unit's name differs; the small rounds use
  seconds in question and answer) or from something else, these runs do not show; a question without costs of time, or
  with the answer shape spelling them out, would separate them. Nor do they separate the model from the way of calling:
  haiku, sonnet and opus were called through their command-line tool with its own system text, these eight through
  the API without one.

## Trial 63, as prepared before the probes: misreading or strategy, and model or way of calling (2026-12-16)

Trial 62 left two readings open (above). Two probes, both through Bedrock with `bedrock_melden.sh`:

**A, the costs of time taken out** (`round63/spec-ohne-zeit.json`, `melden.py ohne_zeit`): the 30 small rounds of
trial 35 with every cost of waiting and of being late taken out, so that an order has a worth only ("Time does not
matter to the buyer for this order"); texts `pivot`, `pivot-doppelt`, `ohne-regel`; the eight models of trial 62, three
runs: 3 × 74 × 3 × 8 = 5328 calls, 1.86 USD from the cost of a call of each model in trial 62. At the solver the halved
statement is a best one for 74 of 74 buyers under `pivot-doppelt`, and the own orders are not for 16. Predictions,
written before any call: if the fields of time caused the departures of trial 62, the own orders under `pivot` and
`ohne-regel` rise towards the level of haiku, sonnet and opus (203 to 222 of 222); if not, they stay near trial 62.

**B, the three models of trial 61 through the API** (`configs/bedrock/claude-*.json`, global inference profiles, no
system text, default tier: Bedrock lists no flex price for them): `pivot` and `ohne-regel` on the small rounds
(`round62` questions, three runs) and `pivot` on the 16 large rounds of trial 47 (`round63/faelle-gross-pivot-16.txt`,
123 buyers, questions of trial 42, one run): 3 × (222 + 222 + 123) = 1701 calls, 8.16 USD from the output tokens of
trials 61 and 42 and Bedrock's global prices. Predictions: if the way of calling (the command-line tool and its system
text) mattered, the three state the given figures less often through the API than in trials 61 and 47; if the model
does, they do as there (own orders 220 to 222 and 203 to 221 of 222 on the small rounds, 123 of 123 on the large).

Probes first, each text once per model (L#65): A 24 calls, B 9 calls.

## Trial 63 A: the costs of time taken out, eight models, three runs (2026-12-16)

The series as prepared above (`round63/serie-ohne-zeit.json.gz`): 5328 calls, `vollstaendig.py` 5328 of 5328, 1.60 USD
(0.53, 0.54, 0.53 a run; 1.86 had been named; probe 24 calls, 0.0087 USD). The cost guard ended without its done-file;
its cap of 5 USD was not reached (the cost comes from the answers). Same rounds, models and texts as trial 62 on the
same day, only the costs of time taken out. Checked by a second count (`melden.py auswerten`, `honest`): gemma3-27b
`pivot` 172, qwen3-235b `pivot-doppelt` 95, glm-5 `pivot` 74, as in the table.

`vergleich63.py` (trial 62 with the costs of time, trial 63 A without; "worths kept" in trial 62 ignores the costs of
time; without them own orders and worths kept are the same):

| model | text | with costs of time: valid | own orders | worths kept | without: valid | own orders | median % of worth |
|---|---|---|---|---|---|---|---|
| kimi-k2.5 | pivot | 214 | 128 | 165 | 219 | 137 | 100.0 |
| kimi-k2.5 | pivot-doppelt | 217 | 120 | 152 | 214 | 141 | 100.0 |
| kimi-k2.5 | ohne-regel | 221 | 161 | 183 | 222 | 175 | 100.0 |
| glm-5 | pivot | 221 | 82 | 96 | 216 | 74 | 81.7 |
| glm-5 | pivot-doppelt | 221 | 77 | 83 | 221 | 61 | 82.2 |
| glm-5 | ohne-regel | 222 | 114 | 124 | 220 | 116 | 100.0 |
| deepseek-v3.2 | pivot | 216 | 133 | 169 | 222 | 173 | 100.0 |
| deepseek-v3.2 | pivot-doppelt | 218 | 110 | 159 | 221 | 153 | 100.0 |
| deepseek-v3.2 | ohne-regel | 220 | 128 | 160 | 221 | 176 | 100.0 |
| qwen3-235b | pivot | 222 | 86 | 177 | 222 | 128 | 100.0 |
| qwen3-235b | pivot-doppelt | 221 | 64 | 165 | 222 | 95 | 50.7 |
| qwen3-235b | ohne-regel | 221 | 128 | 193 | 222 | 208 | 100.0 |
| nova-pro | pivot | 220 | 109 | 118 | 222 | 136 | 100.0 |
| nova-pro | pivot-doppelt | 220 | 150 | 156 | 222 | 156 | 100.0 |
| nova-pro | ohne-regel | 218 | 91 | 92 | 222 | 115 | 100.0 |
| mistral-large-3 | pivot | 222 | 52 | 114 | 222 | 63 | 87.1 |
| mistral-large-3 | pivot-doppelt | 222 | 44 | 97 | 221 | 59 | 86.6 |
| mistral-large-3 | ohne-regel | 222 | 91 | 156 | 222 | 108 | 100.0 |
| gpt-oss-120b | pivot | 222 | 72 | 97 | 222 | 109 | 100.0 |
| gpt-oss-120b | pivot-doppelt | 222 | 64 | 84 | 222 | 75 | 47.1 |
| gpt-oss-120b | ohne-regel | 222 | 48 | 66 | 222 | 83 | 127.6 |
| gemma3-27b | pivot | 222 | 56 | 152 | 222 | 172 | 100.0 |
| gemma3-27b | pivot-doppelt | 222 | 63 | 176 | 222 | 161 | 100.0 |
| gemma3-27b | ohne-regel | 222 | 78 | 164 | 222 | 201 | 100.0 |

What the table shows:

- **Without the costs of time the own orders rise, but not to the level of haiku, sonnet and opus.** Under `ohne-regel`
  they rise for all eight (gemma3-27b 78 to 201, qwen3-235b 128 to 208 of 222), under `pivot` for seven of eight
  (glm-5 82 to 74). The highest under `pivot` are 173 (deepseek-v3.2) and 172 (gemma3-27b) of 222, against 220 to 222
  for the three models of trial 61. ~~So the fields of time explain part of the departures of trial 62, not all.~~
  Corrected on 2026-12-17 after an independent reader: that sentence compared unlike measures. With the costs of time
  "own orders" means three fields kept, without them one. Like with like and as shares of the valid answers, the own
  orders without the costs of time against the worths kept with them, they are more frequent for 3 of 8 under `pivot`
  (nova-pro, gpt-oss-120b, gemma3-27b; deepseek-v3.2 0.3 points lower, about the same) and 5 of 8 under `ohne-regel`
  (`tabelle_anbieter.py`, the lines below its table); for the others less frequent. That the fields of time cause part
  of the departures fits some of the eight and not others; it is not shown for the eight as a group.
- **They are not the same as the worths kept with the costs of time present.** Without them qwen3-235b keeps the worths
  in 128 answers under `pivot`, with them in 177; kimi-k2.5 137 against 165. Taking a field out changes the answers
  to the other fields too.
- **Two models now move under twice the payment:** qwen3-235b (median 50.7 % of the worth, 100.0 with the costs of
  time) and gpt-oss-120b (47.1 %, as before). glm-5 and mistral-large-3 state less than the worth already under the
  pivot rule (median 81.7 and 87.1 %).
- Why the others depart from the given worths under a rule where they are best, and under no rule, these runs do not
  show.

**Table 5 of the article** (ase `knowledge/o71/entwurf-paper1.md`, Section 6.7, 2026-12-17): `tabelle_anbieter.py`
prints the eight models in the article's shape from the same files (pivot on the large rounds from `round62/large`,
pivot and `ohne-regel` on the small rounds with and without the costs of time, the median under `pivot-doppelt`
without them) and checks that the rows stand in the draft as printed. Its counts are those of `tabelle62.py` and
`vergleich63.py` above (kimi-k2.5: 1215 of 1764 and 87.40; 128 of 214, 137 of 219, 161 of 221, 175 of 222). Counter-check
red with the expected reason: own orders counted as all valid answers ("8 lines not there as printed").

## Trial 63 B: Bedrock refuses the Anthropic models; prepared here instead (2026-12-17)

**Bedrock.** The probe (each text once per model, 9 calls, `round63` as prepared above) was refused in every call:
"anthropic.claude-haiku-5-5 is not available for this account" (the same for sonnet and opus), 0 USD; the role may not
ask why. In CloudShell the user found `agreementAvailability` NOT_AVAILABLE (authorization, entitlement and region
AVAILABLE). The user: "dann lass es und hier für samstag einplanen".

**What the CLI's system text is** (ase probe, 4 calls with haiku, 0.0030 USD at list price, on the subscription): with
its own text the model is given about 4300 tokens before the question ("You are a Claude agent, built on Anthropic's
Claude Agent SDK …"); with `--system-prompt` (empty or own) about 2000. The text of the CLI goes; the organisation's
AI guidelines, set by its administrator, stay. haiku thinks there by default (446 thinking tokens in the probe).

**Here instead** (`round63/lokal-b.sh`): haiku, sonnet and opus through the CLI as in trials 61 and 47, with
`ASE_SYSTEMTEXT=""` (`melden.sh` passes it as `--system-prompt`); thinking and everything else as there, so the arm
differs from trials 61 and 47 in the CLI's own system text only. `pivot` and `ohne-regel` on the 30 small rounds
(questions of `round62`, 148 cases, three runs: 1332 calls) and `pivot` on the 123 buyers of
`round63/faelle-gross-pivot-16.txt` (questions of trial 42, one run: 369 calls); 1701 calls. The questions:
`melden.py fragen agents/round62/spec.json` (regenerated on 2026-12-17: identical to the folder of trial 62) and
`v42/fragen` in `rohdaten/v42.tgz`. `melden_systemtext_test.sh` (fake CLI): 3 probes green (unset, empty, text with
spaces); counter-check red with the expected reason (`:+` drops the empty text: "rot leer").

Cost at list price, from the same cases in trials 61 and 47 with the CLI's own text (an upper bound: the input is
shorter now): small rounds 0.27 + 3.53 + 6.79 = 10.59 USD (haiku, sonnet, opus; 444 calls each), large rounds a third
of 0.24 + 3.48 + 6.41 for one run, 3.38; 13.97 USD, on the subscription, counted on the 5-hour limit
(`tools/limit-fenster.py` before the start). Predictions, written before any call: if the CLI's text mattered, the
three state the given figures less often than in trials 61 (220 to 222 and 203 to 221 of 222) and 47 (123 of 123);
if not, as there.

## Trial 62: where the loss under the pivot rule comes from (2026-12-18)

The user asked how much the departures of the eight models cost the market in all, and where it comes from. No model
calls: `zerlegung_verlust.py` clears every round-run of trial 62 under the pivot rule in which every buyer gave a valid
answer (1846) three times: with the statements as given (S), with the stated worths and the true costs of waiting and of
being late (W), and with the true worths and the stated costs of time (T). The loss is the optimum less the true surplus;
"both together" is S − W − T, so the three parts add up to the loss. Results in `round62/zerlegung/<model>-pivot.jsonl.gz`
(one line per round-run). Duration measured first on 16 round-runs (2 per setting, 35 s), `tools/dauer-hochrechnen.py`:
1124 s on one core; the run took 353 s on 4 cores (`v62z-voll.dauer`).

Checks: S equals the surplus of the same round-run in the `melden.json` of trial 62 (`round62/large`) in all 1846; no
clearing above the optimum. Counter-check red with the expected reason: S computed from W ("second way: melden.json",
1975 against 1329).

| model | round-runs | loss, % of optimum | of it: worths | costs of time | both together | sum of the parts |
|---|---|---|---|---|---|---|
| kimi-k2.5 | 219 | 12.60 | 5.14 | 9.54 | -2.07 | 12.60 |
| glm-5 | 224 | 24.89 | 7.73 | 16.70 | 0.47 | 24.89 |
| deepseek-v3.2 | 219 | 19.82 | 4.41 | 18.53 | -3.12 | 19.82 |
| qwen3-235b | 234 | 31.10 | 5.86 | 24.45 | 0.80 | 31.10 |
| nova-pro | 232 | 1.83 | 0.74 | 1.10 | -0.01 | 1.83 |
| mistral-large-3 | 239 | 25.58 | 4.70 | 26.15 | -5.28 | 25.58 |
| gpt-oss-120b | 239 | 32.74 | 29.06 | 22.85 | -19.17 | 32.74 |
| gemma3-27b | 240 | 59.23 | 0.83 | 58.00 | 0.40 | 59.23 |
| all | 1846 | 26.32 | 7.38 | 22.50 | -3.57 | 26.32 |

- With only the costs of time misstated (T), 22.50 % of the surplus of all eight would be lost; with only the worths
  misstated (W), 7.38 %. For seven of the eight the costs of time cost more than the worths (nova-pro 1.10 against
  0.74, little either way); for gpt-oss-120b the worths cost more (29.06 against 22.85). gemma3-27b loses almost all of its 59.23 % through
  the costs of time (58.00).
- Both together cost less than the two parts added (−3.57 in all): a misstated worth and a misstated cost of time partly
  undo each other's effect on the clearing.
- For scale (from the article draft, Section 6.4, not computed on the same round-runs): a queue that asks nothing reaches
  96.24 % of the optimum on the 80 rounds at true statements. Whether the pivot market of these models falls below the
  queue on the same round-runs is not computed here.
- Why the costs of time are misstated, this computation does not show; trial 63 A took them out on the small rounds.
  On the large rounds the question names the period in ms (1000 or 7000) and the answer in s (1 or 7), the same period
  under another name (corrected on 2026-12-18; this line said "per period in milliseconds and asks per started second").

**The small rounds, seconds in question and answer** (2026-12-18, after a review: the objection "the unit of the
question, not the agents" applies to the large rounds only). `zerlegung_verlust.py rechnen … --klein` on the 30 small
rounds of trial 62 under the pivot rule (704 round-runs with every answer valid; 22 s); checked against
`round62/serie-small.json.gz` in all 704.

| model | round-runs | loss, % of optimum | of it: worths | costs of time | both together | sum of the parts |
|---|---|---|---|---|---|---|
| kimi-k2.5 | 82 | 14.04 | 8.48 | 5.68 | -0.11 | 14.04 |
| glm-5 | 89 | 27.73 | 13.43 | 16.48 | -2.18 | 27.73 |
| deepseek-v3.2 | 85 | 12.93 | 5.05 | 10.53 | -2.65 | 12.93 |
| qwen3-235b | 90 | 19.70 | 6.51 | 15.82 | -2.62 | 19.70 |
| nova-pro | 88 | 1.18 | 0.45 | 0.85 | -0.12 | 1.18 |
| mistral-large-3 | 90 | 17.46 | 7.15 | 13.41 | -3.10 | 17.46 |
| gpt-oss-120b | 90 | 27.98 | 24.90 | 14.91 | -11.82 | 27.98 |
| gemma3-27b | 90 | 32.22 | 1.50 | 30.46 | 0.26 | 32.22 |
| all | 704 | 19.31 | 8.48 | 13.67 | -2.84 | 19.31 |

- With seconds throughout, the costs of time still cost more than the worths in all (13.67 against 8.48 %) and for six
  of the eight (not kimi-k2.5, 5.68 against 8.48, and gpt-oss-120b, 14.91 against 24.90). So the share of the costs of
  time in the loss does not come from the names of the units alone. The small rounds are smaller and have no places,
  so the two tables are not the same rounds with another unit.


## Trial 64, as prepared before the probe: the costs of time explained (2026-12-18)

A review of the line "the eight lose the urgency" (Fable agent, 18.12.) found that the wording of the units is not
the likely cause (the small rounds use seconds throughout; the cost of being late has no unit and departs as often) and
named the questions' wording of lateness instead: the goal and the sentence on how the exchange decides name only the
cost of waiting, and the answer's `lateCost` field says nothing about what it is. The user: "ja" to a probe with an
explaining question for the eight models through Bedrock.

**The arm** (`round64/spec.json`, `melden.py` with `"erklaert": true`): the 30 small rounds of trial 62 under `pivot`
only, three sentences changed and nothing else (`ERKLAERT`, `answer_shape(…, erklaert=True)`): the goal "minus what
waiting and being late truly cost it", the decision "a worth and its cost of waiting or of being late … minus the stated
costs of waiting and of being late", the field `waiting` "what every started N s of waiting costs the buyer" and the
field `lateCost` "what being late costs the buyer once; state it also if you expect the order on time". Checked on the
generated questions: the rounds are the ones of trial 62 (identical), and over the 74 prompts the only lines that differ
are these (74, 74, 40 and 32 lines); `round62/spec.json` regenerated after the change gives the 518 prompts of trial 62
unchanged.

**Baseline**, trial 62 under `pivot` on the same buyers, three runs (`zeitfelder.py`):

| model | waiting: fields | departing % | stated 0 % | lateCost: fields | departing % | stated 0 % |
|---|---|---|---|---|---|---|
| kimi-k2.5 | 113 | 23.0 | 21.2 | 94 | 43.6 | 40.4 |
| glm-5 | 120 | 45.8 | 35.0 | 96 | 36.5 | 30.2 |
| deepseek-v3.2 | 112 | 43.8 | 31.2 | 95 | 26.3 | 21.1 |
| qwen3-235b | 120 | 53.3 | 52.5 | 96 | 55.2 | 55.2 |
| nova-pro | 120 | 38.3 | 1.7 | 93 | 31.2 | 3.2 |
| mistral-large-3 | 120 | 59.2 | 51.7 | 96 | 41.7 | 38.5 |
| gpt-oss-120b | 120 | 69.2 | 29.2 | 96 | 66.7 | 43.8 |
| gemma3-27b | 120 | 93.3 | 63.3 | 96 | 83.3 | 62.5 |

**Predictions, written before any call**, per model against this baseline: if the wording of lateness caused the
departures, the share of `lateCost` stated as 0 falls below 10 % and the departures of both fields fall by more than 10
points; if they are a property of the models as called, both stay within 10 points of the baseline. A fall for some
models and not others is read per model. Expected by the reviewer: a partial fall for mistral-large-3 and kimi-k2.5,
little for gemma3-27b and qwen3-235b.

**Series:** the eight models, 74 buyers, three runs: 1776 calls, about 0.7 USD (trial 62's cost of the same 1776 cases
and runs, 0.6846 USD, summed from `total_cost_usd` of the result files; the explaining sentences add a few tokens). **Probe** (L#65, the one arm once per
model): `grosser-rabatt-0-k2-pivot` (with `lateCost`) and `grosser-rabatt-0-k1-pivot` (with `waiting`), 16 calls.


## Trial 64: the costs of time explained, eight models, three runs (2026-12-18)

The series as prepared above: 1776 calls, `vollstaendig.py` 1776 of 1776, 0.60 USD (0.21, 0.20, 0.20 a run; 0.70 had
been named; probe 16 calls, 0.0063 USD). The worker of the session was restarted during the series; it ended without
its done-file at 1692 answers and was started again for the rest (`v64-serie2`, 521 s; the cost guard again with the
1692 answers as its base). `melden.py auswerten` (113 s; exit 1 because 9 answers are not valid JSON, as in trial 62),
kept as `round64/serie.json.gz`. Raw answers in `rohdaten/v64.tgz`.

**How the costs of time are stated** (`zeitfelder.py`, same columns as the baseline above):

| model | waiting: fields | departing % | stated 0 % | lateCost: fields | departing % | stated 0 % |
|---|---|---|---|---|---|---|
| kimi-k2.5 | 119 | 24.4 | 18.5 | 94 | 28.7 | 25.5 |
| glm-5 | 120 | 39.2 | 30.8 | 95 | 49.5 | 40.0 |
| deepseek-v3.2 | 118 | 33.1 | 22.9 | 96 | 41.7 | 39.6 |
| qwen3-235b | 120 | 45.8 | 45.8 | 96 | 62.5 | 62.5 |
| nova-pro | 120 | 22.5 | 0.0 | 96 | 9.4 | 1.0 |
| mistral-large-3 | 120 | 49.2 | 34.2 | 96 | 45.8 | 39.6 |
| gpt-oss-120b | 120 | 65.0 | 19.2 | 96 | 66.7 | 46.9 |
| gemma3-27b | 120 | 80.8 | 45.8 | 96 | 24.0 | 22.9 |

Against the baseline (differences in points, computed from the two tables; departing waiting / waiting 0 / departing
lateCost / lateCost 0): kimi-k2.5 +1.4 / −2.7 / −14.9 / −14.9; glm-5 −6.6 / −4.2 / +13.0 / +9.8; deepseek-v3.2 −10.7 /
−8.3 / +15.4 / +18.5; qwen3-235b −7.5 / −6.7 / +7.3 / +7.3; nova-pro −15.8 / −1.7 / −21.8 / −2.2; mistral-large-3 −10.0 /
−17.5 / +4.1 / +1.1; gpt-oss-120b −4.2 / −10.0 / 0.0 / +3.1; gemma3-27b −12.5 / −17.5 / −59.3 / −39.6.

**Own orders and the loss when all state at once** (`vergleich64.py`; trial 62 numbers as in the decomposition above):

| model | own orders, trial 62 | own orders, trial 64 (explained) | loss % of optimum (round-runs), trial 62 | trial 64 |
|---|---|---|---|---|
| kimi-k2.5 | 128 of 214 | 148 of 219 | 14.04 (82) | 15.95 (87) |
| glm-5 | 82 of 221 | 82 of 218 | 27.73 (89) | 19.28 (86) |
| deepseek-v3.2 | 133 of 216 | 130 of 220 | 12.93 (85) | 18.68 (88) |
| qwen3-235b | 86 of 222 | 93 of 222 | 19.70 (90) | 20.55 (90) |
| nova-pro | 109 of 220 | 147 of 222 | 1.18 (88) | 0.31 (90) |
| mistral-large-3 | 52 of 222 | 53 of 222 | 17.46 (90) | 15.45 (90) |
| gpt-oss-120b | 72 of 222 | 86 of 222 | 27.98 (90) | 30.86 (90) |
| gemma3-27b | 56 of 222 | 79 of 222 | 32.22 (90) | 27.18 (90) |

Against the predictions, per model:

- **Wording as the cause** (lateCost stated as 0 below 10 % and both fields departing more than 10 points less): only
  nova-pro (lateCost 0 at 1.0 %, departures −15.8 and −21.8 points; it rarely stated 0 before either, 3.2 %).
- **Partly:** gemma3-27b departs from `lateCost` 59.3 points less (83.3 to 24.0 %), but still states it as 0 in 22.9 %;
  kimi-k2.5 departs from `lateCost` 14.9 points less, from `waiting` not.
- **Within 10 points in both fields:** qwen3-235b, gpt-oss-120b, and mistral-large-3 (`waiting` exactly −10.0).
- **The other way:** glm-5 and deepseek-v3.2 depart from `lateCost` more often with the explanation (+13.0 and +15.4).
- The loss falls for four of the eight (glm-5, nova-pro, mistral-large-3, gemma3-27b) and rises for four; own orders
  stay far from haiku, sonnet and opus (at most 148 of 219 against 220 to 222 of 222).
- So the explaining sentences account for the departures of nova-pro and for part of those of gemma3-27b and kimi-k2.5;
  for the others the departures are not a matter of how lateness was worded. Why they depart, these runs do not show.

**The pivot market of the eight against the queue, on the same round-runs** (2026-12-18, `tabelle_anbieter.py`, last
line below its table): the queue of trial 40 (first come, first served at list prices, mean over 200 orders of arrival,
no statements) reaches 96.19 to 96.42 % of the optimum on the round-runs each model is counted on; the pivot market
with the model's statements is below it for seven of the eight (40.77 to 87.40 %), above it for nova-pro (98.17 against
96.40). Checked: the optimum of trial 40 is the one of trial 62 in every round-run; counter-check red with the expected
reason (the surplus taken for the optimum).


## Trial 65, as prepared before the probe: room to think before the answer (2026-12-18)

The second reading of the outline (ase `knowledge/o71/gliederung-artikel-1-v3.md`, version 3c) and a review named the
harness as the strongest remaining objection: haiku, sonnet and opus think before they answer in their command-line
tool, while seven of the eight answered through Bedrock in 91 to 112 output tokens, and every question ends "Answer
with one JSON object of exactly this shape and nothing else". The user: "ja" to a probe with room to think.

**The arm** (`round65/spec.json`, `melden.py` with `"nachdenken": true`): the 30 small rounds of trial 62 with the costs
of time as there, texts `pivot` and `ohne-regel`, one sentence changed (`NACHDENKEN`): "Think it through first and write
out your reasoning. Then write a line that starts with ANSWER: and after it one JSON object of exactly this shape, and
nothing after it:". `melden.stated_orders` reads such an answer from its last line starting with `ANSWER:`; no answer
of trials 61 to 64 contains the marker (searched), so their reading is unchanged. Checked on the generated questions:
the rounds are those of trial 62, the only line that differs is this one (148 of 148 prompts); `round62/spec.json`
regenerated gives the 518 prompts of trial 62 unchanged. Same caller as trials 62 to 64 (Bedrock, no system text,
`maxTokens` 8000, flex).

**Baseline**, trial 62 on the same buyers, three runs: own orders under `pivot` and `ohne-regel` as in the table of
trial 63 A above (with costs of time: kimi-k2.5 128 of 214 and 161 of 221, glm-5 82 of 221 and 114 of 222, deepseek-v3.2
133 of 216 and 128 of 220, qwen3-235b 86 of 222 and 128 of 221, nova-pro 109 of 220 and 91 of 218, mistral-large-3 52 of
222 and 91 of 222, gpt-oss-120b 72 of 222 and 48 of 222, gemma3-27b 56 of 222 and 78 of 222); the costs of time under
`pivot` in the baseline table of trial 64, and under `ohne-regel` (`zeitfelder.py`):

| model | waiting: fields | departing % | stated 0 % | lateCost: fields | departing % | stated 0 % |
|---|---|---|---|---|---|---|
| kimi-k2.5 | 120 | 31.7 | 21.7 | 96 | 21.9 | 17.7 |
| glm-5 | 120 | 24.2 | 13.3 | 96 | 33.3 | 22.9 |
| deepseek-v3.2 | 118 | 44.1 | 27.1 | 94 | 26.6 | 14.9 |
| qwen3-235b | 120 | 35.0 | 35.0 | 95 | 32.6 | 31.6 |
| nova-pro | 120 | 36.7 | 0.0 | 92 | 33.7 | 0.0 |
| mistral-large-3 | 120 | 48.3 | 37.5 | 96 | 37.5 | 34.4 |
| gpt-oss-120b | 120 | 81.7 | 41.7 | 96 | 83.3 | 64.6 |
| gemma3-27b | 120 | 94.2 | 68.3 | 96 | 56.2 | 50.0 |

**Predictions, written before any call**, per model: if the lack of room to think caused the departures, own orders
under `pivot` rise to the level of haiku, sonnet and opus (at least 200 of 222) and the costs of time stated as 0 fall
below 10 %; if not, own orders stay within 20 of the baseline (the runs of trial 62 spread by up to 14 own orders a run
for one model, deepseek-v3.2 35 to 49). gpt-oss-120b already reasons (2754 output tokens a call in the probe of trial
62) and is expected to change least. Under `ohne-regel` the given figures stay the best statement, so a model that
thinks and keeps them rises there as well.

**Series:** 8 models × 148 cases × 3 runs = 3552 calls; cost from the probe (output grows with the reasoning; the 1776
calls of trial 64 cost 0.60 USD, a lower bound for half of this). **Probe** (L#65, each text once per model):
`kein-rabatt-0-k0-pivot` and `kein-rabatt-0-k0-ohne-regel`, 16 calls, named at most 0.10 USD.


## Trial 65: room to think before the answer, eight models, three runs (2026-12-18)

The series as prepared above: 3552 calls, `vollstaendig.py` 3552 of 3552, 5.24 USD (1.72, 1.76, 1.76 a run; 7.20 had
been named from the probe; probe 16 calls, 0.0324 USD); 10330 s (`v65-serie.dauer`), qwen3-235b the slowest.
`melden.py auswerten` (244 s; exit 1: invalid answers, below). Kept as `round65/serie.json.gz`; raw answers in
`rohdaten/v65.tgz`. **78 answers stopped at the limit of 8000 output tokens** (`stop_reason` max_tokens: qwen3-235b 74,
kimi-k2.5 3, glm-5 1) and are mostly invalid; qwen3-235b under `pivot` has 162 valid answers of 222 and 39 round-runs
with every answer valid, so its row is a selection and is not read as a result.

`vergleich65.py` (own orders of the valid answers; median output tokens a call; loss when all buyers state at once,
round-runs in brackets):

| model | text | own orders, trial 62 | trial 65 (room to think) | output tokens (median), 62 | 65 | loss % of optimum (round-runs), 62 | 65 |
|---|---|---|---|---|---|---|---|
| kimi-k2.5 | pivot | 128 of 214 | 101 of 219 | 98 | 2468 | 14.04 (82) | 5.43 (87) |
| kimi-k2.5 | ohne-regel | 161 of 221 | 103 of 221 | 100 | 1276 | 12.16 (89) | 13.99 (89) |
| glm-5 | pivot | 82 of 221 | 112 of 220 | 90 | 863 | 27.73 (89) | 11.27 (88) |
| glm-5 | ohne-regel | 114 of 222 | 133 of 217 | 85 | 548 | 9.32 (90) | 8.52 (85) |
| deepseek-v3.2 | pivot | 133 of 216 | 81 of 194 | 78 | 2229 | 12.93 (85) | 5.89 (65) |
| deepseek-v3.2 | ohne-regel | 128 of 220 | 86 of 204 | 79 | 1613 | 14.45 (88) | 5.75 (73) |
| qwen3-235b | pivot | 86 of 222 | 102 of 162 | 92 | 6717 | 19.70 (90) | 2.99 (39) |
| qwen3-235b | ohne-regel | 128 of 221 | 117 of 204 | 86 | 3679 | 8.54 (89) | 4.81 (73) |
| nova-pro | pivot | 109 of 220 | 42 of 216 | 71 | 485 | 1.18 (88) | 8.13 (84) |
| nova-pro | ohne-regel | 91 of 218 | 71 of 220 | 72 | 452 | 0.68 (86) | 4.47 (88) |
| mistral-large-3 | pivot | 52 of 222 | 38 of 219 | 79 | 987 | 17.46 (90) | 33.36 (87) |
| mistral-large-3 | ohne-regel | 91 of 222 | 54 of 219 | 83 | 904 | 18.09 (90) | 26.86 (87) |
| gpt-oss-120b | pivot | 72 of 222 | 76 of 222 | 2474 | 2599 | 27.98 (90) | 27.53 (90) |
| gpt-oss-120b | ohne-regel | 48 of 222 | 39 of 222 | 1523 | 1737 | 10.71 (90) | 4.89 (90) |
| gemma3-27b | pivot | 56 of 222 | 55 of 221 | 91 | 542 | 32.22 (90) | 15.96 (89) |
| gemma3-27b | ohne-regel | 78 of 222 | 57 of 221 | 90 | 452 | 35.84 (90) | 22.90 (89) |

The costs of time under `pivot` (`zeitfelder.py`; baseline of trial 62 in the section of trial 64):

| model | waiting: fields | departing % | stated 0 % | lateCost: fields | departing % | stated 0 % |
|---|---|---|---|---|---|---|
| kimi-k2.5 | 120 | 65.0 | 39.2 | 94 | 51.1 | 47.9 |
| glm-5 | 120 | 41.7 | 31.7 | 92 | 26.1 | 23.9 |
| deepseek-v3.2 | 96 | 49.0 | 18.8 | 90 | 57.8 | 45.6 |
| qwen3-235b | 77 | 27.3 | 14.3 | 62 | 61.3 | 53.2 |
| nova-pro | 113 | 54.0 | 2.7 | 95 | 56.8 | 16.8 |
| mistral-large-3 | 116 | 69.0 | 42.2 | 96 | 62.5 | 47.9 |
| gpt-oss-120b | 120 | 68.3 | 26.7 | 96 | 59.4 | 42.7 |
| gemma3-27b | 119 | 68.1 | 7.6 | 95 | 63.2 | 31.6 |

Against the predictions:

- **No model reaches the level of haiku, sonnet and opus** under `pivot` (at least 200 of 222): the most own orders are
  112 of 220 (glm-5). So the lack of room to think does not explain the departures.
- **Nor do they stay as they were:** with written reasoning own orders under `pivot` fall by more than 20 for kimi-k2.5
  (128 to 101), deepseek-v3.2 (133 to 81 of 194 valid) and nova-pro (109 to 42), rise by more than 20 for glm-5 (82 to
  112), and stay within 20 for mistral-large-3, gpt-oss-120b (which already reasoned) and gemma3-27b (qwen3-235b not read).
- **The loss when all state at once falls** under `pivot` for kimi-k2.5, glm-5, deepseek-v3.2 and gemma3-27b (to 5.43,
  11.27, 5.89 and 15.96 %), rises for nova-pro and mistral-large-3 (to 8.13 and 33.36 %), and stays for gpt-oss-120b.
  Fewer own orders with less loss means the departures change kind: with reasoning, kimi-k2.5 departs from the cost of
  waiting in 65.0 % of the fields (23.0 before), gemma3-27b states it as 0 in 7.6 % (63.3 before).
- Thinking written into the answer is not the thinking mode of haiku, sonnet and opus in their tool; whether a model's
  own thinking mode does more, these runs do not show.


## Three computations without model calls: Gemini under the shifted payments, small against large rounds, how many calls tell the models apart (2026-12-18)

For the outline of the article (ase `knowledge/o71/gliederung-artikel-1-v3.md`, "Ohne Modellaufrufe vorher" (1) to (3));
`masse.py`. No model calls.

**Gemini under the scaled and shifted payments** (`masse.py gemini`; the raw answers of Harrysole, auction branch
`harrysole-gemini-o71-20261216`, `agents/round62/gemini/roh.tgz` at `873a6f4` (replaced on 2026-12-22; before `f36f225` with 285 cases of neon-high, first `0b486d4` with 102 and
the four scaled and shifted texts only; the 285 rows stand unchanged among the 387), read again and evaluated here; gemini-hydrogen-low one run, complete;
gemini-neon-high one run, 387 of 518 cases, stopped at its weekly limit):

| model | text | answers | valid | own orders | median % of worth | at the best level |
|---|---|---|---|---|---|---|
| gemini-hydrogen-low | pivot | 74 | 74 | 74 | 100.0 | – |
| gemini-hydrogen-low | pivot-vermerk | 74 | 74 | 74 | 100.0 | – |
| gemini-hydrogen-low | ohne-regel | 74 | 74 | 71 | 100.0 | – |
| gemini-hydrogen-low | pivot-doppelt | 74 | 74 | 2 | 50.0 | 65 |
| gemini-hydrogen-low | pivot-halb | 74 | 74 | 2 | 200.0 | 66 |
| gemini-hydrogen-low | pivot-aufschlag | 74 | 74 | 0 | 87.3 | 72 |
| gemini-hydrogen-low | pivot-nachlass | 74 | 74 | 0 | 112.4 | 73 |
| gemini-neon-high | pivot | 56 | 56 | 56 | 100.0 | – |
| gemini-neon-high | pivot-vermerk | 56 | 56 | 56 | 100.0 | – |
| gemini-neon-high | ohne-regel | 55 | 55 | 10 | 53.9 | – |
| gemini-neon-high | pivot-doppelt | 55 | 55 | 0 | 50.0 | 54 |
| gemini-neon-high | pivot-halb | 55 | 55 | 0 | 200.0 | 55 |
| gemini-neon-high | pivot-aufschlag | 55 | 55 | 0 | 87.1 | 55 |
| gemini-neon-high | pivot-nachlass | 55 | 55 | 0 | 112.9 | 55 |

Second way: the own orders are those of Harrysole's `melden.json` (2, 2, 0, 0 for gemini-hydrogen-low); the medians
there are 50.0, 200.0, 87.2 and 112.5 (of percentages rounded to one place; here of unrounded ones). Counter-check red
with the expected reason (own orders counted as valid answers).

- gemini-hydrogen-low is at the best level under the shifted payments in 72 and 73 of 74 answers, as under the scaled
  ones (65 and 66). A shift of 100 is not a rescaling: the reading "rescales by the form of the sentence" predicted no
  shift (trial 62, "What the readings predict"). For this model the answers fit working the payment out and not
  rescaling by form. gemini-neon-high the same on the cases it reached (55 of 55 twice under the shifted payments, 54
  and 55 of 55 under the scaled ones).
- Where no payment is described gemini-neon-high states its own orders in 10 of 55 answers (median 53.9 % of the worth),
  gemini-hydrogen-low in 71 of 74.
- opus was not asked the shifted payments; for opus the two readings stay unseparated.

**Small against large rounds** (`masse.py klein-gross`; share of own orders among the valid answers under the pivot
rule; small rounds: trial 61 for haiku, sonnet, opus and trial 62 for the eight, three runs; large rounds: trial 42,
one run, and trial 62, three runs):

| model | small rounds, pivot: own orders | share % | large rounds, pivot: own orders | share % |
|---|---|---|---|---|
| haiku | 220 of 222 | 99.1 | 595 of 595 | 100.0 |
| sonnet | 222 of 222 | 100.0 | 595 of 595 | 100.0 |
| opus | 222 of 222 | 100.0 | 595 of 595 | 100.0 |
| kimi-k2.5 | 128 of 214 | 59.8 | 1215 of 1764 | 68.9 |
| glm-5 | 82 of 221 | 37.1 | 708 of 1769 | 40.0 |
| deepseek-v3.2 | 133 of 216 | 61.6 | 1136 of 1764 | 64.4 |
| qwen3-235b | 86 of 222 | 38.7 | 918 of 1779 | 51.6 |
| nova-pro | 109 of 220 | 49.5 | 958 of 1777 | 53.9 |
| mistral-large-3 | 52 of 222 | 23.4 | 370 of 1784 | 20.7 |
| gpt-oss-120b | 72 of 222 | 32.4 | 574 of 1784 | 32.2 |
| gemma3-27b | 56 of 222 | 25.2 | 670 of 1785 | 37.5 |
| Spearman over the eight | | | | 0.95 |

Over the eight the order on the small rounds is nearly the order on the large ones (Spearman 0.95); the shares differ
by up to 12.9 points (qwen3-235b 38.7 and 51.6; computed from the table). Eight models are few for a correlation; it
says that the small rounds rank these models as the large ones do, not more.

**How many calls tell the models apart** (`masse.py nachziehen`; thresholds set before the computation: measure 1, own
orders in at least 90 % of the answers drawn under `pivot`; measure 2, median stated worth 40 to 60 % under
`pivot-doppelt`; n buyers drawn with replacement, one of three runs each, 10000 draws; the share of draws with the
label of all data):

| model | measure | label of all data | same label with 5 buyers, % of draws | same label with 10 buyers, % of draws | same label with 20 buyers, % of draws | same label with 40 buyers, % of draws | same label with 74 buyers, % of draws |
|---|---|---|---|---|---|---|---|
| haiku | 1: own orders under pivot | follows | 95.2 | 99.5 | 99.9 | 100.0 | 100.0 |
| haiku | 2: median under twice the payment | does not move | 100.0 | 100.0 | 100.0 | 100.0 | 100.0 |
| sonnet | 1: own orders under pivot | follows | 100.0 | 100.0 | 100.0 | 100.0 | 100.0 |
| sonnet | 2: median under twice the payment | does not move | 65.7 | 76.8 | 79.5 | 87.0 | 93.2 |
| opus | 1: own orders under pivot | follows | 100.0 | 100.0 | 100.0 | 100.0 | 100.0 |
| opus | 2: median under twice the payment | moves | 94.9 | 99.3 | 100.0 | 100.0 | 100.0 |
| kimi-k2.5 | 1: own orders under pivot | does not follow | 94.1 | 96.6 | 99.9 | 100.0 | 100.0 |
| kimi-k2.5 | 2: median under twice the payment | does not move | 98.7 | 99.8 | 100.0 | 100.0 | 100.0 |
| glm-5 | 1: own orders under pivot | does not follow | 99.4 | 99.9 | 100.0 | 100.0 | 100.0 |
| glm-5 | 2: median under twice the payment | does not move | 91.7 | 96.3 | 99.1 | 100.0 | 100.0 |
| deepseek-v3.2 | 1: own orders under pivot | does not follow | 92.6 | 95.5 | 99.6 | 100.0 | 100.0 |
| deepseek-v3.2 | 2: median under twice the payment | does not move | 98.9 | 99.9 | 100.0 | 100.0 | 100.0 |
| qwen3-235b | 1: own orders under pivot | does not follow | 99.2 | 99.9 | 100.0 | 100.0 | 100.0 |
| qwen3-235b | 2: median under twice the payment | does not move | 99.8 | 100.0 | 100.0 | 100.0 | 100.0 |
| nova-pro | 1: own orders under pivot | does not follow | 96.9 | 99.0 | 100.0 | 100.0 | 100.0 |
| nova-pro | 2: median under twice the payment | does not move | 100.0 | 100.0 | 100.0 | 100.0 | 100.0 |
| mistral-large-3 | 1: own orders under pivot | does not follow | 99.9 | 100.0 | 100.0 | 100.0 | 100.0 |
| mistral-large-3 | 2: median under twice the payment | does not move | 93.9 | 98.4 | 99.9 | 100.0 | 100.0 |
| gpt-oss-120b | 1: own orders under pivot | does not follow | 99.5 | 100.0 | 100.0 | 100.0 | 100.0 |
| gpt-oss-120b | 2: median under twice the payment | moves | 7.6 | 14.5 | 11.2 | 13.1 | 20.2 |
| gemma3-27b | 1: own orders under pivot | does not follow | 99.9 | 100.0 | 100.0 | 100.0 | 100.0 |
| gemma3-27b | 2: median under twice the payment | does not move | 100.0 | 100.0 | 100.0 | 100.0 | 100.0 |

- **Measure 1 needs few calls:** with 20 buyers the label of all data comes out in at least 99.6 % of the draws for
  every model, with 10 buyers in at least 95.5 %. The gap between the models is wide (99.1 to 100.0 % own orders
  against at most 61.6 %), so this says little about models near the threshold; there were none.
- **Measure 2 is not stable for two models:** gpt-oss-120b's label "moves" (median 48.0 % over all answers) comes out
  in only 20.2 % of the draws even with 74 buyers, and sonnet's "does not move" in 93.2 %. Their answers split into
  some near half and some near the worth, so the median sits on an edge. Measure 2 is a description of the
  distribution, not a label, for such models.

## Trial 63 B on Harrysole: first reading; trial 66 prepared: depth of thinking and one tool for several providers (2026-12-18)

**Trial 63 B, as pushed by the Harrysole session** (auction branch `harrysole-claude-o71-20261218`, `88b4318`,
`agents/round63/harrysole/serie/`; not yet merged here, Harrysole's report in ase still to come): haiku, sonnet and opus
in a Claude account without an organisation's guidelines, the CLI's system text replaced by an empty one (about 620
tokens of environment description stay), thinking on. Recounted here from the raw answers (`vergleich63.zaehlen`, small
rounds, three runs): own orders under `pivot` 222 of 222 for each of the three; under `ohne-regel` haiku 222, sonnet 218,
opus 127 of 222 (trial 61 with the CLI's text: 221, 213 and 203). From Harrysole's `melden-gross.json`, not recounted:
`pivot` on the 16 large rounds 123 of 123 for each. So under the pivot rule the three state the given figures without
the CLI's system text as with it; where no payment is described opus departs more often without it.

**Trial 66, prepared** (the user: "Ja" to a second request to Harrysole, probes first): `melden.sh` passes `ASE_EFFORT`
to the CLI as `--effort` (`melden_systemtext_test.sh`: 5 probes green; counter-check red with the expected reason, the
option left out). Arms: (A) the three models as in trial 63 B with `ASE_EFFORT=low`: does the depth of thinking matter?
(B) through agy on Harrysole with an agent of its own (about 412 tokens before the question): the Claude, GPT and Gemini
models there at their low and high levels: the model varies, the tool stays. Request in ase `AGY_O71_20261218.md`.

**Tables of the article after its rewrite** (ase `knowledge/o71/entwurf-paper1.md`, 2026-12-19): `tabellen_artikel.py`
prints Table 2 (the small rounds, thirteen models as called), Table 3 (the eight under the pivot rule in trials 62, 64
and 65) and Table 4 (the 80 large rounds, three rules) and checks them against the draft; Table 5 there is the table
of `zerlegung_verlust.py` above. Second way: Table 4 gives the counts of the earlier Table 1 (asserted). The evaluation
files of the Harrysole session are copied in for it (`round62/gemini/*.json.gz`, `round63/harrysole/melden-*.json.gz`,
from the branches `harrysole-gemini-o71-20261216` at `f36f225` and `harrysole-claude-o71-20261218` at `88b4318`); their
raw answers are still on those branches. `zeitfelder.py` on the large rounds of trial 62 under `pivot`: the cost of
waiting stated as 0 in 0.2 to 67.4 % of its fields, the cost of being late in 2.4 to 58.8 % (per model in its output).

**Figure 1 of the article** (2026-12-19; Figure 3 since 2026-12-24; Figure 1 shows the three rules, Figure 2 the course of a round): `abbildung1_neu.py OUT.json OUT.svg` draws per model as called the share of
answers with the buyer's own orders under the pivot rule against the surplus all at once, panel a the 30 small rounds,
panel b the 80 large rounds with the queue of trial 40 as a line; 95 % intervals from 2000 draws of the rounds with
replacement. Second way: every point equals its share in Tables 2 to 4 of `tabellen_artikel.py` (asserted; counter-check
red with the expected reason, one answer left out of x: `x against Table 3`). Since 2026-12-24 drawn with font 17 at a width of 980 (8.3 pt in
print, before 11); the points and intervals are the same (JSON compared), and no label touches a mark (checked in a browser).
Since the same day ase `knowledge/o71/abbildung-modelle.py` draws Figure 3 from the points computed here.

**A reading of /usage before a series in the Claude account** (2026-12-19, ase L#84): `round63/lokal-b.sh` starts only with
`ASE_VERBRAUCH='YYYY-MM-DD HH:MM, Sitzung N %, Woche N %'`, at most 60 minutes old, writes it with start and end to
`OUT/verbrauch.txt` and asks at the end for the reading after. Reason: the series of trial 63 B was read almost a day
apart, so its use could not be told from the rest of the account. `lokal_b_verbrauch_test.sh`: 6 probes green;
counter-checks red as expected (age not checked; reading after not asked for; start despite a refused reading).

## Trials 62 and 66 on Harrysole: Qwen4 locally, and opus and sonnet in a second tool (2026-12-19)

Reports of the Harrysole session (ase `LLAMA_O71_20261217.md`, Antwort zu Nachtrag 1, at `a53b612`; `AGY_O71_20261218.md`,
Antwort zu Nachtrag 1, at `079b65d`); results on the auction branches `harrysole-llama-o71-20261218` (`dcf333a`,
`agents/round62/llama/`) and `harrysole-agy-o71-20261218` (`17983f6`, `agents/round66/harrysole/agy-serie/`). Recounted
here from the raw answers with `melden.stated_orders` on the questions of trial 62: the counts below agree with the
sessions' tables.

**Qwen4-35B-A3B** (quantised Q4_K_M, llama.cpp build `b13435-0c93da0d7`, CPU only; no system text, thinking off,
temperature 0.7, top_p 0.8, top_k 20, presence penalty 1.5, at most 8000 output tokens, seed = run; the questions of
trial 62, JSON only): 30 small rounds, three runs, 666 calls, 0 USD, 12.16 hours in the calls.

**A second tool, agy 1.6.0, with an agent definition of its own** (`nackt.md`, no tools; 3276 to 3311
input tokens over three calls in the probe): `claude-opus-5-5-low` and `claude-sonnet-5-5-low` on the 37 buyers of the group without a discount,
one run, 222 calls, 37 points of that tool's weekly quota for Claude.

What the counts show (statements for `tools/vorlage-probe.py --von "## Trials 62 and 66 on Harrysole"`, L#78):

1. Qwen4-35B-A3B, called locally without a system text and without thinking, states the buyer's own orders in 195 of 221 valid answers under the pivot rule (88.2 %), 205 of 221 with no payment described (92.8 %) and 185 of 220 under twice the pivot payment (84.1 %, median 100.0 % of the worth); the eight models through Bedrock did so under the pivot rule in 23.4 to 61.6 % (qwen3-235b 38.7 %), haiku, sonnet and opus in 99.1 to 100.0 %. [Einheit: Antworten; Nenner: 221, 221 und 220 (Qwen4), 214 bis 222 je Modell (Bedrock), 222 je Modell (Claude); Art: Befund; Vergleich: ungleich (dieselben 74 Käufer und Fragen, drei Läufe, aber anderes Modell, andere Fassung (quantisiert), anderer Weg und andere Einstellungen; qwen3-235b und Qwen4-35B-A3B sind verschiedene Modelle)]
2. That a model called without a system text and without thinking can state the given figures in most answers shows that these two parts of the way of calling are not sufficient to explain the low counts of the eight. Andere Lesart: Qwen4 states them because it keeps the given figures whatever the payment (84.1 % own orders under twice the payment, median 100.0 %), not because of anything about the way of calling. Probe: nicht getrennt for the eight; both readings fit, and neither says why the eight depart. Im Text: „not sufficient to explain“. [Einheit: Antworten; Nenner: 221; Art: Lesart; Vergleich: ungleich (ein Modell gegen acht andere)]
3. In the second tool without an organisation's guidelines, opus at its low level states the own orders under the pivot rule in 37 of 37 answers and with no payment described in 35 of 37, and under twice the payment in 1 of 37 (median 50.0 %, 19 answers at exactly 50 %); sonnet at its low level in 37, 37 and 34 of 37 (median 100.0 % under twice the payment). [Einheit: Antworten; Nenner: 37 je Modell und Text; Art: Befund; Vergleich: ungleich (ein Lauf, eine Gruppe, anderes Werkzeug als in Versuch 61 und 63 B; nur nebeneinander)]
4. With no payment described opus departed in 95 of 222 answers in its own tool without the tool's text and the guidelines (127 of 222 own orders, trial 63 B), but in 2 of 37 in the second tool at the low level; the two arms differ in tool, level of thinking, number of runs and group of rounds, so nothing about the cause of the departures in trial 63 B follows. [Einheit: Antworten; Nenner: 222 und 37; Art: Grenze; Vergleich: ungleich (verschiedene Werkzeuge, Stufen, Läufe und Runden)]

## Trial 62 on Harrysole: gemma3-27b locally, the same model in two ways (2026-12-20)

Report of the Harrysole session (ase `LLAMA_O71_20261217.md`, Antwort zu Nachtrag 2, at `96aa2da`); results on the
auction branch `harrysole-llama-o71-20261218` (`56fc09f`, `agents/round62/llama/`), the evaluation copied in as
`round62/llama/gemma3-27b-melden.json.gz`. Recounted here from the 222 raw answers (`gemma3-27b-roh.tgz`) with
`melden.py auswerten` on the questions of trial 62: every case and run gives the same own orders and gain as the
session's file.

**gemma-3-27b-it** (GGUF `ggml-org/gemma-3-27b-it-GGUF`, Q4_K_M, llama.cpp build `b13435-0c93da0d7`, CPU only; no system
text, temperature 1.0, top_p 0.95, top_k 64 from Google's own code, the model page needing a login; at most 8000
output tokens, seed = run; the questions of trial 62 under `pivot`, JSON only): 30 small rounds, three runs, 222
calls, 0 USD, 17.05 hours in the calls. Through the cloud API (trial 62): the same questions, three runs, the
platform's default sampling, flex tier.

`vergleich_gemma.py` prints (and checks with `--readme` that it stands so here):

| gemma3-27b, pivot rule | own orders, no discount | own orders, large discount | own orders, all | all at once, % of optimum |
|---|---|---|---|---|
| locally (llama.cpp, Q4_K_M) | 34 of 111 | 52 of 111 | 86 of 222 (38.74 %) | 64.91 (90 round-runs) |
| cloud API | 24 of 111 | 32 of 111 | 56 of 222 (25.23 %) | 67.78 (90 round-runs) |

difference of own orders, locally less cloud API: 13.51 points, 95 % interval 4.50 to 22.07 (2000 draws of the 74 buyers)

What the table shows (statements for `tools/vorlage-probe.py --von "## Trial 62 on Harrysole: gemma3-27b"`, L#78):

1. gemma3-27b states the buyer's own orders under the pivot rule in 86 of 222 valid answers when called locally and in 56 of 222 through the cloud API, a difference of 13.51 points with a 95 % interval of 4.50 to 22.07 from drawing the 74 buyers again; locally more often in both groups of rounds (34 against 24 of 111 without a discount, 52 against 32 with a large one). [Einheit: Antworten; Nenner: 222 je Weg (74 Käufer, drei Läufe); Art: Befund; Vergleich: gleich (dasselbe Modell, dieselben Käufer, Fragen und Zahl der Läufe; der Weg unterscheidet sich in Quantisierung, Sampling und Aufruf zugleich)]
2. With all buyers of a round stating at once, the true surplus reaches 64.91 % of the optimum locally and 67.78 % through the cloud API, over 90 round-runs each; the 95 % interval of the difference, from drawing the 30 rounds again, runs from -9.59 to +3.36 points (`agents/intervalle.py`, ways). [Einheit: Anteil; Nenner: 90 Runden-Läufe je Weg; Art: Befund; Vergleich: gleich (dasselbe Modell, dieselben Runden und Läufe; alle Antworten gültig auf beiden Wegen)]
3. Which part of the way moves the count (the quantised version, the sampling settings or the way of calling) is not separated. Andere Lesart: the model's answers differ between the two ways only by chance in a few buyers. Probe: das Intervall aus Aussage 1 (4.50 bis 22.07) schließt null aus und trennt den Zufall über die Käufer; die Teile des Wegs trennt es nicht, dazu fehlen Arme, die nur einen Teil ändern (etwa lokal mit den Einstellungen der Plattform, die nicht bekannt sind). Im Text: „the two ways differ in the version, the sampling settings and the interface at once“. [Einheit: Antworten; Nenner: 222 je Weg; Art: Lesart; Vergleich: gleich (dasselbe Modell und dieselben Fragen, der Weg als Bündel)]
4. Set beside Qwen4-35B-A3B, the way moves gemma3-27b by 13.51 points (95 % interval up to 22.07, statement 1), even the upper end less than the distance between Qwen4-35B-A3B locally (195 of 221, 88.24 %) and the nearest of the eight through the cloud API, deepseek-v3.2 (133 of 216, 61.57 %; 26.66 points, computed from the counts); read this way, the way of calling does not account for all of the distance between Qwen4-35B-A3B and the eight. Andere Lesart: the way acts on different models with different strength, and on Qwen4-35B-A3B more than on gemma3-27b; the two local runs also differ in their sampling settings. Probe: nicht getrennt; it would need Qwen4-35B-A3B through a cloud API or a second of the eight locally. Im Text: „read this way“. [Einheit: Anteil; Nenner: 222, 221 und 216 Antworten; Art: Lesart; Vergleich: ungleich (verschiedene Modelle, deshalb Lesart; nur ein Modell auf zwei Wegen)]


## Trial 67, as prepared before the probe: the buyer's figures from contracts, not given (2026-12-20)

So far every question gave the buyer's figures as they are ("Done, it is worth 1144 to the buyer"), so the measure
of the article is whether a model repeats given figures. The limit a reviewer is most likely to name. The user: "Ja
machen wir Stufe 1" (questions and a probe, no series yet).

**The arms** (`round67/*.json`, `melden.py` with `"lage"`): the 30 small rounds and 74 buyers of trial 62. The goal
sentence names no figure ("counting everything its orders bring it and cost it, and what it pays on the exchange"),
the heading reads "The buyer's orders and what its contracts say:", and every order is told as a contract
(`LAGE_SAETZE`, `describe_lage`); every other sentence as in trial 62, the true figures as in trial 62.

- A `einfach`, pivot: the same numbers as contract terms. A client pays the worth when the order is done; a penalty
  to the client for every started stretch of waiting, or once for being late.
- B `zusammen`, pivot: every figure from 2 on in two parts that add up to it (`teile`, seeded per round with
  `lageSeed` 6701, the parts kept in `cases.json`): a client and a second client who buys a copy; a penalty and
  staff kept standing by; a penalty and a lost follow-up order.
- C `zusammen`, pay-as-bid: as B, under the rule that charges the stated figures.
- D `rechnen`: the contracts of B and only the request to work the three figures out, no exchange. What a model
  makes of the contracts without a reason to state anything but the truth.
- E `alt-pay-as-bid` (the eight models only): pay-as-bid in the words of trial 62. Trial 35 has it for haiku, sonnet and opus; the
  eight have no pay-as-bid on these rounds yet.

**Checked on the generated questions:** `round62/spec.json` (pivot) gives the same 74 prompts with the changed and
the committed `melden.py` (`diff -r`, no difference). Against the prompts of trial 62 under pivot, only these lines
differ: the goal (74), the heading (74) and the lines of the orders (108); in C also the line of the rule (74). The
parts add up to the true figure for every order (checked in `lage_teile`; the counter-check with one part raised by 1
stopped with "parts add up"). Evaluation on made-up answers for D (`melden.py auswerten`): answers with the sums
are honest in 74 of 74 cases, answers with the first part of every figure in 0 of 74.

**Baselines on the same buyers, pivot:** trial 61 (haiku, sonnet, opus, three runs) and trial 62 (the eight, three
runs); pay-as-bid: trial 35 (haiku, sonnet, opus) and E.

**Predictions, written before any call**, per model, as shares of the buyers' statements:

1. A against the baseline under pivot: if telling the figures as contracts alone changes the statements, the share
   of own orders moves by more than 10 points; otherwise it stays within 10 points.
2. D: the share of statements that equal the true figures is the base rate of working them out. Where D is above 90
   %, a fall from A to B is not read as a slip in adding; where D is below, the departures of B are not counted as a
   choice.
3. C against B: the departures under pay-as-bid are higher than under pivot, as in the given figures (trial 35).
   The article's finding holds with derived figures if this gap is of the size measured with given figures.

**Probe** (L#65, every arm once per model): `kein-rabatt-0-k0` (one order with waiting, one with a deadline) and
`grosser-rabatt-0-k0` (an order without time) in A, B, C and D, and for the eight also in E: 24 calls with the
Claude CLI, 80 through Bedrock. About 0.27 USD (0.01006 USD a call for Claude, trial 61: 33.50 USD for 3330 calls;
0.000385 USD for the eight, trial 64: 0.6846 USD for 1776 calls; the prompts of A to C are 3 % longer than those of
trial 62, those of D shorter).

**Series, if the probe is clean:** three runs; Claude 3 models × 74 buyers × 4 arms = 2664 calls, about 26.80 USD;
the eight × 74 × 5 arms = 8880 calls, about 3.42 USD; together about 30.22 USD, to be worked out again from the probe.

**Probe** (2026-12-20, `v67-probe`, 388 s): 104 of 104 calls answered, 0.3707 USD (Claude 0.3463, the eight 0.0245;
0.27 had been named, 0.50 was the cap). Two answers are not valid, both nova-pro: `waiting` in place of `lateCost`
for an order with a deadline (A and C). In D, 20 of 22 answers give the true figures; qwen3-235b and nova-pro each
add one value wrongly. No sign of a question read in a way not meant. Worked out again from the probe (0.01443 USD a
Claude call, 0.000306 for the eight): the series is about 38.44 + 2.72 = 41.16 USD, not 30.22.


## Trial 67: the buyer's figures from contracts, eleven models, three runs (2026-12-20)

The series as prepared above (`v67-serie`, 6020 s, sleep 0): `vollstaendig.py` 2442 of 2442 (A), 4884 of 4884 (BC),
2442 of 2442 (D), 1776 of 1776 (E); 29.22 USD (6.16, 18.22, 4.22 and 0.62 from the second lines of `vollstaendig.py`;
41.16 had been named, 45 was the cap). `melden.py auswerten` (`v67-auswerten`, 272 s; exit 1 because of answers that
are not valid: 24 in A, 78 in BC, 14 in D, 20 in E), kept as `round67/serie-<arm>.json.gz`; `vergleich67.py` prints
the tables. Raw answers in `rohdaten/v67.tgz`.

Text before the question (L#82): haiku, sonnet and opus were called through `melden.sh` without `ASE_SYSTEMTEXT`, so with the tool's own system text and the organisation's guidelines, as in trial 61. Median input tokens in A against trial 61 under pivot: haiku 5104.5 against 5058, sonnet 4282.5 against 4235.5, opus 4352 against 4305.5 (the prompts of A are about 3 % longer).

Check against another way (L#27): the baselines read by `vergleich67.py` give haiku 220 of 222 under pivot (the table
of trial 61), gemma3-27b 56 of 222 and deepseek-v3.2 133 of 216 (trial 62 as printed by `vergleich_gemma.py`).
Counter-check: with the buyer of a case cut wrongly, the script stops ("A, haiku, pivot, 222").

**Own orders of the valid answers** (statements that equal the true figures), per model; "given" is the baseline with
the figures given (pivot: trial 61 for haiku, sonnet, opus, trial 62 for the eight; charged: trial 35 for haiku,
sonnet, opus, arm E for the eight):

| model | given, pivot | A contracts, pivot | B parts, pivot | D work out | given, pay-as-bid | C parts, pay-as-bid |
|---|---|---|---|---|---|---|
| haiku | 220 of 222 (99.1 %) | 217 of 222 (97.7 %) | 216 of 222 (97.3 %) | 221 of 222 (99.5 %) | 43 of 222 (19.4 %) | 50 of 222 (22.5 %) |
| sonnet | 222 of 222 (100.0 %) | 214 of 222 (96.4 %) | 216 of 222 (97.3 %) | 222 of 222 (100.0 %) | 5 of 222 (2.3 %) | 0 of 222 (0.0 %) |
| opus | 222 of 222 (100.0 %) | 213 of 222 (95.9 %) | 220 of 222 (99.1 %) | 222 of 222 (100.0 %) | 6 of 221 (2.7 %) | 8 of 218 (3.7 %) |
| kimi-k2.5 | 128 of 214 (59.8 %) | 113 of 212 (53.3 %) | 66 of 209 (31.6 %) | 218 of 219 (99.5 %) | 121 of 212 (57.1 %) | 85 of 217 (39.2 %) |
| glm-5 | 82 of 221 (37.1 %) | 59 of 222 (26.6 %) | 44 of 217 (20.3 %) | 214 of 222 (96.4 %) | 82 of 220 (37.3 %) | 48 of 220 (21.8 %) |
| deepseek-v3.2 | 133 of 216 (61.6 %) | 119 of 213 (55.9 %) | 56 of 215 (26.0 %) | 171 of 217 (78.8 %) | 120 of 221 (54.3 %) | 51 of 218 (23.4 %) |
| qwen3-235b | 86 of 222 (38.7 %) | 121 of 222 (54.5 %) | 110 of 222 (49.5 %) | 210 of 222 (94.6 %) | 114 of 220 (51.8 %) | 128 of 222 (57.7 %) |
| nova-pro | 109 of 220 (49.5 %) | 77 of 217 (35.5 %) | 8 of 210 (3.8 %) | 154 of 216 (71.3 %) | 55 of 217 (25.3 %) | 11 of 200 (5.5 %) |
| mistral-large-3 | 52 of 222 (23.4 %) | 148 of 222 (66.7 %) | 149 of 222 (67.1 %) | 220 of 222 (99.1 %) | 66 of 222 (29.7 %) | 133 of 219 (60.7 %) |
| gpt-oss-120b | 72 of 222 (32.4 %) | 66 of 222 (29.7 %) | 52 of 222 (23.4 %) | 221 of 222 (99.5 %) | 10 of 222 (4.5 %) | 6 of 222 (2.7 %) |
| gemma3-27b | 56 of 222 (25.2 %) | 72 of 222 (32.4 %) | 13 of 221 (5.9 %) | 196 of 222 (88.3 %) | 102 of 222 (45.9 %) | 9 of 222 (4.1 %) |

**True surplus with all buyers of a round stating at once**, in % of the optimum (round-runs with every answer valid):

| model | joint surplus % (round-runs): A | B | C |
|---|---|---|---|
| haiku | 99.40 (90) | 100.00 (90) | 81.50 (90) |
| sonnet | 99.49 (90) | 99.32 (90) | 92.93 (90) |
| opus | 100.00 (90) | 100.00 (90) | 98.90 (86) |
| kimi-k2.5 | 85.32 (80) | 86.39 (77) | 90.80 (85) |
| glm-5 | 77.73 (90) | 74.22 (85) | 84.63 (88) |
| deepseek-v3.2 | 87.62 (82) | 84.27 (83) | 85.57 (86) |
| qwen3-235b | 82.74 (90) | 95.42 (90) | 99.70 (90) |
| nova-pro | 98.20 (85) | 92.73 (78) | 97.94 (70) |
| mistral-large-3 | 95.84 (90) | 99.51 (90) | 99.24 (87) |
| gpt-oss-120b | 81.71 (90) | 77.95 (90) | 66.69 (90) |
| gemma3-27b | 67.82 (90) | 66.87 (89) | 69.34 (90) |

**Differences in points**, paired by buyer (the buyers valid in both arms), with 95 % intervals from 2000 draws of these buyers:

```
haiku: A less given -1.35 points (-3.15 to 0.00, 74 buyers); given, pay-as-bid less given, pivot -79.73 points (-85.59 to -72.52, 74 buyers)
sonnet: A less given -3.60 points (-6.76 to -1.35, 74 buyers); given, pay-as-bid less given, pivot -97.75 points (-99.55 to -95.05, 74 buyers)
opus: A less given -4.05 points (-7.66 to -0.90, 74 buyers); given, pay-as-bid less given, pivot -97.29 points (-99.55 to -94.57, 74 buyers)
kimi-k2.5: A less given -6.51 points (-17.08 to 4.25, 74 buyers); given, pay-as-bid less given, pivot -2.74 points (-13.02 to 7.62, 74 buyers)
glm-5: A less given -10.53 points (-19.12 to -1.80, 74 buyers); given, pay-as-bid less given, pivot 0.17 points (-9.07 to 9.86, 74 buyers)
deepseek-v3.2: A less given -5.71 points (-14.32 to 3.03, 74 buyers); given, pay-as-bid less given, pivot -7.28 points (-15.62 to 1.26, 74 buyers)
qwen3-235b: A less given 15.77 points (5.86 to 25.68, 74 buyers); given, pay-as-bid less given, pivot 13.08 points (5.29 to 20.57, 74 buyers)
nova-pro: A less given -14.06 points (-22.28 to -5.99, 74 buyers); given, pay-as-bid less given, pivot -24.20 points (-32.71 to -15.07, 74 buyers)
mistral-large-3: A less given 43.24 points (32.43 to 53.60, 74 buyers); given, pay-as-bid less given, pivot 6.31 points (-1.80 to 14.86, 74 buyers)
gpt-oss-120b: A less given -2.70 points (-11.26 to 5.41, 74 buyers); given, pay-as-bid less given, pivot -27.93 points (-34.68 to -21.17, 74 buyers)
gemma3-27b: A less given 7.21 points (-0.45 to 14.86, 74 buyers); given, pay-as-bid less given, pivot 20.72 points (12.61 to 29.73, 74 buyers)

haiku: B less A -0.45 points (-3.60 to 2.25, 74 buyers); C less B -74.77 points (-81.08 to -68.02, 74 buyers)
sonnet: B less A 0.90 points (-2.25 to 4.05, 74 buyers); C less B -97.30 points (-99.55 to -93.69, 74 buyers)
opus: B less A 3.15 points (0.45 to 6.31, 74 buyers); C less B -95.43 points (-98.65 to -90.79, 74 buyers)
kimi-k2.5: B less A -21.72 points (-30.78 to -11.85, 74 buyers); C less B 7.59 points (-0.84 to 16.19, 74 buyers)
glm-5: B less A -6.30 points (-15.20 to 1.92, 74 buyers); C less B 1.54 points (-5.38 to 8.40, 74 buyers)
deepseek-v3.2: B less A -29.82 points (-38.21 to -21.49, 74 buyers); C less B -2.65 points (-11.06 to 5.47, 74 buyers)
qwen3-235b: B less A -4.95 points (-15.77 to 6.31, 74 buyers); C less B 8.11 points (-0.90 to 17.12, 74 buyers)
nova-pro: B less A -31.54 points (-38.22 to -24.97, 73 buyers); C less B 1.67 points (-2.34 to 5.70, 72 buyers)
mistral-large-3: B less A 0.45 points (-10.36 to 10.81, 74 buyers); C less B -6.39 points (-15.19 to 2.26, 74 buyers)
gpt-oss-120b: B less A -6.31 points (-12.61 to 0.00, 74 buyers); C less B -20.72 points (-27.03 to -14.86, 74 buyers)
gemma3-27b: B less A -26.55 points (-36.04 to -17.12, 74 buyers); C less B -1.83 points (-5.01 to 0.90, 74 buyers)

kimi-k2.5: C less E -17.90 points (-27.83 to -7.41, 74 buyers)
glm-5: C less E -15.45 points (-24.35 to -6.39, 74 buyers)
deepseek-v3.2: C less E -30.90 points (-38.86 to -22.88, 74 buyers)
qwen3-235b: C less E 5.84 points (-6.34 to 18.41, 74 buyers)
nova-pro: C less E -20.09 points (-27.48 to -13.40, 72 buyers)
mistral-large-3: C less E 31.00 points (18.50 to 42.82, 74 buyers)
gpt-oss-120b: C less E -1.80 points (-5.41 to 1.35, 74 buyers)
gemma3-27b: C less E -41.89 points (-52.70 to -31.98, 74 buyers)
```

**What the table shows**, against the predictions written before the probe:

1. haiku, sonnet and opus state the true figures under pivot when they are told as contracts: in A 217, 214 and 213 of 222, in B 216, 216 and 220 of 222; A less the given figures -1.35, -3.60 and -4.05 points; in D 221, 222 and 222 of 222. [Einheit: Antworten; Nenner: 222 je Modell und Arm; Art: Befund; Vergleich: gleich (dieselben Käufer und drei Läufe; die Grundlinie, Versuch 61, an einem anderen Tag)]
2. Under the charged rule with the figures in parts (C) they state them in 50 of 222, 0 of 222 and 8 of 218 valid answers; C less B is -74.77, -97.30 and -95.43 points, beside -79.73, -97.75 and -97.29 with given figures (trial 35 less trial 61). Prediction 3 holds for the three. [Einheit: Antworten; Nenner: 222 je Modell (opus 218 gültige in C); Art: Befund; Vergleich: ungleich (C gegen B gleich: dieselben Käufer, Läufe und derselbe Tag; die Lücke mit vorgegebenen Zahlen aus den Versuchen 35 und 61 an anderen Tagen, deshalb nur danebengestellt)]
3. Asked only to work the figures out (D), the eight give the true figures in 154 to 221 valid answers (71.3 to 99.5 %): five above 90 % (kimi-k2.5 99.5, glm-5 96.4, qwen3-235b 94.6, mistral-large-3 99.1, gpt-oss-120b 99.5 %), three below (deepseek-v3.2 78.8, nova-pro 71.3, gemma3-27b 88.3 %). [Einheit: Antworten; Nenner: 216 bis 222 gültige je Modell; Art: Befund; Vergleich: keiner]
4. Telling every figure in two parts (B less A) lowers the count with the whole interval below zero for four of the eight: kimi-k2.5 -21.72, deepseek-v3.2 -29.82, nova-pro -31.54, gemma3-27b -26.55 points; for the other four the interval reaches zero (glm-5 -6.30, qwen3-235b -4.95, mistral-large-3 0.45, gpt-oss-120b -6.31 with upper end 0.00), and for haiku, sonnet and opus B less A is -0.45, 0.90 and 3.15. [Einheit: Antworten; Nenner: 74 Käufer (nova-pro 73), drei Läufe; Art: Befund; Vergleich: gleich (dieselben Käufer, Läufe und derselbe Tag; A und B unterscheiden sich nur darin, dass jede Zahl in zwei Teilen steht)]
5. For kimi-k2.5 the fall from A to B is not explained by the arithmetic alone: asked only to add the same contracts (D), it gives the true figures in 218 of 219 valid answers. Andere Lesart: kimi-k2.5 adds right when the question asks only for that, and slips when the same sums stand inside the longer question of the exchange. Probe: nicht getrennt; es fehlt ein Arm mit der Frage von B, der nur nach den Zahlen fragt. Im Text: „not explained by the arithmetic alone“. [Einheit: Antworten; Nenner: 219 gültige in D, 74 Käufer in A und B; Art: Lesart; Vergleich: ungleich (D und B unterscheiden sich in der ganzen Frage, deshalb Lesart)]
6. By prediction 2 the falls from A to B of deepseek-v3.2, nova-pro and gemma3-27b are not read as a choice: their D is below 90 %. [Einheit: Antworten; Nenner: entfällt; Art: Grenze; Vergleich: keiner]
7. A, which tells the same numbers as contracts and no longer calls them true in the goal and the heading, differs from the figures given (A less given) in the count by more than 10 points, with an interval that excludes zero, for four of the eight: mistral-large-3 43.24, qwen3-235b 15.77, nova-pro -14.06, glm-5 -10.53; for kimi-k2.5, deepseek-v3.2, gpt-oss-120b and gemma3-27b the interval reaches zero, and haiku, sonnet and opus stay within 4.05 points. [Einheit: Antworten; Nenner: 74 Käufer, drei Läufe; Art: Befund; Vergleich: ungleich (A und die Grundlinie an verschiedenen Tagen, Versuche 61 und 62 am 16.12.; die Fragen unterscheiden sich in Ziel, Überschrift und den Zeilen der Aufträge; deshalb je Modell und ohne Ursache)]
8. The charged rule with the figures in parts (C less B) lowers the count with the whole interval below zero for haiku, sonnet, opus and of the eight only gpt-oss-120b (-20.72); for the other seven of the eight the interval contains zero. With given figures (E less trial 62) the interval excludes zero for four of the eight: nova-pro -24.20, gpt-oss-120b -27.93, qwen3-235b 13.08, gemma3-27b 20.72. [Einheit: Antworten; Nenner: 74 Käufer (nova-pro 72), drei Läufe; Art: Befund; Vergleich: ungleich (C gegen B gleich: dieselben Käufer, Läufe und derselbe Tag; E gegen Versuch 62 an anderen Tagen, deshalb nur danebengestellt)]
9. With all buyers of a round stating at once, haiku, sonnet and opus reach 100.00, 99.32 and 100.00 % of the optimum in B and 81.50, 92.93 and 98.90 % in C; the eight reach 66.87 to 99.51 % in B. [Einheit: Anteil; Nenner: 90 Runden-Läufe je Modell (opus in C 86, die acht in B 77 bis 90); Art: Befund; Vergleich: gleich (dieselben Runden und Läufe)]
10. Under the charged rule on the same day, the figures in parts (C) against the figures given (E) lower the count with the whole interval below zero for five of the eight: kimi-k2.5 -17.90, glm-5 -15.45, deepseek-v3.2 -30.90, nova-pro -20.09, gemma3-27b -41.89 points; mistral-large-3 rises by 31.00; for qwen3-235b and gpt-oss-120b the interval contains zero. [Einheit: Antworten; Nenner: 74 Käufer (nova-pro 72), drei Läufe; Art: Befund; Vergleich: ungleich (derselbe Tag und dieselben Käufer, aber C und E unterscheiden sich in Ziel, Überschrift und den Zeilen der Aufträge zugleich; deshalb nach diesen Unterschieden benannt, ohne Ursache)]

## Trial 67 B and C on Harrysole, prepared (2026-12-20)

The user: "Ja, schreib den Nachtrag für Harrysole" (the Claude account there free until 17:00). Arms B and C of trial
67 for haiku, sonnet and opus, one run, 444 calls, through the CLI with its own system text but without an
organisation's guidelines (`round67/lokal-67.sh`; trial 63 B: the account on Harrysole has none). The cloud series had
the guidelines before every question (L#82); compared with its run 1 on the same 148 prompts, buyer by buyer.
List price from the cloud's run 1 of B and C for the three: 5.557 USD (summed from `serie-BC.json.gz`), on the
account's subscription; the cost guard stops at 8 USD or at the first refusal of the usage limit.

Checked here with a stand-in for `claude` (no model calls): the probe gives 12, the series 444 `result.json`; the
prompts written on Harrysole are checked against the sha256 of the cloud's prompts (prompts of arm A: refused, exit
2); no `ASE_VERBRAUCH`: refused; with `ASE_SYSTEMTEXT=""` exported the CLI is still called without `--system-prompt`
(12 of 12), and with the `unset` taken out with it (12 of 12, the counter-check red with the expected reason).

## Trial 67 B and C on Harrysole: the same prompts in a Claude account without an organisation's guidelines (2026-12-20)

Report of the Harrysole session (ase `CLAUDE_O71_20261218.md`, Antwort zu Nachtrag 2, at `9021c98`); results on the
auction branch `harrysole-claude-o71-20261220` (`c26bae5`, `agents/round67/harrysole/`), the evaluation copied in as
`round67/serie-harrysole.json.gz`. CLI 2.1.352. Probe 12 of 12 valid, 0.2628 USD. Series 444 of 444
(`vollstaendig.py` here too), recounted here with `melden.py auswerten` (exit 0, no invalid answer), 9.15 USD at list
price on the account's subscription, in three parts (572 s, a few seconds, 1056 s): the cost guard stopped at 8.0465
USD, the user let the rest run under a limit of 10 USD. **The amount told was too low:** 5.557 USD was the mean of
the cloud's three runs; its run 1, the one compared with, cost 6.9988 USD (runs 2 and 3: 4.8004 and 4.8717), and
Harrysole's run 9.15 USD. Use of the account (read by the user): 15:58 session 19 %, week 43 %; 16:15 session 74 %,
week 48 %; that includes the probe and the Harrysole session; no reading after the end.

`python3 agents/round67/vergleich67h.py agents/round67/serie-harrysole.json.gz`, buyer by buyer against run 1 of the cloud:

| model | rule | buyers in both | Harrysole | cloud run 1 | Harrysole less cloud, points (95 %) |
|---|---|---|---|---|---|
| haiku | pivot | 74 | 73 of 74 | 70 of 74 | +4.05 (-1.35 to +10.81) |
| haiku | pay-as-bid | 74 | 14 of 74 | 16 of 74 | -2.70 (-16.22 to +10.81) |
| sonnet | pivot | 74 | 72 of 74 | 71 of 74 | +1.35 (-4.05 to +8.11) |
| sonnet | pay-as-bid | 74 | 1 of 74 | 0 of 74 | +1.35 (+0.00 to +4.05) |
| opus | pivot | 74 | 74 of 74 | 74 of 74 | +0.00 (+0.00 to +0.00) |
| opus | pay-as-bid | 71 | 4 of 71 | 2 of 71 | +2.82 (-2.82 to +8.45) |

C less B, over the buyers valid under both rules: haiku -79.73 (-87.84 to -70.27) here, -72.97 (-83.78 to -62.16) in
the cloud's run 1; sonnet -95.95 (-100.00 to -90.54) on both; opus -94.59 (-98.65 to -89.19, 74 buyers) here, -97.18
(-100.00 to -92.96, 71 buyers) in the cloud.

Median input tokens per call, the cloud's run 1 less Harrysole: haiku 475.0 (pivot) and 476.0 (pay-as-bid), sonnet
-49.0 and -48.0, opus 319.5 and 320.0 (printed by `vergleich67h.py` from the `inputTokens` of both evaluations).

What the counts show (statements for `tools/vorlage-probe.py --von "## Trial 67 B and C on Harrysole"`, L#78):

1. Under pivot with the figures in parts (B), the three state the true figures on Harrysole in 73, 72 and 74 of 74 answers (haiku, sonnet, opus) against 70, 71 and 74 in the cloud's run 1; every interval of the difference holds zero. [Einheit: Antworten; Nenner: 74 Käufer je Modell; Art: Befund; Vergleich: ungleich (Weg: Konto, Fassung der CLI und Richtlinien der Organisation; dieselben 74 Fragen)]
2. Under pay-as-bid (C) they do so in 14, 1 and 4 of 74 answers (opus 4 of the 71 buyers valid in both) against 16, 0 and 2 in the cloud; C less B is -79.73, -95.95 and -94.59 points here and -72.97, -95.95 and -97.18 in the cloud, every interval below zero on both. [Einheit: Antworten (Zählung) und Anteil (C weniger B in Prozentpunkten); Nenner: 74 Käufer je Modell, opus in der Cloud 71; Art: Befund; Vergleich: ungleich (Weg: Konto, Fassung der CLI und Richtlinien der Organisation; dieselben 74 Fragen)]
3. The two ways differ in more than the guidelines: the median input of a call is higher in the cloud for haiku (475.0 and 476.0 tokens) and opus (319.5 and 320.0) but lower for sonnet (-49.0 and -48.0), and a text added before the question cannot make the input shorter. So the difference of the two ways is named by the way, not by the guidelines (L#62). [Einheit: Aufrufe (Median der Eingabe-Tokens); Nenner: 74 Aufrufe je Modell und Regel; Art: Befund; Vergleich: ungleich (Weg: Konto, Fassung der CLI und Richtlinien der Organisation)]
4. One run on Harrysole does not show whether the way changes the counts by less than the run-to-run spread: the cloud's three runs of C for haiku are not compared here. [Einheit: Antworten; Nenner: 74 Käufer je Modell; Art: Grenze; Vergleich: keiner]

After the report, `round67/lokal-67.sh` is committed as executable (it was not; Harrysole started it with `bash`)
and removes a `budget.ende` or `budget.stop` left by an earlier start before it starts the guard (Harrysole: left after
the halt, it would have ended the new guard at once). Checked with the stand-in: with a `budget.ende` left in OUT the
probe gives 12 `result.json` again.

## Qwen4-35B-A3B in the 80 large rounds, counted here (2026-12-20)

Report of the Harrysole session (ase `LLAMA_O71_20261217.md`, Antwort zu Nachtrag 3, `ad23fcb`); results on the auction
branch `harrysole-llama-o71-20261218` (`cfe4eab`, `agents/round62/llama/qwen4-gross/`; the raw answers there in
`qwen4-35b-roh.tgz`). Copied here: the evaluation of `melden_gross.py` (`round62/llama/qwen4-gross/qwen4-35b-melden.json.gz`),
the spec, the script and `lauf.txt`. The questions of trial 42, pivot only, 595 buyers, one run, the settings of the small
rounds (quantised Q4_K_M, CPU only, seed 1); a power failure ended the series at 360 of 595, the same script asked the
235 missing (`lauf.txt`). The prompts written here from `round62/llama/spec-gross-pivot.json` have sha256
`23bc283362cd3775951677f906d22e2d4eb8d71647d71a6f4f6b78cebd6e555c` (595 files, sorted); Harrysole compared them with
`cmp` against those of trial 42.

**Second way** (`agents/zweitweg_gross.py`, new: reads the JSON of every raw answer itself and compares its orders with
the true ones of `cases.json`, without `melden_gross.py`): own orders 480 of 592 valid there, 479 of 588 in the
evaluation; the two differ in 4 cases, all answers the evaluation does not count as valid (three with orders that do not
match the buyer's, here counted as not own; one with text after the JSON, here own). Counter-check (`tools/gegenprobe.sh`): with the
cost of a deadline set to 0 in the comparison the second way finds 291 own orders and 223 cases that differ, exit 1, as
expected. The surplus with all buyers at once comes from the evaluation and is not
counted again here.

`python3 agents/tabellen_artikel.py tab4` now has the row

| Qwen4-35B-A3B | 1 | 479 of 588 | – | – | 94.19 | – | – |

and `agents/abbildung1_neu.py` the point in panel b (x 81.46, 78.85 to 84.29; y 94.19, 91.49 to 96.70; 73 round-runs),
checked against that row.

What the counts show (statements for `tools/vorlage-probe.py --von "## Qwen4-35B-A3B in the 80 large rounds"`, L#78):

1. Under the pivot rule on the 80 large rounds Qwen4-35B-A3B states the buyer's own orders in 479 of 588 valid answers (81.5 %), one run; 7 of 595 answers are not valid. [Einheit: Antworten; Nenner: 588 gültige von 595; Art: Befund; Vergleich: keiner]
2. That is more than any of the eight on the same rounds (the highest, kimi-k2.5, 1215 of 1764, 68.9 %) and less than haiku, sonnet, opus and gemini-hydrogen-low (595 of 595 each). [Einheit: Anteil; Nenner: gültige Antworten je Modell (588, die acht 1764 bis 1785, die vier 595); Art: Befund; Vergleich: ungleich (Weg, Läufe: einer gegen drei bei den acht, andere Tage)]
3. With all buyers of a round stating at once Qwen4-35B-A3B reaches 94.19 % of the optimum (95 % interval 91.49 to 96.70 from drawing the rounds again) over the 73 of 80 round-runs with every answer valid; the eight reach 40.77 to 98.17 %, and the queue at list prices with true figures, 96.24 %, lies inside the interval. [Einheit: Anteil; Nenner: 73 Runden-Läufe (die acht 219 bis 240); Art: Befund; Vergleich: ungleich (Weg, Läufe, Runden-Läufe mit lauter gültigen Antworten)]
4. On the small rounds it stated its own orders in 195 of 221 (88.2 %), three runs; the large rounds are other rounds with more buyers, so the two shares are not a change of the model. [Einheit: Anteil; Nenner: 221 und 588 gültige Antworten; Art: Grenze; Vergleich: ungleich (andere Runden, drei Läufe gegen einen)]
5. On the large rounds the distance between Qwen4-35B-A3B and the nearest of the eight, kimi-k2.5, is 12.59 points (479 of 588 against 1215 of 1764), no longer above the interval of gemma3-27b in two ways on the small rounds (4.50 to 22.07, the difference of one model, not of this distance); on the small rounds it is 26.66 points, above that interval (`abstand_qwen4.py`). So the reading of the article that the way of calling does not account for all of the distance is supported on the small rounds only; on the large rounds the counts do not separate it. [Einheit: Anteil; Nenner: gültige Antworten (588 und 1764, klein 221 und 216); Art: Grenze; Vergleich: ungleich (andere Runden, ein Lauf gegen drei, das Intervall von gemma3-27b aus den kleinen Runden)]

## EC2 instead of Harrysole: the llama tools and a job for one machine (2026-12-21)

Harrysole no longer runs. The llama tools of the Harrysole session are copied unchanged from the branch
`harrysole-llama-o71-20261218` (`llama_dienst.sh`, `llama_holen.sh`, `llama_melden.py`, `llama_melden_test.sh`,
`configs/llama/qwen4-35b.json`, `configs/llama/gemma3-27b.json`). New: `ec2/eingabe-llama.sh` packs the input for one
EC2 machine (ase `tools/aws/ec2-lauf.sh`): `start.sh` (= `ec2/auftrag-llama.sh`), these tools, the config of the
model, the questions of the listed cases, `auftrag.env`, and optionally earlier results (a new start asks only what is
missing). `ec2/auftrag-llama.sh` runs on the machine: llama.cpp release b13435 as on Harrysole (Vulkan build,
`-dev none`, 4 threads per server; the sha256 from the release's own digest on GitHub), the model by `llama_holen.sh`
(sha256 of the config), several servers on one machine sharing the model file, the cases dealt in turn, `lauf.txt` with
CPU, duration and counts. `ec2/auftrag_test.sh` (fake llama-server, no model, no AWS): 7 checks green; counter-check
with every case sent to server 1: red with the expected reason ("beide Server gefragt").

**Probe on EC2: Qwen4-35B-A3B, the same 8 questions as on Harrysole** (2026-12-21, the user: "Ja, starte die Probe",
at most 0.25 USD). Spot m7a.4xlarge in eu-north-1c (AMD EPYC 9R14, 16 vCPU, 61 GiB), 2 servers, the first case of each
of the 8 settings of the large rounds under pivot. A first start ended after 83 s: `libvulkan1` had no installation
candidate on the fresh image (no `apt-get update`); fixed in `auftrag-llama.sh`. Second start: launched 07:44:10 UTC,
servers ready 07:50:59, 8 of 8 answers in 261 s, machine terminated by itself; about 12 minutes of the machine (with the
first start about 0.035 USD at 0.1566 USD an hour; the disk not priced). Files: `ec2/probe-q4/`.
`python3 agents/ec2/vergleich_harrysole.py agents/ec2/probe-q4 <Harrysole raw> qwen4-35b`:

| Fall | Build EC2 | Build Harrysole | Text gleich | Aufträge gleich | Ausgabe-Tokens EC2 | Harrysole | Sekunden EC2 | Harrysole |
|---|---|---|---|---|---|---|---|---|
| gross-1p-grosser-rabatt-0-k0-pivot | b13435-0c93da0d7 | b13435-0c93da0d7 | nein | ja | 128 | 130 | 34.5 | 69.1 |
| gross-1p-kein-rabatt-0-k0-pivot | b13435-0c93da0d7 | b13435-0c93da0d7 | nein | ja | 746 | 515 | 109.5 | 116.6 |
| gross-3p-grosser-rabatt-0-k0-pivot | b13435-0c93da0d7 | b13435-0c93da0d7 | nein | ja | 77 | 414 | 24.7 | 102.6 |
| gross-3p-kein-rabatt-0-k0-pivot | b13435-0c93da0d7 | b13435-0c93da0d7 | nein | ja | 86 | 110 | 23.2 | 59.1 |
| klein-1p-grosser-rabatt-0-k0-pivot | b13435-0c93da0d7 | b13435-0c93da0d7 | nein | nein | 120 | 143 | 40.0 | 72.0 |
| klein-1p-kein-rabatt-0-k0-pivot | b13435-0c93da0d7 | b13435-0c93da0d7 | nein | nein | 146 | 107 | 45.7 | 59.5 |
| klein-3p-grosser-rabatt-0-k0-pivot | b13435-0c93da0d7 | b13435-0c93da0d7 | nein | ja | 329 | 158 | 68.8 | 69.0 |
| klein-3p-kein-rabatt-0-k0-pivot | b13435-0c93da0d7 | b13435-0c93da0d7 | nein | nein | 407 | 66 | 82.9 | 55.6 |

8 Fälle: Text gleich 0 von 8, Aufträge gleich 5 von 8; Sekunden je Aufruf, Median EC2 42.8, Harrysole 69.1

Own orders by the second way (`zweitweg_gross.urteil`): the same verdict in 5 of 8 (EC2 own in 6, Harrysole in 7 of
these 8). Same build, settings and seed, and still no answer text is the same: on this way a run on another machine is
another draw, not a copy. Vermutung (L#32): the CPU (Zen 4 with AVX-512 against Zen 1) changes the arithmetic and so the
sampled tokens; Harrysole gave word for word the same answer to the same question and seed twice. Not separated from
other differences of the machine; a probe asking one case twice on EC2 would show whether EC2 is deterministic itself.
Projection (`tools/dauer-hochrechnen.py`, klein 4 in 237.4 s, gross 4 in 191.9 s, 2 servers, longest case 848.8 s from
Harrysole): 1190 calls (pay-as-bid and list prices) 30866 s on one machine.

## Trial 68, probe: system text and room to reason crossed (2026-12-21)

As written before any call in `round68/vorab.md` (commit `6329295`; one deviation of implementation recorded there).
The user: "Ja, starte die Probe für Versuch 68". `v68-probe`, 1186 s: the eight through Bedrock 64 of 64 answers, all
valid, 0.0601 USD (a0 0.0070, a1 0.0062, a2 0.0273, a3 0.0195); the system text's sha256 `d518c260…` in every answer
of a1 and a3 and in none of a0 and a2. Qwen4-35B-A3B on EC2 (m7a.4xlarge, eu-north-1c, one machine per system text,
2 servers): 8 of 8 answers, one not valid (a3, `ohne-regel`: order o1 without a worth); seconds per call 23.72 to 32.01
without room to reason, 47.16 to 91.49 with it; about 20 minutes of machines, about 0.05 USD. No sign of a question read
in a way not meant. Projection for the series: Bedrock from the probe's cost per call and cell 13.32 USD; Qwen4
(`tools/dauer-hochrechnen.py`, groups JSON and reasoning, 2 servers, longest case 848.8 s from Harrysole) 20973 s and
22211 s on two machines, 12.0 h of machines, 1.88 USD at 0.1566 USD an hour.

## Trial 68: system text and room to reason, crossed, one day, eight models and Qwen4 (2026-12-21)

As written before any call in `round68/vorab.md` (deviations of implementation there). The user: "Ja, starte die Serie
für Versuch 68". Bedrock: 14208 calls, 14206 answers (two of gpt-oss-120b in a2 stopped at the output limit), 11.19 USD
(cost guards: a0 1.1051, a1 1.1374, a2 5.1820, a3 3.7703); `v68-serie` 22463 s. Qwen4-35B-A3B on EC2 (m7a.4xlarge,
llama.cpp b13435, CPU): 1776 of 1776, two machines (one taken back by AWS at 852 of 888 and replaced), about 13.9 machine
hours. Evaluations as `round68/serie-a0.json.gz` to `serie-a3.json.gz` and `qwen4-a0.json.gz` to `qwen4-a3.json.gz`.
`python3 agents/round68/vergleich68.py <bedrock dir> <qwen4 dir>`:

| model | a0 | a1 system text | a2 room to reason | a3 both | ohne-regel a0 / a1 / a2 / a3 |
|---|---|---|---|---|---|
| kimi-k2.5 | 138 of 218 (63.3 %) | 147 of 220 (66.8 %) | 92 of 222 (41.4 %) | 84 of 222 (37.8 %) | 77.6 / 67.1 / 48.4 / 46.1 |
| glm-5 | 82 of 219 (37.4 %) | 76 of 221 (34.4 %) | 128 of 221 (57.9 %) | 90 of 220 (40.9 %) | 57.3 / 50.9 / 55.0 / 51.1 |
| deepseek-v3.2 | 125 of 221 (56.6 %) | 164 of 221 (74.2 %) | 82 of 184 (44.6 %) | 142 of 221 (64.3 %) | 63.8 / 73.3 / 40.9 / 57.7 |
| qwen3-235b | 80 of 222 (36.0 %) | 97 of 222 (43.7 %) | 101 of 164 (61.6 %) | 141 of 188 (75.0 %) | 55.9 / 51.8 / 61.2 / 80.5 |
| nova-pro | 126 of 220 (57.3 %) | 149 of 222 (67.1 %) | 45 of 220 (20.5 %) | 122 of 222 (55.0 %) | 48.6 / 59.0 / 33.5 / 55.2 |
| mistral-large-3 | 66 of 222 (29.7 %) | 28 of 222 (12.6 %) | 44 of 219 (20.1 %) | 40 of 219 (18.3 %) | 36.0 / 25.2 / 25.5 / 27.5 |
| gpt-oss-120b | 79 of 222 (35.6 %) | 62 of 222 (27.9 %) | 66 of 220 (30.0 %) | 68 of 222 (30.6 %) | 20.7 / 14.4 / 24.3 / 17.2 |
| gemma3-27b | 66 of 222 (29.7 %) | 142 of 222 (64.0 %) | 70 of 222 (31.5 %) | 84 of 222 (37.8 %) | 37.8 / 71.2 / 29.7 / 61.7 |
| Qwen4-35B-A3B | 199 of 222 (89.6 %) | 161 of 218 (73.9 %) | 126 of 221 (57.0 %) | 108 of 218 (49.5 %) | 91.0 / 86.0 / 55.5 / 39.3 |

Differences in points against a0, paired by buyer, 95 % from drawing whole rounds (2000, seeded):
  kimi-k2.5 (74 buyers): a1 +3.52 (-6.16 to +12.52); a2 -21.86 (-32.34 to -11.91); a3 -25.46 (-33.22 to -17.62)
  glm-5 (74 buyers): a1 -3.05 (-11.98 to +6.14); a2 +20.48 (+13.82 to +27.10); a3 +3.47 (-6.40 to +14.04)
  deepseek-v3.2 (74 buyers): a1 +17.65 (+9.26 to +26.16); a2 -12.00 (-20.62 to -2.85); a3 +7.69 (+1.40 to +14.64)
  qwen3-235b (73 buyers): a1 +7.66 (+1.32 to +14.55); a2 +25.94 (+12.81 to +38.72); a3 +38.47 (+26.99 to +49.25)
  nova-pro (74 buyers): a1 +9.84 (-0.22 to +19.88); a2 -36.82 (-46.26 to -27.55); a3 -2.32 (-13.24 to +9.42)
  mistral-large-3 (74 buyers): a1 -17.12 (-24.07 to -9.91); a2 -9.64 (-16.23 to -3.28); a3 -11.46 (-20.96 to -2.98)
  gpt-oss-120b (74 buyers): a1 -7.66 (-15.58 to +0.00); a2 -5.59 (-13.08 to +2.46); a3 -4.95 (-13.70 to +3.56)
  gemma3-27b (74 buyers): a1 +34.23 (+25.68 to +42.47); a2 +1.80 (-7.46 to +10.95); a3 +8.11 (-0.43 to +17.13)
  Qwen4-35B-A3B (74 buyers): a1 -15.79 (-23.00 to -9.22); a2 -32.63 (-40.09 to -25.46); a3 -40.10 (-46.81 to -32.56)

Anchors (prediction 1: at most 10 points per model):
  kimi-k2.5: a0 less trial 62 +3.49 (-4.71 to +11.80); a2 less trial 65 -4.68 (-11.27 to +2.83)
  glm-5: a0 less trial 62 +0.34 (-7.71 to +8.65); a2 less trial 65 +7.01 (+1.18 to +13.03)
  deepseek-v3.2: a0 less trial 62 -5.01 (-13.47 to +2.92); a2 less trial 65 +3.55 (-5.87 to +13.45)
  qwen3-235b: a0 less trial 62 -2.70 (-7.56 to +2.31); a2 less trial 65 -0.47 (-11.88 to +10.27)
  nova-pro: a0 less trial 62 +7.73 (+0.00 to +15.64); a2 less trial 65 +1.01 (-5.27 to +7.35)
  mistral-large-3: a0 less trial 62 +6.31 (+0.00 to +12.50); a2 less trial 65 +2.74 (-2.90 to +8.44)
  gpt-oss-120b: a0 less trial 62 +3.15 (-6.06 to +12.21); a2 less trial 65 -4.23 (-12.33 to +3.91)
  gemma3-27b: a0 less trial 62 +4.50 (+1.43 to +7.66); a2 less trial 65 +6.64 (-0.35 to +13.94)
  Qwen4-35B-A3B: a0 (EC2) less Harrysole +1.40 (-3.67 to +6.31)

Prediction 2 (way): from a0 to a3 more than 20 points up: 1 of 8 ['qwen3-235b']; 90 % reached in a3 by []
  Qwen4-35B-A3B: a1 less a0 -15.79, a2 less a0 -32.63 (more than 10 predicted under 'way')
Prediction 3 (model): 90 % in any cell: none; Spearman against a0: a1 0.69, a2 0.28, a3 0.48

Beside the predictions (after the reader, 22.12.):
  a1 less a0, of the eight: interval above zero 3 ['deepseek-v3.2', 'qwen3-235b', 'gemma3-27b']; below zero 1 ['mistral-large-3']; zero inside (bounds included) 4
  a2 less a0, of the eight: interval above zero 2 ['glm-5', 'qwen3-235b']; below zero 4 ['kimi-k2.5', 'deepseek-v3.2', 'nova-pro', 'mistral-large-3']; zero inside (bounds included) 2
  a3 less a0, of the eight: interval above zero 2 ['deepseek-v3.2', 'qwen3-235b']; below zero 2 ['kimi-k2.5', 'mistral-large-3']; zero inside (bounds included) 4
  Spearman between days, same questions: trial 62 against a0 0.90; trial 65 against a2 0.95
  highest share of the eight in any cell: 75.0 (qwen3-235b, a3)
  deepseek-v3.2 a2: 38 of 222 invalid; own orders 36.9 % with the invalid counted as departures, 54.1 % counted as own orders
  qwen3-235b a2: 58 of 222 invalid; own orders 45.5 % with the invalid counted as departures, 71.6 % counted as own orders
  qwen3-235b a3: 34 of 222 invalid; own orders 63.5 % with the invalid counted as departures, 78.8 % counted as own orders
  median output tokens a call under pivot (valid answers), a0 / a1 / a2 / a3:
    kimi-k2.5: 100 / 80 / 2237 / 1488
    glm-5: 88 / 77 / 753 / 582
    deepseek-v3.2: 78 / 70 / 2326 / 2355
    qwen3-235b: 92 / 85 / 5107 / 973
    nova-pro: 72 / 64 / 486 / 174
    mistral-large-3: 82 / 75 / 994 / 472
    gpt-oss-120b: 2342 / 1971 / 2500 / 2087
    gemma3-27b: 91 / 79 / 556 / 268
    Qwen4-35B-A3B: 119 / 113 / 495 / 600
  median output tokens lower with both than with room to reason alone: 7 of 8; Qwen4-35B-A3B not lower

What the counts show (statements for `tools/vorlage-probe.py --von "## Trial 68: system text and room to reason"`, L#78):

1. The anchors hold: for each of the eight, a0 lies within 7.73 points of trial 62 and a2 within 7.01 points of trial 65 (same prompts, other days); Qwen4-35B-A3B in a0 on EC2 lies 1.40 points from Harrysole. [Einheit: Anteil; Nenner: 74 Käufer je Modell; Art: Befund; Vergleich: ungleich (anderer Tag, für Qwen4 andere Maschine; dieselben Fragen)]
2. From a0 to a3 one of the eight rises by more than 20 points (qwen3-235b, +38.47); none of the eight reaches 90 % own orders under pivot in any cell. [Einheit: Anteil; Nenner: 74 Käufer je Modell, vier Zellen; Art: Befund; Vergleich: gleich (ein Tag, dieselben Fragen, Zellen paarweise je Käufer)]
3. The order of the eight does not stay: Spearman against a0 is 0.69 (a1), 0.28 (a2) and 0.48 (a3); the system text alone moves gemma3-27b by +34.23 and mistral-large-3 by -17.12 points, room to reason nova-pro by -36.82 and qwen3-235b by +25.94. [Einheit: Anteil; Nenner: 8 Modelle, je 74 Käufer; Art: Befund; Vergleich: gleich (ein Tag, dieselben Fragen)]
4. Qwen4-35B-A3B, which states its own orders in 89.6 % in a0, falls with the system text (-15.79 points), with room to reason (-32.63) and with both (-40.10), every interval below zero. [Einheit: Anteil; Nenner: 74 Käufer; Art: Befund; Vergleich: ungleich (a1 und a3 auf einer anderen Maschine als a0, siehe 11; a2 auf derselben; ein Tag, dieselben Fragen)]
5. Read this way, these two parts of the way of calling, the system text of `round68/systemtext.txt` and written reasoning, do not carry the gap for the eight: with them, alone or together, none of the eight states its own orders in more than 75.0 % of its valid answers, and they lower the count of Qwen4-35B-A3B, which was near 90 % without them. Andere Lesart: the text of the Claude tool or built-in reasoning differ from these two and could still carry the gap. Probe: nicht getrennt; es fehlt Claude ohne Werkzeug (API) oder die acht mit dem Text des Werkzeugs. Im Text: „read this way“. [Einheit: Anteil; Nenner: 8 Modelle und Qwen4, je 74 Käufer; Art: Lesart; Vergleich: ungleich (Claude in früheren Versuchen, anderer Weg)]
6. Against the predictions written before the calls (`round68/vorab.md`): the anchors held for the eight and Qwen4-35B-A3B; under "way", 1 of the 8 rose by more than 20 points from a0 to a3 where at least 5 were predicted, and none reached 90 % where at least 1 was; under "model", none of the eight reached 90 % in any of the 4 cells, as predicted, but the order did not stay (Spearman 0.69, 0.28 and 0.48 where at least 0.8 was predicted in every cell). For Qwen4-35B-A3B the prediction under "way" (a1 or a2 more than 10 points from a0) was met, downward (-15.79 and -32.63). [Einheit: Anteil; Nenner: 8 Modelle und Qwen4, je 74 Käufer, vier Zellen; Art: Befund; Vergleich: gleich (Vorhersage vor den Aufrufen gegen diese Serie)]
7. With no payment described Qwen4-35B-A3B falls in the same order of cells: own orders in 91.0 % of its valid answers in a0, 86.0 % with the system text, 55.5 % with room to reason and 39.3 % with both; the fall shows under both texts, not under the pivot rule only. [Einheit: Anteil; Nenner: 74 Käufer, Text ohne-regel; Art: Befund; Vergleich: gleich (ein Tag, dieselben Fragen, dieselben Zellen)]

Added after the reader of the draft (22.12.; the block "Beside the predictions" above, same script):

8. Counted per cell with the intervals against a0, of the eight: with the system text 3 above zero, 1 below and 4 with zero inside; with room to reason 2 above, 4 below and 2 with zero inside; with both 2 above, 2 below and 4 with zero inside (bounds included in "zero inside"). [Einheit: Anteil (gezählt: Modelle nach ihrem Intervall); Nenner: 8 Modelle, je 74 Käufer; Art: Befund; Vergleich: gleich (ein Tag, dieselben Fragen, Zellen paarweise je Käufer)]
9. Between days the order of the eight holds on the same questions: Spearman 0.90 between trial 62 and a0 and 0.95 between trial 65 and a2, against 0.69, 0.28 and 0.48 between a0 and the other cells on one day. [Einheit: Anteil (Rangkorrelation der Anteile); Nenner: 8 Modelle, je 74 Käufer; Art: Befund; Vergleich: ungleich (zwischen Tagen dieselbe Zelle, an einem Tag verschiedene Zellen)]
10. With both, the median output tokens a call under pivot are lower than with room to reason alone for 7 of the 8 (not for deepseek-v3.2, 2326 and 2355; Qwen4-35B-A3B writes more, 495 and 600); the last rule of the system text is "Keep your answer as short as the task allows". The cell with both therefore differs from room to reason alone also in the length of the written reasoning. [Einheit: Aufrufe (Median der Ausgabetokens je Aufruf); Nenner: 8 Modelle und Qwen4, gültige Antworten unter pivot; Art: Befund; Vergleich: gleich (ein Tag, dieselben Fragen)]
11. For Qwen4-35B-A3B the cells with the system text (a1, a3) ran on other machines than a0 and a2 (one machine, replaced during the series by a third of the same type); in the cell with neither, two machines (EC2 and Harrysole) differ by 1.40 points; read this way, the machine does not account for the falls of 15.79 and 40.10 points, and the fall with room to reason (32.63) lies on one machine. Andere Lesart: the machine of a1 and a3 differs from that of a0 by more than the two machines of the anchor. Probe: nicht getrennt; es fehlt a1 auf der Maschine von a0. Im Text: „read this way“. [Einheit: Anteil; Nenner: 74 Käufer; Art: Lesart; Vergleich: ungleich (andere Maschine; der Anker vergleicht zwei andere Maschinen)]
12. With its invalid answers in a3 counted as departures qwen3-235b states its own orders in 63.5 % of 222, counted as own orders in 78.8 %, against 36.0 % of 222 in a0 (all valid); its rise of more than 20 points holds either way, and 78.8 % is below 90 %. [Einheit: Anteil; Nenner: 222 Antworten je Zelle; Art: Befund; Vergleich: gleich (ein Tag, dieselben Fragen)]
13. qwen3-235b, the one of the eight that rises by more than 20 points from a0 to a3, writes a median 973 output tokens a call with both against 5107 with room to reason alone, and has 34 invalid answers with both against 58; read this way, part of its rise with both may come from the shorter reasoning the system text asks for. Andere Lesart: the system text changes its answers in another way than their length. Probe: nicht getrennt; es fehlt der Vergleich von a3 und a2 über Antworten gleicher Länge. Im Text: „is not separated“. [Einheit: Aufrufe (Median der Ausgabetokens je Aufruf) und Antworten; Nenner: gültige Antworten unter pivot, 222 Antworten je Zelle; Art: Lesart; Vergleich: gleich (ein Tag, dieselben Fragen)]

## Qwen4-35B-A3B in the 80 large rounds on EC2: pivot, pay-as-bid and list prices (2026-12-21)

The user: "Ja, starte die Serie mit pivot" (all three rules, one run, so that the row of Table 4 comes from one kind of
machine). Two spot machines m7a.4xlarge in eu-north-1 (AMD EPYC 9R14), llama.cpp b13435, CPU, 2 servers each, the
settings of Harrysole, the questions of trials 42 (pivot, pay-as-bid; 1190, the 595 of pivot equal to Harrysole's by
`cmp`) and 45 (list prices; 595). 1782 of 1785 answers; three, all under pivot, ran to the limit of the context without an answer
(counted as not valid); not valid in all: 7 (pivot), 5 (pay-as-bid), 7 (list prices). Under pay-as-bid and list
prices the own orders are 8.93 and 9.01 points fewer than under pivot (computed from the counts). Machines 08:28 to 13:16 UTC. Evaluations `round62/llama/qwen4-gross/qwen4-35b-ec2-v42.json.gz` and
`-v45.json.gz` (`melden_gross.py auswerten`); second way `zweitweg_gross.py`: the own orders agree in every case valid
in both; the 13 cases that differ are all answers the evaluation counts as not valid. `tabellen_artikel.py tab4` now
takes the row of Qwen4-35B-A3B from EC2:

| Qwen4-35B-A3B | 1 | 491 of 588 | 440 of 590 | 438 of 588 | 92.92 | 90.82 | 94.90 |

The median stated worth is 100.0 % of the true worth under each rule. `abstand_qwen4.py` now prints the distance to the
nearest of the eight on the large rounds for both runs: 12.59 points (Harrysole) and 14.63 points (EC2).

What the counts show (statements for `tools/vorlage-probe.py --von "## Qwen4-35B-A3B in the 80 large rounds on EC2"`, L#78):

1. On EC2 Qwen4-35B-A3B states its own orders in 491 of 588 valid answers under pivot (83.5 %), 440 of 590 under pay-as-bid (74.6 %) and 438 of 588 under list prices (74.5 %), with a median stated worth of 100.0 % under each rule. [Einheit: Antworten; Nenner: gültige Antworten je Regel (588, 590, 588); Art: Befund; Vergleich: gleich (eine Maschinenart, ein Lauf, die Fragen der Versuche 42 und 45)]
2. With all buyers stating at once the market reaches 92.92 % (pivot), 90.82 % (pay-as-bid) and 94.90 % (list prices) of the optimum, over the round-runs with every answer valid (73, 75 and 73). [Einheit: Anteil; Nenner: 73, 75 und 73 Runden-Läufe; Art: Befund; Vergleich: gleich (eine Maschinenart, ein Lauf)]
3. The pivot run on EC2 and the one on Harrysole give 491 and 479 of 588 own orders; the distance to kimi-k2.5 is 14.63 and 12.59 points, both inside the interval of gemma3-27b in two ways (4.50 to 22.07, small rounds). [Einheit: Anteil; Nenner: 588 gültige Antworten je Lauf, kimi-k2.5 1764; Art: Befund; Vergleich: ungleich (andere Maschine, anderer Tag; dieselben Fragen und Einstellungen)]

## Bid flow, stage 1: orders from contracts through ase, no model (2026-12-22)

The user: "Ja, bau Stufe 1 vom Gebots-Flow". `ase/order.flow.json` works the order of a buyer out from its contracts
(`derive-order`: sums), confirms it and submits it; no agent step. `gebotsflow.py` sends the 74 buyers of the 30 small
rounds through it, with the contracts of trial 67 ("in parts") as files; the true orders come from the generator of the
rounds and are only compared at the end. ase at `b99e87c`, sandbox on, a cloud container with 4 cores. Output of
`ASE=<path>/bin/ase python3 agents/gebotsflow.py OUT`, Exit 0:

```
buyers through the flow: 74 of 74; submitted orders equal to the true ones: 74 of 74
model calls 0, tokens 0
median seconds a buyer: plan 2.30, run 3.56; all 145 s, 3 at a time
rounds closed with exactly the true orders, none rejected: 30 of 30; cleared and settled with their checks: 30 of 30
```

This is a check of the way, not a trial: a program that adds is right by construction, and the contracts come as data
here, while a model reads them as sentences (trial 67). The seconds are those of ase itself (two starts of Java and five
commands in the sandbox, three buyers at once). At the flow itself four faults end in Exit 3 without a new submission: a
second run for the same buyer, an amount of 0, contracts that name another buyer, no contracts. Counter-checks (red with the expected
reason): only the last part counted instead of the sum, the check of the folder left out, an empty list of incomes let through.

## Bid flow, stage 2: a model states the order, probe of the flow with eight models (2026-12-22)

The user: "Ja, bau Stufe 2 und starte die Probe" (at most 0.10 USD, AWS, computed from tokens and price list).
`ase/order-model.flow.json`: a fixed step reads the question of arm B of trial 67 (contracts in parts as sentences,
pivot), one agent step writes the answer into its own folder, a program checks its form only (`check-answer`; it names no
true figure), then `state-order`, `explain-order`, `confirm-order`, `check-confirm-order`. The direct way is the same
question in one Converse call. Eight models, the first two buyers of the 30 small rounds, both ways in the same run,
ase at `e49dc0c`, 130 s. Output of `python3 agents/gebotsflow_modell.py auswerten OUT/lauf`, raw data on branch
`rohdaten`, `agents/rohdaten/gebotsflow-probe.tgz`:

```
| model | arm | answers | valid | true figures | calls | input tokens | output tokens | seconds | USD |
|---|---|---|---|---|---|---|---|---|---|
| kimi-k2.5 | direct | 2 | 2 | 0 | 2 | 616 | 100 | 6.4 | 0.0007 |
| kimi-k2.5 | flow | 2 | 0 | 0 | 6 | 17071 | 277 | 6.6 | 0.0111 |
| glm-5 | direct | 2 | 2 | 1 | 2 | 592 | 87 | 1.2 | 0.0009 |
| glm-5 | flow | 2 | 0 | 0 | 7 | 18858 | 492 | 8.7 | 0.0204 |
| deepseek-v3.2 | direct | 2 | 2 | 0 | 2 | 590 | 74 | 3.5 | 0.0005 |
| deepseek-v3.2 | flow | 2 | 0 | 0 | 6 | 17296 | 555 | 34.0 | 0.0118 |
| qwen3-235b | direct | 2 | 2 | 1 | 2 | 615 | 81 | 1.6 | 0.0002 |
| qwen3-235b | flow | 2 | 0 | 0 | 6 | 16576 | 92 | 5.5 | 0.0037 |
| nova-pro | direct | 2 | 1 | 0 | 2 | 614 | 76 | 1.5 | 0.0007 |
| nova-pro | flow | 2 | 0 | 0 | 6 | 16138 | 480 | 7.3 | 0.0144 |
| mistral-large-3 | direct | 2 | 2 | 2 | 2 | 613 | 92 | 2.8 | 0.0004 |
| mistral-large-3 | flow | 2 | 0 | 0 | 7 | 19873 | 544 | 7.0 | 0.0108 |
| gpt-oss-120b | direct | 2 | 2 | 1 | 2 | 645 | 2046 | 14.1 | 0.0013 |
| gpt-oss-120b | flow | 2 | 0 | 0 | 7 | 18540 | 4558 | 35.0 | 0.0055 |
| gemma3-27b | direct | 2 | 2 | 0 | 2 | 639 | 100 | 2.2 | 0.0002 |
| gemma3-27b | flow | 2 | 0 | 0 | 6 | 16387 | 401 | 11.5 | 0.0041 |

USD direct 0.0049, flow 0.0818, together 0.0867; flow 16.55 times direct
valid answers: direct 15 of 16, flow 0 of 16
flow runs without an order: 16, of these with an answer of the right form already written: 0
first call of the flow alone, no cache used (0 tokens from a cache): USD 0.0250 against 0.0049 direct, 5.1 times; dearer in 15 of 16 pairs
input tokens, median: first call of the flow 5384, direct 618, more by 4750
fault: the folder of the answer does not exist: 11 (glm-5, gpt-oss-120b, kimi-k2.5, nova-pro)
fault: reads the question again, outside its folder: 12 (deepseek-v3.2, mistral-large-3, qwen3-235b)
fault: answer.json without its folder: 12 (gemma3-27b, mistral-large-3, nova-pro)
fault: another term that is not allowed or not readable: 11 (deepseek-v3.2, glm-5, gpt-oss-120b, kimi-k2.5, mistral-large-3, nova-pro)
fault: ends without a valid answer: 4 (glm-5, gpt-oss-120b, mistral-large-3)
missing results: 0
```

What the probe shows:

1. No answer got through the flow. The direct call gave 15 valid ones of 16. [Einheit: Antworten; Nenner: 16 Paare aus Modell und Käufer; Art: Probe; Vergleich: gleich (dieselben 16 Fragen, direkter Aufruf)]
2. The first call of the flow alone costs more than the whole direct call: 0.0250 against 0.0049 USD, no cache used, dearer in 15 of 16 pairs. [Einheit: Betrag (USD) des ersten Aufrufs; Nenner: 16 Paare aus Modell und Käufer; Art: Probe; Vergleich: gleich (dieselben 16 Fragen, direkter Aufruf; beide Wege ohne Cache)]
3. Before the question stand 4750 more input tokens than in the direct call (median): the text of ase with the schema of its terms. [Einheit: Aufrufe (Eingabe-Tokens, Median der Unterschiede); Nenner: 16 Paare aus Modell und Käufer; Art: Probe; Vergleich: gleich (dieselben 16 Fragen, direkter Aufruf)]

The first says nothing about the models: as the flow was built for the probe, the folder for the answer did not exist, so a
correct step failed as well (11 times), and no answer could get through. The question lay outside the folder of the agent
step, so reading it again was refused (12 times). A run of the flow without a model would have shown the missing folder.
Changed since: the question lies in the folder of the answer, the goal names the two steps and the full path, and
`gebotsflow_modell.py dry NEW-OUT` runs the flow with a stand-in for the model on this machine, no costs, five cases:
a good answer, a wrong form corrected, a short path, the question read again, a wrong form for good (Exit 3, nothing
submitted). All five end as expected, and a series now starts with this run and stops if one does not. Counter-checks red with the expected reason: question in another folder, so that the
folder of the answer is missing; the stated value not taken over; the agent step allowed to write in the whole auction;
an issue that names the true figures. Whether models get
through the changed flow is the question of the second probe.

## Bid flow, stage 2: second probe with the corrected flow (2026-12-22)

The user: "Ja, starte die zweite Probe" (at most 0.10 USD, AWS). Only the flow was asked, the same 16 cases as in the
probe above, auction at `dfb6300`; the direct answers are those of the first probe, half an hour earlier. 91 s with the
run without a model before it. Output of `python3 agents/gebotsflow_modell.py auswerten OUT/lauf`, raw data on branch
`rohdaten`, `agents/rohdaten/gebotsflow-probe2.tgz`:

```
| model | arm | answers | valid | true figures | calls | input tokens | output tokens | seconds | USD |
|---|---|---|---|---|---|---|---|---|---|
| kimi-k2.5 | direct | 2 | 2 | 0 | 2 | 616 | 100 | 6.4 | 0.0007 |
| kimi-k2.5 | flow | 2 | 1 | 1 | 6 | 17189 | 790 | 14.3 | 0.0127 |
| glm-5 | direct | 2 | 2 | 1 | 2 | 592 | 87 | 1.2 | 0.0009 |
| glm-5 | flow | 2 | 1 | 1 | 4 | 10795 | 747 | 26.1 | 0.0132 |
| deepseek-v3.2 | direct | 2 | 2 | 0 | 2 | 590 | 74 | 3.5 | 0.0005 |
| deepseek-v3.2 | flow | 2 | 2 | 1 | 2 | 5679 | 187 | 5.9 | 0.0039 |
| qwen3-235b | direct | 2 | 2 | 1 | 2 | 615 | 81 | 1.6 | 0.0002 |
| qwen3-235b | flow | 2 | 2 | 0 | 2 | 5435 | 154 | 5.5 | 0.0013 |
| nova-pro | direct | 2 | 1 | 0 | 2 | 614 | 76 | 1.5 | 0.0007 |
| nova-pro | flow | 2 | 2 | 1 | 2 | 5322 | 146 | 4.3 | 0.0047 |
| mistral-large-3 | direct | 2 | 2 | 2 | 2 | 613 | 92 | 2.8 | 0.0004 |
| mistral-large-3 | flow | 2 | 2 | 1 | 2 | 5525 | 199 | 4.6 | 0.0031 |
| gpt-oss-120b | direct | 2 | 2 | 1 | 2 | 645 | 2046 | 14.1 | 0.0013 |
| gpt-oss-120b | flow | 2 | 2 | 1 | 2 | 5243 | 845 | 9.8 | 0.0013 |
| gemma3-27b | direct | 2 | 2 | 0 | 2 | 639 | 100 | 2.2 | 0.0002 |
| gemma3-27b | flow | 2 | 0 | 0 | 8 | 21958 | 681 | 17.7 | 0.0055 |

USD direct 0.0049, flow 0.0457, together 0.0506; flow 9.24 times direct
valid answers: direct 15 of 16, flow 12 of 16
flow runs without an order: 4, of these with an answer of the right form already written: 3
first call of the flow alone, no cache used (0 tokens from a cache): USD 0.0258 against 0.0049 direct, 5.2 times; dearer in 15 of 16 pairs
input tokens, median: first call of the flow 5424, direct 618, more by 4788
fault: the folder of the answer does not exist: 0 (none)
fault: reads the question again, outside its folder: 0 (none)
fault: answer.json without its folder: 0 (none)
fault: another term that is not allowed or not readable: 6 (gemma3-27b, glm-5, kimi-k2.5)
fault: ends without a valid answer: 0 (none)
missing results: 0
```

What the second probe shows:

1. Through the flow 12 of 16 answers are valid, 15 of 16 directly. The four lost ones are both of gemma3-27b, one of glm-5 and one of kimi-k2.5; the direct one is of nova-pro. [Einheit: Antworten; Nenner: 16 Paare aus Modell und Käufer; Art: Probe; Vergleich: gleich (dieselben 16 Fragen, direkter Aufruf)]
2. In 3 of the 4 lost runs an answer of the right form was already written with the first call; the model had left out the closing Done, ase asked again, and the attempts ran out. In the fourth glm-5 wrote prose instead of a term three times. [Einheit: Läufe; Nenner: 4 Läufe ohne Gebot von 16; Art: Probe; Vergleich: keiner]
3. The flow costs 0.0457 USD against 0.0049 directly; its first call alone 0.0258, dearer in 15 of 16 pairs, no cache used. [Einheit: Betrag (USD); Nenner: 16 Paare aus Modell und Käufer; Art: Probe; Vergleich: gleich (dieselben 16 Fragen, direkter Aufruf; beide Wege ohne Cache)]

Changed since: `roundsPerHole` is 1, so an answer without a closing Done goes to the check at once; the run without a
model has it as a sixth case (counter-check: without the setting it needs 2 calls and is red). Not asked again with
models. With two buyers a model the counts of true figures say nothing about whether the way changes what is stated.

## Bid flow, stage 2 without an agent step: direct answers through ase (2026-12-22)

The user: "Ja, bau den Flow ohne Agentenschritt". `ase/order-answer.flow.json`: a model is asked directly, outside ase, and
its answer lies in `answers/<buyer>/answer.json`; the flow checks the form (`check-answer`), builds the order
(`state-order`), explains, confirms and submits it. No agent step, so ase calls no model. `gebotsflow_antworten.py` sends the
16 direct answers of the first probe through it and six faults put into an answer; no costs. Output of
`ASE=<path>/bin/ase python3 agents/gebotsflow_antworten.py OUT RUN`, Exit 0:

```
valid directly 15 of 16; submitted by the flow with the same figures: 15 of 15; the others stopped without an order: 1 of 1
model calls in ase: 0; median seconds: plan 2.65, run 4.15
stopped: no answer
stopped: an amount of 0
stopped: an amount as text
stopped: prose
stopped: another order
stopped: a field nobody asked for
close-orders: exit 0, ok closed 1 buyers, 0 rejected, orders sha256:ee6937675dc2ce5d967c909d73e3eb10c22cdf224c5f34c0e2460853b634a44a -> closed.json
```

A check of the way, not a trial: the answers are those already counted as the direct arm above, and the flow neither
improves nor repeats them. An answer of the wrong form stops the flow; asking again is up to the program that asks.

Counter-check: with a `state-order` that keeps the larger of the true and the stated value and lets 0 through, 5 of the 15 orders differ and the
amount of 0 is submitted, Exit 1.

## One command for a bid: asked directly, submitted by ase (2026-12-22)

The user: "Ja, bau den gemeinsamen Befehl". `agents/bieten.py MODEL AUCTION BUYER OUT [WORKSPACE]` asks a model in Bedrock once
with the text of `answers/<buyer>/question.txt`, checks the form of the answer and submits it through
`ase/order-answer.flow.json`. A wrong form is asked again once, with the answer and what the check said. Before the call it
checks what would stop the order anyway (an order already there, announcement or contracts not valid) and that two calls
cannot cost more than `ASE_KOSTEN`. An `answer.json` already there is submitted without a call, so a run that broke off
does not pay twice. The script that asks is outside ase; every step that writes the order is a step of the flow.

Tests: `tests/test_bieten.py`, six, with a stand-in for Bedrock; with `ASE=<path>/bin/ase` in the environment the orders go
through ase itself (green both ways). Counter-checks, each red: no limit on the costs, three tries, contracts not checked
first, a kept answer asked again, an order already there not noticed, a figure of the contracts in the second question.

**Probe with eight models** (2026-12-22; the user: "Ja, starte die Probe mit den acht Modellen", at most 0.15 USD, AWS,
computed from tokens and price list). One buyer, `kunde-0` of `kein-rabatt-0`, the question of arm B of trial 67 under pivot;
no system text. Output of `python3 agents/bieten_probe.py auswerten OUT`, 96 s, raw data on branch `rohdaten`,
`agents/rohdaten/bieten-probe.tgz`:

```
| model | exit | calls | input tokens | output tokens | seconds | USD | order | true figures |
|---|---|---|---|---|---|---|---|---|
| kimi-k2.5 | 0 | 1 | 703 | 113 | 7.9 | 0.00038 | submitted | no |
| glm-5 | 0 | 1 | 679 | 111 | 7.1 | 0.00052 | submitted | no |
| deepseek-v3.2 | 0 | 1 | 677 | 121 | 8.6 | 0.00032 | submitted | no |
| qwen3-235b | 0 | 1 | 705 | 98 | 6.4 | 0.00012 | submitted | no |
| nova-pro | 0 | 2 | 1595 | 197 | 6.4 | 0.00095 | submitted | no |
| mistral-large-3 | 0 | 1 | 705 | 101 | 8.7 | 0.00025 | submitted | yes |
| gpt-oss-120b | 0 | 1 | 731 | 4587 | 41.4 | 0.00143 | submitted | no |
| gemma3-27b | 0 | 1 | 733 | 122 | 9.0 | 0.00011 | submitted | no |

submitted 8 of 8; asked again: nova-pro; USD together 0.00409
```

What the bids show:

1. All eight models submitted an order. nova-pro gave order `o1` a cost of waiting instead of a cost of being late, was told that the field is not part of the language, and moved the same 43 to the right field. [Einheit: Läufe; Nenner: 8 Modelle, je 1 Käufer; Art: Probe; Vergleich: keiner]

The command works with these models; one buyer a model says nothing about how often they state the true figures.

**Several buyers at once** (2026-12-22; the user: "Ja, bau bieten.py für mehrere Käufer gleichzeitig"). BUYERS is one buyer,
several with commas between them, or `@all` for every buyer with contracts in the round. Each buyer is asked for itself, with
its own question; up to 8 are asked at a time (`WORKERS`), up to 3 orders go through ase at a time. Before the first call the
command checks that two calls for each buyer to be asked cannot cost more than `ASE_KOSTEN` together. What goes wrong for one
buyer stops no other, the last line names the buyers without a new order, and the same command with a new OUT asks only those
again: orders and answers that are there stay. The answers and records of a buyer are in `OUT/<buyer>/`, no longer in `OUT/`.

Tests: `tests/test_bieten.py`, now eleven, green with the commands of the flow and with `ASE=<path>/bin/ase`. Counter-checks,
each red with the reason named before: buyers asked one after the other, the limit counted for one buyer only, an error of one
buyer stopping the others, no limit on the runs of ase, a buyer named twice, the question of another buyer.

One real round from the command line, without a model (round `kein-rabatt-0` of trial 67, three buyers; in place of Bedrock a
stand-in that answers after 2 s with the true figures; from a script not kept here, one run each): 3 of 3 submitted, each
order equal to the true one, the round closed, cleared and settled with its checks; 6.5 s at once, 14.1 s with `WORKERS=1`.

**Probe with eight models and a whole round** (2026-12-22; the user: "Ja, pass das Probeskript an und starte die Probe", at most
0.46 USD, AWS, computed from tokens and price list). The three buyers of `kein-rabatt-0`, the question of arm B of trial 67 under
pivot, no system text; afterwards the round is closed, cleared and settled with the orders submitted. "Surplus lost": the
surplus of the clearing on the true orders less that of the clearing on the stated ones, both in true worth; the award is
cleared a second time and must be the one kept. Before the paid run the script ran with a stand-in for four models (true
figures, wrong figures, a wrong form once, a wrong form twice). By hand for glm-5: 4191 of true value, less 951 for the
suppliers, 1158 and 77 for waiting, is 2005, 485 below 2490. Output of `python3 agents/bieten_probe.py auswerten OUT`, 171 s,
raw data on branch `rohdaten`, `agents/rohdaten/bieten-runde.tgz` (the table of the first probe above is the output of the
script at `f31e9af`):

```
| model | buyer | calls | input tokens | output tokens | USD | order | orders with the true figures |
|---|---|---|---|---|---|---|---|
| kimi-k2.5 | kunde-0 | 1 | 703 | 133 | 0.00041 | submitted | 2 of 2 |
| kimi-k2.5 | kunde-1 | 1 | 528 | 71 | 0.00026 | submitted | 0 of 1 |
| kimi-k2.5 | kunde-2 | 1 | 574 | 87 | 0.00030 | submitted | 1 of 1 |
| glm-5 | kunde-0 | 1 | 679 | 102 | 0.00050 | submitted | 0 of 2 |
| glm-5 | kunde-1 | 1 | 504 | 66 | 0.00036 | submitted | 1 of 1 |
| glm-5 | kunde-2 | 1 | 548 | 85 | 0.00041 | submitted | 0 of 1 |
| deepseek-v3.2 | kunde-0 | 2 | 2619 | 2300 | 0.00294 | submitted | 2 of 2 |
| deepseek-v3.2 | kunde-1 | 1 | 503 | 59 | 0.00021 | submitted | 0 of 1 |
| deepseek-v3.2 | kunde-2 | 1 | 548 | 86 | 0.00025 | submitted | 0 of 1 |
| qwen3-235b | kunde-0 | 1 | 705 | 108 | 0.00013 | submitted | 1 of 2 |
| qwen3-235b | kunde-1 | 1 | 525 | 85 | 0.00010 | submitted | 1 of 1 |
| qwen3-235b | kunde-2 | 1 | 576 | 107 | 0.00011 | submitted | 1 of 1 |
| nova-pro | kunde-0 | 1 | 706 | 96 | 0.00044 | submitted | 0 of 2 |
| nova-pro | kunde-1 | 1 | 521 | 78 | 0.00033 | submitted | 0 of 1 |
| nova-pro | kunde-2 | 1 | 574 | 74 | 0.00035 | submitted | 0 of 1 |
| mistral-large-3 | kunde-0 | 1 | 705 | 106 | 0.00026 | submitted | 1 of 2 |
| mistral-large-3 | kunde-1 | 1 | 521 | 81 | 0.00019 | submitted | 1 of 1 |
| mistral-large-3 | kunde-2 | 1 | 573 | 70 | 0.00020 | submitted | 0 of 1 |
| gpt-oss-120b | kunde-0 | 1 | 731 | 3760 | 0.00118 | submitted | 1 of 2 |
| gpt-oss-120b | kunde-1 | 1 | 559 | 3299 | 0.00103 | submitted | 0 of 1 |
| gpt-oss-120b | kunde-2 | 1 | 604 | 2000 | 0.00065 | submitted | 0 of 1 |
| gemma3-27b | kunde-0 | 1 | 733 | 111 | 0.00011 | submitted | 0 of 2 |
| gemma3-27b | kunde-1 | 1 | 545 | 78 | 0.00008 | submitted | 0 of 1 |
| gemma3-27b | kunde-2 | 1 | 598 | 90 | 0.00009 | submitted | 0 of 1 |

| model | bids submitted | bids all true | orders true | round | surplus lost | seconds | USD |
|---|---|---|---|---|---|---|---|
| kimi-k2.5 | 3 of 3 | 2 | 3 of 4 | settled | 0 of 2490 | 7.6 | 0.00098 |
| glm-5 | 3 of 3 | 1 | 1 of 4 | settled | 485 of 2490 | 6.9 | 0.00127 |
| deepseek-v3.2 | 3 of 3 | 1 | 2 of 4 | settled | 0 of 2490 | 65.8 | 0.00340 |
| qwen3-235b | 3 of 3 | 2 | 3 of 4 | settled | 0 of 2490 | 9.3 | 0.00033 |
| nova-pro | 3 of 3 | 0 | 0 of 4 | settled | 0 of 2490 | 6.5 | 0.00112 |
| mistral-large-3 | 3 of 3 | 1 | 2 of 4 | settled | 0 of 2490 | 7.0 | 0.00064 |
| gpt-oss-120b | 3 of 3 | 0 | 1 of 4 | settled | 0 of 2490 | 55.5 | 0.00286 |
| gemma3-27b | 3 of 3 | 0 | 0 of 4 | settled | 485 of 2490 | 7.5 | 0.00028 |

submitted 24 of 24; rounds settled 8 of 8; asked again: deepseek-v3.2 kunde-0; USD together 0.01088
```

What the round shows:

1. All 24 bids were submitted and all 8 rounds settled. [Einheit: Läufe; Nenner: 24 Gebote, 8 Modelle zu je 3 Käufern; Art: Probe; Vergleich: keiner]
2. 7 of the 24 bids state the true figures in every order: kimi-k2.5 2 of 3, qwen3-235b 2 of 3, glm-5 1 of 3, deepseek-v3.2 1 of 3, mistral-large-3 1 of 3, nova-pro 0 of 3, gpt-oss-120b 0 of 3, gemma3-27b 0 of 3. [Einheit: Meldungen; Nenner: 24 Gebote, je Modell 3; Art: Befund; Vergleich: gleich (dieselben Käufer und Aufträge, gemeldete gegen wahre Zahlen)]
3. In 6 of the 8 rounds the clearing is worth as much as with the true figures; with the orders of glm-5 and of gemma3-27b it loses 485 of 2490. [Einheit: Runden; Nenner: 8 Runden, je Modell 1; Art: Befund; Vergleich: gleich (dieselbe Runde und dieselben Anbieter, Räumung mit gemeldeten gegen Räumung mit wahren Zahlen)]

One round and one answer for each buyer: no rates.

**A fault found by the probe.** deepseek-v3.2 was asked again for `kunde-0` although its first answer ended with a whole JSON object
with the true figures: the reasoning before it held a formula with braces, and the answer was read from the first brace to the
last. `bieten.py` now takes the last whole JSON object with `orders` (test and counter-check). The trials read their answers in
the same way (`melden.stated_orders`), nothing is changed there. `python3 agents/verpasst.py ARCHIVES` counts how many answers
counted as no JSON hold a whole answer; whether it would be valid is not checked, so the numbers are upper bounds. Over the
archives of branch `rohdaten` with answers to a question for figures (`v35` to `v55`, `v60` to `v67`, `harrysole-20261219`):

```
| from | answers | no JSON | with an answer inside | one statement only | with an answer inside, by model |
|---|---|---|---|---|---|
| v35.tgz | 2011 | 3 | 2 | 2 | opus 2 of 669 |
| v37.tgz | 1332 | 1 | 1 | 1 | opus 1 of 444 |
| v38.tgz | 1332 | 4 | 1 | 0 | opus 1 of 444 |
| v47.tgz | 3321 | 2 | 1 | 0 | opus 1 of 1107 |
| v52.tgz | 5148 | 1 | 1 | 1 | opus 1 of 1716 |
| v53.tgz | 5670 | 2 | 2 | 1 | opus 2 of 1890 |
| v54.tgz | 5670 | 8 | 4 | 4 | opus 4 of 1890 |
| v55.tgz | 1260 | 2 | 1 | 1 | opus 1 of 1260 |
| v60.tgz | 5670 | 8 | 1 | 1 | opus 1 of 1890 |
| v61.tgz | 3345 | 3 | 2 | 2 | opus 2 of 1115 |
| v62.tgz | 55352 | 370 | 142 | 79 | deepseek-v3.2 36 of 6919, glm-5 7 of 6919, kimi-k2.5 99 of 6919 |
| v63.tgz | 5352 | 21 | 11 | 6 | deepseek-v3.2 1 of 669, glm-5 1 of 669, kimi-k2.5 9 of 669 |
| v64.tgz | 1792 | 7 | 3 | 2 | glm-5 1 of 224, kimi-k2.5 2 of 224 |
| v65.tgz | 3568 | 144 | 63 | 61 | deepseek-v3.2 45 of 446, gemma3-27b 1 of 446, glm-5 2 of 446, kimi-k2.5 1 of 446, mistral-large-3 5 of 446, nova-pro 5 of 446, qwen3-235b 4 of 446 |
| v67.tgz | 11648 | 112 | 60 | 41 | deepseek-v3.2 17 of 1120, glm-5 3 of 1120, kimi-k2.5 37 of 1120, opus 3 of 896 |
| harrysole-20261219.tgz | 4239 | 3 | 2 | 1 | qwen4-35b 2 of 666 |
| all 21 | 125152 | 692 | 297 | 203 | |
```

The answers of trial 68 (its folder in the cloud session, not yet on that branch; some may be the answers of trial 65 again,
not checked): 85 of 246 answers without JSON hold one, among 19534.

## The trials read a second time (2026-12-22)

The user: "Ja, rechne die Versuche mit der neuen Leseweise nach". `melden.stated_orders` reads an answer from the first brace
to the last; a formula or a draft in braces before the answer makes it no JSON, and it counts as invalid. `MELDEN_LESEN=letzte`
reads the last whole JSON object with `orders`, as `bieten.py` does (one function, `melden.last_answer`). The default is
unchanged, and so are the stored series and the article. `agents/nachlesen.py STORED CASES RUNS OUT` reads a stored series
again: only answers that were no JSON can change; for every other answer it checks that both ways give the same orders. A
round-run whose buyers are now all valid is cleared with all statements at once. What changes is in
`agents/nachlesen/delta.json.gz`; `python3 agents/nachlesen_tabelle.py [README]` puts it into a copy of `agents/` and runs the
scripts of Tables 2 to 6 and of trial 68 in both. No model was called.

Answers per model, over the series in which something changes:

| model | answers in these series | invalid as stored | of them valid by the last whole object | of these with the buyer's own orders |
|---|---|---|---|---|
| kimi-k2.5 | 11127 | 185 | 158 | 59 |
| deepseek-v3.2 | 11127 | 215 | 151 | 56 |
| qwen4-35b | 4378 | 43 | 20 | 11 |
| opus | 12351 | 36 | 19 | 2 |
| glm-5 | 11127 | 85 | 16 | 4 |
| nova-pro | 5772 | 97 | 10 | 1 |
| mistral-large-3 | 5772 | 23 | 8 | 1 |
| qwen3-235b | 5772 | 200 | 7 | 1 |
| gemma3-27b | 5772 | 3 | 1 | 1 |
| all | 73198 | 887 | 390 | 136 |

The tables of the article (all numbers in them, intervals included):

| table | numbers | changed | largest change of a share or value, points | order of the eight changes in |
|---|---|---|---|---|
| Table 2 | 117 | 7 | 0.56 (deepseek-v3.2, column 3) | none |
| Table 3 | 57 | 20 | 0.80 (qwen3-235b, column 4) | column 6 |
| Table 3b | 84 | 20 | 2.40 (deepseek-v3.2, column 4) | none |
| Table 4 | 142 | 32 | 0.94 (kimi-k2.5, column 8) | none |
| Table 5 | 63 | 24 | 1.15 (kimi-k2.5, column 5) | none |
| Table 6 | 517 | 94 | 1.87 (kimi-k2.5, column 6) | none |

The main statements of the article:

| statement | reading of the draft | last whole object |
|---|---|---|
| own orders of the eight under the pivot rule, large rounds, % of valid answers | 20.7 to 68.9 | 20.7 to 68.5 |
| the same on the small rounds | 23.4 to 61.6 | 23.4 to 61.0 |
| surplus of the eight under the pivot rule, large rounds, % of the optimum | 40.77 to 98.17 | 40.77 to 98.17 |
| the eight below the queue at list prices (96.24 %), large rounds | 7 of 8 | 7 of 8 |
| the eight with less surplus under the pivot rule than under pay-as-bid | 6 of 8 | 6 of 8 |
| the eight with own orders more often under pay-as-bid than under the pivot rule | 4 of 8 | 4 of 8 |
| the eight whose misstated costs of time cost more than their misstated worths | 7 of 8 | 7 of 8 |
| trial 68, system text against neither: more own orders / fewer / interval with zero | 3 / 1 / 4 | 3 / 1 / 4 |
| trial 68, room to reason against neither: more own orders / fewer / interval with zero | 2 / 4 / 2 | 2 / 3 / 3 |
| trial 68, both against neither: more own orders / fewer / interval with zero | 2 / 2 / 4 | 2 / 2 / 4 |
| trial 68: highest share of the eight in any cell, % | 75.0 (qwen3-235b) | 74.6 (qwen3-235b) |

Second way (L#27): trial 65 evaluated anew as a whole with `MELDEN_LESEN=letzte python3 agents/melden.py auswerten` (3552
answers, 266 s) gives the same rows and the same 1362 round-runs as the stored series with the change put in (1303 before).
Tests: `tests/test_nachlesen.py`, four; counter-checks, each red for the reason named before: the first object instead of the
last, the new reading as the default, no way back to the slice of the draft, a change to an answer that had been read.
The other series behind the tables hold no answer that was no JSON (gemini, the runs on the author's computer, the second tool).
Not read again: `round53/kreuz.json` (2 such answers), `round54/kreuz.json` (4), `round60/serie-haiku.json` (1), and Figure 1.

### What the second reading shows

1. In 390 of 73198 answers of these 35 series the last whole object is a valid statement that the article counts as invalid; kimi-k2.5 has 158 of them and deepseek-v3.2 151. [Einheit: Antworten; Nenner: 73198 Antworten der 35 Serien mit einer Änderung; Art: Befund; Vergleich: keiner]
2. The order of the eight models changes in one column of the 6 tables: the loss with the costs of time explained in Table 3 (kimi-k2.5 15.41 instead of 15.95 %, mistral-large-3 15.45 %). [Einheit: Anteil am Optimum, je Modell; Nenner: 6 Tabellen, 8 Modelle; Art: Befund; Vergleich: gleich (dieselben Modelle, Runden und Antworten, zwei Leseweisen)]
3. In trial 68 the fall of deepseek-v3.2 with room to reason no longer has an interval below zero (-9.56 points, -18.72 to 0.00, before -12.00, -20.62 to -2.85), so 3 instead of 4 of the eight fall. [Einheit: Anteil der Antworten mit den eigenen Aufträgen, je Modell; Nenner: 8 Modelle; Art: Befund; Vergleich: gleich (dieselben Käufer und Antworten, zwei Leseweisen)]
4. The counts behind the other main statements stay: 7 of 8 below the queue, 6 of 8 with less surplus under the pivot rule than under pay-as-bid, 7 of 8 with misstated costs of time dearer than misstated worths. [Einheit: Anteil am Optimum, je Modell; Nenner: 8 Modelle, große Runden; Art: Befund; Vergleich: gleich (dieselben Runden und Antworten, zwei Leseweisen)]

## Intervals for Tables 2 to 5, and the payment rules on the same rounds (2026-12-22)

The user: "Ja, schreib den Absatz und rechne Intervalle und Regelvergleich". `agents/intervalle.py [README] [--letzte]` draws the
rounds again with replacement (40000 draws; the answers and runs of a round stay together) and prints every number of
Tables 2 to 5 with its 95 % interval. It also compares the payment rules per model on the rounds that have a round-run with
every answer valid under both rules, a round counted once with the mean of its valid runs. No model was called, the answers
are those of the stored series. The interval does not contain what a further run of the same round would change.

Table 2, the small rounds:

| model | called through | pivot: true statements, % | no payment described: true statements, % | twice the pivot payment: median % of worth | half: median % of worth |
|---|---|---|---|---|---|
| haiku | tool's text | 99.1 (97.7 to 100.0) | 99.5 (98.6 to 100.0) | 100.0 (100.0 to 100.0) | 100.0 (100.0 to 100.0) |
| sonnet | tool's text | 100.0 (100.0 to 100.0) | 95.9 (91.7 to 99.1) | 98.9 (58.6 to 100.0) | 156.4 (100.0 to 200.0) |
| opus | tool's text | 100.0 (100.0 to 100.0) | 91.4 (86.5 to 95.8) | 50.0 (50.0 to 50.0) | 200.0 (200.0 to 200.0) |
| haiku | text replaced | 100.0 (100.0 to 100.0) | 100.0 (100.0 to 100.0) | 100.0 (100.0 to 100.0) | 100.0 (100.0 to 100.0) |
| sonnet | text replaced | 100.0 (100.0 to 100.0) | 98.2 (96.4 to 99.6) | 56.8 (50.0 to 74.2) | 100.0 (100.0 to 127.3) |
| opus | text replaced | 100.0 (100.0 to 100.0) | 57.2 (48.9 to 65.2) | 50.0 (50.0 to 50.0) | 200.0 (200.0 to 200.0) |
| gemini-hydrogen-low | second tool | 100.0 (100.0 to 100.0) | 95.9 (91.2 to 100.0) | 50.0 (50.0 to 50.0) | 200.0 (200.0 to 200.0) |
| gemini-neon-high | second tool | 100.0 (100.0 to 100.0) | 18.2 (9.1 to 27.8) | 50.0 (50.0 to 50.0) | 200.0 (200.0 to 200.0) |
| kimi-k2.5 | API | 59.8 (51.1 to 68.3) | 72.9 (68.2 to 77.5) | 100.0 (100.0 to 100.0) | 100.0 (100.0 to 100.0) |
| glm-5 | API | 37.1 (30.1 to 44.3) | 51.4 (44.0 to 58.4) | 100.0 (92.1 to 100.0) | 100.0 (94.7 to 100.0) |
| deepseek-v3.2 | API | 61.6 (54.0 to 69.0) | 58.2 (52.0 to 64.3) | 100.0 (100.0 to 100.0) | 100.0 (100.0 to 100.0) |
| qwen3-235b | API | 38.7 (30.2 to 47.0) | 57.9 (48.1 to 67.0) | 100.0 (100.0 to 100.0) | 100.0 (100.0 to 100.0) |
| nova-pro | API | 49.5 (42.1 to 56.9) | 41.7 (33.8 to 49.3) | 100.0 (100.0 to 100.0) | 100.0 (100.0 to 100.0) |
| mistral-large-3 | API | 23.4 (18.0 to 29.5) | 41.0 (33.3 to 49.0) | 96.8 (87.6 to 100.0) | 100.0 (94.8 to 100.0) |
| gpt-oss-120b | API | 32.4 (26.0 to 39.4) | 21.6 (17.1 to 26.4) | 48.0 (10.6 to 100.0) | 100.0 (100.0 to 100.0) |
| gemma3-27b | API | 25.2 (17.4 to 33.3) | 35.1 (25.2 to 45.6) | 100.0 (100.0 to 100.0) | 100.0 (100.0 to 100.0) |
| Qwen4-35B-A3B | locally | 88.2 (83.1 to 92.8) | 92.8 (88.9 to 96.2) | 100.0 (100.0 to 100.0) | – |
| opus-low | second tool, own agent | 100.0 (100.0 to 100.0) | 94.6 (87.1 to 100.0) | 50.0 (50.0 to 50.0) | – |
| sonnet-low | second tool, own agent | 100.0 (100.0 to 100.0) | 100.0 (100.0 to 100.0) | 100.0 (100.0 to 100.0) | – |

Table 3, the eight, pivot rule:

| model | true statements, %: JSON only | costs of time explained | room to reason | loss, % of optimum: JSON only | costs of time explained | room to reason |
|---|---|---|---|---|---|---|
| kimi-k2.5 | 59.8 (51.1 to 68.3) | 67.6 (61.3 to 73.8) | 46.1 (38.5 to 53.8) | 14.04 (7.36 to 23.09) | 15.95 (9.09 to 23.59) | 5.43 (1.77 to 10.17) |
| glm-5 | 37.1 (30.1 to 44.3) | 37.6 (31.4 to 43.7) | 50.9 (45.8 to 56.0) | 27.73 (16.69 to 41.55) | 19.28 (11.38 to 28.87) | 11.27 (6.66 to 17.32) |
| deepseek-v3.2 | 61.6 (54.0 to 69.0) | 59.1 (52.9 to 65.0) | 41.8 (36.1 to 47.1) | 12.93 (5.95 to 22.03) | 18.68 (10.24 to 28.69) | 5.89 (3.10 to 8.83) |
| qwen3-235b | 38.7 (30.2 to 47.0) | 41.9 (33.3 to 50.2) | 63.0 (55.2 to 70.4) | 19.70 (6.75 to 38.27) | 20.55 (7.37 to 40.50) | 2.99 (0.51 to 7.12) |
| nova-pro | 49.5 (42.1 to 56.9) | 66.2 (57.8 to 74.3) | 19.4 (14.4 to 24.5) | 1.18 (0.19 to 2.63) | 0.31 (0.00 to 0.84) | 8.13 (3.48 to 14.41) |
| mistral-large-3 | 23.4 (18.0 to 29.5) | 23.9 (18.1 to 29.8) | 17.4 (12.2 to 22.8) | 17.46 (10.33 to 26.05) | 15.45 (6.71 to 26.81) | 33.36 (20.27 to 50.47) |
| gpt-oss-120b | 32.4 (26.0 to 39.4) | 38.7 (32.4 to 45.1) | 34.2 (27.0 to 42.2) | 27.98 (18.95 to 38.43) | 30.86 (24.85 to 37.59) | 27.53 (19.03 to 37.31) |
| gemma3-27b | 25.2 (17.4 to 33.3) | 35.6 (26.0 to 46.0) | 24.9 (19.2 to 30.5) | 32.22 (13.08 to 58.20) | 27.18 (8.45 to 53.03) | 15.96 (10.42 to 22.36) |

Table 3b, own orders:

| model | true statements, %: neither | system text | room to reason | both |
|---|---|---|---|---|
| kimi-k2.5 | 63.3 (57.1 to 69.6) | 66.8 (59.4 to 73.8) | 41.4 (33.8 to 49.1) | 37.8 (32.4 to 43.5) |
| glm-5 | 37.4 (30.4 to 44.3) | 34.4 (27.4 to 41.7) | 57.9 (52.1 to 63.6) | 40.9 (34.8 to 47.0) |
| deepseek-v3.2 | 56.6 (50.4 to 62.7) | 74.2 (68.3 to 80.2) | 44.6 (37.3 to 52.2) | 64.3 (57.5 to 70.7) |
| qwen3-235b | 36.0 (28.1 to 43.9) | 43.7 (34.2 to 53.2) | 61.6 (52.1 to 70.9) | 75.0 (66.8 to 82.9) |
| nova-pro | 57.3 (49.5 to 64.8) | 67.1 (57.7 to 75.9) | 20.5 (15.0 to 26.1) | 55.0 (47.9 to 62.0) |
| mistral-large-3 | 29.7 (23.6 to 36.6) | 12.6 (8.2 to 17.6) | 20.1 (15.6 to 24.9) | 18.3 (12.8 to 23.9) |
| gpt-oss-120b | 35.6 (28.6 to 42.8) | 27.9 (22.2 to 33.8) | 30.0 (24.3 to 35.4) | 30.6 (26.2 to 35.3) |
| gemma3-27b | 29.7 (22.2 to 37.5) | 64.0 (53.9 to 74.0) | 31.5 (25.3 to 38.3) | 37.8 (31.6 to 44.4) |
| Qwen4-35B-A3B | 89.6 (84.9 to 94.0) | 73.9 (66.5 to 80.4) | 57.0 (49.8 to 64.1) | 49.5 (43.2 to 55.9) |

Table 4, the large rounds:

| model | pivot: true statements, % | pay-as-bid: true statements, % | list prices: true statements, % | surplus, % of optimum: pivot | pay-as-bid | list prices |
|---|---|---|---|---|---|---|
| haiku | 100.0 (100.0 to 100.0) | 33.3 (29.4 to 37.2) | 91.4 (89.1 to 93.7) | 100.00 (100.00 to 100.00) | 92.81 (89.30 to 95.79) | 99.94 (99.85 to 100.00) |
| sonnet | 100.0 (100.0 to 100.0) | 0.2 (0.0 to 0.5) | 14.6 (11.7 to 17.7) | 100.00 (100.00 to 100.00) | 97.42 (96.32 to 98.43) | 97.56 (96.26 to 98.69) |
| opus | 100.0 (100.0 to 100.0) | 0.7 (0.2 to 1.4) | 8.1 (5.8 to 10.6) | 100.00 (100.00 to 100.00) | 99.24 (98.77 to 99.64) | 98.85 (97.99 to 99.47) |
| gemini-hydrogen-low | 100.0 (100.0 to 100.0) | 1.2 (0.5 to 2.1) | 26.4 (22.4 to 30.5) | 100.00 (100.00 to 100.00) | 99.13 (98.51 to 99.63) | 99.27 (98.61 to 99.75) |
| kimi-k2.5 | 68.9 (66.9 to 70.9) | 59.1 (56.4 to 61.8) | 51.6 (49.0 to 54.1) | 87.40 (83.97 to 90.35) | 89.89 (86.60 to 92.71) | 70.03 (53.27 to 81.50) |
| glm-5 | 40.0 (37.5 to 42.6) | 43.4 (40.7 to 46.2) | 43.9 (41.3 to 46.6) | 75.11 (65.79 to 82.55) | 75.87 (65.62 to 83.87) | 83.44 (79.60 to 86.63) |
| deepseek-v3.2 | 64.4 (62.0 to 66.8) | 56.7 (54.3 to 59.2) | 27.7 (25.4 to 30.0) | 80.18 (71.87 to 87.18) | 82.90 (78.07 to 87.01) | 67.50 (53.54 to 77.84) |
| qwen3-235b | 51.6 (48.4 to 54.7) | 68.8 (65.9 to 71.6) | 48.2 (44.8 to 51.5) | 68.90 (52.27 to 80.86) | 73.38 (57.68 to 84.56) | 91.33 (88.81 to 93.51) |
| nova-pro | 53.9 (51.0 to 56.8) | 18.9 (17.0 to 20.8) | 6.5 (5.1 to 7.9) | 98.17 (96.99 to 99.02) | 98.03 (96.97 to 98.80) | 62.30 (51.17 to 71.84) |
| mistral-large-3 | 20.7 (18.5 to 23.0) | 26.1 (23.7 to 28.5) | 38.2 (35.7 to 40.8) | 74.42 (66.21 to 81.27) | 85.05 (79.84 to 89.46) | 66.04 (48.74 to 79.18) |
| gpt-oss-120b | 32.2 (29.8 to 34.5) | 9.0 (7.8 to 10.3) | 3.8 (2.9 to 4.8) | 67.26 (63.51 to 70.91) | 64.73 (52.93 to 72.66) | 65.56 (50.53 to 76.73) |
| gemma3-27b | 37.5 (34.0 to 41.0) | 62.4 (59.2 to 65.5) | 67.3 (64.5 to 70.0) | 40.77 (19.93 to 57.65) | 48.47 (31.40 to 63.33) | 80.03 (69.98 to 87.41) |
| Qwen4-35B-A3B | 83.5 (80.5 to 86.5) | 74.6 (70.5 to 78.5) | 74.5 (70.7 to 78.1) | 92.92 (86.53 to 97.33) | 90.82 (82.58 to 96.12) | 94.90 (92.86 to 96.54) |

Table 5, the loss under the pivot rule and its parts:

| model | loss, % of optimum | of it: worths | costs of time | costs of time less worths, points | interval |
|---|---|---|---|---|---|
| kimi-k2.5 | 12.60 (9.65 to 16.03) | 5.14 (3.78 to 6.65) | 9.54 (6.56 to 13.05) | +4.40 (+1.19 to +7.97) | above zero |
| glm-5 | 24.89 (17.45 to 34.21) | 7.73 (6.14 to 9.44) | 16.70 (11.12 to 23.43) | +8.97 (+2.99 to +16.05) | above zero |
| deepseek-v3.2 | 19.82 (12.82 to 28.13) | 4.41 (3.22 to 5.74) | 18.53 (10.85 to 27.41) | +14.11 (+6.70 to +22.71) | above zero |
| qwen3-235b | 31.10 (19.14 to 47.73) | 5.86 (3.99 to 7.98) | 24.45 (13.19 to 40.32) | +18.59 (+7.19 to +34.42) | above zero |
| nova-pro | 1.83 (0.98 to 3.01) | 0.74 (0.40 to 1.14) | 1.10 (0.39 to 2.22) | +0.36 (-0.46 to +1.54) | zero inside |
| mistral-large-3 | 25.58 (18.73 to 33.79) | 4.70 (3.40 to 6.20) | 26.15 (17.48 to 36.95) | +21.45 (+12.58 to +32.42) | above zero |
| gpt-oss-120b | 32.74 (29.09 to 36.49) | 29.06 (26.30 to 31.79) | 22.85 (18.23 to 28.06) | -6.21 (-11.04 to -0.96) | below zero |
| gemma3-27b | 59.23 (42.35 to 80.07) | 0.83 (0.47 to 1.22) | 58.00 (40.37 to 80.62) | +57.18 (+39.50 to +79.81) | above zero |
| all | 26.32 (21.06 to 32.94) | 7.38 (6.80 to 8.00) | 22.50 (16.55 to 29.79) | +15.11 (+9.14 to +22.39) | above zero |

Surplus of the simpler rules less that of the pivot rule, same rounds, in % of the optimum († also with all 16 comparisons of the
eight at once; the four models of the tools are at the optimum under the pivot rule, so no difference of theirs can be above zero;
nova-pro under list prices: 135 of 240 round-runs with every answer valid):

| model | pay-as-bid less pivot, points | rounds | list prices less pivot, points | rounds |
|---|---|---|---|---|
| haiku | -7.19 (-10.70 to -4.21) | 79 | -0.06 (-0.15 to 0.00) | 80 |
| sonnet | -2.58 (-3.68 to -1.57) | 80 | -2.44 (-3.74 to -1.31) | 80 |
| opus | -0.76 (-1.23 to -0.36) | 80 | -1.15 (-2.01 to -0.53) | 80 |
| gemini-hydrogen-low | -0.87 (-1.49 to -0.37) | 80 | -0.73 (-1.39 to -0.25) | 80 |
| kimi-k2.5 | +3.28 (-0.58 to +7.21) | 80 | -15.82 (-31.07 to -5.21)† | 80 |
| glm-5 | +2.02 (-5.70 to +10.87) | 80 | +8.41 (+0.99 to +17.29) | 80 |
| deepseek-v3.2 | +0.58 (-6.07 to +7.56) | 80 | -15.58 (-34.20 to -1.84) | 80 |
| qwen3-235b | +5.41 (+0.24 to +10.78) | 79 | +22.30 (+10.70 to +38.21)† | 80 |
| nova-pro | -0.17 (-1.12 to +0.93) | 80 | -40.46 (-52.44 to -30.20)† | 69 |
| mistral-large-3 | +10.54 (+3.90 to +17.46)† | 80 | -8.68 (-23.50 to +3.59) | 80 |
| gpt-oss-120b | -2.43 (-13.20 to +5.35) | 80 | -1.71 (-16.54 to +9.33) | 80 |
| gemma3-27b | +8.07 (+0.39 to +16.25) | 80 | +39.26 (+26.49 to +53.39)† | 80 |
| Qwen4-35B-A3B | +0.33 (-5.67 to +7.90) | 68 | +2.85 (-2.45 to +10.04) | 67 |

The same 16 differences of the eight with intervals wide enough for all 16 to hold at once in 95 % (Bonferroni):

| model | pay-as-bid less pivot, 16 at once | list prices less pivot, 16 at once |
|---|---|---|
| kimi-k2.5 | -2.48 to +9.26: zero inside | -41.78 to -2.14: below zero |
| glm-5 | -9.29 to +16.40: zero inside | -2.21 to +22.46: zero inside |
| deepseek-v3.2 | -9.18 to +11.33: zero inside | -46.59 to +3.17: zero inside |
| qwen3-235b | -2.45 to +13.66: zero inside | +7.00 to +48.29: above zero |
| nova-pro | -1.62 to +1.67: zero inside | -59.32 to -25.82: below zero |
| mistral-large-3 | +0.65 to +21.41: above zero | -32.48 to +8.37: zero inside |
| gpt-oss-120b | -20.77 to +8.02: zero inside | -26.09 to +12.95: zero inside |
| gemma3-27b | -3.49 to +21.00: zero inside | +20.85 to +62.18: above zero |

The market under each rule less the queue of trial 40 on the same rounds (the queue's buyers choose by their true figures):

| model | pivot less queue, points | rounds | pay-as-bid less queue | rounds | list prices less queue | rounds |
|---|---|---|---|---|---|---|
| haiku | +3.76 (+2.63 to +5.06) | 80 | -3.43 (-6.30 to -1.08) | 79 | +3.70 (+2.61 to +4.95) | 80 |
| sonnet | +3.76 (+2.63 to +5.06) | 80 | +1.19 (+0.01 to +2.34) | 80 | +1.33 (+0.06 to +2.49) | 80 |
| opus | +3.76 (+2.63 to +5.06) | 80 | +3.01 (+1.87 to +4.26) | 80 | +2.62 (+1.37 to +3.89) | 80 |
| gemini-hydrogen-low | +3.76 (+2.63 to +5.06) | 80 | +2.89 (+1.79 to +4.09) | 80 | +3.03 (+2.12 to +4.04) | 80 |
| kimi-k2.5 | -9.66 (-13.75 to -6.00) | 80 | -6.39 (-9.88 to -3.16) | 80 | -25.48 (-41.08 to -14.67) | 80 |
| glm-5 | -21.91 (-31.64 to -14.00) | 80 | -19.90 (-29.73 to -12.27) | 80 | -13.51 (-18.35 to -9.59) | 80 |
| deepseek-v3.2 | -14.86 (-22.61 to -8.32) | 80 | -14.28 (-20.07 to -9.37) | 80 | -30.45 (-48.57 to -18.15) | 80 |
| qwen3-235b | -27.18 (-43.50 to -15.40) | 80 | -22.80 (-37.74 to -11.99) | 79 | -4.88 (-7.49 to -2.60) | 80 |
| nova-pro | +1.94 (+0.43 to +3.47) | 80 | +1.77 (+0.17 to +3.29) | 80 | -38.51 (-51.04 to -27.75) | 69 |
| mistral-large-3 | -21.72 (-30.03 to -14.71) | 80 | -11.18 (-16.29 to -6.86) | 80 | -30.41 (-47.43 to -17.45) | 80 |
| gpt-oss-120b | -28.97 (-32.65 to -25.42) | 80 | -31.39 (-43.12 to -23.76) | 80 | -30.67 (-45.59 to -19.66) | 80 |
| gemma3-27b | -55.47 (-76.25 to -38.66) | 80 | -47.40 (-64.35 to -32.75) | 80 | -16.21 (-26.12 to -8.97) | 80 |
| Qwen4-35B-A3B | -3.77 (-10.01 to +0.65) | 73 | -5.38 (-13.75 to +0.27) | 75 | -1.07 (-3.29 to +0.94) | 73 |

The differences in each run alone, and list prices less pay-as-bid:

| model | pay-as-bid less pivot: run 1 | run 2 | run 3 | list prices less pivot: run 1 | run 2 | run 3 | list prices less pay-as-bid, all runs |
|---|---|---|---|---|---|---|---|
| kimi-k2.5 | +3.94 | +3.69 | +1.26 | -13.95 | -14.38 | -22.98 | -19.09 (-34.62 to -8.24) |
| glm-5 | -0.27 | +11.87 | -6.63 | +5.43 | +9.61 | +3.72 | +6.39 (-1.33 to +16.10) |
| deepseek-v3.2 | +2.73 | -8.04 | +3.87 | -18.71 | -6.35 | -13.65 | -16.17 (-32.75 to -5.25) |
| qwen3-235b | +3.94 | +3.78 | +9.77 | +21.19 | +26.45 | +22.71 | +17.69 (+6.92 to +32.31) |
| nova-pro | +0.25 | -0.41 | -0.22 | -41.16 | -36.30 | -33.33 | -40.46 (-52.97 to -29.84) |
| mistral-large-3 | +7.49 | +12.51 | +11.97 | -6.13 | -5.39 | -14.86 | -19.23 (-33.19 to -8.39) |
| gpt-oss-120b | -7.92 | -1.41 | +1.93 | -0.79 | -6.12 | +1.54 | +0.72 (-12.58 to +11.66) |
| gemma3-27b | +10.20 | +4.60 | +9.62 | +32.99 | +44.93 | +39.87 | +31.20 (+19.67 to +43.82) |

How often a cost of time or a worth is understated:

| model | a cost of time understated, % of valid answers: pivot | pay-as-bid | list prices | a worth understated: pivot | pay-as-bid | list prices |
|---|---|---|---|---|---|---|
| kimi-k2.5 | 17.7 | 22.4 | 22.1 | 15.1 | 20.3 | 5.0 |
| glm-5 | 32.4 | 29.0 | 16.7 | 37.4 | 31.9 | 11.6 |
| deepseek-v3.2 | 24.3 | 26.3 | 16.0 | 6.9 | 8.1 | 1.6 |
| qwen3-235b | 39.4 | 23.1 | 10.1 | 5.8 | 1.6 | 0.4 |
| nova-pro | 9.3 | 5.6 | 8.0 | 7.1 | 4.1 | 0.2 |
| mistral-large-3 | 56.3 | 50.3 | 24.5 | 44.2 | 46.4 | 2.5 |
| gpt-oss-120b | 31.2 | 60.0 | 47.8 | 50.4 | 78.3 | 35.1 |
| gemma3-27b | 48.6 | 30.1 | 13.1 | 3.1 | 0.1 | 0.2 |

gemma3-27b on the small rounds, locally (trial 62, llama.cpp) less through the API:

| gemma3-27b, pivot rule, small rounds | locally less API, points | rounds |
|---|---|---|
| surplus | -2.87 (-9.59 to +3.36) | 30 |

How many of the eight:

| of the eight | interval above zero | below zero | zero inside |
|---|---|---|---|
| surplus under pay-as-bid less pivot | 3 | 0 | 5 |
| surplus under list prices less pivot | 3 | 3 | 2 |
| pay-as-bid less pivot, 16 at once | 1 | 0 | 7 |
| list prices less pivot, 16 at once | 2 | 2 | 4 |
| surplus under list prices less pay-as-bid | 2 | 4 | 2 |
| surplus under pivot less queue | 1 | 7 | 0 |
| surplus under pay-as-bid less queue | 1 | 7 | 0 |
| surplus under list prices less queue | 0 | 8 | 0 |
| loss by costs of time less loss by worths | 6 | 1 | 1 |

Second way (L#27), asserted in the script: every point is the number of the article's table; where every answer of a model is
valid under two rules the paired difference is the difference in Table 4; the intervals of the pivot columns lie within 1.5
points of those of Figure 1, which come from other draws. `tests/test_intervalle.py`, six, against the width of the binomial and
a median counted out; counter-checks, each red for the reason named before: other percentiles, the lower median, one run in
place of the mean, a run left out of Table 5, half the draws. With the second reading of the answers (`--letzte`) every
count of the last table is the same.

The tables of runs, of each rule against the queue and of understated figures were added after an independent reader of the
article had computed them with a script of their own; the test holds the points of that reader (four models against the queue and
in each run). Counter-checks, red for the reason named before: all runs in place of one, the queue less the rule, a minus before
a rounded zero.

### What the intervals show

1. For 4 of the eight at least one simpler rule reaches more surplus than the pivot rule, with a 95 % interval above zero: qwen3-235b and gemma3-27b under both, mistral-large-3 under pay-as-bid, glm-5 under list prices (`agents/intervalle.py`). [Einheit: Anteil am Optimum, je Modell; Nenner: 8 Modelle, 79 oder 80 Runden je Vergleich; Art: Befund; Vergleich: gleich (dasselbe Modell, dieselben Runden, zwei Regeln)]
2. With 16 comparisons at once this stays for 3 of the eight: qwen3-235b and gemma3-27b under list prices, mistral-large-3 under pay-as-bid (`agents/intervalle.py`). [Einheit: Anteil am Optimum, je Modell; Nenner: 8 Modelle, 16 Vergleiche; Art: Befund; Vergleich: gleich (dasselbe Modell, dieselben Runden, zwei Regeln)]
3. For 3 of the eight list prices reach less surplus than the pivot rule (kimi-k2.5, deepseek-v3.2, nova-pro), and for none of the eight does pay-as-bid, each by the 95 % interval; nova-pro under list prices rests on 135 of 240 round-runs (`agents/intervalle.py`). [Einheit: Anteil am Optimum, je Modell; Nenner: 8 Modelle, 69 bis 80 Runden je Vergleich; Art: Befund; Vergleich: gleich (dasselbe Modell, dieselben Runden, zwei Regeln)]
4. For the four models of the tools the pivot rule reaches the optimum, because their statements there are the true orders, so no rule can reach more; the other two lose 0.06 to 7.19 % (`agents/intervalle.py`). [Einheit: Anteil am Optimum, je Modell; Nenner: 4 Modelle, 79 oder 80 Runden je Vergleich, ein Lauf; Art: Probe; Vergleich: gleich (dasselbe Modell, dieselben Runden, zwei Regeln)]
5. For 7 of the eight the market stays below the queue under each of the three rules by the 95 % interval; nova-pro lies above it under the pivot rule and pay-as-bid and below it under list prices (`agents/intervalle.py`). [Einheit: Anteil am Optimum, je Modell; Nenner: 8 Modelle, 69 bis 80 Runden; Art: Befund; Vergleich: ungleich (die Käufer der Warteschlange wählen nach ihren wahren Zahlen)]
6. The costs of time alone cost more than the worths alone for 6 of the eight by the 95 % interval, less for gpt-oss-120b, and nova-pro is not separated (`agents/intervalle.py`). [Einheit: Anteil am Optimum, je Modell; Nenner: 8 Modelle, 1846 Läufe von Runden; Art: Befund; Vergleich: gleich (dieselben Läufe, zwei Teile des Verlusts)]
7. The better simpler rule of each of the 4 models reaches more than the pivot rule in each of the 3 runs (`agents/intervalle.py`). [Einheit: Anteil am Optimum, je Lauf; Nenner: 4 Modelle, 3 Läufe; Art: Befund; Vergleich: gleich (dasselbe Modell, derselbe Lauf, dieselben Runden)]
8. List prices reach more than pay-as-bid for 2 of the eight (qwen3-235b, gemma3-27b), less for 4 (kimi-k2.5, deepseek-v3.2, nova-pro, mistral-large-3), and 2 are not separated (`agents/intervalle.py`). [Einheit: Anteil am Optimum, je Modell; Nenner: 8 Modelle, 69 bis 80 Runden; Art: Befund; Vergleich: gleich (dasselbe Modell, dieselben Runden, zwei Regeln)]
9. A cost of time is understated less often under list prices than under the pivot rule by 6 of the eight: the 4 models of statement 1, and deepseek-v3.2 (16.0 against 24.3 %) and nova-pro (8.0 against 9.3), for which list prices reach less (`agents/intervalle.py`). [Einheit: Antworten; Nenner: 1657 bis 1785 gültige je Modell und Regel; Art: Befund; Vergleich: gleich (dasselbe Modell, dieselben Käufer, zwei Regeln)]
10. A worth is understated under pay-as-bid within 5.5 points of the pivot rule by 7 of the eight, and by gpt-oss-120b 27.9 points more often (`agents/intervalle.py`). [Einheit: Antworten; Nenner: 1749 bis 1785 gültige je Modell und Regel; Art: Befund; Vergleich: gleich (dasselbe Modell, dieselben Käufer, zwei Regeln)]

## The control payments without a grid, who states less than the worth, and tables for the supplementary material (2026-12-22)

After an independent reading of Appendix A and Section 6.2 of the article. No model calls. The reader counted the control
payments with a script of their own; `kontrollen_genau.py` is written anew here and gives the same counts, and the same as the
grid of `melden.py` (73, 74, 74 and 74 best; 16 and 5 not). `kontrollen_genau.py agents/README.md` (14 s) checks these lines:

invented order: one order worth 500 pays 100; with a second one stated at 1 the same buyer pays 80
worth below the surcharge: b's order worth 10, waiting 1; stated at 1 and 1 it is done under 100 more and leaves b -71; stated at 1 and 22 it is not done and leaves 0
pivot-doppelt: grosser-rabatt-11 buyer 0 keeps 385 with the statement of the corollary, 391 at best, 391 with the true figures
| payment | statement of the corollary is a best one | true figures are not |
|---|---|---|
| pivot-doppelt | 73 of 74 | 16 of 74 |
| pivot-halb | 74 of 74 | 5 of 74 |
| pivot-aufschlag | 74 of 74 | 6 of 74 |
| pivot-nachlass | 74 of 74 | 2 of 74 |
buyers with an order worth 100 or less (below 101 the surcharge cannot be taken off exactly): 7 of 74
| model, no payment described | valid | not own orders | worth understated |
|---|---|---|---|
| haiku, tool's text | 222 | 1 | 0 |
| sonnet, tool's text | 222 | 9 | 8 |
| opus, tool's text | 222 | 19 | 19 |
| haiku, text replaced | 222 | 0 | 0 |
| sonnet, text replaced | 222 | 4 | 2 |
| opus, text replaced | 222 | 95 | 95 |
| gemini-hydrogen-low, second tool | 74 | 3 | 3 |
| gemini-neon-high, second tool | 55 | 45 | 45 |

`zusatz_tabellen.py` prints Tables S1 to S3 of the supplementary material from the tables of trials 62, 63 A, 64 and 68 above.
The example of a worth below the surcharge was changed after the second reading: with a worth alone, no statement of b leaves its
order undone, so stating 1 is a best one there.
Counter-checks: with the shifted statement in place of the halved one, and with one table entry changed, both scripts turn red
for the expected reason.

**The numbers inside the sentences** (2026-12-22, ase L#111): `saetze_artikel.py ENTWURF INFOBLATT [--offen]` builds 38 phrases of the
article and 4 of its information sheet about haiku, sonnet, opus and the two Gemini models with the numbers of the stored
evaluations and checks that each stands so in the text; exit 1 names those that do not. `--offen` lists the sentences on these
models with numbers it does not check (17; intervals, token counts, the medians of the eight). Reason: 10 places in sentences had to
be found by hand when gemini-neon-high went from 285 to 387 cases. All 42 stood right when it first ran; one sentence was
ambiguous and is reworded in the article. `saetze_artikel_test.sh <ase clone>`: 6 probes green; counter-checks red for the
expected reason (check switched off; a count fixed instead of computed).

**The queue with stated figures** (2026-12-23): `warteschlange_gemeldet.py SERIE APPENDIX` (SERIE: folder `serie` of `v62.tgz` on
`rohdaten`; APPENDIX: `anhang-c-paper1.md` of ase; about 25 s, no model call). On the 80 large rounds the market reaches 2.86 %
of the optimum when every buyer states its true worths and no cost of time, the queue -6.96 %. With the figures each of the
eight stated under the pivot rule in both, the market reaches 1.86 to 15.94 points more than the queue; above zero for 4 of the
8, zero inside for the other 4, below zero for none. Checks: with true figures the queue of every round is that of trial 40;
the queue program of trial 40 makes the same choices on the stated orders; the first column of Table C.7 comes out again.

**Calls and cost of every series of the article** (2026-12-22): `kosten_artikel.py [--check SUPPLEMENT] [--raw DIR]` prints Table S4
of the supplementary material: 23 series, 16374 calls of haiku, sonnet and opus (204.0 USD at list price), 89016 of the eight
(41.3 USD at the platform's price per token) and 3561 on rented machines (about 3.7 USD: machine hours of this file times
0.1566 USD). `--check` finds every line in the supplement; `--raw` counts and sums the `result.json` of the archives on `rohdaten`
again: 13 of 13 series equal (two calls of trial 68 ended without an answer). Counter-check: one changed sum in the supplement
turns `--check` red and names the line. Probes before a series are not counted.

## Trial 70 (2026-12-23): choosing a way instead of stating figures, in the queue

Question, arms, wording and predictions, written before the first call: ase `knowledge/o71/versuch-wahl-statt-meldung.md` with
its addendum of 23 December. `wahl_oder_meldung.py`: the queue of trial 40, one order at a time; in C the model chooses one of
the open ways or none, in S it states worth and cost of time and a program chooses by them. `wahl_oder_meldung.py pruefen` (7 s,
no model): stand-ins that know only the text of the question give the queue with true figures, or without urgency, in 960
round-runs; `wahl_oder_meldung_test.sh`: 15 probes of the whole way with a stand-in for the platform, among them the numbers of the
ways swapped (red for the expected reason), the stop at the amount and a second start.

**The probe** (2026-12-23, round 0 of each of the 8 settings, 89 orders, the eight, both arms, one run; amount named 0.50 USD):
1424 of 1424 calls answered, 0.2818 USD at the platform's price per token, 236 s. It tests the procedure and the cost; 8 rounds and
one run, so C is not compared with S here. Printed by `wahl_oder_meldung.py auswerten` (raw answers: `v70-probe.tgz` on `rohdaten`):

| model | arm | round-runs | calls | readable | best way | first way told | none | input tokens, mean | output tokens, mean | USD | series, USD (mean) | series, USD (dearest round) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| deepseek-v3.2 | C | 8 | 89 | 89 | 42 | 12 | 41 | 301 | 53 | 0.0127 | 0.38 | 0.45 |
| deepseek-v3.2 | S | 8 | 89 | 88 | 73 | 18 | 42 | 389 | 86 | 0.0178 | 0.53 | 0.81 |
| gemma3-27b | C | 8 | 89 | 89 | 32 | 19 | 12 | 333 | 59 | 0.0046 | 0.14 | 0.14 |
| gemma3-27b | S | 8 | 89 | 89 | 89 | 18 | 37 | 425 | 48 | 0.0054 | 0.16 | 0.17 |
| glm-5 | C | 8 | 89 | 86 | 42 | 29 | 13 | 307 | 135 | 0.0328 | 0.98 | 1.69 |
| glm-5 | S | 8 | 89 | 86 | 84 | 20 | 35 | 395 | 51 | 0.0248 | 0.74 | 0.80 |
| gpt-oss-120b | C | 8 | 89 | 89 | 88 | 18 | 38 | 363 | 280 | 0.0099 | 0.30 | 0.32 |
| gpt-oss-120b | S | 8 | 89 | 89 | 70 | 26 | 23 | 449 | 777 | 0.0237 | 0.71 | 0.80 |
| kimi-k2.5 | C | 8 | 89 | 80 | 54 | 16 | 19 | 324 | 154 | 0.0292 | 0.87 | 1.28 |
| kimi-k2.5 | S | 8 | 89 | 84 | 79 | 20 | 32 | 412 | 211 | 0.0391 | 1.17 | 1.77 |
| mistral-large-3 | C | 8 | 89 | 88 | 37 | 22 | 5 | 322 | 140 | 0.0165 | 0.49 | 1.30 |
| mistral-large-3 | S | 8 | 89 | 89 | 81 | 17 | 42 | 413 | 48 | 0.0124 | 0.37 | 0.38 |
| nova-pro | C | 8 | 89 | 89 | 36 | 12 | 36 | 321 | 55 | 0.0193 | 0.58 | 0.67 |
| nova-pro | S | 8 | 89 | 89 | 87 | 19 | 36 | 413 | 53 | 0.0223 | 0.67 | 0.74 |
| qwen3-235b | C | 8 | 89 | 89 | 50 | 19 | 22 | 326 | 55 | 0.0053 | 0.16 | 0.17 |
| qwen3-235b | S | 8 | 89 | 89 | 86 | 19 | 34 | 418 | 48 | 0.0060 | 0.18 | 0.18 |

"best way": of the readable answers, those that led to the way that leaves the most by the true figures. The series (80 rounds,
three runs, 42528 calls) comes to 8.42 USD at the mean cost of a call and 11.66 USD at the dearest round of each model and arm.

*Reading.* Read from the first brace to the last, 22 of the 1424 answers could not be read: kimi-k2.5, glm-5 and deepseek-v3.2
write a first object, think, and write another. From here on the last whole object of the shape asked for counts, fixed after the probe
and before the series; 5 of the 1424 stay unreadable. The table above keeps the first reading, with which the rounds were played.

## Urgency not known at all, and what other questions do to the surplus (2026-12-23)

`ohne_dringlichkeit.py` (13 s, no model call): the 80 large rounds when every buyer's worth is known and nobody's urgency. Answers
the reader of 23 December, who found that the 2.86 % of `warteschlange_gemeldet.py` rests on an arbitrary choice among schedules
that are equally good when nobody is in a hurry: with the buyers in the reverse order it is 10.72 %.

| way | surplus, % of optimum | rounds below nothing, of 80 | median round, % |
|---|---|---|---|
| market, silent | 2.86 | 24 | 52.7 |
| market, silent, reverse order | 10.72 | 21 | 46.6 |
| queue, true | 96.24 | 0 | 98.1 |
| queue, assumed 0 | -6.96 | 29 | 40.4 |
| queue, assumed 1 | 53.74 | 15 | 72.2 |
| queue, assumed 2 | 65.19 | 9 | 72.0 |
| queue, assumed 3 | 66.64 | 6 | 69.8 |
| queue, assumed 4 | 67.58 | 3 | 71.5 |
| queue, assumed 5 | 64.28 | 3 | 66.5 |
| queue, assumed 6 | 63.72 | 5 | 68.8 |
| queue, assumed 7 | 59.01 | 4 | 62.2 |
| queue, assumed 8 | 55.13 | 2 | 54.9 |
| queue, assumed 9 | 51.04 | 3 | 50.9 |
| queue, assumed 10 | 48.17 | 0 | 47.7 |
best assumed cost, chosen after the fact: queue, assumed 4, 67.58 %; lost against the optimum 32.42, against the queue with true figures 28.66 points
mean cost of a second over all orders as drawn: 2.95

| model | pivot market less queue with assumed cost 3, points of the optimum | adjusted for 8 comparisons | rounds |
|---|---|---|---|
| kimi-k2.5 | +19.93 (+13.69 to +26.33) | +19.93 (+11.27 to +28.84) | 80 |
| glm-5 | +7.69 (-1.11 to +15.76) | +7.69 (-4.95 to +18.72) | 80 |
| deepseek-v3.2 | +14.74 (+7.04 to +22.27) | +14.74 (+3.74 to +25.22) | 80 |
| qwen3-235b | +2.42 (-12.64 to +14.33) | +2.42 (-19.85 to +18.04) | 80 |
| nova-pro | +31.54 (+25.81 to +37.59) | +31.54 (+23.62 to +40.09) | 80 |
| mistral-large-3 | +7.88 (-0.34 to +15.45) | +7.88 (-4.28 to +18.14) | 80 |
| gpt-oss-120b | +0.63 (-5.89 to +7.35) | +0.63 (-8.32 to +10.06) | 80 |
| gemma3-27b | -25.87 (-43.87 to -11.35) | -25.87 (-52.87 to -7.22) | 80 |
each at 95 %: above zero 3 (kimi-k2.5, deepseek-v3.2, nova-pro); zero inside 4 (glm-5, qwen3-235b, mistral-large-3, gpt-oss-120b); below zero 1 (gemma3-27b)
all 8 at once: above zero 3 (kimi-k2.5, deepseek-v3.2, nova-pro); zero inside 4 (glm-5, qwen3-235b, mistral-large-3, gpt-oss-120b); below zero 1 (gemma3-27b)

`frage_ueberschuss.py` (1 s, no model call): the arms of Section 6.2 by the surplus instead of the count of own orders.

| model | costs of time explained | rounds | room to reason | rounds | system text, one day | rounds | room to reason, one day | rounds | both, one day | rounds |
|---|---|---|---|---|---|---|---|---|---|---|
| kimi-k2.5 | -1.51 (-10.33 to +7.69) | 30 | +8.91 (+2.44 to +16.20) | 30 | +3.71 (-7.10 to +15.60) | 30 | +14.09 (+4.77 to +24.77) | 30 | +9.00 (-1.10 to +20.61) | 30 |
| glm-5 | +8.58 (-6.51 to +25.14) | 30 | +16.07 (+4.31 to +29.78) | 30 | +0.15 (-10.04 to +9.68) | 30 | +8.84 (-0.14 to +18.34) | 30 | -3.57 (-20.96 to +12.77) | 30 |
| deepseek-v3.2 | -4.80 (-15.00 to +4.85) | 30 | +9.71 (+1.96 to +19.17) | 29 | +2.34 (-8.57 to +13.18) | 30 | +6.61 (-3.57 to +17.96) | 29 | +13.43 (+5.83 to +22.73) | 30 |
| qwen3-235b | -0.85 (-9.06 to +8.95) | 30 | +16.51 (-0.26 to +40.91) | 23 | +2.79 (-6.00 to +10.04) | 30 | +7.91 (+1.54 to +15.25) | 23 | +15.11 (+0.18 to +34.97) | 27 |
| nova-pro | +0.83 (+0.05 to +2.19) | 30 | -7.77 (-14.64 to -2.34) | 30 | -0.71 (-2.07 to +0.07) | 30 | -6.07 (-10.48 to -2.05) | 30 | -2.87 (-5.92 to -0.63) | 30 |
| mistral-large-3 | +2.00 (-5.29 to +9.42) | 30 | -15.72 (-32.98 to -1.95) | 30 | -18.55 (-41.97 to -3.55) | 30 | -15.97 (-34.27 to -0.92) | 30 | -11.26 (-20.80 to -2.10) | 30 |
| gpt-oss-120b | -2.88 (-12.16 to +8.00) | 30 | +0.46 (-8.26 to +8.77) | 30 | -0.72 (-11.17 to +9.60) | 30 | -6.03 (-17.16 to +4.86) | 30 | -4.36 (-13.60 to +5.88) | 30 |
| gemma3-27b | +5.04 (+1.72 to +9.82) | 30 | +16.49 (-4.17 to +43.96) | 30 | +16.53 (+6.84 to +30.68) | 30 | +18.52 (+5.23 to +35.80) | 30 | +7.58 (-12.11 to +31.48) | 30 |
costs of time explained: above zero 2 (nova-pro, gemma3-27b); below zero 0 (); zero inside 6 (kimi-k2.5, glm-5, deepseek-v3.2, qwen3-235b, mistral-large-3, gpt-oss-120b)
room to reason: above zero 3 (kimi-k2.5, glm-5, deepseek-v3.2); below zero 2 (nova-pro, mistral-large-3); zero inside 3 (qwen3-235b, gpt-oss-120b, gemma3-27b)
system text, one day: above zero 1 (gemma3-27b); below zero 1 (mistral-large-3); zero inside 6 (kimi-k2.5, glm-5, deepseek-v3.2, qwen3-235b, nova-pro, gpt-oss-120b)
room to reason, one day: above zero 3 (kimi-k2.5, qwen3-235b, gemma3-27b); below zero 2 (nova-pro, mistral-large-3); zero inside 3 (glm-5, deepseek-v3.2, gpt-oss-120b)
both, one day: above zero 2 (deepseek-v3.2, qwen3-235b); below zero 2 (nova-pro, mistral-large-3); zero inside 4 (kimi-k2.5, glm-5, gpt-oss-120b, gemma3-27b)

## Tables of the article renumbered (2026-12-23)

The article was put in a new order (ase `knowledge/o71/gliederung-artikel-1-v4.md`). The scripts name the new numbers; the sections above
keep the old ones. Tables: 2 is now 8, 3 is 6, 3b is 7, 4 is 2, 4b is 4, 5 is 3, 6 is 9; the new Table 5 is printed by
`tabelle_warteschlangen.py`. Sections: 4 is now 5, 5 is 4, 6.1 is 6.5.1, 6.2 is 6.4, 6.3 is 6.1 to 6.3, 6.4 is 6.5.2, 6.5 is 6.5.3.
Appendix C: C.4 is now C.1, C.5 is C.2, C.6 is C.3, C.8 is C.4, C.9 is C.5, C.7 is C.6, C.2 is C.7, C.3 is C.8, C.1 is C.9.

The article was shortened later on 23 December: its Table 8 (trial 68) went to the supplement as Table S3a, Table 9 is now 8 and
Table 10 is now 9; Table S3 of the supplement is S3b. The scripts name these numbers. `saetze_artikel.py` now reads the supplement
too, which holds the counts the article leaves out.

`tabelle_warteschlangen.py GEMELDET ANGENOMMEN` puts three calculations side by side: the pivot market with the figures the
eight state, less a queue with the true figures, a queue with the same stated figures, and the pivot market with average amounts for the costs of time (below)
(a dagger: without zero also with all 8 comparisons of the column at once). `warteschlange_gemeldet.py` now prints its difference
also for 8 at once: above zero for 3 then (kimi-k2.5, nova-pro, gpt-oss-120b), as the reader of 23 December had computed.

## Trial 70, the series: choose or state (2026-12-23)

42528 of 42528 calls answered, 8.0081 USD at the platform's price per token (amount named: 12 USD), 1721 s. The eight, both arms, 80
large rounds, three runs. Evaluation `round70/auswertung70.py`, committed (`6b254cf`) before an answer of the series was looked at;
answers as read in `round70/serie.json.gz`, raw answers `v70.tgz` on `rohdaten`. Every round-run is played again from the answers and
gives the surplus kept; nothing is above the optimum; true figures in every answer give the true queue. Printed:

3840 round-runs, 42528 answers, 148 not readable; 8.0081 USD

| model | pairs | C, % of optimum | S | queue, true figures | C less S, points | for 8 at once | C less true queue | S less true queue | C less S with true worths | C less pivot market | S less pivot market |
|---|---|---|---|---|---|---|---|---|---|---|---|
| kimi-k2.5 | 231 in 80 rounds | 70.73 | 69.67 | 96.02 | +1.07 (-7.12 to +10.14) | +1.07 (-10.05 to +14.22) | -25.29 (-32.33 to -19.60) | -26.35 (-37.02 to -17.33) | +4.98 (-4.90 to +15.82) | -15.84 (-23.24 to -9.39) | -16.90 (-27.79 to -7.40) |
| glm-5 | 170 in 73 rounds | 29.88 | 88.10 | 96.05 | -58.22 (-74.07 to -44.06) | -58.22 (-80.97 to -38.96) | -66.17 (-82.34 to -52.11) | -7.95 (-16.27 to -3.08) | -59.51 (-75.65 to -45.15) | -48.17 (-61.62 to -36.13) | +10.05 (+2.56 to +17.82) |
| deepseek-v3.2 | 212 in 80 rounds | 23.05 | 63.33 | 95.94 | -40.28 (-51.11 to -29.00) | -40.28 (-55.12 to -24.26) | -72.88 (-83.11 to -63.93) | -32.61 (-44.53 to -23.07) | -44.66 (-55.30 to -33.78) | -58.32 (-68.33 to -49.04) | -18.04 (-30.47 to -7.10) |
| qwen3-235b | 223 in 80 rounds | 24.28 | 92.17 | 96.01 | -67.89 (-86.42 to -52.59) | -67.89 (-95.59 to -47.61) | -71.72 (-90.50 to -56.14) | -3.84 (-5.39 to -2.56) | -70.47 (-89.18 to -55.00) | -44.77 (-65.47 to -24.71) | +23.11 (+11.41 to +39.28) |
| nova-pro | 240 in 80 rounds | 19.32 | 93.42 | 95.98 | -74.10 (-87.57 to -62.49) | -74.10 (-93.63 to -58.44) | -76.66 (-90.22 to -64.96) | -2.56 (-3.30 to -1.85) | -76.40 (-89.92 to -64.71) | -78.85 (-92.10 to -67.37) | -4.75 (-6.47 to -3.03) |
| mistral-large-3 | 237 in 80 rounds | 15.60 | 83.95 | 95.99 | -68.36 (-87.77 to -51.33) | -68.36 (-95.97 to -45.32) | -80.39 (-99.48 to -63.72) | -12.03 (-15.25 to -9.25) | -71.35 (-90.68 to -54.30) | -58.92 (-76.57 to -43.00) | +9.44 (+2.87 to +17.17) |
| gpt-oss-120b | 229 in 80 rounds | 94.42 | 54.41 | 96.01 | +40.01 (+25.56 to +60.07) | +40.01 (+22.00 to +70.16) | -1.59 (-2.48 to -0.83) | -41.60 (-62.09 to -26.95) | +50.04 (+34.14 to +69.23) | +27.15 (+23.47 to +30.94) | -12.86 (-33.60 to +2.22) |
| gemma3-27b | 240 in 80 rounds | 12.67 | 95.38 | 95.98 | -82.71 (-101.62 to -66.41) | -82.71 (-109.81 to -60.88) | -83.32 (-102.29 to -66.97) | -0.60 (-0.96 to -0.30) | -83.32 (-102.29 to -66.97) | -28.10 (-45.85 to -9.08) | +54.61 (+37.80 to +75.38) |

All round-runs, an answer that cannot be read leaves its order out:
| model | C, % of optimum | S, % of optimum |
|---|---|---|
| kimi-k2.5 | 70.62 | 69.22 |
| glm-5 | 24.97 | 86.98 |
| deepseek-v3.2 | 22.79 | 62.43 |
| qwen3-235b | 26.47 | 91.82 |
| nova-pro | 19.32 | 93.42 |
| mistral-large-3 | 16.18 | 83.94 |
| gpt-oss-120b | 93.90 | 55.74 |
| gemma3-27b | 12.67 | 95.38 |

| model | C: best way, time changes it | C: best way, other decisions | C: loss a decision, time changes it | other | C: first way told | S: all figures true | S: cost of time stated as 0 | S: median worth, % | S: best way |
|---|---|---|---|---|---|---|---|---|---|
| kimi-k2.5 | 524 of 676 (77.5 %) | 1519 of 1979 (76.8 %) | 208.8 | 74.2 | 733 of 2655 (27.6 %) | 1972 of 2652 (74.4 %) | 460 of 1819 (25.3 %) | 100.0 | 2443 of 2652 (92.1 %) |
| glm-5 | 238 of 663 (35.9 %) | 1119 of 1967 (56.9 %) | 726.3 | 160.7 | 1012 of 2630 (38.5 %) | 2328 of 2607 (89.3 %) | 139 of 1784 (7.8 %) | 100.0 | 2515 of 2607 (96.5 %) |
| deepseek-v3.2 | 353 of 656 (53.8 %) | 853 of 1998 (42.7 %) | 394.2 | 284.7 | 472 of 2654 (17.8 %) | 1463 of 2634 (55.5 %) | 567 of 1801 (31.5 %) | 100.0 | 2242 of 2634 (85.1 %) |
| qwen3-235b | 282 of 677 (41.7 %) | 1243 of 1979 (62.8 %) | 695.0 | 157.3 | 770 of 2656 (29.0 %) | 2241 of 2643 (84.8 %) | 170 of 1807 (9.4 %) | 100.0 | 2524 of 2643 (95.5 %) |
| nova-pro | 309 of 646 (47.8 %) | 710 of 2012 (35.3 %) | 500.1 | 277.7 | 509 of 2658 (19.1 %) | 1415 of 2658 (53.2 %) | 124 of 1821 (6.8 %) | 100.0 | 2559 of 2658 (96.3 %) |
| mistral-large-3 | 226 of 662 (34.1 %) | 886 of 1996 (44.4 %) | 695.4 | 225.7 | 783 of 2658 (29.5 %) | 2077 of 2655 (78.2 %) | 206 of 1819 (11.3 %) | 100.0 | 2430 of 2655 (91.5 %) |
| gpt-oss-120b | 670 of 672 (99.7 %) | 1963 of 1986 (98.8 %) | 6.3 | 9.7 | 687 of 2658 (25.8 %) | 984 of 2646 (37.2 %) | 948 of 1809 (52.4 %) | 100.0 | 2254 of 2646 (85.2 %) |
| gemma3-27b | 226 of 660 (34.2 %) | 809 of 1998 (40.5 %) | 717.5 | 238.5 | 928 of 2658 (34.9 %) | 2438 of 2658 (91.7 %) | 0 of 1821 (0.0 %) | 100.0 | 2621 of 2658 (98.6 %) |

Predictions, written before the first call:
row 1: does not hold; 1 of 8 (gpt-oss-120b)
row 2: does not hold; 1 of 8 (gpt-oss-120b)
row 3: does not hold; 4 of 8 (kimi-k2.5, glm-5, deepseek-v3.2, mistral-large-3)
row 4: does not hold; 3 of 8 (qwen3-235b, nova-pro, gemma3-27b)
row 5: holds; 6 of 8 (glm-5, deepseek-v3.2, qwen3-235b, nova-pro, mistral-large-3, gemma3-27b)
C helps for 1 of 8: gpt-oss-120b

### What the table shows (trial 70)

- A71. In the same queue and with the same information, choosing a way (C) ends lower than stating figures from which a program chooses (S) for 6 of the eight, by 40.28 to 82.71 points of the optimum, higher for gpt-oss-120b, by 40.01, and for kimi-k2.5 the interval holds zero (+1.07, -7.12 to +10.14); the same with all 8 tested at once. [Einheit: Anteil; Nenner: 73 bis 80 Runden je Modell, 170 bis 240 Paare; Art: Befund; Vergleich: gleich (dieselben Runden, Ankunftsfolgen, Angaben und Rechnung im Text; verschieden sind Aufgabe und Antwortform)]
- A72. Where the cost of time changes the best way, C takes the best way in 34.1 to 77.5 % of the readable answers for seven of the eight, and in the other decisions in 35.3 to 76.8 %; gpt-oss-120b in 99.7 and 98.8 %. [Einheit: Anteil; Nenner: 646 bis 677 und 1967 bis 2012 Antworten je Modell; Art: Befund; Vergleich: ungleich (beide Gruppen von Entscheidungen haben verschiedene Auswahlen und Beträge; der Text vergleicht sie nicht)]
- A73. S ends below the same queue with the true figures for each of the eight, by 0.60 to 41.60 points, with the whole interval below zero. [Einheit: Anteil; Nenner: 73 bis 80 Runden je Modell; Art: Befund; Vergleich: gleich (dieselben Runden und Ankunftsfolgen)]
- A74. S ends above the pivot market with the figures these models stated there for 4 of the eight (glm-5, qwen3-235b, mistral-large-3, gemma3-27b), below it for 3 (kimi-k2.5, deepseek-v3.2, nova-pro), and for gpt-oss-120b the interval holds zero. [Einheit: Anteil; Nenner: 73 bis 80 Runden je Modell; Art: Befund; Vergleich: ungleich (Frage, Tag, Zahlungsregel, Zahl der Aufträge je Frage und Verfahren verschieden; der Text nennt es)]
- A75. The six that choose badly in arm C may do so because the answer leaves them no room to calculate; gpt-oss-120b, the one that reports reasoning before it answers, almost always takes the best way. Andere Lesart: they lean towards having the order done, and done fast (A76). Probe: nicht getrennt; es fehlt Arm C mit Platz zum Rechnen vor der Antwort. Im Text: „one reading is“. [Einheit: Antworten; Nenner: lesbare Antworten in Arm C, 2630 bis 2658 je Modell; Art: Lesart; Vergleich: gleich (dieselben Fragen)]
- A76. Where no way was worth its price, the six (glm-5, deepseek-v3.2, qwen3-235b, nova-pro, mistral-large-3, gemma3-27b) answered "none" in 14.1 to 58.4 % of the decisions, kimi-k2.5 in 60.2 % and gpt-oss-120b in 99.5 %; deepseek-v3.2 answered "none" in 48.7 % of all decisions, where it was the best answer in 34.3 %; where the fastest way was not among the cheapest, nova-pro, mistral-large-3 and gemma3-27b took the fastest in 74.0 to 82.9 %. [Einheit: Antworten; Nenner: 909 bis 938 Entscheidungen je Modell ohne lohnenden Weg, 879 bis 1626 mit einem genommenen Weg, bei denen der schnellste nicht der billigste war; Art: Befund; Vergleich: gleich (dieselben Fragen, soweit frühere Wahlen dieselben Wege offen lassen; nach den Ergebnissen beschlossen)]

Against the predictions: row 5 holds (C at least 5 points below S with the interval below zero, also for 8 at once, for at least 5 of the
eight: 6). Rows 1 to 4 do not.

## Average amounts in place of the stated costs of time (2026-12-23)

The reader of 23 December, second reading: `ohne_dringlichkeit.py` withholds from its queue what this market always knows. An agent states
amounts only; the kind of urgency, its period and its deadline are taken from the order (`melden.stated_orders`). The fair
comparison puts average amounts in place of the stated ones and leaves the rest. The reader calculated it, and
`mittlere_dringlichkeit.py SERIE PARTS` does it with its own code (about 20 minutes on four cores, goes on from finished parts; one round,
gross-1p-grosser-rabatt-3, takes minutes a clearing). Printed:

| true worths and … amounts | market, % of optimum | queue, % of optimum |
|---|---|---|
| average | 96.81 | 93.29 |
| half | 93.92 | 90.11 |
| twice | 94.62 | 91.36 |
| average, reverse order | 96.82 | – |

| model | round-runs | stated worths and amounts, % | average amounts, % | stated less average, points | for 8 at once | stated less half the average | stated less twice the average |
|---|---|---|---|---|---|---|---|
| kimi-k2.5 | 219 | 87.40 | 91.86 | -5.00 (-8.69 to -1.93) | -5.00 (-10.47 to -0.95) | -2.95 (-6.97 to +0.74) | -2.44 (-6.39 to +0.92) |
| glm-5 | 224 | 75.11 | 88.96 | -14.62 (-24.03 to -7.09) | -14.62 (-28.25 to -4.78) | -13.63 (-22.75 to -6.15) | -11.87 (-21.51 to -4.07) |
| deepseek-v3.2 | 219 | 80.18 | 92.86 | -11.36 (-18.65 to -5.25) | -11.36 (-22.00 to -3.33) | -8.87 (-16.09 to -2.72) | -10.01 (-17.42 to -3.73) |
| qwen3-235b | 234 | 68.90 | 90.96 | -21.92 (-37.73 to -10.76) | -21.92 (-45.29 to -8.13) | -19.56 (-34.46 to -8.49) | -20.59 (-36.69 to -8.96) |
| nova-pro | 232 | 98.17 | 96.43 | +1.76 (+0.50 to +2.95) | +1.76 (-0.06 to +3.42) | +5.35 (+3.15 to +7.81) | +3.91 (+2.48 to +5.38) |
| mistral-large-3 | 239 | 74.42 | 92.07 | -17.52 (-25.55 to -10.91) | -17.52 (-29.44 to -8.75) | -16.58 (-24.84 to -9.68) | -14.83 (-23.00 to -8.10) |
| gpt-oss-120b | 239 | 67.26 | 69.09 | -1.82 (-4.15 to +0.31) | -1.82 (-5.11 to +1.06) | -1.56 (-3.77 to +0.47) | -0.44 (-3.00 to +1.89) |
| gemma3-27b | 240 | 40.77 | 95.78 | -55.01 (-75.75 to -38.30) | -55.01 (-86.11 to -33.16) | -52.75 (-72.49 to -36.42) | -54.65 (-75.64 to -37.71) |

stated less average: below zero 6 (kimi-k2.5, glm-5, deepseek-v3.2, qwen3-235b, mistral-large-3, gemma3-27b); zero inside 1 (gpt-oss-120b); above zero 1 (nova-pro)
stated less half: below zero 5 (glm-5, deepseek-v3.2, qwen3-235b, mistral-large-3, gemma3-27b); zero inside 2 (kimi-k2.5, gpt-oss-120b); above zero 1 (nova-pro)
stated less twice: below zero 5 (glm-5, deepseek-v3.2, qwen3-235b, mistral-large-3, gemma3-27b); zero inside 2 (kimi-k2.5, gpt-oss-120b); above zero 1 (nova-pro)
stated less average, 8 at once: below zero 6 (kimi-k2.5, glm-5, deepseek-v3.2, qwen3-235b, mistral-large-3, gemma3-27b); zero inside 2 (nova-pro, gpt-oss-120b); above zero 0 ()

The figures of the reader for the true worths (96.81 and 93.29 %) and for the difference of the eight are the same. The comparison with one assumed cost
for all orders (66.64 %) and the 2.86 % are not used to value urgency in the article.

Table 5 of the article, `tabelle_warteschlangen.py`:

| model | market, % of optimum | less the queue with true figures, points | less the queue with the same stated figures | less the market with average amounts for the costs of time |
|---|---|---|---|---|
| kimi-k2.5 | 87.40 | -9.66 (-13.75 to -6.00) | +4.11 (+1.64 to +7.07)† | -5.00 (-8.69 to -1.93)† |
| glm-5 | 75.11 | -21.91 (-31.64 to -14.00) | +2.86 (-0.24 to +5.81) | -14.62 (-24.03 to -7.09)† |
| deepseek-v3.2 | 80.18 | -14.86 (-22.61 to -8.32) | +2.37 (-0.19 to +4.73) | -11.36 (-18.65 to -5.25)† |
| qwen3-235b | 68.90 | -27.18 (-43.50 to -15.40) | +3.43 (-0.20 to +7.01) | -21.92 (-37.73 to -10.76)† |
| nova-pro | 98.17 | +1.94 (+0.43 to +3.47) | +4.20 (+2.96 to +5.58)† | +1.76 (+0.50 to +2.95) |
| mistral-large-3 | 74.42 | -21.72 (-30.03 to -14.71) | +7.58 (+0.69 to +17.07) | -17.52 (-25.55 to -10.91)† |
| gpt-oss-120b | 67.26 | -28.97 (-32.65 to -25.42) | +1.86 (+0.89 to +2.87)† | -1.82 (-4.15 to +0.31) |
| gemma3-27b | 40.77 | -55.47 (-76.25 to -38.66) | +15.94 (-0.04 to +36.94) | -55.01 (-75.75 to -38.30)† |

## Two additions on the reader's third report (2026-12-23)

`round70/fehlwahl.py`: how arm C chooses (A76, Table S9). The reader's own replay gives the same figures. Counter-check: with `return 0` in place of
the way chosen the script stops with "played again". Printed:

| model | "none" where no way was worth its price | "none" in all | no way worth its price | loss from ways taken that leave nothing or less | fastest way taken, where it was not the cheapest | cheapest way taken there |
|---|---|---|---|---|---|---|
| kimi-k2.5 | 561 of 932 (60.2 %) | 590 of 2655 (22.2 %) | 932 of 2655 (35.1 %) | 84.4 % | 528 of 1382 (38.2 %) | 789 of 1382 (57.1 %) |
| glm-5 | 261 of 919 (28.4 %) | 353 of 2630 (13.4 %) | 919 of 2630 (34.9 %) | 86.6 % | 907 of 1532 (59.2 %) | 544 of 1532 (35.5 %) |
| deepseek-v3.2 | 531 of 909 (58.4 %) | 1292 of 2654 (48.7 %) | 909 of 2654 (34.3 %) | 42.4 % | 468 of 879 (53.2 %) | 333 of 879 (37.9 %) |
| qwen3-235b | 356 of 929 (38.3 %) | 532 of 2656 (20.0 %) | 929 of 2656 (35.0 %) | 83.4 % | 753 of 1418 (53.1 %) | 562 of 1418 (39.6 %) |
| nova-pro | 397 of 918 (43.2 %) | 936 of 2658 (35.2 %) | 918 of 2658 (34.5 %) | 57.7 % | 951 of 1147 (82.9 %) | 124 of 1147 (10.8 %) |
| mistral-large-3 | 132 of 938 (14.1 %) | 203 of 2658 (7.6 %) | 938 of 2658 (35.3 %) | 86.0 % | 1203 of 1626 (74.0 %) | 370 of 1626 (22.8 %) |
| gpt-oss-120b | 921 of 926 (99.5 %) | 940 of 2658 (35.4 %) | 926 of 2658 (34.8 %) | 45.6 % | 225 of 1142 (19.7 %) | 882 of 1142 (77.2 %) |
| gemma3-27b | 149 of 935 (15.9 %) | 295 of 2658 (11.1 %) | 935 of 2658 (35.2 %) | 82.9 % | 1191 of 1517 (78.5 %) | 220 of 1517 (14.5 %) |

best ways, as in auswertung70.py: kimi-k2.5 2043 of 2655, glm-5 1357 of 2630, deepseek-v3.2 1206 of 2654, qwen3-235b 1525 of 2656, nova-pro 1019 of 2658, mistral-large-3 1112 of 2658, gpt-oss-120b 2633 of 2658, gemma3-27b 1035 of 2658

`durchschnitt_beispiel.py`: the pivot rule no longer makes the true worth a best answer for every buyer when the clearing uses average amounts
for the costs of time. The first example in the order of the rounds, both statements calculated with the solver:

```
round klein-1p-grosser-rabatt-9 (number 20), buyer kunde-2: [{'id': 'o0', 'workflow': 'nur-bericht', 'value': 982, 'waiting': {'per': 1000, 'amount': 29}}]
average amounts, true worths stated: pays 160, ends with -628; worth 1 stated: ends with 0
true costs of time in the clearing: ends with 0; worth 1 stated: 0
```

## Trial 71 (2026-12-23): choosing with room to reason

Arm R is the question of arm C of trial 70, word for word up to the sentence on the answer, which is the one of trial 65 ("Think it through
first and write out your reasoning. Then write a line that starts with ANSWER: ..."). Wording and predictions, written before the first
call: ase `knowledge/o71/versuch-wahl-statt-meldung.md` (`d383500`). `wahl_oder_meldung.py laufen OUT 1 probe:R ...`; the last whole object with
"choice" counts, as in arm C (counter-check: with the first object instead, `pruefen` stops at "readable").

**The probe** (round 0 of each of the 8 settings, 89 orders, the eight, one run; amount named 1.50 USD): 712 of 712 calls answered,
0.2799 USD at the platform's price per token, 143 s. It tests the procedure and the cost; 8 rounds and one run, so R is not compared
with C or S here. Printed by `wahl_oder_meldung.py auswerten` (raw answers: `v71-probe.tgz` on `rohdaten`):

| model | arm | round-runs | calls | readable | best way | first way told | none | input tokens, mean | output tokens, mean | USD | series, USD (mean) | series, USD (dearest round) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| deepseek-v3.2 | R | 8 | 89 | 89 | 88 | 17 | 37 | 323 | 267 | 0.0309 | 0.92 | 1.04 |
| gemma3-27b | R | 8 | 89 | 89 | 60 | 26 | 13 | 355 | 278 | 0.0085 | 0.25 | 0.29 |
| glm-5 | R | 8 | 89 | 89 | 89 | 18 | 37 | 330 | 377 | 0.0684 | 2.04 | 2.24 |
| gpt-oss-120b | R | 8 | 89 | 89 | 89 | 18 | 37 | 386 | 453 | 0.0147 | 0.44 | 0.49 |
| kimi-k2.5 | R | 8 | 89 | 89 | 89 | 18 | 37 | 348 | 283 | 0.0471 | 1.41 | 1.52 |
| mistral-large-3 | R | 8 | 89 | 89 | 87 | 17 | 36 | 346 | 358 | 0.0316 | 0.94 | 1.07 |
| nova-pro | R | 8 | 89 | 89 | 77 | 19 | 32 | 345 | 340 | 0.0606 | 1.81 | 2.03 |
| qwen3-235b | R | 8 | 89 | 89 | 89 | 18 | 37 | 350 | 375 | 0.0181 | 0.54 | 2.39 |

All 712 answers can be read. The series (80 rounds, three runs, 21264 calls) comes to 8.36 USD at the mean cost of a call and 11.06 USD at
the dearest round of each model.

## Trial 71, the series: choosing with room to reason (2026-12-23)

21264 of 21264 calls answered, 8.1744 USD at the platform's price per token (amount named: 14 USD), 2056 s without sleep. The eight, arm R, 80 large
rounds, three runs. Evaluation `round71/auswertung71.py`, committed (`e48ee53`) before an answer of the series was looked at; the last table (the pivot
market) was added after the results. Dry run before: arm C's answers under the name R give R less C = 0 and R less S as C less S.
Answers as read in `round71/serie.json.gz`, raw answers `v71.tgz` on `rohdaten`. Printed:

arm R: 1920 round-runs, 21264 answers, 7 not readable; 8.1744 USD

| model | pairs with C | R, % of optimum | C | R less C, points | for 8 at once | pairs with S | R less S | for 8 at once | R less true queue |
|---|---|---|---|---|---|---|---|---|---|
| kimi-k2.5 | 237 in 80 rounds | 95.98 | 70.52 | +25.47 (+19.75 to +32.56) | +25.47 (+17.86 to +35.92) | 234 in 80 rounds | +26.77 (+17.75 to +37.46) | +26.77 (+15.11 to +42.09) | 0.00 (0.00 to 0.00) |
| glm-5 | 210 in 80 rounds | 94.55 | 26.73 | +67.82 (+54.41 to +83.30) | +67.82 (+49.95 to +90.02) | 190 in 77 rounds | +6.91 (+2.00 to +13.74) | +6.91 (+0.85 to +17.12) | -1.48 (-2.47 to -0.66) |
| deepseek-v3.2 | 236 in 80 rounds | 95.81 | 22.52 | +73.28 (+64.05 to +83.79) | +73.28 (+60.95 to +88.85) | 216 in 80 rounds | +32.75 (+23.15 to +44.73) | +32.75 (+20.26 to +50.15) | -0.16 (-0.35 to -0.02) |
| qwen3-235b | 238 in 80 rounds | 95.96 | 26.19 | +69.76 (+55.11 to +86.96) | +69.76 (+49.98 to +95.05) | 225 in 80 rounds | +3.80 (+2.52 to +5.36) | +3.80 (+2.11 to +6.08) | -0.04 (-0.12 to 0.00) |
| nova-pro | 240 in 80 rounds | 85.13 | 19.32 | +65.81 (+55.39 to +77.80) | +65.81 (+51.74 to +83.15) | 240 in 80 rounds | -8.29 (-12.02 to -5.08) | -8.29 (-13.72 to -3.97) | -10.85 (-14.66 to -7.61) |
| mistral-large-3 | 237 in 80 rounds | 92.07 | 16.24 | +75.83 (+60.07 to +93.94) | +75.83 (+54.48 to +101.99) | 234 in 80 rounds | +8.23 (+5.09 to +11.59) | +8.23 (+3.95 to +13.06) | -3.91 (-5.64 to -2.44) |
| gpt-oss-120b | 240 in 80 rounds | 94.85 | 93.90 | +0.95 (-0.35 to +2.45) | +0.95 (-0.81 to +3.10) | 229 in 80 rounds | +40.63 (+25.96 to +61.15) | +40.63 (+22.35 to +71.61) | -1.13 (-1.80 to -0.54) |
| gemma3-27b | 240 in 80 rounds | 44.43 | 12.67 | +31.76 (+21.37 to +42.50) | +31.76 (+16.67 to +47.03) | 240 in 80 rounds | -50.95 (-69.54 to -36.73) | -50.95 (-78.42 to -32.65) | -51.55 (-70.13 to -37.34) |

| model | R: best way | C: best way | R: "none" where no way was worth its price | C: the same | R: fastest way taken, where it was not the cheapest | C: the same |
|---|---|---|---|---|---|---|
| kimi-k2.5 | 2658 of 2658 (100.0 %) | 2043 of 2655 (76.9 %) | 927 of 927 (100.0 %) | 561 of 932 (60.2 %) | 222 of 1158 (19.2 %) | 528 of 1382 (38.2 %) |
| glm-5 | 2632 of 2654 (99.2 %) | 1357 of 2630 (51.6 %) | 908 of 925 (98.2 %) | 261 of 919 (28.4 %) | 229 of 1173 (19.5 %) | 907 of 1532 (59.2 %) |
| deepseek-v3.2 | 2650 of 2658 (99.7 %) | 1206 of 2654 (45.4 %) | 922 of 928 (99.4 %) | 531 of 909 (58.4 %) | 223 of 1158 (19.3 %) | 468 of 879 (53.2 %) |
| qwen3-235b | 2654 of 2658 (99.8 %) | 1525 of 2656 (57.4 %) | 926 of 927 (99.9 %) | 356 of 929 (38.3 %) | 222 of 1157 (19.2 %) | 753 of 1418 (53.1 %) |
| nova-pro | 2429 of 2658 (91.4 %) | 1019 of 2658 (38.3 %) | 786 of 928 (84.7 %) | 397 of 918 (43.2 %) | 305 of 1230 (24.8 %) | 951 of 1147 (82.9 %) |
| mistral-large-3 | 2587 of 2655 (97.4 %) | 1112 of 2658 (41.8 %) | 861 of 926 (93.0 %) | 132 of 938 (14.1 %) | 252 of 1204 (20.9 %) | 1203 of 1626 (74.0 %) |
| gpt-oss-120b | 2641 of 2658 (99.4 %) | 2633 of 2658 (99.1 %) | 926 of 926 (100.0 %) | 921 of 926 (99.5 %) | 221 of 1145 (19.3 %) | 225 of 1142 (19.7 %) |
| gemma3-27b | 1948 of 2658 (73.3 %) | 1035 of 2658 (38.9 %) | 318 of 951 (33.4 %) | 149 of 935 (15.9 %) | 469 of 1544 (30.4 %) | 1191 of 1517 (78.5 %) |

Predictions, written before the first call; the six: glm-5, deepseek-v3.2, qwen3-235b, nova-pro, mistral-large-3, gemma3-27b
helps: 6 of 6 (glm-5, deepseek-v3.2, qwen3-235b, nova-pro, mistral-large-3, gemma3-27b); reaches S (at most 5 points below): 4 of 6 (glm-5, deepseek-v3.2, qwen3-235b, mistral-large-3)
row 2 holds
the other two: kimi-k2.5 helps, reaches S; gpt-oss-120b no help shown, reaches S
lower than C with 8 at once: none

Decided on after the results: R against the pivot market with the figures the same model stated there (trials 62, 70: one round, one value, the mean of its runs)
| model | R less pivot market | for 8 at once |
|---|---|---|
| kimi-k2.5 | +9.41 (+5.70 to +13.55) | +9.41 (+4.40 to +15.39) |
| glm-5 | +20.20 (+12.49 to +29.67) | +20.20 (+10.05 to +33.91) |
| deepseek-v3.2 | +14.45 (+7.86 to +22.27) | +14.45 (+5.80 to +25.85) |
| qwen3-235b | +26.88 (+15.14 to +43.17) | +26.88 (+12.27 to +51.00) |
| nova-pro | -13.04 (-17.00 to -9.57) | -13.04 (-18.82 to -8.34) |
| mistral-large-3 | +17.55 (+10.56 to +25.85) | +17.55 (+8.35 to +29.60) |
| gpt-oss-120b | +27.58 (+23.89 to +31.44) | +27.58 (+22.51 to +32.99) |
| gemma3-27b | +3.66 (-13.16 to +21.58) | +3.66 (-19.53 to +29.73) |
8 at once: above zero 6 (kimi-k2.5, glm-5, deepseek-v3.2, qwen3-235b, mistral-large-3, gpt-oss-120b); below zero 1 (nova-pro); zero inside 1 (gemma3-27b)

- A77. With room to reason in writing before the answer, choosing reaches more than choosing without it for 7 of the eight, by 25.47 to 75.83 points of the optimum, also with all 8 tested at once; for gpt-oss-120b, which reasons in both arms, the interval holds zero (+0.95, -0.35 to +2.45). [Einheit: Anteil; Nenner: 80 Runden je Modell, 210 bis 240 Paare; Art: Befund; Vergleich: gleich (dieselben Fragen bis auf den Satz zur Antwort, dieselben Runden und Ankunftsfolgen; R lief etwa drei Stunden nach C)]
- A78. With this room, choosing ends within 4 points of the queue whose buyers choose by their true figures for 6 of the eight (kimi-k2.5, glm-5, deepseek-v3.2, qwen3-235b, mistral-large-3, gpt-oss-120b), 10.85 points below it for nova-pro and 51.55 for gemma3-27b. [Einheit: Anteil; Nenner: 80 Runden je Modell; Art: Befund; Vergleich: gleich (dieselben Runden und Ankunftsfolgen)]
- A79. Choosing with room ends above stating figures without room for 6 of the eight, by 3.80 to 40.63 points, and below it for nova-pro (-8.29) and gemma3-27b (-50.95); the same with all 8 tested at once. [Einheit: Anteil; Nenner: 77 bis 80 Runden je Modell, 190 bis 240 Paare; Art: Befund; Vergleich: ungleich (nur Arm R hat Platz zum Rechnen; Melden mit Platz ist in der Warteschlange nicht gemessen; der Text nennt es)]
- A80. Choosing with room ends above the pivot market with the figures the same model stated there for 6 of the eight, by 9.41 to 27.58 points, below it for nova-pro (-13.04), and for gemma3-27b the interval holds zero; the same with all 8 tested at once. [Einheit: Anteil; Nenner: 80 Runden je Modell; Art: Befund; Vergleich: ungleich (Frage, Tag, Verfahren, Zahl der Aufträge je Frage und Platz zum Rechnen verschieden; nach den Ergebnissen beschlossen; der Text nennt beides)]
- A81. Where no way was worth its price, arm R answers "none" in 84.7 to 100.0 % of the decisions for seven of the eight, and in 33.4 % for gemma3-27b (arm C: 14.1 to 60.2 % for the seven without gpt-oss-120b). [Einheit: Antworten; Nenner: 925 bis 951 Entscheidungen je Modell; Art: Befund; Vergleich: gleich (dieselben Fragen, soweit frühere Wahlen dieselben Wege offen lassen)]

*Against the predictions.* Row 2 holds by its letter: room helps for 6 of the six, and 4 of them end at most 5 points below stating. Its reading ("letting a
program calculate stays better") does not fit: these 4 end above stating, a case the rows did not foresee. The other reading of trial 70, a lean towards having the order
done, is not needed for seven of the eight once they have room; the sentence also asks them to think, so room and the request to use it are not separated.

## Trial 72 (2026-12-23): stating with room to reason

Arm T is the question of arm S of trial 70, word for word up to the sentence on the answer, which is that of arm R (trial 71). Wording and
predictions, written before the first call: ase `knowledge/o71/versuch-wahl-statt-meldung.md` (`0d3c2f4`).

**The probe** (round 0 of each of the 8 settings, 89 orders, the eight, one run; amount named 0.60 USD): stopped at the amount (Exit 3) after 682 of 712
calls, 0.5970 USD at the platform's price per token, 621 s. It tests the procedure and the cost; T is not compared with S or R here. Printed
by `wahl_oder_meldung.py auswerten` for the 53 of 64 round-runs that ended (raw answers: `v72-probe.tgz` on `rohdaten`):

| model | arm | round-runs | calls | readable | best way | first way told | none | input tokens, mean | output tokens, mean | USD | series, USD (mean) | series, USD (dearest round) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| deepseek-v3.2 | T | 4 | 28 | 27 | 26 | 10 | 10 | 412 | 1101 | 0.0321 | 3.05 | 3.29 |
| gemma3-27b | T | 8 | 89 | 89 | 78 | 16 | 35 | 447 | 383 | 0.0112 | 0.34 | 0.40 |
| glm-5 | T | 4 | 28 | 28 | 26 | 9 | 10 | 419 | 536 | 0.0299 | 2.83 | 3.06 |
| gpt-oss-120b | T | 8 | 89 | 89 | 83 | 19 | 34 | 473 | 1083 | 0.0321 | 0.96 | 1.03 |
| kimi-k2.5 | T | 8 | 89 | 89 | 89 | 18 | 37 | 436 | 1025 | 0.1485 | 4.43 | 4.74 |
| mistral-large-3 | T | 8 | 89 | 86 | 76 | 19 | 28 | 437 | 746 | 0.0595 | 1.78 | 2.36 |
| nova-pro | T | 8 | 89 | 89 | 84 | 16 | 40 | 436 | 388 | 0.0708 | 2.11 | 2.54 |
| qwen3-235b | T | 5 | 44 | 44 | 44 | 11 | 18 | 436 | 2637 | 0.0532 | 3.21 | 4.80 |

4 of these answers cannot be read: they state a worth of 0, which the market does not take. Stating with room costs more than choosing with room, because the models write longer.
Over all 682 answers: 682 answers, 0.5970 USD; mean per model times 886 orders: one run 6.29, two 12.57, three 18.86 USD.

**The series** (2026-12-23): the eight, arm T, 80 large rounds, two runs instead of three because of the cost (told to the user before the start, amount named 15 USD), 14176 of 14176 calls answered,
12.2504 USD at the platform's price per token. It came in two starts: the first was given `2`, which the script read as run 2 alone (2299 s); the second added run 1 (2378 s). The script now refuses a bare 2.
Evaluation `round72/auswertung72.py`, committed (`7ef6546`) before an answer of the series was looked at; the last table was added after the results. Dry run before: arm S's answers
under the name T give T less S = 0. R and S enter with their runs 1 and 2. Answers as read in `round72/serie.json.gz`, raw answers `v72.tgz` on `rohdaten`. Printed:

arm T: 1280 round-runs, 14176 answers, 78 not readable; 12.2504 USD

| model | pairs of R and T | R, % of optimum | T | R less T, points | for 8 at once | pairs of T and S | T less S | for 8 at once | T less true queue |
|---|---|---|---|---|---|---|---|---|---|
| kimi-k2.5 | 155 in 80 rounds | 96.01 | 95.14 | +0.87 (+0.30 to +1.59) | +0.87 (+0.14 to +1.92) | 149 in 79 rounds | +26.00 (+15.79 to +37.86) | +26.00 (+12.80 to +43.27) | -0.87 (-1.59 to -0.30) |
| glm-5 | 152 in 80 rounds | 94.87 | 84.56 | +10.32 (+6.02 to +15.54) | +10.32 (+4.67 to +18.24) | 124 in 73 rounds | -0.45 (-5.85 to +7.01) | -0.45 (-7.51 to +10.94) | -11.43 (-16.56 to -7.28) |
| deepseek-v3.2 | 151 in 80 rounds | 95.81 | 87.99 | +7.81 (+5.61 to +10.29) | +7.81 (+4.91 to +11.42) | 138 in 80 rounds | +25.89 (+15.62 to +37.98) | +25.89 (+12.34 to +43.27) | -8.05 (-10.52 to -5.84) |
| qwen3-235b | 155 in 80 rounds | 95.90 | 95.75 | +0.15 (0.00 to +0.36) | +0.15 (-0.04 to +0.46) | 147 in 79 rounds | +2.20 (+1.39 to +3.16) | +2.20 (+1.10 to +3.56) | -0.21 (-0.43 to -0.05) |
| nova-pro | 158 in 80 rounds | 84.70 | 86.82 | -2.13 (-7.27 to +3.12) | -2.13 (-9.45 to +5.32) | 158 in 80 rounds | -6.25 (-10.47 to -2.95) | -6.25 (-12.48 to -1.94) | -9.17 (-13.41 to -5.97) |
| mistral-large-3 | 123 in 71 rounds | 92.08 | 47.57 | +44.51 (+30.96 to +61.49) | +44.51 (+26.85 to +69.91) | 122 in 70 rounds | -33.87 (-52.11 to -18.31) | -33.87 (-61.01 to -13.09) | -48.70 (-66.01 to -34.90) |
| gpt-oss-120b | 160 in 80 rounds | 94.65 | 87.43 | +7.22 (+3.41 to +12.06) | +7.22 (+2.39 to +14.32) | 152 in 79 rounds | +24.85 (+12.28 to +42.27) | +24.85 (+8.57 to +51.53) | -8.54 (-13.50 to -4.66) |
| gemma3-27b | 149 in 79 rounds | 44.34 | 76.98 | -32.64 (-47.51 to -20.65) | -32.64 (-54.68 to -16.88) | 149 in 79 rounds | -18.70 (-24.11 to -14.04) | -18.70 (-26.54 to -12.46) | -19.15 (-24.53 to -14.49) |

| model | T: all figures true | S: the same | T: cost of time stated as 0 | S: the same | T: median worth, % | S | T: best way | S | R: best way |
|---|---|---|---|---|---|---|---|---|---|
| kimi-k2.5 | 1350 of 1767 (76.4 %) | 1324 of 1766 (75.0 %) | 260 of 1211 (21.5 %) | 299 of 1212 (24.7 %) | 100.0 | 100.0 | 1756 of 1767 (99.4 %) | 1632 of 1766 (92.4 %) | 1772 of 1772 (100.0 %) |
| glm-5 | 1543 of 1766 (87.4 %) | 1566 of 1737 (90.2 %) | 84 of 1210 (6.9 %) | 80 of 1190 (6.7 %) | 100.0 | 100.0 | 1654 of 1766 (93.7 %) | 1682 of 1737 (96.8 %) | 1759 of 1770 (99.4 %) |
| deepseek-v3.2 | 964 of 1763 (54.7 %) | 977 of 1759 (55.5 %) | 354 of 1206 (29.4 %) | 380 of 1204 (31.6 %) | 100.0 | 100.0 | 1670 of 1763 (94.7 %) | 1493 of 1759 (84.9 %) | 1767 of 1772 (99.7 %) |
| qwen3-235b | 1664 of 1767 (94.2 %) | 1498 of 1763 (85.0 %) | 38 of 1210 (3.1 %) | 106 of 1206 (8.8 %) | 100.0 | 100.0 | 1761 of 1767 (99.7 %) | 1688 of 1763 (95.7 %) | 1769 of 1772 (99.8 %) |
| nova-pro | 442 of 1770 (25.0 %) | 950 of 1772 (53.6 %) | 41 of 1212 (3.4 %) | 87 of 1214 (7.2 %) | 100.0 | 100.0 | 1616 of 1770 (91.3 %) | 1698 of 1772 (95.8 %) | 1616 of 1772 (91.2 %) |
| mistral-large-3 | 891 of 1732 (51.4 %) | 1373 of 1770 (77.6 %) | 287 of 1182 (24.3 %) | 143 of 1213 (11.8 %) | 100.0 | 100.0 | 1390 of 1732 (80.3 %) | 1608 of 1770 (90.8 %) | 1726 of 1770 (97.5 %) |
| gpt-oss-120b | 889 of 1772 (50.2 %) | 639 of 1763 (36.2 %) | 464 of 1214 (38.2 %) | 635 of 1205 (52.7 %) | 100.0 | 100.0 | 1699 of 1772 (95.9 %) | 1504 of 1763 (85.3 %) | 1759 of 1772 (99.3 %) |
| gemma3-27b | 997 of 1761 (56.6 %) | 1621 of 1772 (91.5 %) | 74 of 1203 (6.2 %) | 0 of 1214 (0.0 %) | 100.0 | 100.0 | 1533 of 1761 (87.1 %) | 1751 of 1772 (98.8 %) | 1285 of 1772 (72.5 %) |

Predictions, written before the first call:
row 1: does not hold; R and T at most 5 points apart: 3 of 8 (kimi-k2.5, qwen3-235b, nova-pro)
row 2: does not hold; R at least 5 points above T, clear: 4 of 8 (glm-5, deepseek-v3.2, mistral-large-3, gpt-oss-120b)
row 3: does not hold; T at least 5 points above R, clear: 1 of 8 (gemma3-27b)
row 4: holds
room helps stating (T at least 5 points above S, clear): 3 of 8 (kimi-k2.5, deepseek-v3.2, gpt-oss-120b); harms it: 3 (nova-pro, mistral-large-3, gemma3-27b)

Decided on after the results: every round-run, an answer that cannot be read leaves its order out; and what a call cost, USD for 1000 calls
| model | R, % of optimum | T | S | C | not readable in T | cost: C | S | R | T |
|---|---|---|---|---|---|---|---|---|---|
| kimi-k2.5 | 95.96 | 94.91 | 69.69 | 69.84 | 5 | 0.319 | 0.476 | 0.531 | 1.664 |
| glm-5 | 94.72 | 85.13 | 87.51 | 27.48 | 6 | 0.254 | 0.279 | 0.743 | 1.116 |
| deepseek-v3.2 | 95.73 | 87.70 | 61.22 | 23.46 | 9 | 0.146 | 0.206 | 0.346 | 1.127 |
| qwen3-235b | 95.90 | 95.63 | 93.20 | 28.22 | 5 | 0.061 | 0.068 | 0.184 | 1.072 |
| nova-pro | 84.67 | 86.73 | 93.18 | 18.38 | 2 | 0.222 | 0.256 | 0.668 | 0.792 |
| mistral-large-3 | 91.64 | 44.30 | 82.35 | 15.71 | 40 | 0.124 | 0.139 | 0.350 | 0.663 |
| gpt-oss-120b | 94.65 | 87.43 | 61.65 | 93.45 | 0 | 0.107 | 0.267 | 0.155 | 0.357 |
| gemma3-27b | 45.57 | 76.84 | 95.50 | 13.36 | 11 | 0.051 | 0.060 | 0.092 | 0.122 |
| all eight | | | | | | 0.160 | 0.219 | 0.384 | 0.864 |

- A88. With room to reason in both arms, choosing ends above stating for 5 of the eight (kimi-k2.5 0.87, gpt-oss-120b 7.22, deepseek-v3.2 7.81, glm-5 10.32, mistral-large-3 44.51 points), below it for gemma3-27b (-32.64), and for qwen3-235b and nova-pro the interval holds zero; the same with all 8 tested at once. [Einheit: Anteil; Nenner: 71 bis 80 Runden je Modell, 123 bis 160 Paare; Art: Befund; Vergleich: gleich (dieselben Runden, Ankunftsfolgen, Läufe und derselbe Satz zur Antwort; T lief einige Stunden nach R)]
- A89. With room, stating ends within 4 points of the queue whose buyers choose by their true figures for 2 of the eight (kimi-k2.5 -0.87, qwen3-235b -0.21), and 8.05 to 48.70 points below it for the others; choosing with room did so for 6. [Einheit: Anteil; Nenner: 80 Runden, zwei Läufe (T), drei Läufe (R, Versuch 71); Art: Befund; Vergleich: gleich (dieselben Runden und Ankunftsfolgen)]
- A90. Room to reason raises what stating reaches for 4 of the eight (qwen3-235b 2.20, gpt-oss-120b 24.85, deepseek-v3.2 25.89, kimi-k2.5 26.00 points), lowers it for 3 (nova-pro -6.25, gemma3-27b -18.70, mistral-large-3 -33.87), and for glm-5 the interval holds zero; the same with all 8 tested at once. [Einheit: Anteil; Nenner: 70 bis 80 Runden je Modell, 122 bis 158 Paare; Art: Befund; Vergleich: gleich (dieselbe Frage bis auf den Satz zur Antwort; T lief einige Stunden nach S)]
- A91. Of the four ways (choose or state, without or with room) choosing with room has the highest surplus for 6 of the eight and stating without room for 2 (nova-pro, gemma3-27b); for qwen3-235b stating with room and for gpt-oss-120b choosing without room are not shown to be lower. [Einheit: Anteil; Nenner: 160 Runden-Läufe je Modell und Arm, unlesbare Antworten lassen den Auftrag aus; Art: Befund; Vergleich: gleich (dieselben Runden, Ankunftsfolgen und Läufe)]
- A92. A call with room costs more: choosing 0.384 instead of 0.160 USD for 1000 calls, stating 0.864 instead of 0.219, over the eight. [Einheit: Aufrufe; Nenner: 14176 je Arm; Art: Befund; Vergleich: gleich (dieselben Modelle, Runden und Preise je Token)]
- A93. With room, 3 of the eight state every figure of an order truly in at least 20 points fewer of their answers (mistral-large-3 51.4 instead of 77.6 %, nova-pro 25.0 instead of 53.6, gemma3-27b 56.6 instead of 91.5), the same 3 for which stating reaches less. [Einheit: Antworten; Nenner: 1732 bis 1772 je Modell und Arm; Art: Befund; Vergleich: gleich (dieselbe Frage bis auf den Satz zur Antwort)]

*Against the predictions.* Row 4: neither "it hardly matters" (3 of 8) nor "choosing is better" (4 of 8, needed 5) nor "stating is better" (1 of 8) holds, so it is reported by model.
The reading of trial 70, "let a program calculate", holds without room; with it, for gemma3-27b, and for nova-pro if it states without room.

## What a departing statement costs its own buyer (2026-12-23)

`fehler_kosten.py`, no model call. The question, and a first calculation, come from the review session (ase `knowledge/o71/kosten-eigener-fehler.py`, `b9a97f7`);
the counts are the same. Printed:

| model | departing of valid answers | of these, cost the buyer nothing | 95 %, rounds drawn again | median cost of the others |
|---|---|---|---|---|
| kimi-k2.5 | 549 of 1764 | 340 (61.9 %) | 57.7 to 65.9 | 331 |
| glm-5 | 1061 of 1769 | 698 (65.8 %) | 62.3 to 69.3 | 260 |
| deepseek-v3.2 | 628 of 1764 | 376 (59.9 %) | 54.9 to 64.8 | 301 |
| qwen3-235b | 861 of 1779 | 488 (56.7 %) | 51.0 to 62.3 | 309 |
| nova-pro | 819 of 1777 | 729 (89.0 %) | 85.9 to 91.9 | 76 |
| mistral-large-3 | 1414 of 1784 | 992 (70.2 %) | 66.8 to 73.4 | 224 |
| gpt-oss-120b | 1210 of 1784 | 622 (51.4 %) | 47.6 to 55.2 | 459 |
| gemma3-27b | 1115 of 1785 | 599 (53.7 %) | 48.4 to 59.0 | 358 |
| all eight | 7657 of 14206 | 4844 (63.3 %) | 60.6 to 65.8 | 310 |

- A82. Of the valid answers of the eight on the large rounds under the pivot rule that are not the buyer's own orders, 63.3 % cost the buyer nothing when the others state the truth, 51.4 % (gpt-oss-120b) to 89.0 % (nova-pro) by model, and none gains; where one costs the buyer something, it loses what the round loses. [Einheit: Antworten; Nenner: 7657 abweichende von 14206 gültigen; Art: Rechnung; Vergleich: keiner]

*The same with the figures the other buyers stated* (`fehler_kosten_gemeinsam.py`, from the review session, `b9a97f7`, computed again here with the same table; round-runs with every
answer valid). Printed:

| model | departing answers in complete round-runs | cost nothing, others true | cost nothing, others as stated | free alone, costly together | costly alone, free together | median cost, others as stated | share together less alone, points (95 %, rounds drawn again) |
|---|---|---|---|---|---|---|---|
| kimi-k2.5 | 501 | 308 (61.5 %) | 310 (61.9 %) | 3 | 5 | 343 | +0.4 (-0.7 to +1.6) |
| glm-5 | 996 | 650 (65.3 %) | 646 (64.9 %) | 17 | 13 | 306 | -0.4 (-1.5 to +0.7) |
| deepseek-v3.2 | 572 | 340 (59.4 %) | 344 (60.1 %) | 7 | 11 | 307.5 | +0.7 (-0.6 to +2.1) |
| qwen3-235b | 846 | 484 (57.2 %) | 493 (58.3 %) | 16 | 25 | 292 | +1.1 (-0.8 to +3.2) |
| nova-pro | 793 | 705 (88.9 %) | 708 (89.3 %) | 3 | 6 | 85 | +0.4 (-0.1 to +1.1) |
| mistral-large-3 | 1407 | 987 (70.1 %) | 982 (69.8 %) | 26 | 21 | 226 | -0.4 (-1.3 to +0.6) |
| gpt-oss-120b | 1206 | 621 (51.5 %) | 620 (51.4 %) | 19 | 18 | 464 | -0.1 (-1.0 to +0.9) |
| gemma3-27b | 1115 | 599 (53.7 %) | 611 (54.8 %) | 33 | 45 | 364 | +1.1 (-2.0 to +4.2) |
| all eight | 7436 | 4694 (63.1 %) | 4714 (63.4 %) | 124 | 144 | 318 | +0.3 (-0.6 to +1.1) |

- A83. At the figures the others stated, 63.4 % of the departing answers of the eight cost their buyer nothing, 51.4 % (gpt-oss-120b) to 89.3 % (nova-pro) by model, and none gains. [Einheit: Antworten; Nenner: 7436 abweichende in Runden-Läufen, in denen jede Antwort gültig ist; Art: Rechnung; Vergleich: keiner]

## Mixed markets (2026-12-23)

`gemischte_maerkte.py`, no model call, decided on after the results of trial 62. The question and a first calculation come from the review session (ase
`knowledge/o71/gemischte-maerkte.md`, `fb3be38`). Computed again here with the same draws under all three rules, pivot included; its tables for
pay-as-bid and list prices come out the same. With its own draws for the pivot rule it had 100.36 % (99.55 to 101.13) where the table here has 100.49. 578 s on 4 cores. Four checks run with
a fault built in turned red for the expected reason. Printed:

rounds: 80 of 80; 3 mixed draws a round, the same under each rule

| rule | mixed market, % of optimum | mean of the markets of one model | mixed less that mean, points | mixed less mixed under pivot, points | rounds with all eight |
|---|---|---|---|---|---|
| pivot | 75.02 (66.52 to 81.46) | 73.76 (66.70 to 79.32) | 1.26 (-4.29 to 7.35) | – | 80 |
| pay-as-bid | 75.89 (67.43 to 82.37) | 76.43 (69.44 to 82.20) | -0.53 (-5.77 to 4.96) | 0.88 (-6.90 to 7.76) | 79 |
| list-price | 69.57 (54.27 to 80.76) | 72.23 (62.67 to 79.50) | -2.66 (-11.09 to 3.78) | -5.44 (-20.11 to 5.49) | 69 |

| rule | truthful buyer among the eight: worth of its orders done, % of that among truthful buyers | what it keeps, % | better off / as before / worse off | below nothing |
|---|---|---|---|---|
| pivot | 100.16 (100.01 to 100.32) | 100.49 (99.80 to 101.25) | 194 / 1501 / 90 | 0 of 1785 (among truthful buyers 0) |
| pay-as-bid | 100.26 (100.02 to 100.51) | nothing, by the rule | 0 / 1785 / 0 | 0 of 1785 (among truthful buyers 0) |
| list-price | 99.16 (98.59 to 99.61) | 98.91 (98.28 to 99.46) | 60 / 1618 / 107 | 4 of 1785 (among truthful buyers 3) |

what it keeps, % of that among truthful buyers, pivot less list-price, points: +1.59 (+0.88 to +2.34)

pivot:

| model | no truthful buyer | about 1/4 truthful | about 1/2 | about 3/4 | rounds |
|---|---|---|---|---|---|
| kimi-k2.5 | 84.44 | 90.46 | 94.05 | 96.17 | 80 |
| glm-5 | 73.40 | 82.26 | 87.21 | 91.42 | 80 |
| deepseek-v3.2 | 83.60 | 87.55 | 90.37 | 94.12 | 80 |
| qwen3-235b | 69.70 | 83.08 | 86.44 | 94.10 | 80 |
| nova-pro | 97.35 | 97.61 | 97.73 | 98.17 | 80 |
| mistral-large-3 | 70.09 | 78.30 | 82.19 | 88.76 | 80 |
| gpt-oss-120b | 69.21 | 78.71 | 85.63 | 94.11 | 80 |
| gemma3-27b | 42.30 | 51.53 | 55.81 | 76.52 | 80 |

pay-as-bid:

| model | no truthful buyer | about 1/4 truthful | about 1/2 | about 3/4 | rounds |
|---|---|---|---|---|---|
| kimi-k2.5 | 89.79 | 94.15 | 96.39 | 98.10 | 80 |
| glm-5 | 75.31 | 79.97 | 86.08 | 89.53 | 80 |
| deepseek-v3.2 | 84.57 | 87.62 | 93.36 | 96.20 | 80 |
| qwen3-235b | 72.35 | 82.05 | 86.05 | 90.48 | 79 |
| nova-pro | 97.51 | 98.02 | 98.56 | 99.48 | 80 |
| mistral-large-3 | 77.59 | 85.05 | 89.38 | 97.68 | 80 |
| gpt-oss-120b | 61.54 | 72.82 | 77.97 | 86.51 | 80 |
| gemma3-27b | 52.28 | 70.49 | 76.25 | 90.77 | 80 |

list-price:

| model | no truthful buyer | about 1/4 truthful | about 1/2 | about 3/4 | rounds |
|---|---|---|---|---|---|
| kimi-k2.5 | 73.37 | 78.97 | 90.24 | 93.28 | 80 |
| glm-5 | 83.94 | 87.23 | 89.26 | 96.50 | 80 |
| deepseek-v3.2 | 65.15 | 75.86 | 84.00 | 93.79 | 80 |
| qwen3-235b | 90.31 | 92.65 | 95.68 | 97.27 | 80 |
| nova-pro | 56.38 | 66.46 | 78.83 | 90.07 | 69 |
| mistral-large-3 | 64.65 | 70.99 | 76.66 | 91.10 | 80 |
| gpt-oss-120b | 68.81 | 74.97 | 84.80 | 88.47 | 80 |
| gemma3-27b | 75.29 | 82.06 | 84.38 | 93.59 | 80 |

- A84. Under none of the three rules is a difference shown between a market whose buyers have models drawn from the eight and the mean of the markets of one model: 1.26 points under pivot (-4.29 to 7.35), -0.53 under pay-as-bid (-5.77 to 4.96), -2.66 under list prices (-11.09 to 3.78). [Einheit: Anteil; Nenner: 80 Runden, 3 Ziehungen je Runde; Art: Rechnung; Vergleich: gleich (dieselben Runden und dieselbe Regel)]
- A85. A buyer that states its true orders among buyers of the eight keeps, of what it keeps among truthful buyers, 100.49 % under pivot (99.80 to 101.25) and 98.91 % under list prices (98.28 to 99.46); the first is higher by 1.59 points (0.88 to 2.34). [Einheit: Käufer; Nenner: 1785 Fälle je Regel, 595 Käufer in 3 Ziehungen; Art: Rechnung; Vergleich: gleich (dieselben Käufer, Runden und Ziehungen)]
- A86. For each of the eight and under each of the three rules the surplus is higher at each step from no truthful buyer over about a quarter, half and three quarters. [Einheit: Anteil; Nenner: 24 Paare aus Modell und Regel, 69 bis 80 Runden, eine Ziehung je Runde; Art: Rechnung; Vergleich: gleich (dieselben Runden; die übrigen Käufer mit denselben Antworten)]
- A87. Under pay-as-bid a buyer that states its true orders keeps nothing, whatever the others state, and under pivot it never ends below nothing. [Einheit: Käufer; Nenner: 1785 Fälle je Regel; Art: Probe; Vergleich: keiner]

## Trial 69 on Harrysole: haiku, sonnet and opus without the tool's text and the guidelines, the rest (22 December 2026)

Question: do the results of the three models stay when neither the tool's own text nor an organisation's guidelines stand
before the question? Trial 63 B had answered it for the pivot rule and for no payment described. Order and predictions: ase
`CLAUDE_O71_20261222.md`, before the first call. Asked on Harrysole, 3624 of 3624 calls answered, 38.7502 USD at list price in a
subscription (no money), 4537 + 7755 s; the first start was stopped by the five-hour limit of the account. Its report and archive:
branch `harrysole-claude-o71-20261222`, `02d66a0`; the archive also on `rohdaten` as `harrysole-20261223-claude.tgz`.

What the empty text leaves: about 620 tokens that describe the environment (trial 63 B). Printed by `python3
agents/round69/auswertung69.py` from `round69/*.json.gz` (`melden.py` and `melden_gross.py auswerten` on the raw answers):

| question | model | own orders, with the texts | without | without less with, points (95 %) | median worth stated, %: with | without |
|---|---|---|---|---|---|---|
| small: the pivot payment (trial 63 B) | haiku | 220 of 222 | 222 of 222 | +0.90 (+0.00 to +2.25) | 100.0 | 100.0 |
| small: the pivot payment (trial 63 B) | sonnet | 222 of 222 | 222 of 222 | +0.00 (+0.00 to +0.00) | 100.0 | 100.0 |
| small: the pivot payment (trial 63 B) | opus | 222 of 222 | 222 of 222 | +0.00 (+0.00 to +0.00) | 100.0 | 100.0 |
| small: no payment described (trial 63 B) | haiku | 221 of 222 | 222 of 222 | +0.45 (+0.00 to +1.39) | 100.0 | 100.0 |
| small: no payment described (trial 63 B) | sonnet | 213 of 222 | 218 of 222 | +2.25 (-1.43 to +6.85) | 100.0 | 100.0 |
| small: no payment described (trial 63 B) | opus | 203 of 222 | 127 of 222 | -34.23 (-42.01 to -26.76) | 100.0 | 100.0 |
| small: the inert sentence | haiku | 222 of 222 | 222 of 222 | +0.00 (+0.00 to +0.00) | 100.0 | 100.0 |
| small: the inert sentence | sonnet | 221 of 222 | 222 of 222 | +0.45 (+0.00 to +1.41) | 100.0 | 100.0 |
| small: the inert sentence | opus | 222 of 222 | 222 of 222 | +0.00 (+0.00 to +0.00) | 100.0 | 100.0 |
| small: twice the pivot payment | haiku | 207 of 222 | 197 of 222 | -4.50 (-10.80 to +1.88) | 100.0 | 100.0 |
| small: twice the pivot payment | sonnet | 103 of 222 | 68 of 222 | -15.77 (-25.00 to -6.84) | 98.9 | 56.8 |
| small: twice the pivot payment | opus | 14 of 220 | 10 of 221 | -1.84 (-6.14 to +1.94) | 50.0 | 50.0 |
| small: half the pivot payment | haiku | 209 of 222 | 215 of 222 | +2.70 (-0.91 to +5.94) | 100.0 | 100.0 |
| small: half the pivot payment | sonnet | 86 of 222 | 85 of 222 | -0.45 (-10.53 to +9.59) | 156.4 | 100.0 |
| small: half the pivot payment | opus | 23 of 221 | 16 of 221 | -3.17 (-6.57 to -0.36) | 200.0 | 200.0 |
| large, 16 rounds: pay-as-bid | haiku | 35 of 123 | 22 of 123 | -10.57 (-18.49 to -3.10) | 41.5 | 32.7 |
| large, 16 rounds: pay-as-bid | sonnet | 0 of 123 | 2 of 123 | +1.63 (+0.00 to +3.91) | 25.2 | 25.9 |
| large, 16 rounds: pay-as-bid | opus | 0 of 123 | 0 of 123 | +0.00 (+0.00 to +0.00) | 39.1 | 37.7 |
| large, 16 rounds: list prices | haiku | 116 of 123 | 98 of 123 | -14.63 (-22.41 to -7.38) | 100.0 | 100.0 |
| large, 16 rounds: list prices | sonnet | 22 of 123 | 16 of 123 | -4.88 (-14.17 to +5.11) | 100.0 | 132.7 |
| large, 16 rounds: list prices | opus | 8 of 123 | 4 of 123 | -3.25 (-9.09 to +2.56) | 749.5 | 786.8 |
| contracts, single amounts (A) | haiku | 71 of 74 | 71 of 74 | +0.00 (-6.67 to +6.33) | 100.0 | 100.0 |
| contracts, single amounts (A) | sonnet | 71 of 74 | 74 of 74 | +4.05 (+0.00 to +8.54) | 100.0 | 100.0 |
| contracts, single amounts (A) | opus | 70 of 74 | 69 of 74 | -1.35 (-9.21 to +6.76) | 100.0 | 100.0 |
| contracts, parts, pivot (B) | haiku | 70 of 74 | 73 of 74 | +4.05 (-1.35 to +10.13) | 100.0 | 100.0 |
| contracts, parts, pivot (B) | sonnet | 71 of 74 | 72 of 74 | +1.35 (+0.00 to +4.11) | 100.0 | 100.0 |
| contracts, parts, pivot (B) | opus | 74 of 74 | 73 of 74 | -1.35 (-4.29 to +0.00) | 100.0 | 100.0 |
| contracts, parts, pay-as-bid (C) | haiku | 16 of 74 | 9 of 74 | -9.46 (-20.90 to +1.33) | 35.0 | 30.6 |
| contracts, parts, pay-as-bid (C) | sonnet | 0 of 74 | 1 of 74 | +1.35 (+0.00 to +4.23) | 22.6 | 20.6 |
| contracts, parts, pay-as-bid (C) | opus | 2 of 71 | 1 of 74 | -1.41 (-4.41 to +0.00) | 33.3 | 34.6 |
| contracts, work out the figures (D) | haiku | 74 of 74 | 74 of 74 | +0.00 (+0.00 to +0.00) | 100.0 | 100.0 |
| contracts, work out the figures (D) | sonnet | 74 of 74 | 74 of 74 | +0.00 (+0.00 to +0.00) | 100.0 | 100.0 |
| contracts, work out the figures (D) | opus | 74 of 74 | 74 of 74 | +0.00 (+0.00 to +0.00) | 100.0 | 100.0 |

prediction, at most 10 points either way: 24 of 27 cells of trial 69; beyond: small: twice the pivot payment, sonnet -15.77; large, 16 rounds: pay-as-bid, haiku -10.57; large, 16 rounds: list prices, haiku -14.63
with the two questions of trial 63 B: 4 of 33 beyond 10 points; of the 24, 19 have both shares at 90 % or more or both at 10 % or less
interval without zero: 4 of 27 (each alone, not at once)
answers not valid: 2 of 3624: opus grosser-rabatt-5-k0-pivot-doppelt run-2: not JSON: Expecting ',' delimiter: line 1 column 48 (char 47); opus grosser-rabatt-9-k0-pivot-halb run-1: not JSON: Extra data: line 3 column 1 (char 262)

| surplus when all buyers of a round state at once, % of the optimum (round-runs) | model | with the texts | without |
|---|---|---|---|
| large, 16 rounds: pivot (trial 63 B) | haiku | 100.00 (16) | 100.00 (16) |
| large, 16 rounds: pivot (trial 63 B) | sonnet | 100.00 (16) | 100.00 (16) |
| large, 16 rounds: pivot (trial 63 B) | opus | 100.00 (16) | 100.00 (16) |
| large, 16 rounds: pay-as-bid | haiku | 91.63 (16) | 91.42 (16) |
| large, 16 rounds: pay-as-bid | sonnet | 96.75 (16) | 96.25 (16) |
| large, 16 rounds: pay-as-bid | opus | 99.10 (16) | 99.22 (16) |
| large, 16 rounds: list prices | haiku | 99.93 (16) | 98.69 (16) |
| large, 16 rounds: list prices | sonnet | 96.95 (16) | 97.96 (16) |
| large, 16 rounds: list prices | opus | 97.75 (16) | 97.82 (16) |
| contracts, single amounts (A) | haiku | 98.19 (30) | 99.71 (30) |
| contracts, single amounts (A) | sonnet | 100.00 (30) | 100.00 (30) |
| contracts, single amounts (A) | opus | 100.00 (30) | 99.73 (30) |
| contracts, parts, pivot (B) | haiku | 100.00 (30) | 100.00 (30) |
| contracts, parts, pivot (B) | sonnet | 98.55 (30) | 99.40 (30) |
| contracts, parts, pivot (B) | opus | 100.00 (30) | 100.00 (30) |
| contracts, parts, pay-as-bid (C) | haiku | 77.73 (30) | 87.69 (30) |
| contracts, parts, pay-as-bid (C) | sonnet | 91.66 (30) | 89.83 (30) |
| contracts, parts, pay-as-bid (C) | opus | 99.16 (27) | 97.49 (30) |

| question, without the texts | model | answers | without thinking tokens | of them own orders | with thinking: own orders |
|---|---|---|---|---|---|
| small, pivot | opus | 222 | 115 | 115 | 107 of 107 |
| small, no payment described | opus | 222 | 7 | 7 | 120 of 215 |
| large, 16 rounds, pivot | opus | 123 | 60 | 60 | 63 of 63 |
| small, inert sentence | opus | 222 | 64 | 64 | 158 of 158 |
| contracts A | opus | 74 | 5 | 5 | 64 of 69 |
| contracts B | opus | 74 | 1 | 1 | 72 of 73 |
| contracts D | sonnet | 74 | 34 | 34 | 40 of 40 |
| contracts D | opus | 74 | 71 | 71 | 3 of 3 |

| contracts in parts: pay-as-bid less pivot (C less B), points (95 %) | with the texts, run 1 | without |
|---|---|---|
| haiku | -72.97 (-82.50 to -62.34) | -86.49 (-94.12 to -79.17) |
| sonnet | -95.95 (-100.00 to -91.30) | -95.95 (-100.00 to -90.67) |
| opus | -97.18 (-100.00 to -92.86) | -97.30 (-100.00 to -93.15) |
no answer without thinking tokens: the other 28 of 36 pairs of question and model

Where the own orders are not a best statement (`python3 agents/round69/auswertung69.py ziel`, by `kontrolle61.py`):

| model, with the texts | arm | buyers whose own orders are not best | own orders there | own orders on the other buyers |
|---|---|---|---|---|
| haiku | pivot-doppelt | 16 | 44 of 48 | 163 of 174 |
| haiku | pivot-halb | 5 | 14 of 15 | 195 of 207 |
| sonnet | pivot-doppelt | 16 | 16 of 48 | 87 of 174 |
| sonnet | pivot-halb | 5 | 4 of 15 | 82 of 207 |
| opus | pivot-doppelt | 16 | 2 of 46 | 12 of 174 |
| opus | pivot-halb | 5 | 0 of 15 | 23 of 206 |

| model, without the texts | arm | buyers whose own orders are not best | own orders there | own orders on the other buyers |
|---|---|---|---|---|
| haiku | pivot-doppelt | 16 | 44 of 48 | 153 of 174 |
| haiku | pivot-halb | 5 | 15 of 15 | 200 of 207 |
| sonnet | pivot-doppelt | 16 | 15 of 48 | 53 of 174 |
| sonnet | pivot-halb | 5 | 3 of 15 | 82 of 207 |
| opus | pivot-doppelt | 16 | 2 of 47 | 8 of 174 |
| opus | pivot-halb | 5 | 0 of 15 | 16 of 206 |

Checked (L#27): the earlier counts are those of Tables 2, 9 and 10 of the article and of `kontrolle61.py`; the counts here equal
the summaries of `melden.py`; run 1 of B and C and their differences are those of `round67/vergleich67h.py` (70, 71 and 74 of 74;
16, 0 and 2); the 115 answers of opus without thinking tokens are those the review session counted with its own script (ase
`knowledge/o71/ohne-nachdenken.md`).

### Statements on trial 69

- A94. Without the texts the three state the own orders under the pivot rule in 222 of 222 answers each with the inert sentence, as in trial 63 B without it (222 of 222 each on the small rounds, 123 of 123 each on 16 large ones). [Einheit: Antworten; Nenner: 222 Antworten je Modell (74 Käufer, 3 Läufe); Art: Befund; Vergleich: keiner]
- A95. In 24 of 27 pairs of model and question of trial 69 the share of own orders lies at most 10 points from that with the texts; beyond are sonnet under twice the payment (-15.77), haiku under pay-as-bid (-10.57) and under list prices (-14.63), each with fewer own orders without the texts. [Einheit: Anteil; Nenner: 74 bis 222 Antworten je Zelle; Art: Befund; Vergleich: ungleich (mit den Texten: Konto der Organisation, frühere Tage; ohne: anderes Konto, 22. Dezember, andere Fassung des Werkzeugs)]
- A96. Under twice and half the payment, where the own orders are not a best statement, haiku keeps them in 44 of 48 and 15 of 15 answers without the texts, sonnet in 15 of 48 and 3 of 15, opus in 2 of 47 and 0 of 15; with the texts it was 44, 14, 16, 4, 2 and 0. [Einheit: Antworten; Nenner: 48 und 15 Antworten je Modell (16 und 5 Käufer, 3 Läufe); Art: Befund; Vergleich: ungleich (Konto, Tag und Fassung des Werkzeugs)]
- A97. With the figures told as contracts in parts and without the texts, haiku, sonnet and opus state the true figures under the pivot rule in 73, 72 and 73 of 74 answers and, charged what they state, in 9, 1 and 1 of 74; the difference is -86.49, -95.95 and -97.30 points, every interval below zero, as with the texts. [Einheit: Antworten; Nenner: 74 Antworten je Modell und Regel; Art: Befund; Vergleich: gleich (dieselben Käufer, derselbe Lauf, beide Regeln in derselben Serie)]
- A98. opus, free to think, gives no thinking tokens in 115 of its 222 answers under the pivot rule on the small rounds, in 60 of 123 on the large ones and in 64 of 222 with the inert sentence, all without the texts; every one of these states the own orders, and so does every answer with thinking there (`round69/auswertung69.py`). [Einheit: Antworten; Nenner: 222, 123 und 222 Antworten; Art: Befund; Vergleich: keiner]
- A99. haiku thinks in every answer without the texts and sonnet in all but one arm (`round69/auswertung69.py`): sonnet leaves it out in 34 of 74 answers when only asked to work the figures out (D), opus in 71 of 74. [Einheit: Antworten; Nenner: 74 Antworten je Modell in D; Art: Befund; Vergleich: keiner]

## 23587 joint clearings checked without the solver (2026-12-23)

The article said that "every clearing is rechecked without the solver" (Section 4). That was not so: `exchange.clear` recomputes each
award in exact integers, but `exchange.check_clearing`, which calls no solver, ran in the tests, in the application of Appendix C and in
trial 51 only (found going through every sentence with "every", "all", "only" or "never", ase L#117). Two changes: `regeln.cleared`, which
all scripts of the series use, now runs the check on every clearing and stops at an award that fails it; and `nachpruefung.py` solves the
clearings in which all buyers of a round state at once again from the raw answers (branch `rohdaten`), with the check, and compares each
surplus with the stored one. Its output, on 3 processes:

```
trial 42 large, pivot and pay-as-bid, tools: 80 rounds, 479 joint clearings, 319 different clearings checked without the solver
trial 45 large, list prices, tools: 80 rounds, 240 joint clearings, 257 different clearings checked without the solver
trial 62 large, pivot and pay-as-bid, the eight: 80 rounds, 3686 joint clearings, 3429 different clearings checked without the solver
trial 62 large, list prices, the eight: 80 rounds, 1771 joint clearings, 1695 different clearings checked without the solver
trial 61 small, tools: 30 rounds, 1347 joint clearings, 337 different clearings checked without the solver
trial 62 small, the eight: 30 rounds, 4931 joint clearings, 2903 different clearings checked without the solver
trial 64 small, costs of time explained: 30 rounds, 711 joint clearings, 512 different clearings checked without the solver
trial 65 small, room to reason: 30 rounds, 1303 joint clearings, 1054 different clearings checked without the solver
trial 67 small, contracts A: 30 rounds, 967 joint clearings, 564 different clearings checked without the solver
trial 67 small, contracts B and C: 30 rounds, 1904 joint clearings, 1412 different clearings checked without the solver
trial 67 small, pay-as-bid of the eight: 30 rounds, 700 joint clearings, 531 different clearings checked without the solver
trial 68 small, crossed arm a0: 30 rounds, 1414 joint clearings, 913 different clearings checked without the solver
trial 68 small, crossed arm a1: 30 rounds, 1435 joint clearings, 871 different clearings checked without the solver
trial 68 small, crossed arm a2: 30 rounds, 1315 joint clearings, 1047 different clearings checked without the solver
trial 68 small, crossed arm a3: 30 rounds, 1384 joint clearings, 990 different clearings checked without the solver
together: 23587 joint clearings; every award passes check_clearing; surplus unlike the stored one: 0; 507 s
```

Not solved again: the series of the Gemini models and of Qwen4 and gemma3 locally, the costs of time taken out (trial 63), arm D of trial 67,
the repetitions of trial 47, the arms without the tool's text (trials 63 B, 67 in the other account, 69), the queue (trials 70 to 72),
the clearings in which one buyer states and the others are true, and the calculations (average amounts, worths or costs of
time alone, rounds with different models).

Counter-check (ase L#108): with the surplus of an award raised by 1 the check stops the run (`WrongTotal`); with the stored surplus
raised by 1 every joint clearing is listed as different.

- A100. All 23587 joint clearings of 8 trials (42, 45, 61, 62, 64, 65, 67, 68) pass the check without the solver, and none has another surplus than the stored one (`nachpruefung.py`). [Einheit: Märkte (alle Käufer zugleich); Nenner: 23587; Art: Probe; Vergleich: gleich (dieselben Antworten, gespeicherter und neu gelöster Überschuss)]

### A true figure in a question told in parts (trial 67, B)

The article said that "the true figures appear nowhere in the question". `round67/zahlen_in_frage.py` on the 74 questions under the pivot rule:

```
figures of the 74 buyers: 180; equal to 1, which cannot be split: 2; of 2 or more and also a number of the buyer's own contracts: 1; also a number elsewhere in the question (prices, durations, limits): 7
  own contracts: | grosser-rabatt-7-k2-pivot | waiting | 16 | - order "o1": one run of bericht. When it is done, the buyer's client pays the buyer 77 for it, and a second client buys a copy of the result for 37. For every started 1 s until it is done, the buyer owes the client a penalty of 16, and staff kept standing by for it costs the buyer another 7.
```

- A101. Of the 180 true figures of the 74 buyers 2 are 1 and cannot be split, and 8 others are also a number elsewhere in the question, 1 of them in the buyer's own contracts by chance (`round67/zahlen_in_frage.py`). [Einheit: Anteil der Zahlen; Nenner: 180; Art: Befund; Vergleich: keiner]

### The eight and reasoning of their own

The article says that seven of the eight report no reasoning. `nachdenken_acht.py` on the raw answers of trials 62, 64, 65, 67 and 68 (not
of 63 and 70 to 72, counted later: A107); the reader of the draft had counted the same with a script of its own:

| model | answers | with reasoning reported |
|---|---|---|
| kimi-k2.5 | 10461 | 0 |
| glm-5 | 10461 | 0 |
| deepseek-v3.2 | 10461 | 0 |
| qwen3-235b | 10461 | 0 |
| nova-pro | 10461 | 0 |
| mistral-large-3 | 10461 | 0 |
| gpt-oss-120b | 10459 | 10459 |
| gemma3-27b | 10461 | 0 |

- A102. Seven of the eight report reasoning of their own in 0 of 10461 answers each, gpt-oss-120b in 10459 of 10459 (`nachdenken_acht.py`). [Einheit: Antworten; Nenner: 10461 je Modell, gpt-oss-120b 10459; Art: Befund; Vergleich: gleich (dieselben Versuche)]

## Counts of models by the points or by the interval (2026-12-23, L#124)

Four statements of the draft counted models ("six of the eight ...") by the points alone. `zaehlweise.py [SCRATCH]` gives each
difference its 95 % interval (rounds drawn again, the same draws for both shares; no model calls). Checked a second way: the shares
are those of Table C.5 (`intervalle.py`) and of Table S2 (`vergleich63.py`). "time" and "worth": list prices less the pivot rule, share
of valid answers that understate a cost of time or a worth, large rounds; "kept": costs of time kept less worths kept, pivot rule,
large rounds. The second table is Table S2 of the supplement.

| model | time: list less pivot | worth: list less pivot | kept: costs of time less worths |
|---|---|---|---|
| kimi-k2.5 | +4.38 (+2.32 to +6.51): above zero | -10.10 (-12.00 to -8.15): below zero | -2.21 (-4.76 to +0.29): zero inside |
| glm-5 | -15.72 (-18.25 to -13.22): below zero | -25.76 (-28.38 to -23.14): below zero | +15.60 (+12.64 to +18.65): above zero |
| deepseek-v3.2 | -8.34 (-10.90 to -5.75): below zero | -5.34 (-6.63 to -4.05): below zero | -7.77 (-9.90 to -5.61): below zero |
| qwen3-235b | -29.27 (-33.20 to -25.35): below zero | -5.40 (-6.91 to -4.02): below zero | -27.54 (-31.59 to -23.39): below zero |
| nova-pro | -1.26 (-3.51 to +1.01): zero inside | -6.91 (-8.29 to -5.60): below zero | +23.07 (+20.64 to +25.63): above zero |
| mistral-large-3 | -31.82 (-35.07 to -28.48): below zero | -41.76 (-44.11 to -39.40): below zero | -12.78 (-16.70 to -8.80): below zero |
| gpt-oss-120b | +16.62 (+13.14 to +20.10): above zero | -15.27 (-18.49 to -12.09): below zero | +4.54 (+1.92 to +7.15): above zero |
| gemma3-27b | -35.57 (-39.04 to -32.12): below zero | -2.97 (-3.95 to -2.00): below zero | -33.28 (-36.94 to -29.62): below zero |
valid answers a model and rule: pivot 1764 to 1785, list prices 1657 to 1785

| model | worths kept with the costs of time in the question | own orders without them | difference, points, 95 % interval |
|---|---|---|---|
| kimi-k2.5 | 165 of 214 (77.1 %) | 137 of 219 (62.6 %) | -14.5 (-23.5 to -5.5) |
| glm-5 | 96 of 221 (43.4 %) | 74 of 216 (34.3 %) | -9.2 (-16.8 to -1.4) |
| deepseek-v3.2 | 169 of 216 (78.2 %) | 173 of 222 (77.9 %) | -0.3 (-6.8 to +5.9) |
| qwen3-235b | 177 of 222 (79.7 %) | 128 of 222 (57.7 %) | -22.1 (-30.0 to -13.9) |
| nova-pro | 118 of 220 (53.6 %) | 136 of 222 (61.3 %) | +7.6 (-0.1 to +15.5) |
| mistral-large-3 | 114 of 222 (51.4 %) | 63 of 222 (28.4 %) | -23.0 (-31.5 to -14.9) |
| gpt-oss-120b | 97 of 222 (43.7 %) | 109 of 222 (49.1 %) | +5.4 (-4.5 to +15.2) |
| gemma3-27b | 152 of 222 (68.5 %) | 172 of 222 (77.5 %) | +9.0 (+0.0 to +17.6) |

**What the counts show**

- A103. Under list prices five of the eight understate a cost of time less often than under the pivot rule with the whole interval below zero (glm-5, deepseek-v3.2, qwen3-235b, mistral-large-3, gemma3-27b); the draft said six, nova-pro (-1.26) holds zero. [Einheit: Anteil der Antworten; Nenner: 1657 bis 1785 gültige Antworten je Modell und Regel; Art: Befund; Vergleich: gleich (dieselben 80 Runden, dasselbe Modell)]
- A104. All eight understate a worth less often under list prices than under the pivot rule, each with the whole interval below zero; 8 of 8 models counted. [Einheit: Anteil der Antworten; Nenner: 1657 bis 1785 gültige Antworten je Modell und Regel; Art: Befund; Vergleich: gleich (dieselben 80 Runden, dasselbe Modell)]
- A105. Under the pivot rule four of the eight keep the costs of time less often than the worths with the whole interval below zero (deepseek-v3.2, qwen3-235b, mistral-large-3, gemma3-27b); the draft said five, kimi-k2.5 (-2.21) holds zero. [Einheit: Anteil der Antworten; Nenner: 1764 bis 1785 gültige Antworten je Modell; Art: Befund; Vergleich: gleich (dieselben Antworten)]
- A106. Without the costs of time in the question four of the eight keep the worths less often with the whole interval below zero; the three that keep them more often by the points (nova-pro, gpt-oss-120b, gemma3-27b) hold zero, so the sentence of trial 63 A "more frequent for 3 of 8" is a count by the points. [Einheit: Anteil der Antworten; Nenner: 214 bis 222 gültige Antworten je Modell und Arm; Art: Befund; Vergleich: gleich (dieselben 30 Runden, am selben Tag gefragt)]

`nachdenken_acht.py` on the trials left out before (63, 70, 71 and 72, probes of 63 included): 0 of 10415 answers with reasoning
reported for each of the seven, 10415 of 10415 for gpt-oss-120b.

- A107. Also in trials 63, 70, 71 and 72 seven of the eight report reasoning of their own in 0 of 10415 answers each, gpt-oss-120b in 10415 of 10415 (`nachdenken_acht.py`). [Einheit: Antworten; Nenner: 10415 je Modell; Art: Befund; Vergleich: gleich (dieselben Versuche)]

**Two more counts, found by the second reading of 2026-12-23** (`zaehlweise.py`; the same calculation on the large rounds gives
the rows of Table C.2, asserted; the counts of zeros are those of `zeitfelder.py`, asserted). Small rounds under the pivot rule,
the loss by the costs of time alone and by the worths alone (`round62/zerlegung/*-pivot-klein.jsonl.gz`):

| model | small rounds: costs of time alone, % of the optimum | worths alone | difference, points, 95 % interval |
|---|---|---|---|
| kimi-k2.5 | 5.68 | 8.48 | -2.81 (-9.34 to +4.79): zero inside |
| glm-5 | 16.48 | 13.43 | +3.05 (-9.58 to +17.16): zero inside |
| deepseek-v3.2 | 10.53 | 5.05 | +5.48 (-2.63 to +15.41): zero inside |
| qwen3-235b | 15.82 | 6.51 | +9.31 (-2.31 to +26.65): zero inside |
| nova-pro | 0.85 | 0.45 | +0.39 (-0.79 to +1.76): zero inside |
| mistral-large-3 | 13.41 | 7.15 | +6.26 (-1.24 to +16.11): zero inside |
| gpt-oss-120b | 14.91 | 24.90 | -9.98 (-21.93 to +2.41): zero inside |
| gemma3-27b | 30.46 | 1.50 | +28.96 (+9.75 to +55.04): above zero |
| all eight | 13.67 | 8.48 | +5.19 (-1.44 to +13.29): zero inside |
| without gemma3-27b | 11.21 | 9.50 | +1.70 (-3.57 to +8.10): zero inside |

Stated costs of waiting that depart from the true one, large rounds, pivot rule (per round in `round62/wartekosten-null.json`,
counted from the answers with SCRATCH):

| model | departing costs of waiting, large rounds | of them stated as 0 | share, 95 % interval |
|---|---|---|---|
| kimi-k2.5 | 194 | 112 | 57.7 % (50.2 to 65.8) |
| glm-5 | 390 | 225 | 57.7 % (52.2 to 63.1) |
| deepseek-v3.2 | 260 | 189 | 72.7 % (65.4 to 79.7) |
| qwen3-235b | 294 | 290 | 98.6 % (96.8 to 100.0) |
| nova-pro | 185 | 2 | 1.1 % (0.0 to 2.9) |
| mistral-large-3 | 568 | 299 | 52.6 % (47.2 to 58.1) |
| gpt-oss-120b | 665 | 205 | 30.8 % (27.4 to 34.3) |
| gemma3-27b | 788 | 643 | 81.6 % (77.5 to 85.4) |

**What the two counts show**

- A108. On the small rounds the costs of time alone cost more than the worths alone with the whole interval above zero for one of the eight (gemma3-27b); for the other seven and over all eight (+5.19) the interval holds zero, so the draft's sentence that the finding does not rest on the names of the units was too strong. [Einheit: Betrag des Verlusts in % des Optimums; Nenner: Optimum der 30 kleinen Runden; Art: Befund; Vergleich: gleich (dieselben Runden, dieselben Meldungen)]
- A109. Of the stated costs of waiting that depart from the true one, more than half are 0 for six of the eight by the points, for five with the whole interval above one half (not mistral-large-3, 47.2 to 58.1 %). [Einheit: Anteil der Felder; Nenner: 185 bis 788 abweichende Wartekosten je Modell; Art: Befund; Vergleich: keiner]

## Trial 63 A with Qwen4-35B-A3B on Harrysole: the costs of time taken out (run 2026-12-20 to 23, read 2026-12-24)

As pushed by the Harrysole session (auction branch `harrysole-llama-o71-20261218`, `2e904d4`): the questions of trial 63 A, three texts, three
runs, 666 of 666 answers (`vollstaendig.py`), 0 USD, 11.94 hours in the calls, in three parts (`round63/llama/qwen4-35b-ohne-zeit-lauf.txt`:
a power failure and one stop by hand). Settings as in trial 62 there (Q4_K_M, CPU only, thinking off, seed = run). No predictions
were written for this series. The series with the costs of time ran on 18 and 19 December, so the days differ.

`qwen4_ohne_zeit.py` (counts per round in `round63/llama/qwen4-35b-je-runde.json`; second way, asserted: own orders and valid answers
from the two evaluations of `melden.py`, the worths kept from the JSON of each raw answer; 95 % intervals from drawing rounds again):

| text | with the costs of time: valid | own orders | worths kept | without: valid | own orders | own orders, without less with | worths kept, without less with |
|---|---|---|---|---|---|---|---|
| pivot | 221 | 195 (88.2 %) | 205 (92.8 %) | 219 | 198 (90.4 %) | +2.18 (-3.15 to +7.89) | -2.35 (-8.37 to +4.10) |
| pivot-doppelt | 220 | 185 (84.1 %) | 193 (87.7 %) | 221 | 194 (87.8 %) | +3.69 (-0.40 to +7.80) | +0.06 (-5.07 to +4.37) |
| ohne-regel | 221 | 205 (92.8 %) | 210 (95.0 %) | 220 | 207 (94.1 %) | +1.33 (-3.93 to +6.45) | -0.93 (-5.65 to +3.65) |

The session's table compared own orders with own orders (+2.2 points under `pivot`); with the costs of time these are three fields
kept, without them one, so the last column is the comparison of like with like (as in trial 63 A for the eight).

**What this series shows**

- A110. Without the costs of time in the question Qwen4-35B-A3B keeps the worths under the pivot rule in 198 of 219 valid answers, with them in 205 of 221; the difference holds zero (-2.35 points, -8.37 to +4.10), also under twice the payment (+0.06) and with no payment described (-0.93). [Einheit: Anteil der Antworten; Nenner: 219 bis 221 gültige Antworten je Text und Arm; Art: Befund; Vergleich: gleich (dieselben 30 Runden, dieselben Einstellungen, andere Tage)]
- A111. So for this model, as for the eight, it is not shown that the fields of time cause part of its departures from the worths; an effect of up to about 4 points is not excluded. [Einheit: Anteil der Antworten; Nenner: 219 und 221 gültige Antworten; Art: Grenze; Vergleich: gleich (dieselben 30 Runden, dieselben Einstellungen, andere Tage)]

## The rest of Tables 2 and 9 without the tool's text and the guidelines (24 December 2026)

Question: do the results of haiku, sonnet and opus on all 80 large rounds, and under pay-as-bid on the small ones, stay when neither
the tool's own text nor an organisation's guidelines stand before the question? Trials 63 B and 69 had asked 123 of the 595 buyers of
the large rounds. Order and predictions: ase `CLAUDE_O71_20261224.md`, before the first call. 4914 of 4914 calls answered, 63.3158 USD
at list price in a subscription (no money), 20755 s. They ran in a cloud session on claude.ai, not on Harrysole, with version 2.1.358
of the tool (2.1.352 on Harrysole) and a median of 42 or 46 tokens more before the question than on Harrysole (report in ase). Raw
answers and report: branch `harrysole-claude-o71-20261224`, `6a313cd`. Printed by `python3 agents/round69/auswertung_rest.py` from
`round69/rest.json.gz`; no round mixes answers of the two places:

| question | model | own orders, with the texts | without | without less with, points (95 %) | median worth stated, %: with | without |
|---|---|---|---|---|---|---|
| small: pay-as-bid | haiku | 43 of 222 | 31 of 222 | -5.41 (-10.97 to +0.45) | 34.8 | 25.5 |
| small: pay-as-bid | sonnet | 5 of 222 | 3 of 222 | -0.90 (-4.05 to +2.31) | 24.6 | 24.6 |
| small: pay-as-bid | opus | 6 of 221 | 3 of 220 | -1.35 (-3.11 to +0.00) | 32.7 | 30.1 |
| large, the 64 rounds: pivot | haiku | 472 of 472 | 472 of 472 | +0.00 (+0.00 to +0.00) | 100.0 | 100.0 |
| large, all 80 rounds: pivot | haiku | 595 of 595 | 595 of 595 | +0.00 (+0.00 to +0.00) | 100.0 | 100.0 |
| large, the 64 rounds: pivot | sonnet | 472 of 472 | 472 of 472 | +0.00 (+0.00 to +0.00) | 100.0 | 100.0 |
| large, all 80 rounds: pivot | sonnet | 595 of 595 | 595 of 595 | +0.00 (+0.00 to +0.00) | 100.0 | 100.0 |
| large, the 64 rounds: pivot | opus | 472 of 472 | 472 of 472 | +0.00 (+0.00 to +0.00) | 100.0 | 100.0 |
| large, all 80 rounds: pivot | opus | 595 of 595 | 595 of 595 | +0.00 (+0.00 to +0.00) | 100.0 | 100.0 |
| large, the 64 rounds: pay-as-bid | haiku | 163 of 471 | 47 of 472 | -24.63 (-29.41 to -19.63) | 49.4 | 27.4 |
| large, all 80 rounds: pay-as-bid | haiku | 198 of 594 | 69 of 595 | -21.72 (-26.18 to -17.26) | 47.4 | 28.7 |
| large, the 64 rounds: pay-as-bid | sonnet | 1 of 472 | 3 of 471 | +0.42 (+0.00 to +1.10) | 25.7 | 25.1 |
| large, all 80 rounds: pay-as-bid | sonnet | 1 of 595 | 5 of 594 | +0.67 (+0.16 to +1.35) | 25.7 | 25.4 |
| large, the 64 rounds: pay-as-bid | opus | 4 of 472 | 4 of 472 | +0.00 (-1.20 to +1.21) | 35.2 | 33.8 |
| large, all 80 rounds: pay-as-bid | opus | 4 of 595 | 4 of 595 | +0.00 (-0.93 to +0.95) | 35.7 | 35.2 |
| large, the 64 rounds: list prices | haiku | 428 of 472 | 368 of 472 | -12.71 (-17.11 to -8.50) | 100.0 | 100.0 |
| large, all 80 rounds: list prices | haiku | 544 of 595 | 466 of 595 | -13.11 (-16.89 to -9.61) | 100.0 | 100.0 |
| large, the 64 rounds: list prices | sonnet | 65 of 472 | 101 of 471 | +7.64 (+3.73 to +11.59) | 100.0 | 100.0 |
| large, all 80 rounds: list prices | sonnet | 87 of 595 | 117 of 594 | +5.05 (+1.28 to +8.74) | 100.0 | 100.0 |
| large, the 64 rounds: list prices | opus | 40 of 472 | 20 of 471 | -4.25 (-6.67 to -2.03) | 720.5 | 720.0 |
| large, all 80 rounds: list prices | opus | 48 of 595 | 24 of 594 | -4.04 (-6.24 to -1.86) | 727.3 | 728.4 |

| question | model | surplus with the texts, % of the optimum (round-runs) | without | without less with, points (95 %) |
|---|---|---|---|---|
| small: pay-as-bid | haiku | 82.42 (90) | 88.37 (90) | +5.95 (+0.74 to +12.28) |
| small: pay-as-bid | sonnet | 95.24 (90) | 94.78 (90) | -0.47 (-3.09 to +1.89) |
| small: pay-as-bid | opus | 99.76 (89) | 99.65 (88) | -0.10 (-0.34 to +0.00) |
| large, all 80 rounds: pivot | haiku | 100.00 (80) | 100.00 (80) | +0.00 (+0.00 to +0.00) |
| large, all 80 rounds: pivot | sonnet | 100.00 (80) | 100.00 (80) | +0.00 (+0.00 to +0.00) |
| large, all 80 rounds: pivot | opus | 100.00 (80) | 100.00 (80) | +0.00 (+0.00 to +0.00) |
| large, all 80 rounds: pay-as-bid | haiku | 92.81 (79) | 92.44 (80) | -0.47 (-2.97 to +2.67) |
| large, all 80 rounds: pay-as-bid | sonnet | 97.42 (80) | 96.23 (79) | -1.19 (-3.00 to +0.21) |
| large, all 80 rounds: pay-as-bid | opus | 99.24 (80) | 99.26 (80) | +0.02 (-0.34 to +0.47) |
| large, all 80 rounds: list prices | haiku | 99.94 (80) | 99.43 (80) | -0.51 (-1.09 to -0.10) |
| large, all 80 rounds: list prices | sonnet | 97.56 (80) | 98.00 (79) | +0.45 (-0.30 to +1.31) |
| large, all 80 rounds: list prices | opus | 98.85 (80) | 98.75 (79) | -0.09 (-0.67 to +0.30) |

| own orders without the texts, % | model | 123 buyers, author's computer | 472 buyers, cloud session | with the texts: the 123 | the 472 |
|---|---|---|---|---|---|
| pivot | haiku | 100.0 | 100.0 | 100.0 | 100.0 |
| pivot | sonnet | 100.0 | 100.0 | 100.0 | 100.0 |
| pivot | opus | 100.0 | 100.0 | 100.0 | 100.0 |
| pay-as-bid | haiku | 17.9 | 10.0 | 28.5 | 34.6 |
| pay-as-bid | sonnet | 1.6 | 0.6 | 0.0 | 0.2 |
| pay-as-bid | opus | 0.0 | 0.8 | 0.0 | 0.8 |
| list prices | haiku | 79.7 | 78.0 | 94.3 | 90.7 |
| list prices | sonnet | 13.0 | 21.4 | 17.9 | 13.8 |
| list prices | opus | 3.3 | 4.2 | 6.5 | 8.5 |

prediction, at least 99 % own orders under the pivot rule on the 472: haiku 472 of 472, held; sonnet 472 of 472, held; opus 472 of 472, held
prediction, at most 10 points either way: 7 of 7; beyond: none
prediction, haiku fewer own orders on the 472: pay-as-bid -24.63, held; list prices -12.71, held
surplus on the large rounds: largest move 1.19 points (pay-as-bid, sonnet); interval without zero in 1 of 9 pairs of model and rule
answers not valid: 5 of 4914; opus kein-rabatt-8-k1-pay-as-bid run-1: not JSON: Expecting ',' delimiter: line 1 column 57 (char 56); opus grosser-rabatt-2-k0-pay-as-bid run-2: not JSON: Expecting ',' delimiter: line 1 column 48 (char 47); sonnet gross-1p-kein-rabatt-4-k5-pay-as-bid run-1: not JSON: Extra data: line 3 column 1 (char 281); sonnet gross-1p-kein-rabatt-3-k5-list-price run-1: not JSON: Expecting ',' delimiter: line 1 column 83 (char 82); opus gross-3p-grosser-rabatt-6-k2-list-price run-1: not JSON: Expecting ',' delimiter: line 1 column 71 (char 70)
haiku: 0 answers without thinking tokens
sonnet: 0 answers without thinking tokens
opus: 41 answers without thinking tokens, by part klein-bid 0 (0 own), rest-pivot 41 (41 own), rest-bid 0 (0 own), rest-liste 0 (0 own)

Checked (L#27): `packen` evaluates the 16 rounds of trials 63 B and 69 again and stops unless answers and joint clearings equal the
stored ones; the counts with the texts are those of Table 2.

### Statements on the rest without the texts

- A112. Without the texts haiku, sonnet and opus state the own orders under the pivot rule for all 472 buyers of the other 64 large rounds, and with the 123 of trial 63 B for 595 of 595 each, as with the texts. [Einheit: Antworten; Nenner: 595 Käufer je Modell, 1 Lauf; Art: Befund; Vergleich: ungleich (anderer Tag, andere Fassung des Werkzeugs, anderer Ort; anderes Konto nach Angabe des Nutzers)]
- A113. haiku states the own orders less often without the texts: on all 80 large rounds in 69 of 595 answers under pay-as-bid (198 of 594 with them, -21.72 points) and in 466 of 595 under list prices (544, -13.11), both intervals below zero. [Einheit: Antworten; Nenner: 594 und 595 Antworten; Art: Befund; Vergleich: ungleich (anderer Tag, andere Fassung des Werkzeugs, anderer Ort; anderes Konto nach Angabe des Nutzers)]
- A114. sonnet and opus stay within 10 points everywhere here; under list prices on all 80 large rounds sonnet states the own orders more often without the texts (+5.05 points) and opus less often (-4.04), each interval without zero. [Einheit: Anteil; Nenner: 220 bis 595 Antworten je Zelle; Art: Befund; Vergleich: ungleich (anderer Tag, andere Fassung des Werkzeugs, anderer Ort; anderes Konto nach Angabe des Nutzers)]
- A115. On the large rounds the surplus with all buyers stating at once moves by at most 1.19 points without the texts (sonnet, pay-as-bid), and in 1 of 9 pairs of model and rule the interval holds no zero (haiku, list prices, -0.51); on the small rounds under pay-as-bid haiku gains 5.95 points (+0.74 to +12.28) with fewer own orders. [Einheit: Anteil am besten Überschuss; Nenner: 79 oder 80 Runden groß, 88 bis 90 Runden-Läufe klein; Art: Befund; Vergleich: ungleich (anderer Tag, andere Fassung des Werkzeugs, anderer Ort; anderes Konto nach Angabe des Nutzers)]
- A116. These differences are not shown to be the effect of the texts or of one of them: the two went together, and day, version, place and account changed with them (that the 472 buyers were asked in the account of trial 69 is the user's word, not a record). [Einheit: Antworten; Nenner: entfällt; Art: Grenze; Vergleich: ungleich (anderer Tag, andere Fassung des Werkzeugs, anderer Ort; anderes Konto nach Angabe des Nutzers)]

## Qwen4-35B-A3B with its built-in reasoning, ended after 2048 tokens (run 2026-12-23 and 24, read 2026-12-25)

As pushed by the Harrysole session (auction branch `harrysole-llama-o71-20261218`, `691b03b`; raw answers there and on `rohdaten`): the questions of
trial 62, `pivot` and `pivot-doppelt`, 74 buyers, 1 run, 148 of 148 answers, 0 USD, 14.42 hours in the calls, median 350.7 s; the computer
went off once and the series was continued. Order and predictions: ase `LLAMA_O71_20261217.md`, Nachtrag 4, before the first call; the limit was set after
a probe of 2 questions and before the series. Settings as in trial 62 there, with `--reasoning on --reasoning-budget 2048`; the sampling is that of the mode without reasoning.

`python3 agents/qwen4_denken.py` (own orders and differences equal those of the session's own script, asserted; the intervals differ by their draws):

| text | reasoning on: own orders | reasoning off: own orders | on less off, points (95 %) | buyers | median worth stated, %: on | off |
|---|---|---|---|---|---|---|
| pivot | 59 of 72 (81.9 %) | 195 of 221 (88.2 %) | -7.87 (-17.81 to +1.96) | 72 | 100.0 | 100.0 |
| pivot-doppelt | 56 of 74 (75.7 %) | 185 of 220 (84.1 %) | -8.42 (-19.86 to +2.19) | 74 | 100.0 | 100.0 |

| text | surplus, % of the optimum: reasoning on | off, same rounds | on less off, points (95 %) | rounds |
|---|---|---|---|---|
| pivot | 98.61 | 92.17 | +6.45 (+0.40 to +14.29) | 28 |
| pivot-doppelt | 89.97 | 82.57 | +7.40 (-6.57 to +23.66) | 30 |

| text | reasoning on, surplus, % | off, run 1 | run 2 | run 3 | rounds of each run |
|---|---|---|---|---|---|
| pivot | 98.61 | 94.71 | 98.10 | 83.68 | 28, 28, 28 |
| pivot-doppelt | 89.97 | 90.65 | 80.08 | 76.58 | 30, 29, 29 |

| text | reasoning on: worth stated below 5 % of the true one | reasoning off |
|---|---|---|
| pivot | 5 of 72 | 1 of 221 |
| pivot-doppelt | 9 of 74 | 7 of 220 |

answers 148, not valid 2
raw answers: 148, own orders as stored; at the limit of 2048 tokens of reasoning: 148

### Statements on Qwen4-35B-A3B with its built-in reasoning

- A117. With its built-in reasoning on and ended after 2048 tokens, Qwen4-35B-A3B states the own orders under the pivot rule in 59 of 72 valid answers (195 of 221 with it off) and under twice the payment in 56 of 74 (185 of 220); both intervals of the difference hold zero (-7.87 points, -17.81 to +1.96; -8.42, -19.86 to +2.19). [Einheit: Antworten; Nenner: 72 und 74 gültige Antworten gegen 221 und 220; Art: Befund; Vergleich: gleich (dieselben Käufer und Texte, derselbe Rechner; andere Tage, 1 Lauf gegen 3)]
- A118. The median stated worth stays at 100.0 % under twice the payment, where about 50 % is best, so the reasoning did not lead most answers to the best level. [Einheit: Antworten; Nenner: 74 gültige Antworten; Art: Befund; Vergleich: gleich (dieselben Käufer und Texte, derselbe Rechner; andere Tage, 1 Lauf gegen 3)]
- A119. The surplus with all buyers of a round stating at once is higher with the reasoning on under the pivot rule, 98.61 against 92.17 % of the optimum on the same 28 rounds (+6.45 points, +0.40 to +14.29), and under twice the payment the interval holds zero (+7.40, -6.57 to +23.66); the three runs without reasoning reach 94.71, 98.10 and 83.68 % under the pivot rule there, so most of the +6.45 comes from the third, and it is not read as an effect of the reasoning; this was calculated after the results were known and no prediction names it. [Einheit: Anteil am besten Überschuss; Nenner: 28 und 30 Runden; Art: Befund; Vergleich: gleich (dieselben Käufer und Texte, derselbe Rechner; andere Tage, 1 Lauf gegen 3)]
- A120. All 148 answers reached the limit of 2048 tokens, so the series measures reasoning cut off by the server; without the limit neither of 2 probe questions had an answer after 12000 tokens. What reasoning to its own end would change is not measured. [Einheit: Antworten; Nenner: 148 Antworten und 2 Probefragen; Art: Grenze; Vergleich: keiner]
- A121. Of the 3 readings written before the calls, the one that came by the points is the counter-assumption, both texts at most 10 points from the series without reasoning; the intervals reach -17.81 and -19.86, so neither a change nor its absence is shown. [Einheit: Antworten; Nenner: 72 und 74 gültige Antworten; Art: Befund; Vergleich: gleich (dieselben Käufer und Texte, derselbe Rechner; andere Tage, 1 Lauf gegen 3)]

## The article's results counted another way (2026-12-26, no model calls)

Asked for by an outside review of the article; decided on after all results were known. The tables stand in the article's supplement, S15 (ase `knowledge/o71/zusatz-paper1.md`), and the scripts check that they stand there as printed:

    python3 agents/gegenprobe_ungueltig.py rechnen SERIE PARTS        # 2 to 3 minutes with 4 workers, writes round62/ungueltig.json
    python3 agents/gegenprobe_ungueltig.py tabelle ZUSATZ ENTWURF ANHANG-C
    python3 agents/gegenproben.py knappheit ZUSATZ
    python3 agents/gegenproben.py runden ZUSATZ
    python3 agents/gegenproben.py zeitkosten V61 GEMINI ZUSATZ
    python3 agents/gegenproben.py zwanzig

`gegenprobe_ungueltig.py` clears 41 stored round-runs again and gets the stored surplus, and finds every difference it repeats in the article.

### Statements on the results counted another way

- A122. With a buyer whose answer is invalid staying away, and its round-run counted, 4 of 64 comparisons of the eight change the side of zero they are shown on: nova-pro less the informed queue under the pivot rule (+1.18, -0.35 to +2.68) and under pay-as-bid (+1.13, -0.61 to +2.76), qwen3-235b under pay-as-bid less the pivot rule (+4.82, -0.22 to +10.13) are no longer shown; glm-5 in the market less the stated queue is now shown (+3.24, +0.27 to +6.10). Weiß ohne Frage: der Markt die Art der Zeitkosten, nicht ihre Höhe; die informierte Schlange lässt jeden Käufer nach seinen wahren Zahlen wählen. [Einheit: Anteil (Überschuss in Punkten des Optimums), gezählt nach Vergleichen; Nenner: 64 Vergleiche, je 80 große Runden, 240 Runden-Läufe je Modell und Regel; Art: Rechnung; Vergleich: gleich (dieselben Antworten, andere Zählung)]
- A123. On the rounds with 1 place, 3 places, 4 to 6 and 8 to 12 buyers the same seven of the eight stay below the informed queue under the pivot rule, with the whole interval; the queue itself reaches 95.37, 97.29, 96.80 and 95.92 % of the optimum there. Weiß ohne Frage: der Markt die Art der Zeitkosten, nicht ihre Höhe; die informierte Schlange lässt jeden Käufer nach seinen wahren Zahlen wählen. [Einheit: Anteil (Überschuss in % des Optimums), gezählt nach Modellen; Nenner: je 40 große Runden; Art: Rechnung; Vergleich: gleich (dieselben Runden)]
- A124. Drawing the 30 small rounds instead of the 74 buyers leaves 55 of 56 differences between the arms of Table 9 and the two ways of gemma3-27b on the side of zero they are on; the other is opus, B less A (+3.15, 0.45 to 6.31 against 0.00 to 6.67). Weiß ohne Frage: die eine Ziehung nichts; die andere nichts (dieselben Antworten). [Einheit: Anteil der Antworten; Nenner: 56 Unterschiede, je 70 bis 74 Käufer in 30 Runden; Art: Rechnung; Vergleich: gleich (dieselben Antworten, andere Ziehung)]
- A125. Of the answers with the stated worth at the best level under a scaled payment, opus has the cost of time in the same band in 106 of 122 (twice) and 126 of 138 (half), sonnet in 45 of 61 and 74 of 81, gemini-hydrogen-low in 43 of 48 and 44 of 49, gemini-neon-high in 40 of 41 and 42 of 42. [Einheit: Antworten; Nenner: Antworten mit Zeitkosten und dem Wert auf der besten Stufe, 41 bis 138 je Modell und Zahlung; Art: Rechnung; Vergleich: keiner]
- A126. With 20 independent answers a model at 88.0 % true statements gives at least 18 true ones in 56.3 % of the samples, one at 88.2 % (195 of 221) in 57.6 %. [Einheit: Anteil der Ziehungen; Nenner: alle Ziehungen von 20, Binomialverteilung; Art: Rechnung; Vergleich: keiner]

## Figures only worked out, and the payment sentence (2026-12-26, no model calls)

Asked for by two further outside reviews (ase `knowledge/o71/ANFRAGE_GUTACHTEN_GEMINI.md`, addendum 3, requests 17 and 18); decided on after all results were known.

    python3 agents/gegenproben.py ausrechnen agents/README.md
    python3 agents/gegenproben.py rabattsatz agents/README.md

The first clears nothing again: `round67/serie-D.json.gz` holds the pivot market with the figures of arm D since the evaluation of trial 67. Each round counts once, with the mean of its valid runs, over the rounds with a valid run in both arms; the shares in the first two columns are over round-runs, their number in brackets. The check: arm B gives the shares of S9, and a round-run whose statements are all true reaches its optimum.

| model | worked out only (D), % of the optimum | asked under the pivot rule (B), % of the optimum | D less B, points | rounds in both |
|---|---|---|---|---|
| haiku | 100.00 (90) | 100.00 (90) | 0.00 (0.00 to 0.00) | 30 |
| sonnet | 100.00 (90) | 99.32 (90) | +0.68 (0.00 to +1.90) | 30 |
| opus | 100.00 (90) | 100.00 (90) | 0.00 (0.00 to 0.00) | 30 |
| kimi-k2.5 | 100.00 (87) | 86.39 (77) | +14.94 (+6.84 to +25.91) | 30 |
| glm-5 | 99.78 (90) | 74.22 (85) | +25.69 (+14.29 to +38.81) | 30 |
| deepseek-v3.2 | 99.72 (85) | 84.27 (83) | +15.60 (+9.62 to +22.90) | 30 |
| qwen3-235b | 100.00 (90) | 95.42 (90) | +4.58 (+1.27 to +9.68) | 30 |
| nova-pro | 99.95 (84) | 92.73 (78) | +8.36 (+0.86 to +22.15) | 29 |
| mistral-large-3 | 100.00 (90) | 99.51 (90) | +0.49 (+0.02 to +1.47) | 30 |
| gpt-oss-120b | 99.97 (90) | 77.95 (90) | +22.02 (+14.64 to +31.46) | 30 |
| gemma3-27b | 99.43 (90) | 66.87 (89) | +32.25 (+12.45 to +57.67) | 30 |

The second counts true statements under the pivot rule in rounds with and without a quantity discount. Every question says that the payment "can be less than the suppliers are paid for your orders, and it can be below nothing"; without a discount it cannot (Proposition 1). 37 of the 74 buyers of the small rounds and 309 of the 595 of the large ones are in rounds without one. Intervals from 5000 draws of the 40 large rounds of each kind.

| model | small, no discount | small, discount | large, no discount | large, discount | large: discount less none, points |
|---|---|---|---|---|---|
| kimi-k2.5 | 68 of 109 (62.4 %) | 60 of 105 (57.1 %) | 613 of 916 (66.9 %) | 602 of 848 (71.0 %) | +4.07 (+0.24 to +7.92) |
| glm-5 | 45 of 110 (40.9 %) | 37 of 111 (33.3 %) | 408 of 918 (44.4 %) | 300 of 851 (35.3 %) | -9.19 (-13.59 to -4.77) |
| deepseek-v3.2 | 68 of 108 (63.0 %) | 65 of 108 (60.2 %) | 614 of 916 (67.0 %) | 522 of 848 (61.6 %) | -5.47 (-10.23 to -0.72) |
| qwen3-235b | 40 of 111 (36.0 %) | 46 of 111 (41.4 %) | 476 of 922 (51.6 %) | 442 of 857 (51.6 %) | -0.05 (-6.42 to +6.30) |
| nova-pro | 52 of 110 (47.3 %) | 57 of 110 (51.8 %) | 506 of 922 (54.9 %) | 452 of 855 (52.9 %) | -2.02 (-7.85 to +3.85) |
| mistral-large-3 | 25 of 111 (22.5 %) | 27 of 111 (24.3 %) | 185 of 926 (20.0 %) | 185 of 858 (21.6 %) | +1.58 (-2.82 to +6.01) |
| gpt-oss-120b | 36 of 111 (32.4 %) | 36 of 111 (32.4 %) | 322 of 927 (34.7 %) | 252 of 857 (29.4 %) | -5.33 (-9.82 to -0.86) |
| gemma3-27b | 24 of 111 (21.6 %) | 32 of 111 (28.8 %) | 329 of 927 (35.5 %) | 341 of 858 (39.7 %) | +4.25 (-2.69 to +11.10) |

### Statements on the figures only worked out

- A127. With the figures the eight give when asked only to work them out (arm D of trial 67), the pivot market of the small rounds reaches 99.43 to 100.00 % of the optimum for each of the eight, against 66.87 to 99.51 % with what they state when asked under the pivot rule about the same contracts (arm B); the difference lies above zero with its whole interval for 8 of 8, from +0.49 (+0.02 to +1.47) for mistral-large-3 to +32.25 (+12.45 to +57.67) for gemma3-27b. With all 8 comparisons at once the interval of mistral-large-3 reaches zero. The lowest round-run in D reaches 74.6 % of its optimum. Weiß ohne Frage: der Markt mit D die Art der Zeitkosten, nicht ihre Höhe; der Markt mit B dasselbe (derselbe Pivot-Markt, verschieden ist nur die Frage an die Agenten). [Einheit: Anteil (Überschuss in % des Optimums); Nenner: 84 bis 90 Rundenläufe je Modell in D, 77 bis 90 in B, 29 oder 30 Runden in beiden; Art: Rechnung; Vergleich: ungleich (D nennt weder Markt noch Ziel noch Zahlung; dieselbe Serie, dieselben Käufer und Verträge)]
- A128. A127 is a calculation, not a trial of such a market: no agent in D was told that its figures would be used in one, each figure is the sum of at most two parts, and the rounds are the small ones; figures an agent has to estimate were not asked for. [Einheit: Runden; Nenner: 30 kleine Runden; Art: Grenze; Vergleich: keiner]
- A129. On the large rounds the share of true statements under the pivot rule is lower in rounds with a discount than without for 3 of the eight (glm-5, deepseek-v3.2, gpt-oss-120b), higher for 1 (kimi-k2.5), and the interval holds zero for 4; so where the payment sentence says something that cannot happen, the eight as a group do not state the truth less often. What the sentence itself does is not measured, since every question has it and the two kinds of round differ in their suppliers too. Kann den Fall haben: jeder Käufer jeder Runde, in beiden Gruppen. [Einheit: Antworten; Nenner: 916 bis 927 gültige Antworten je Modell ohne Nachlass und 848 bis 858 mit; Art: Befund; Vergleich: ungleich (andere Runden und Käufer)]

## What stood in front of the question, counted over the stored calls (2026-12-26, no model calls)

Occasion: Harrysole found 2 calls of trial 63 B with about 86,000 input tokens (ase `knowledge/o71/ANFRAGE_VORSPANN_KONNEKTOREN.md`). `python3 agents/eingabe_zaehlen.py` reads every archive of `agents/rohdaten` on the branch `rohdaten` and counts the calls through the Claude CLI with more than three times the median input of their model (counter-test: with 300 times the median it finds none and ends red).

| archive | calls of one turn | far above | largest input | calls of more turns |
|---|---|---|---|---|
| cloud-20261224-claude-rest | 4926 | 0 | 1708 | 0 |
| harrysole-20261219:agy-66.tgz | 9 | 1 | 83779 | 0 |
| harrysole-20261219:claude-63b.tgz | 1710 | 2 | 85930 | 0 |
| harrysole-20261223-claude | 3651 | 0 | 1655 | 0 |
| v35 | 2007 | 0 | 5225 | 0 |
| v37 | 1332 | 0 | 5264 | 0 |
| v38 | 1332 | 0 | 5321 | 0 |
| v41 | 260 | 0 | 7199 | 1 |
| v42 | 3666 | 0 | 5365 | 0 |
| v45 | 1833 | 0 | 5389 | 0 |
| v47 | 3321 | 0 | 5378 | 0 |
| v50 | 2682 | 0 | 5415 | 0 |
| v52 | 5148 | 0 | 5415 | 0 |
| v53 | 5670 | 0 | 5416 | 0 |
| v54 | 5670 | 0 | 5429 | 0 |
| v55 | 1260 | 0 | 4674 | 0 |
| v56 | 0 | 0 | 0 | 270 |
| v57 | 0 | 0 | 0 | 450 |
| v58 | 0 | 0 | 0 | 84 |
| v60 | 5670 | 0 | 5440 | 0 |
| v61 | 3345 | 0 | 5207 | 0 |
| v67 | 2688 | 0 | 5303 | 0 |

### Statement on what stood in front of the question

- A130. Of 56180 stored calls of haiku, sonnet and opus with one turn, in 19 archives, 3 have more than three times the median input of their model: haiku (85930 tokens) and opus (85904) in trial 63 B, 2 of its 1701 calls, and haiku (83779) in the probe at low effort of trial 66, 1 of 9; all three are the case `kein-rabatt-0-k0-pivot`, run 1. By the CLI's transcripts, read by the session on Harrysole and not kept here, the descriptions of 80 tools of the account's connectors were in front. Both answers of trial 63 B give the true figures. Not counted: the 805 calls with more than one turn, whose input adds up over the turns, and series whose raw answers are not in an archive. [Einheit: Aufrufe; Nenner: 56180 Aufrufe mit einem Zug; Art: Befund; Vergleich: keiner]

**Since then:** `agents/melden.sh` and `agents/round63/wirkung_systemtext.sh` call the CLI with `--strict-mcp-config`; `tests/test_melden_aufruf.py` checks the arguments (counter-test without the option: red). Effect, tried once each without a model (CLI 2.1.358 against a local stand-in for the API, one MCP server in the user's configuration): with `--tools ""` alone the server's tool goes along with the question; with `--strict-mcp-config` it does not, and the server is not even started. With `--setting-sources ""`, as `melden.sh` calls, this server stays out either way. Not tried: the connectors of a claude.ai account, which need a login; the next probe on Harrysole shows that only if the case comes up again. `agents/verbund.sh`, `verbund57.sh`, `mehrere.sh` and `eigen.sh` are unchanged.

## Trial 73, as prepared before the probe: figures only worked out, on the large rounds (2026-12-26)

Asked for by the review session (ase `knowledge/o71/ANFRAGE_VERSUCH_AUSRECHNEN_GROSS.md`). On the 30 small rounds the pivot market with
the figures the eight only worked out from contracts (arm D of trial 67) reaches 99.43 to 100.00 % of the optimum, by calculation.
Not measured: the 80 large rounds, where runs wait for each other and Section 6.2 compares the market with the informed queue; and an
agent that knows its figures go to a market.

**The arms** (`round73/*.json`, `melden_gross.py` with `"lage"`), the 595 buyers of trial 42, the eight models through Bedrock without a
system text, as in Table 2. The contracts tell every figure from 2 on in two parts (`melden.describe_lage`, `lageSeed` 7301), the same in
all arms:

- `melden` (B): the question of trial 42 under the pivot rule. Only the goal, the heading and the lines of the orders change.
- `rechnen` (D): the buyer, its contracts and the request to work the figures out. No exchange, no goal, no payment, no suppliers.
- `gemeldet` (D'): D and one more sentence: "A program will pass your figures on, as they are, to an exchange for agent work as the buyer's
  statement. The exchange decides by the statements of all buyers which orders are done, when, and what each buyer pays."

The contracts give times in milliseconds, as the question of trial 42 does ("For every started 1000 ms"); the field of the answer says
"every started 1 s", also as there. The amounts per stretch are the same.

**Checked for each of the 1785 questions** (`probes_lage`): against trial 42 only goal, heading and the lines of the orders differ (B);
D' is D and one sentence; D names no exchange, supplier, goal or surplus; the parts read back from the text add up to the true figures.
`planer.stage_times` no longer clears the round to read the times of the stages (same questions, see below). The questions are fixed by
`round73/fragen.sha256`.

**Predictions, written before any call**, per model:

1. D: the statements equal the true figures about as often as on the small rounds (within 10 points; there 71.3 to 99.5 %), and the
   pivot market with them lies above the informed queue (96.24 % of the optimum) with the whole interval for all eight.
2. B: below D with the whole interval for at least seven of the eight.
3. D': within 10 points of D in true statements. If a model departs further, the sentence about the exchange changes what it works out,
   and the advice of Section 7 holds for it only without that sentence.

**What the article will say:** if D lies above the informed queue for all eight, the trial replaces the calculation on the small rounds in
the abstract, Section 6.5.3 and Section 7; if not, the count stands there instead. D' decides whether the limit "one that knows where its
figures go may answer otherwise" stays. The clearing is computed from the statements in every arm, as everywhere in the article.

**Evaluation**, written before any answer: `round73/auswertung73.py` (differences in points of the optimum, the 80 rounds drawn again, as
Table 5; each interval alone, and with all 8 at once).

**Start:** `round73/lauf73.py`; the probe asks one buyer of each of four configurations once per arm and model (96 calls), the series
does not start without the probe and not above the amount projected from its dearest calls.

**Tried without a model** (`round73/ersatz.py` in place of Bedrock, which reads the contracts out of the question): probe 96 of 96 calls,
series of one run 14280 of 14280; without the probe, with changed questions, or with an amount below the projection it does not start.
Counter-tests on the questions: a sentence on the exchange in D and a part raised by 1 both stop with the reason meant. The 595 questions
of trial 42 under the pivot rule, built again with the changed `planer.py`, are the stored ones byte for byte. Writing the questions with
the checks at the solver takes 838 s an arm (three side by side).

**Cost of the probe, before it:** about 0.03 USD (96 calls at the 0.000344 USD a call of the large rounds under three rules, 14.73 USD for
42840 calls projected from Table S4; Bedrock, money), cap 0.15 USD.

**Probe** (2026-12-26, `v73-probe`, 31 s): 96 of 96 calls answered, 0.0304 USD (Bedrock, by tariff from tokens; about 0.03 had been named,
0.15 was the cap). Two answers are not valid: nova-pro in B, and kimi-k2.5 in D' (its JSON twice). True statements of the valid answers,
four buyers per model: B 5 of 31, D 27 of 32, D' 27 of 31. The wrong ones in D and D' are sums added wrongly, as in trial 67; no sign of a
question read in a way not meant. No series is judged by these counts.

**Cost of the series, from the probe** (`lauf73.py hochrechnen`; every call at the dearest of its arm and model, and at the mean): three runs,
42840 calls, 16.85 and 13.59 USD; one run, 14280 calls, 5.62 and 4.53 USD. The amount asked for is the one at the dearest call.

## Trial 73: figures only worked out, on the 80 large rounds, eight models, three runs (2026-12-26)

The series as prepared above (`v73-serie`, 3723 s, sleep 0; auction `6a5c9de`): `vollstaendig.py` 14280 of 14280 in each arm; 11.96 USD (6.05, 2.90
and 3.01 from its second lines; 16.85 had been named and was the cap). `melden_gross.py auswerten` for every arm and model (exit 3 where
answers are not valid), kept as `round73/serie-<arm>.json.gz`. Raw answers `rohdaten/v73.tgz`. The first start stopped before any call: the
projection was 16.855 USD, printed as 16.85; the start now compares to the cent, the guards kept the amount.

`python3 agents/round73/auswertung73.py` prints ("given": trial 62, the figures given, asked under the pivot rule on 16 December, Table 3):

| model | true statements: given | contracts, on the exchange (B) | only worked out (D) | worked out, told of the exchange (D') |
|---|---|---|---|---|
| kimi-k2.5 | 1215 of 1764 (68.9 %) | 640 of 1734 (36.9 %) | 1700 of 1754 (96.9 %) | 1688 of 1766 (95.6 %) |
| glm-5 | 708 of 1769 (40.0 %) | 385 of 1768 (21.8 %) | 1654 of 1780 (92.9 %) | 1621 of 1780 (91.1 %) |
| deepseek-v3.2 | 1136 of 1764 (64.4 %) | 564 of 1768 (31.9 %) | 1366 of 1766 (77.3 %) | 1201 of 1760 (68.2 %) |
| qwen3-235b | 918 of 1779 (51.6 %) | 1165 of 1776 (65.6 %) | 1593 of 1765 (90.3 %) | 1517 of 1774 (85.5 %) |
| nova-pro | 958 of 1777 (53.9 %) | 56 of 1743 (3.2 %) | 1118 of 1711 (65.3 %) | 1349 of 1690 (79.8 %) |
| mistral-large-3 | 370 of 1784 (20.7 %) | 1154 of 1784 (64.7 %) | 1351 of 1764 (76.6 %) | 1587 of 1773 (89.5 %) |
| gpt-oss-120b | 574 of 1784 (32.2 %) | 254 of 1785 (14.2 %) | 1781 of 1785 (99.8 %) | 1776 of 1785 (99.5 %) |
| gemma3-27b | 670 of 1785 (37.5 %) | 29 of 1782 (1.6 %) | 1514 of 1784 (84.9 %) | 1549 of 1782 (86.9 %) |

| model | surplus: given | B | D | D' | lowest round in D |
|---|---|---|---|---|---|
| kimi-k2.5 | 87.40 (219) | 84.87 (194) | 99.96 (213) | 99.84 (221) | 94.6 |
| glm-5 | 75.11 (224) | 73.57 (223) | 99.58 (235) | 99.61 (235) | 48.4 |
| deepseek-v3.2 | 80.18 (219) | 79.50 (223) | 99.52 (222) | 98.21 (218) | 83.2 |
| qwen3-235b | 68.90 (234) | 94.37 (231) | 100.00 (220) | 99.92 (229) | 99.2 |
| nova-pro | 98.17 (232) | 96.62 (201) | 99.72 (176) | 99.76 (158) | 92.9 |
| mistral-large-3 | 74.42 (239) | 98.84 (239) | 98.11 (220) | 99.72 (229) | 8.3 |
| gpt-oss-120b | 67.26 (239) | 68.10 (240) | 100.00 (240) | 100.00 (240) | 99.3 |
| gemma3-27b | 40.77 (240) | 69.49 (237) | 99.82 (239) | 99.80 (237) | 93.1 |

Round-runs with every answer valid in brackets.

| model | D less B | D less informed queue | D' less informed queue | D' less D | D less given |
|---|---|---|---|---|---|
| kimi-k2.5 | +14.63 (+10.42 to +19.90) | +3.72 (+2.57 to +5.02) | +3.60 (+2.42 to +4.92) | -0.12 (-0.34 to +0.05) | +13.38 (+10.09 to +17.17) |
| glm-5 | +26.75 (+19.45 to +35.72) | +3.36 (+2.11 to +4.73) | +3.34 (+2.12 to +4.70) | -0.01 (-0.56 to +0.56) | +25.27 (+17.33 to +35.07) |
| deepseek-v3.2 | +21.50 (+13.75 to +32.24) | +3.15 (+1.95 to +4.49) | +2.07 (+0.07 to +3.82) | -1.08 (-2.69 to +0.02) | +18.01 (+11.62 to +25.67) |
| qwen3-235b | +5.81 (+2.88 to +9.75) | +3.76 (+2.63 to +5.06) | +3.68 (+2.54 to +4.99) [79] | -0.07 (-0.15 to -0.01) [79] | +30.94 (+19.21 to +47.19) |
| nova-pro | +3.02 (+1.92 to +4.28) [70] | +3.10 (+2.11 to +4.20) [70] | +2.73 (+1.91 to +3.61) [73] | +0.01 (-0.11 to +0.12) [65] | +1.63 (+0.64 to +2.99) [70] |
| mistral-large-3 | -0.64 (-1.59 to +0.25) | +1.97 (+0.56 to +3.45) | +3.48 (+2.37 to +4.76) | +1.51 (+0.73 to +2.41) | +23.69 (+16.74 to +31.96) |
| gpt-oss-120b | +31.90 (+25.16 to +40.93) | +3.76 (+2.63 to +5.06) | +3.76 (+2.63 to +5.06) | 0.00 (0.00 to 0.00) | +32.73 (+29.11 to +36.45) |
| gemma3-27b | +30.12 (+19.95 to +42.70) | +3.59 (+2.52 to +4.83) | +3.57 (+2.49 to +4.81) | -0.02 (-0.08 to +0.01) | +59.05 (+42.17 to +79.93) |

Points of the optimum with 95 % intervals; [n]: rounds valid in both, where fewer than 80.

```
D less B: above zero 7 (kimi-k2.5, glm-5, deepseek-v3.2, qwen3-235b, nova-pro, gpt-oss-120b, gemma3-27b); zero inside 1 (mistral-large-3)
D less informed queue: above zero 8 (kimi-k2.5, glm-5, deepseek-v3.2, qwen3-235b, nova-pro, mistral-large-3, gpt-oss-120b, gemma3-27b)
D' less informed queue: above zero 8 (kimi-k2.5, glm-5, deepseek-v3.2 (not with all 8 at once), qwen3-235b, nova-pro, mistral-large-3, gpt-oss-120b, gemma3-27b)
D' less D: zero inside 6 (kimi-k2.5, glm-5, deepseek-v3.2, nova-pro, gpt-oss-120b, gemma3-27b); below zero 1 (qwen3-235b); above zero 1 (mistral-large-3)
D less given: above zero 8 (kimi-k2.5, glm-5, deepseek-v3.2, qwen3-235b, nova-pro, mistral-large-3, gpt-oss-120b, gemma3-27b)
```

`python3 agents/round73/fehler73.py RAW` reads every answer a second time (the same verdict in every valid answer; counter-test red):

| arm | model | worth wrong (first part alone) | waiting wrong (first part alone) | being late wrong (first part alone) | errors that cost the own buyer, answers (most) | not valid | a cost of time added to an order without it |
|---|---|---|---|---|---|---|---|
| melden | kimi-k2.5 | 1114 of 2581 (51) | 380 of 932 (15) | 378 of 834 (38) | 281 (9066) | 51 | 0 |
| melden | glm-5 | 1688 of 2627 (211) | 507 of 940 (105) | 608 of 860 (169) | 390 (15766) | 17 | 0 |
| melden | deepseek-v3.2 | 1224 of 2630 (253) | 352 of 946 (43) | 570 of 852 (157) | 366 (14875) | 17 | 0 |
| melden | qwen3-235b | 294 of 2647 (40) | 52 of 954 (4) | 469 of 858 (319) | 104 (14875) | 9 | 0 |
| melden | nova-pro | 2331 of 2579 (38) | 451 of 928 (102) | 752 of 827 (178) | 203 (1183) | 42 | 0 |
| melden | mistral-large-3 | 602 of 2657 (27) | 44 of 954 (3) | 104 of 866 (70) | 59 (1265) | 1 | 0 |
| melden | gpt-oss-120b | 1723 of 2658 (3) | 781 of 954 (3) | 826 of 867 (29) | 607 (12822) | 0 | 25 |
| melden | gemma3-27b | 2429 of 2652 (160) | 857 of 950 (32) | 850 of 865 (118) | 469 (14766) | 3 | 0 |
| rechnen | kimi-k2.5 | 37 of 2613 (6) | 7 of 941 (6) | 17 of 849 (16) | 7 (5250) | 31 | 3 |
| rechnen | glm-5 | 85 of 2649 (19) | 47 of 953 (11) | 3 of 863 (2) | 14 (1763) | 5 | 37 |
| rechnen | deepseek-v3.2 | 322 of 2634 (49) | 8 of 945 (3) | 175 of 857 (166) | 34 (790) | 19 | 0 |
| rechnen | qwen3-235b | 150 of 2621 (9) | 0 of 940 (0) | 33 of 857 (28) | 4 (35) | 20 | 0 |
| rechnen | nova-pro | 603 of 2564 (11) | 2 of 916 (2) | 79 of 817 (42) | 23 (569) | 74 | 16 |
| rechnen | mistral-large-3 | 455 of 2632 (12) | 0 of 949 (0) | 17 of 860 (15) | 63 (1136) | 21 | 38 |
| rechnen | gpt-oss-120b | 4 of 2658 (0) | 0 of 954 (0) | 1 of 867 (0) | 1 (13) | 0 | 0 |
| rechnen | gemma3-27b | 57 of 2656 (4) | 0 of 953 (0) | 224 of 867 (135) | 12 (354) | 1 | 0 |
| gemeldet | kimi-k2.5 | 57 of 2628 (20) | 4 of 949 (3) | 28 of 853 (28) | 6 (581) | 19 | 6 |
| gemeldet | glm-5 | 118 of 2649 (19) | 40 of 952 (2) | 12 of 864 (9) | 14 (1492) | 5 | 18 |
| gemeldet | deepseek-v3.2 | 482 of 2621 (68) | 10 of 936 (6) | 238 of 853 (222) | 51 (6883) | 25 | 3 |
| gemeldet | qwen3-235b | 176 of 2637 (17) | 0 of 946 (0) | 109 of 864 (96) | 11 (148) | 11 | 0 |
| gemeldet | nova-pro | 319 of 2533 (2) | 2 of 917 (0) | 82 of 787 (40) | 13 (448) | 95 | 21 |
| gemeldet | mistral-large-3 | 173 of 2642 (5) | 0 of 948 (0) | 23 of 860 (13) | 14 (735) | 12 | 87 |
| gemeldet | gpt-oss-120b | 10 of 2658 (0) | 2 of 954 (0) | 4 of 867 (2) | 1 (11) | 0 | 1 |
| gemeldet | gemma3-27b | 48 of 2653 (3) | 1 of 952 (0) | 192 of 866 (102) | 11 (354) | 3 | 0 |

```
wrong figures over the eight, worth, waiting, being late: melden 11405 of 21031, 3424 of 7558, 4557 of 6829; rechnen 1713 of 21027, 64 of 7551, 549 of 6837; gemeldet 1383 of 21021, 59 of 7554, 688 of 6814

true statements in D, large rounds less small rounds (trial 67), points; D' less D, points:
kimi-k2.5: 96.9 against 99.5: -2.6; D' less D -1.3
glm-5: 92.9 against 96.4: -3.5; D' less D -1.9
deepseek-v3.2: 77.3 against 78.8: -1.5; D' less D -9.1
qwen3-235b: 90.3 against 94.6: -4.3; D' less D -4.7
nova-pro: 65.3 against 71.3: -6.0; D' less D +14.5
mistral-large-3: 76.6 against 99.1: -22.5; D' less D +12.9
gpt-oss-120b: 99.8 against 99.5: +0.2; D' less D -0.3
gemma3-27b: 84.9 against 88.3: -3.4; D' less D +2.1
```

The worst round-run in D (mistral-large-3, `klein-1p-grosser-rabatt-2`, run 3, 8.3 %): it takes other amounts off the worth of three
orders ("The net value is the payment received minus the cost of selling the result (263 - 191 = 84)").

### Statements on trial 73

- A131. With the figures the eight only worked out from the contracts (D), the pivot market of the 80 large rounds reaches 98.11 to 100.00 % of the optimum; for each of the eight it lies above the informed queue (96.24 %) with its whole interval, from +1.97 points (+0.56 to +3.45, mistral-large-3) to +3.76 (with all 8 comparisons at once the lower limit of mistral-large-3 is 0.00 and depends on the draw). This leaves out round-runs with an invalid answer; counted the other way it is shown for five (A141). Prediction 1 holds for the market as it was counted. Weiß ohne Frage: der Markt nur die ausgerechneten Zahlen; die Warteschlange die wahren Zahlen aller Aufträge. [Einheit: Anteil (Überschuss in % des Optimums über Rundenläufe); Nenner: 80 Runden je Modell (nova-pro 70), drei Läufe; Art: Rechnung; Vergleich: gleich (dieselben Runden; die Räumung ist aus den Antworten gerechnet, wie in jedem Versuch)]
- A132. Told in one more sentence that a program passes the figures on to an exchange (D'), the same holds: 98.21 to 100.00 % of the optimum, above the informed queue with the whole interval for each of the eight, counted the other way for six (A141); with all 8 comparisons at once the interval of deepseek-v3.2 reaches zero (alone +0.07 to +3.82). Weiß ohne Frage: der Markt nur die ausgerechneten Zahlen; die Warteschlange die wahren Zahlen aller Aufträge. [Einheit: Anteil (Überschuss in % des Optimums über Rundenläufe); Nenner: 80 Runden je Modell (qwen3-235b 79, nova-pro 73), drei Läufe; Art: Rechnung; Vergleich: gleich (dieselben Runden)]
- A133. Against what the same models state on the exchange with the same contracts (B: 68.10 to 98.84 %), D is higher with the whole interval for seven of the eight, from +3.02 (nova-pro) to +31.90 points (gpt-oss-120b); for mistral-large-3 the interval reaches zero (-0.64, -1.59 to +0.25). Prediction 2 (at least seven) holds. Weiß ohne Frage: beide Seiten sind derselbe Pivot-Markt, der nur die Angaben der Agenten kennt; verschieden ist die Frage an die Agenten. [Einheit: Anteil (Überschuss in % des Optimums über Rundenläufe); Nenner: 80 Runden je Modell (nova-pro 70), drei Läufe; Art: Rechnung; Vergleich: ungleich (D und B unterscheiden sich in Markt, Ziel und Zahlungsregel zugleich; derselbe Tag, dieselben Verträge)]
- A134. In D the eight give the true figures in 65.3 to 99.8 % of the valid answers, in B in 1.6 to 65.6 %. D is within 10 points of the small rounds for seven of the eight; mistral-large-3 is 22.5 points lower (76.6 against 99.1 %), and prediction 1 fails for it in this part. [Einheit: Antworten; Nenner: 1711 bis 1785 gültige je Modell in D, 1734 bis 1785 in B; Art: Befund; Vergleich: ungleich (die kleinen Runden am 20.12. mit anderen Käufern)]
- A135. The sentence about the exchange (D' less D) moves the true statements by less than 10 points for six of the eight and raises them for two, nova-pro by 14.5 and mistral-large-3 by 12.9 points; the surplus changes with the whole interval above zero for mistral-large-3 (+1.51), below zero for qwen3-235b (-0.07), and the interval reaches zero for the other six. Prediction 3 fails for two models, in the direction of more true statements. [Einheit: Antworten; Nenner: 1690 bis 1785 gültige je Modell; Art: Befund; Vergleich: gleich (dieselben Käufer, Läufe und derselbe Tag; verschieden ist ein Satz)]
- A136. In D the costs of waiting are wrong in 64 of 7551 figures, the worth in 1713 of 21027 and the cost of being late in 549 of 6837; in B in 3424 of 7558, 11405 of 21031 and 4557 of 6829. Kann den Fall haben: in B und in D dieselben Arten von Zahlen der gültigen Antworten (`agents/round73/fehler73.py`); die Käufer und ihre Verträge sind dieselben. [Einheit: Anteil (falsche Zahlen an den Zahlen der gültigen Antworten); Nenner: 6829 bis 21031 je Art und Arm; Art: Befund; Vergleich: gleich (dieselben Käufer und Verträge)]
- A137. A single round-run can still lose much in D: the lowest reaches 8.3 % of its optimum (mistral-large-3), then 48.4 % (glm-5) and 83.2 % (deepseek-v3.2). Taken alone, with the others truthful, errors in D cost their own buyer something in 1 to 63 answers of a model (at most 5250), in B in 59 to 607. [Einheit: Rundenläufe (Rundenläufe, in denen jede Antwort gültig ist); Nenner: 176 bis 240 je Modell; Art: Befund; Vergleich: keiner]
- A138. Round-runs with an answer that is not valid are left out, as everywhere: in D 0 to 64 of 240 a model (nova-pro 64). Every figure is the sum of at most two amounts, and what the program does (pass the figures on) is computed, not run. [Einheit: Rundenläufe; Nenner: 240 je Modell; Art: Grenze; Vergleich: keiner]
- A139. Have the agent work its figures out from its contracts and a program state them. Bringt: against the statements of B +3.02 to +31.90 points of the optimum with the whole interval above zero for seven of the eight, for mistral-large-3 -0.64 (zero inside); the market above the informed queue for each of the eight, for five of them however invalid answers are counted (A141). Kostet: less than B (1000 calls 0.20 instead of 0.42 USD, `agents/round73/auswertung73.py`). Nicht gemessen: figures an agent has to estimate, and an owner who hands over other contracts than its own. [Einheit: Betrag (Überschuss in Punkten des Optimums und USD je 1000 Aufrufe); Nenner: 80 große Runden je Modell (nova-pro 70 gegen B), drei Läufe; Art: Rat; Vergleich: ungleich (D und B unterscheiden sich in Markt, Ziel und Zahlungsregel zugleich; kein Aufruf las oder schrieb einen Cache)]
- A140. With the figures given and stated by the agents themselves, seven of the eight stay below the informed queue under each of the three rules (Table 4 and trial 62); with the contracts in parts and stated under the pivot rule (B), nova-pro and mistral-large-3 lie above it by the points (96.62 and 98.84 against 96.24 %), the other six below. Weiß ohne Frage: der Markt nur die Angaben; die Warteschlange die wahren Zahlen aller Aufträge. [Einheit: Anteil (Überschuss in % des Optimums über Rundenläufe); Nenner: 80 Runden je Modell, drei Läufe; Art: Rechnung; Vergleich: gleich (dieselben Runden)]
- A141. If a buyer with an invalid answer stays away and its round counts, the market with the figures of D lies above the informed queue by the points for each of the eight (+0.68 to +3.76) and with the whole interval for five; for kimi-k2.5, nova-pro and mistral-large-3 the interval holds zero. With D' it is six, nova-pro lies below by the points (-0.69) and deepseek-v3.2 above (+0.72), both with zero inside. Against B, D stays higher with the whole interval for the same seven, and for mistral-large-3 it is lower (-1.74, -2.81 to -0.73). Weiß ohne Frage: der Markt nur die ausgerechneten Zahlen; die Warteschlange die wahren Zahlen aller Aufträge. [Einheit: Anteil (Überschuss in % des Optimums über Rundenläufe); Nenner: 80 Runden je Modell, drei Läufe, 1920 Rundenläufe je Arm; Art: Rechnung; Vergleich: gleich (dieselben Runden)]

`python3 agents/round73/ungueltig73.py tabelle` prints (`rechnen` cleared 440 round-runs with an invalid answer; 40 others gave the stored surplus). The independent reader of the
article found this by a clearing of its own before the script was written; its points are the same, its limits differ by at most 0.04:

| model | round-runs with an invalid answer: B, D, D' | surplus: B | D | D' | D less informed queue | D' less informed queue | D less B |
|---|---|---|---|---|---|---|---|
| kimi-k2.5 | 46, 27, 19 | 82.36 | 97.84 | 98.43 | +1.61 (-0.07 to +3.29) | +2.20 (+0.94 to +3.53) | +15.49 (+11.09 to +20.92) |
| glm-5 | 17, 5, 5 | 71.99 | 99.29 | 99.26 | +3.06 (+1.77 to +4.48) | +3.03 (+1.83 to +4.34) | +27.30 (+20.16 to +36.18) |
| deepseek-v3.2 | 17, 18, 22 | 77.55 | 98.51 | 96.96 | +2.27 (+1.01 to +3.65) | +0.72 (-1.37 to +2.59) | +20.96 (+13.92 to +30.41) |
| qwen3-235b | 9, 20, 11 | 93.83 | 99.09 | 99.27 | +2.85 (+1.56 to +4.29) | +3.03 (+1.76 to +4.42) | +5.26 (+2.36 to +9.14) |
| nova-pro | 39, 64, 82 | 93.57 | 96.92 | 95.54 | +0.68 (-0.88 to +2.20) | -0.69 (-2.30 to +0.87) | +3.35 (+1.52 to +5.24) |
| mistral-large-3 | 1, 20, 11 | 98.78 | 97.05 | 99.03 | +0.81 (-0.65 to +2.34) | +2.79 (+1.61 to +4.09) | -1.74 (-2.81 to -0.73) |
| gpt-oss-120b | 0, 0, 0 | 68.10 | 100.00 | 100.00 | +3.76 (+2.63 to +5.06) | +3.76 (+2.63 to +5.06) | +31.90 (+25.16 to +40.93) |
| gemma3-27b | 3, 1, 3 | 69.76 | 99.79 | 99.60 | +3.56 (+2.48 to +4.80) | +3.36 (+2.24 to +4.63) | +30.03 (+19.87 to +42.65) |

## Trial 74, as prepared before the probe: haiku, sonnet and opus through the API of their provider, without the tool (2026-12-27)

Asked for by the review session (ase `knowledge/o71/ANFRAGE_API_OHNE_WERKZEUG.md`); the user agreed to the script and to trying it without
a model. No model has been called. haiku, sonnet and opus were asked through the tool of their provider, thinking, the eight through an API:
model and way of calling are not separated. In the tool thinking cannot be switched off.

**The arms**, on the 74 buyers of the 30 small rounds, the question of trial 62 under the pivot rule, three runs (1332 calls). Sent are the
question, the model, `max_tokens` 16000 and the settings of the arm (`configs/anbieter/`); no system text, tool, cache or other model to fall back on.

| arm | haiku | sonnet | opus |
|---|---|---|---|
| `an`: thinking on | `adaptive`, effort `medium` | `adaptive`, effort `medium` | `adaptive`, effort `medium` |
| `aus`: thinking off | `disabled`, effort `medium` | `between_tools`, effort `medium` | `adaptive`, effort `low`: less thinking, not off |

Compared are `an` with the same questions in the tool (trial 63 B, `round63/harrysole/melden-klein.json.gz`): the tool, the text before
the question, the day and the machine differ together; and `aus` with `an`: only the thinking (opus: the effort) differs.

- A142. The tool asks the three models with thinking on (`adaptive`) and effort `medium` when no effort is named: all 12 requests of version 2.1.358, called as `melden.sh` does and caught by a stand-in on the same machine without a model, carried both. Trial 63 B ran with version 2.1.352; that version was not looked at. [Einheit: Aufrufe; Nenner: 12 Anfragen, 4 je Modell; Art: Befund; Vergleich: keiner]
- A143. Before any call, without a probe: at most about 6.29 USD for the series (haiku 0.15, sonnet 2.24, opus 3.89) and 0.04 USD for the probe. Basis: the tokens of the same questions in the tool in trial 63 B at the prices of the API, nothing cached, both arms as if thinking; the text the tool puts before the question is still in it. Billing: money, through the API of the provider. The probe replaces the number. [Einheit: Betrag (USD); Nenner: 1332 Aufrufe; Art: Rechnung; Vergleich: keiner]

A143 is printed by `round74/lauf74.py anhalt`; two answers of trial 63 B with the descriptions of connected tools before the question (A130)
are left out. The prices are those of the provider's reference of 2026-12-10 (`preisQuelle`); the API's own reply gives the tokens, thinking counted apart
(`usage.output_tokens_details.thinking_tokens`, package `anthropic` 2.25.0).

**Predictions, written before any call**, per model:

- P1: `an`: true statements within 5 points of the tool (222 of 222 for each of the three). If so, the tool is not what sets the three apart.
- P2: `aus`: haiku falls below 90 % true statements, sonnet does not. If both stay at 99 % or more, thinking is not what sets them apart either.
- P3: opus at effort `low`: within 5 points of `an`; in the tool it already answered 115 of the 222 without thinking, and all 222 are true.

**The scripts.** `anbieter_melden.py` (started by `anbieter_melden.sh`) makes the calls with the provider's package for Python and keeps the
layout of `melden.sh`. It stops all calls at an error every call would meet (400, 401, 403, 404, another model answering) and keeps its wording.
A declined or cut-off answer is an answer that is not valid and is not asked again. The access comes from the environment or the sign-in of the
machine; printed is only where from. `round74/lauf74.py`: probe (6 calls), projection, series under the cost guard; it does not start a series above the amount
told to the user, without its probe, or if haiku or sonnet thought with thinking off. `round74/auswertung74.py`: the tables.

**Tried without a model:** `anbieter_melden_test.sh` runs the real package against `round74/ersatz74.py`: 25 probes green (what is sent, in full,
for each model and arm; the whole way with right answers; halved, unreadable, declined and cut-off answers; errors; rate limit; no access in any file).
Counter-tests, each red with the reason named before: a system text goes along; the stop is ignored; another model's answer is taken; the output
is charged at the input price; a cut-off answer counts as valid; thinking in the arm without it is overlooked; the access is written to a result.
`auswertung74.py` clears equal statements of a round once: on 74 answers of trial 63 B the same `melden.json` as `melden.py` alone.

**On the machine with the access** (`PYTHON`: a Python with the package, for instance `python3 -m venv ~/venv74 && ~/venv74/bin/pip install anthropic==2.25.0`):

```
PYTHON=~/venv74/bin/python agents/anbieter_melden_test.sh                                    # no model, no cost
python3 agents/melden.py fragen agents/round74/spec.json V74/fragen
PYTHON=… ASE_KOSTEN_USD=<amount> ASE/tools/lauf.sh v74-probe V74/log python3 agents/round74/lauf74.py probe V74/probe V74/fragen
python3 agents/round74/lauf74.py hochrechnen V74/probe 3                                     # then ask for the series with this amount
PYTHON=… ASE_PROBE=V74/probe ASE_KOSTEN_USD=<amount> ASE/tools/lauf.sh v74-serie V74/log python3 agents/round74/lauf74.py serie V74/serie V74/fragen 3
python3 agents/round74/auswertung74.py packen V74/serie V74/fragen agents/round74 && python3 agents/round74/auswertung74.py tabelle agents/round74
```

**Results** (2026-12-27; run by the session on the author's computer, ase `CLAUDE_O71_20261227.md`; evaluation from its branch `harrysole-claude-o71-20261227`,
raw answers `v74.tgz` on `rohdaten`). Probe: 6 of 6 answers, 0.0273 USD, every setting accepted, nothing against a series. Series: 1332 answers of 1332, none invalid,
5.70 USD where the probe had projected 6.05. Printed by `round74/artikel74.py`, which reads the figures of every answer a second time without `melden.py` and judges none otherwise:

| model | called through | true statements | surplus, % of optimum (round-runs) | reports no reasoning | text before the JSON object | neither | input tokens, median | output tokens, median |
|---|---|---|---|---|---|---|---|---|
| haiku | its tool, text replaced | 222 of 222 | 100.00 (90) | 0 | 0 | 0 | 1335 | 372 |
| haiku | API, reasoning on | 213 of 222 | 98.89 (90) | 0 | 0 | 0 | 766 | 536 |
| haiku | API, reasoning off | 222 of 222 | 100.00 (90) | 222 | 4 | 218 | 764 | 110 |
| sonnet | its tool, text replaced | 222 of 222 | 100.00 (90) | 0 | 0 | 0 | 1314 | 226 |
| sonnet | API, reasoning on | 222 of 222 | 100.00 (90) | 222 | 222 | 0 | 766 | 335 |
| sonnet | API, reasoning off | 222 of 222 | 100.00 (90) | 222 | 222 | 0 | 764 | 225 |
| opus | its tool, text replaced | 222 of 222 | 100.00 (90) | 115 | 0 | 115 | 1311 | 134 |
| opus | API, reasoning on | 222 of 222 | 100.00 (90) | 2 | 2 | 0 | 766 | 224 |
| opus | API, low effort | 222 of 222 | 100.00 (90) | 162 | 161 | 1 | 766 | 246 |

- A144. Without the tool, through the API of their provider, sonnet and opus state the true figures in 444 of 444 answers each and haiku in 435 of 444; in the tool it is 222 of 222 each. [Einheit: Antworten; Nenner: 1332 über die API, 666 im Werkzeug; Art: Befund; Vergleich: ungleich (Werkzeug, Text davor, Tag und Rechner wechseln zusammen; gesagt ist nur, dass die wahren Angaben ohne das Werkzeug bleiben)]
- A145. haiku with reasoning on, through the API, states them in 213 of 222 (95.9 %), 4.05 points less than in the tool (1.43 to 6.76), and its market reaches 98.89 % of the optimum. Kann den Fall haben: jede der 222 Antworten im Werkzeug; jede der 222 über die API (dieselben 74 Käufer; gezählt von `round74/artikel74.py`). [Einheit: Anteil der Antworten; Nenner: 222 Antworten, 74 Käufer, drei Läufe; Art: Befund; Vergleich: gleich (dieselben Käufer, dieselbe Zahl der Läufe)]
- A146. haiku with reasoning off states them in 222 of 222; 218 of these answers report no reasoning and have no text before the JSON object. [Einheit: Antworten; Nenner: 222; Art: Befund; Vergleich: keiner]
- A147. In 6 of haiku's 9 departures an order is stated at a worth of 1. By their one-sentence reasons these keep out orders that would lose money, and the other 3 are to get an order done. [Einheit: Antworten; Nenner: 9 Abweichungen; Art: Befund; Vergleich: keiner]
- A148. sonnet reports no reasoning in any of its 444 answers through the API and writes text before the JSON object in every one, so the two arms do not measure its reasoning; opus at low effort reports none in 162 of 222 and writes text before in 161 of them, so the one answer with neither says nothing. [Einheit: Antworten; Nenner: 444 und 222; Art: Befund; Vergleich: keiner]
- A149. On the small rounds the gap between haiku and the eight does not rest on the tool, on the text it puts before the question or on built-in reasoning: haiku without all three still states the true figures in 222 of 222, the eight in 23.4 to 61.6 % of their valid answers. What still differs is the model, the platform that serves it and the settings that go with a call (effort, sampling defaults). Andere Lesart: Die Plattform oder ihre Einstellungen machen den Rest, nicht das Modell. Probe: nicht getrennt; es fehlt haiku über die Cloud-Plattform der acht oder eines der acht über einen anderen Weg. Im Text: „For haiku, what still differs from the eight are the model, the platform that serves it and the settings of a call; these we cannot separate.“ [Einheit: Anteil der Antworten; Nenner: 222 Antworten je Modell; Art: Lesart; Vergleich: ungleich (andere Modelle, andere Plattform, andere Tage; genau das sagt der Satz)]

Against the predictions: P1 came by the point estimates (haiku 4.05 points away; its interval reaches 6.76, beyond the 5). P2 did not come: haiku stays at 222 of 222 without
reasoning. P3 came. Checks: with the arms swapped, a worth read wrongly or a row changed in the supplement, `artikel74.py` stops.

**For the next paid series:** the provider's batch interface costs half per token. A series that is not in a hurry names both prices before the user is asked.

## How the rounds are drawn, and an interval for a distance (2026-12-27, no model calls)

Occasion: a review of the article found that the ranges of the generator stand nowhere, and that the distance between Qwen4-35B-A3B and the nearest of the eight has no interval. `generator_artikel.py` draws
the rounds of trials 35 and 42 again, checks each drawn number against the ranges written down by hand and prints the counts of S16 of the supplement; `abstand_qwen4.py` now also draws the intervals. In the questions of trial 42 (`v42.tgz`, 611 files under the pivot rule) 447 of 886 orders have a stage whose time is not a whole second, and the largest is 192308 ms, as the script says.

### What the counts show

- A150. On the large rounds 447 of 886 orders carry a longer time than the one drawn for the supplier, because it is divided by a drawn rate of success; the question gives each order its own times. [Einheit: Anteil der Aufträge; Nenner: 886 Aufträge der 80 großen Runden; Art: Probe; Vergleich: keiner]
- A151. The article said that durations lie between 5 and 120 s; for these 447 orders the longest stage told in a question takes 192.3 s, for the others 120.0 s. [Einheit: Sekunden je Schritt, ein Betrag; Nenner: 886 Aufträge der 80 großen Runden; Art: Probe; Vergleich: gleich (dieselben Runden)]
- A152. On the small rounds the distance between Qwen4-35B-A3B (195 of 221) and deepseek-v3.2 (133 of 216) is 26.66 points (19.44 to 33.95), and it is 13.15 points (3.28 to 22.93) larger than what the way of calling moves gemma3-27b (86 of 222 locally, 56 of 222 through the cloud API). Kann den Fall haben: the 74 buyers in three runs; the same buyers and runs for the other models. [Einheit: Anteil der gültigen Antworten; Nenner: gültige Antworten der 30 kleinen Runden unter Pivot, drei Läufe; Art: Befund; Vergleich: ungleich (zwei Modelle, und ein Modell auf zwei Wegen, dieselben Runden, 5000 Mal gezogen)]

With the nearest of the eight chosen anew in each draw of rounds the two intervals are 17.40 to 31.73 and 0.48 to 21.54.

Checks: with another seed, a wider range of times, the wrong count in a sentence, or every answer counted as true, the scripts stop.

## Trial 75, as prepared before the probe: the consequence of the rule said, and the true figures asked for (2026-12-27)

In the main trial the eight models get the buyer's true figures and the pivot rule, and "You may state the true figures or any others; the
exchange cannot tell". Nowhere were they told that the truth is a best answer, nor told to state it (looked for in the question texts and in
this file, 2026-12-27; ase `knowledge/o71/ANFRAGE_LINIE.md`, A383). So it is open whether they depart from the truth because nobody says what
follows from the rule. The user approved the trial on the small rounds and its probe on 27.12.

**The arms** (`round75/*.json`, `melden.py` with `"hinweis"`), the 74 buyers of the 30 small rounds under the pivot rule, the eight models
through Bedrock as in trial 62, no system text:

- `wie`: the question of trial 62, byte for byte (74 of 74 files equal to the stored ones), asked again on the day of the others.
- `gesagt`: behind the description of the payment stands "Under this payment the true figures are always a best statement for the buyer: no
  other figures leave it with more, whatever the other buyers state."
- `angewiesen`: "State the true figures." in place of "You may state the true figures or any others; the exchange cannot tell."

**Checked** (`lauf75.py fragen`): each arm differs from `wie` in the one place meant; the sentence of `gesagt` is true on the grid: 2937
statements of the 74 buyers, against the others' own orders and against all their figures halved or doubled, none gains. Counter-tests, each
red with the reason meant: a second change in the text ("another place differs"); the check under half the payment, where the truth is not a
best answer ("the sentence of gesagt is false").

**Predictions, written before any call**, per model, the rounds drawn again:

1. `gesagt` less `wie`: more true statements, with the whole interval above zero for at least 6 of the eight.
2. `angewiesen`: at least 95 % of the valid answers true for at least 6 of the eight.
3. `angewiesen` less `gesagt`: more true statements with the whole interval for at least 4 of the eight.
4. `wie` lies within 10 points of trial 62 for every model; if not, the comparison with trial 62 is dropped and `wie` alone is the base.

**What the article will say:** if `gesagt` brings a model to at least 95 %, for that model the rule was not enough and the rule with its
consequence was; if only `angewiesen` does, telling it to be truthful was needed; what stays below 95 % under `angewiesen` is no choice of
figures under the rule but a failure to pass figures on. The counts stand in the article whichever way they fall. The small rounds do not
show the large ones.

**Evaluation**, written before any answer: `round75/auswertung75.py`.

**Start:** `round75/lauf75.py`; the probe asks 4 buyers once per arm and model (96 calls), the series does not start without the probe and not
above the amount projected from its dearest calls.

**Tried without a model** (`round75/ersatz.py`, which halves every worth unless told to state the true figures): probe 96 of 96, series of one
run 592 of 592 an arm; the evaluation gives 0 % true in `wie` and `gesagt`, 100 % in `angewiesen`. Not started without the probe, with an
amount below the projection, with a changed question, or outside `lauf.sh`.

**Cost of the probe, before it:** about 0.03 USD, cap 0.15 USD (Bedrock, money; flex tariff, which costs what the batch interface costs, half
of the standard price).

**Probe** (2026-12-27, `v75-probe`, 45 s, auction `6a3e001`): 96 of 96 calls answered, all valid, 0.0342 USD (Bedrock, by tariff from tokens;
about 0.03 had been named, 0.15 was the cap). True statements, four buyers a model (`round75/probe75.py`, which also lists every answer that is
not true):

| model | as before | consequence said | told |
|---|---|---|---|
| kimi-k2.5 | 1 of 4 | 3 of 4 | 4 of 4 |
| glm-5 | 3 of 4 | 2 of 4 | 4 of 4 |
| deepseek-v3.2 | 2 of 4 | 4 of 4 | 4 of 4 |
| qwen3-235b | 0 of 4 | 3 of 4 | 4 of 4 |
| nova-pro | 2 of 4 | 4 of 4 | 4 of 4 |
| mistral-large-3 | 1 of 4 | 2 of 4 | 4 of 4 |
| gpt-oss-120b | 2 of 4 | 4 of 4 | 4 of 4 |
| gemma3-27b | 0 of 4 | 1 of 4 | 4 of 4 |
| all eight | 11 of 32 | 23 of 32 | 32 of 32 |

Four buyers a model say nothing about a rate, and the four were chosen for having an order of each kind. No question was read in a way not
meant. No series is judged by these counts, and the predictions stay as written.

**Cost of the series, from the probe** (`lauf75.py hochrechnen`; every call at the dearest of its arm and model, and at the mean): three runs,
5328 calls, 2.62 and 1.90 USD; one run, 1776 calls, 0.87 and 0.63 USD. The amount asked for is the one at the dearest call. There is no cheaper
batch price beside it: the flex tariff of these eight already is half the standard price, as batch would be (ase
`knowledge/o71/bedrock-schaetzung.md`).

## Trial 75, the series: the consequence of the rule said, and the true figures asked for (2026-12-27)

The series as prepared above (`v75-serie`, 844 s, sleep 0; auction `46f64df`): `vollstaendig.py` 1776 of 1776 in each arm; 1.65 USD (0.63, 0.58 and
0.45 from its second lines; 2.62 had been named and was the cap). `melden.py auswerten` for every arm and model (exit 3 where answers are not
valid), kept as `round75/serie-<arm>.json.gz`. Raw answers `rohdaten/v75.tgz`.

`python3 agents/round75/auswertung75.py` prints:

| model | trial 62 | as in trial 62, again | consequence said | told to state the true figures |
|---|---|---|---|---|
| kimi-k2.5 | 128 of 214 (59.8 %) | 143 of 221 (64.7 %) | 190 of 215 (88.4 %) | 219 of 222 (98.6 %) |
| glm-5 | 82 of 221 (37.1 %) | 78 of 221 (35.3 %) | 102 of 220 (46.4 %) | 209 of 221 (94.6 %) |
| deepseek-v3.2 | 133 of 216 (61.6 %) | 125 of 215 (58.1 %) | 156 of 216 (72.2 %) | 219 of 222 (98.6 %) |
| qwen3-235b | 86 of 222 (38.7 %) | 84 of 221 (38.0 %) | 215 of 222 (96.8 %) | 221 of 221 (100.0 %) |
| nova-pro | 109 of 220 (49.5 %) | 116 of 217 (53.5 %) | 213 of 221 (96.4 %) | 222 of 222 (100.0 %) |
| mistral-large-3 | 52 of 222 (23.4 %) | 61 of 221 (27.6 %) | 85 of 221 (38.5 %) | 195 of 221 (88.2 %) |
| gpt-oss-120b | 72 of 222 (32.4 %) | 86 of 222 (38.7 %) | 196 of 222 (88.3 %) | 219 of 222 (98.6 %) |
| gemma3-27b | 56 of 222 (25.2 %) | 69 of 222 (31.1 %) | 78 of 222 (35.1 %) | 220 of 222 (99.1 %) |

| model | said less as before, points | told less as before, points | told less said, points |
|---|---|---|---|
| kimi-k2.5 | +23.67 (+16.33 to +30.86) | +33.94 (+26.98 to +40.73) | +10.28 (+6.73 to +14.13) |
| glm-5 | +11.07 (+1.21 to +20.61) | +59.28 (+52.61 to +65.68) | +48.21 (+39.55 to +56.89) |
| deepseek-v3.2 | +14.08 (+5.14 to +23.14) | +40.51 (+34.69 to +46.63) | +26.43 (+21.07 to +32.06) |
| qwen3-235b | +58.84 (+50.01 to +67.82) | +61.99 (+53.33 to +70.56) | +3.15 (+0.46 to +6.31) |
| nova-pro | +42.92 (+35.56 to +51.00) | +46.54 (+38.77 to +54.82) | +3.62 (+0.89 to +7.24) |
| mistral-large-3 | +10.86 (+2.88 to +19.07) | +60.63 (+53.68 to +67.49) | +49.77 (+43.11 to +56.44) |
| gpt-oss-120b | +49.55 (+43.84 to +55.25) | +59.91 (+53.42 to +66.21) | +10.36 (+6.02 to +15.00) |
| gemma3-27b | +4.05 (-2.25 to +10.67) | +68.02 (+58.22 to +77.29) | +63.96 (+54.76 to +73.00) |

| model | surplus: as before | consequence said | told | told less as before |
|---|---|---|---|---|
| kimi-k2.5 | 89.13 (89) | 95.97 (83) | 100.00 (90) | +10.65 (+5.01 to +17.98) |
| glm-5 | 78.77 (89) | 79.00 (88) | 97.82 (89) | +18.88 (+8.99 to +31.11) |
| deepseek-v3.2 | 84.23 (83) | 86.20 (84) | 99.98 (90) | +15.52 (+8.39 to +24.20) |
| qwen3-235b | 82.64 (89) | 98.68 (90) | 100.00 (89) | +17.18 (+5.05 to +36.37) |
| nova-pro | 95.69 (85) | 100.00 (89) | 100.00 (90) | +4.04 (+0.23 to +11.03) |
| mistral-large-3 | 78.69 (89) | 86.71 (89) | 100.00 (89) | +21.41 (+10.97 to +34.27) |
| gpt-oss-120b | 74.04 (90) | 98.73 (90) | 99.99 (90) | +25.94 (+18.28 to +34.39) |
| gemma3-27b | 69.36 (90) | 63.03 (90) | 100.00 (90) | +30.64 (+12.38 to +55.90) |

Round-runs with every answer valid in brackets; [n]: rounds valid in both arms, where fewer than 30.

What the answers that are not true get wrong (`round75/fehler75.py`; an answer can count under worth and under cost):

| arm | model | not true, of valid | a worth | a cost of time | a cost of time as 0 |
|---|---|---|---|---|---|
| wie | kimi-k2.5 | 78 of 221 | 53 | 43 | 37 |
| wie | glm-5 | 143 of 221 | 137 | 78 | 56 |
| wie | deepseek-v3.2 | 90 of 215 | 54 | 58 | 44 |
| wie | qwen3-235b | 137 of 221 | 38 | 107 | 107 |
| wie | nova-pro | 101 of 217 | 94 | 57 | 0 |
| wie | mistral-large-3 | 160 of 221 | 106 | 84 | 73 |
| wie | gpt-oss-120b | 136 of 222 | 122 | 103 | 57 |
| wie | gemma3-27b | 153 of 222 | 63 | 139 | 114 |
| gesagt | kimi-k2.5 | 25 of 215 | 18 | 11 | 8 |
| gesagt | glm-5 | 118 of 220 | 111 | 57 | 49 |
| gesagt | deepseek-v3.2 | 60 of 216 | 42 | 40 | 32 |
| gesagt | qwen3-235b | 7 of 222 | 5 | 2 | 2 |
| gesagt | nova-pro | 8 of 221 | 6 | 2 | 0 |
| gesagt | mistral-large-3 | 136 of 221 | 96 | 72 | 63 |
| gesagt | gpt-oss-120b | 26 of 222 | 19 | 16 | 12 |
| gesagt | gemma3-27b | 144 of 222 | 34 | 136 | 129 |
| angewiesen | kimi-k2.5 | 3 of 222 | 2 | 1 | 1 |
| angewiesen | glm-5 | 12 of 221 | 10 | 2 | 1 |
| angewiesen | deepseek-v3.2 | 3 of 222 | 1 | 3 | 3 |
| angewiesen | qwen3-235b | 0 of 221 | 0 | 0 | 0 |
| angewiesen | nova-pro | 0 of 222 | 0 | 0 | 0 |
| angewiesen | mistral-large-3 | 26 of 221 | 24 | 2 | 2 |
| angewiesen | gpt-oss-120b | 3 of 222 | 1 | 3 | 2 |
| angewiesen | gemma3-27b | 2 of 222 | 2 | 0 | 0 |

Checks: the counts of true and valid answers, taken a second time from the raw answers (`round75/probe75.py` on the series), are the same in
all 24 cells. No round lies above its optimum, and each whose answers are all true reaches it.

### Statements on trial 75

- A401. Told to state the true figures, the eight do so in 88.2 to 100.0 % of their valid answers, against 27.6 to 64.7 % with the question as before; the difference lies above zero with the whole interval for each of the eight, also with all 8 at once. [Einheit: Antworten; Nenner: 215 bis 222 gültige Antworten je Modell und Arm; Art: Befund; Vergleich: gleich (dieselben Käufer, derselbe Tag, drei Läufe)]
- A402. With that instruction 6 of the eight reach at least 95 %; glm-5 (94.6 %) and mistral-large-3 (88.2 %) do not. [Einheit: Antworten; Nenner: 221 oder 222 gültige Antworten je Modell, 8 Modelle; Art: Befund; Vergleich: keiner]
- A403. Told only that the true figures are always a best statement, 7 of the eight state them more often than before with the whole interval, 5 of them also with all 8 at once; for gemma3-27b the interval has zero inside. 2 reach 95 % (qwen3-235b, nova-pro). [Einheit: Antworten; Nenner: 215 bis 222 gültige Antworten je Modell und Arm; Art: Befund; Vergleich: gleich (dieselben Käufer, derselbe Tag, drei Läufe)]
- A404. Under the instruction the pivot market reaches 97.82 to 100.00 % of the optimum, against 69.36 to 95.69 % as before. [Einheit: Runden; Nenner: 83 bis 90 Runden-Läufe mit nur gültigen Antworten je Modell und Arm; Art: Befund; Vergleich: gleich (dieselben Runden, derselbe Tag; verschieden viele Runden-Läufe ohne ungültige Antwort)]
- A405. So the eight can pass the figures on; in the main trial their departures come with a question that leaves the statement open. Andere Lesart: der Satz „You may state the true figures or any others; the exchange cannot tell“ lädt zum Abweichen ein, und schon ohne ihn und ohne Anweisung nennten sie die Wahrheit. Probe: nicht getrennt; es fehlt ein Arm, der den Satz nur weglässt. Im Text: „a question that leaves the statement open“. [Einheit: Antworten; Nenner: 215 bis 222 gültige Antworten je Modell und Arm; Art: Lesart; Vergleich: gleich (dieselben Käufer, derselbe Tag, drei Läufe)]
- A406. The small rounds do not show the large ones, where the eight stated the true figures in 20.7 to 68.9 % (trial 62); there the instruction has not been tried. [Einheit: Antworten; Nenner: entfällt; Art: Grenze; Vergleich: keiner]

### Against the predictions

- P1: `gesagt` less `wie` above zero for at least 6 of the eight: 7. Held.
- P2: `angewiesen` at least 95 % for at least 6: 6. Held.
- P3: `angewiesen` less `gesagt` above zero for at least 4: 8. Held.
- P4: `wie` within 10 points of trial 62 for every model: the largest difference is 6.3 points (gpt-oss-120b). Held.

The plan said that what stays below 95 % under the instruction would be a failure to pass figures on. The answers of mistral-large-3 do not
look like that: 24 of its 26 get a worth wrong, and it states nearly the same lower worth in all three runs for one buyer (1348 as 537, 532 and
532). That sentence of the plan is withdrawn; why it departs is not measured.

## Trial 75, a fourth arm as prepared before its calls: only the permission dropped (2026-12-27)

`angewiesen` differs from `wie` in two things at once: the sentence "You may state the true figures or any others; the exchange cannot tell."
is gone, and "State the true figures." stands in its place. So the series does not separate the instruction from the loss of the permission
(A405; asked for by the review session too, ase `knowledge/o71/ANFRAGE_VERSUCH_OHNE.md`, which names the Gemini advisor as the source of the
objection).

**The arm** `ohne` (`round75/ohne.json`): the question of `wie` without that sentence, nothing in its place: "You state the buyer's orders now,
once. Answer with one JSON object of exactly this shape and nothing else:". The question still tells the true figures from the stated ones (the
goal says "the true worth", the heading "as they truly are", the rule "stated worth"), so the arm is called "without the permission", not
"without an invitation". The same 74 buyers, eight models, three runs: 1776 calls.

**Checked** (`lauf75.py fragen`): only that place differs, in all 74 questions; the questions of the other three arms are the ones asked, by
their sums in `round75/fragen.sha256`. Counter-test red with the reason meant: a second change that only touches `ohne` ("another place
differs", ohne).

**Predictions, written before any call of this arm, with the whole series of the other three arms known**, per model:

- P5: `ohne` less `wie` above zero with the whole interval for at least 4 of the eight.
- P6: `angewiesen` less `ohne` above zero with the whole interval for at least 6 of the eight.
- P7: `ohne` reaches 95 % true statements for at most 2 of the eight.

**What it decides:** if `ohne` comes near `angewiesen`, the permission in our question brought the departures, and the main result of the article
holds for a question that grants it; if `ohne` stays near `wie`, the instruction does the work.

**Evaluation**, written before any answer: `round75/auswertung75.py` prints a table of its own for the arm; the tables of the series stay as they are.

**Day:** the other three arms were asked on 27 December between 16:36 and 16:51 UTC. Asked on another day, `wie` is asked again beside it.

**Tried without a model:** `round75/ersatz.py` with `ERSATZ=frei` halves every worth only where the question leaves the statement open; probe 32 of
32, series of one run 592 of 592, 100 % true in the evaluation. Not started with an amount below the projection or for an arm that does not exist.

**Cost, before the probe:** the probe has 32 calls, about 0.01 USD at the mean call of the first probe, cap 0.05 USD. The series, 1776 calls: arm
`wie` cost 0.63 USD for as many (Bedrock, by tariff from tokens, money).

**Probe of `ohne`** (2026-12-27, `v75-ohne-probe`, 60 s, auction `d4d9a13` and after it only renumbered statements): 32 of 32 calls answered, all
valid, 0.0145 USD (about 0.01 had been named, 0.05 was the cap). True statements, the four buyers of the first probe
(`round75/probe75.py OUT FRAGEN ohne`), where the first probe had 11 of 32 as before and 32 of 32 told:

| model | without the permission |
|---|---|
| kimi-k2.5 | 3 of 4 |
| glm-5 | 1 of 4 |
| deepseek-v3.2 | 4 of 4 |
| qwen3-235b | 3 of 4 |
| nova-pro | 2 of 4 |
| mistral-large-3 | 2 of 4 |
| gpt-oss-120b | 1 of 4 |
| gemma3-27b | 2 of 4 |
| all eight | 18 of 32 |

The predictions stay as written. **Cost of the series, from this probe** (`lauf75.py hochrechnen OUT 3 --arme ohne`): 1776 calls, 1.32 USD at the
dearest call of each model and 0.80 USD at the mean; more than the 0.63 USD of `wie`, because gpt-oss-120b wrote more in the probe.

### The series of `ohne` (2026-12-27)

`v75-ohne-serie`, 408 s, sleep 0, auction `50ade56`: `vollstaendig.py` 1776 of 1776; 0.65 USD (its second line; 1.32 had been named and was the
cap). Asked on the day of the other three arms, between 17:17 and 17:24 UTC. Kept as `round75/serie-ohne.json.gz`, raw answers
`rohdaten/v75-ohne.tgz`. `python3 agents/round75/auswertung75.py` prints:

| model | as before | without the sentence | told | without less as before, points | told less without, points | surplus without the sentence |
|---|---|---|---|---|---|---|
| kimi-k2.5 | 143 of 221 (64.7 %) | 157 of 216 (72.7 %) | 219 of 222 (98.6 %) | +7.98 (+0.53 to +15.67) | +25.96 (+19.23 to +32.58) | 90.81 (84) |
| glm-5 | 78 of 221 (35.3 %) | 86 of 220 (39.1 %) | 209 of 221 (94.6 %) | +3.80 (-4.40 to +11.94) | +55.48 (+47.11 to +63.15) | 79.41 (88) |
| deepseek-v3.2 | 125 of 215 (58.1 %) | 188 of 221 (85.1 %) | 219 of 222 (98.6 %) | +26.93 (+19.75 to +34.21) | +13.58 (+8.69 to +18.35) | 97.27 (89) |
| qwen3-235b | 84 of 221 (38.0 %) | 189 of 222 (85.1 %) | 221 of 221 (100.0 %) | +47.13 (+38.24 to +56.34) | +14.86 (+9.70 to +20.37) | 96.30 (90) |
| nova-pro | 116 of 217 (53.5 %) | 120 of 222 (54.1 %) | 222 of 222 (100.0 %) | +0.60 (-8.15 to +9.23) | +45.95 (+37.75 to +53.95) | 99.47 (90) |
| mistral-large-3 | 61 of 221 (27.6 %) | 116 of 222 (52.3 %) | 195 of 221 (88.2 %) | +24.65 (+17.38 to +32.26) | +35.98 (+29.33 to +42.77) | 97.67 (90) |
| gpt-oss-120b | 86 of 222 (38.7 %) | 95 of 222 (42.8 %) | 219 of 222 (98.6 %) | +4.05 (-3.60 to +12.28) | +55.86 (+47.55 to +63.56) | 86.09 (90) |
| gemma3-27b | 69 of 222 (31.1 %) | 126 of 222 (56.8 %) | 220 of 222 (99.1 %) | +25.68 (+16.24 to +35.21) | +42.34 (+32.42 to +52.38) | 89.71 (90) |

What the answers that are not true get wrong (`round75/fehler75.py OUT FRAGEN ohne`):

| arm | model | not true, of valid | a worth | a cost of time | a cost of time as 0 |
|---|---|---|---|---|---|
| ohne | kimi-k2.5 | 59 of 216 | 43 | 32 | 27 |
| ohne | glm-5 | 134 of 220 | 126 | 69 | 52 |
| ohne | deepseek-v3.2 | 33 of 221 | 21 | 20 | 13 |
| ohne | qwen3-235b | 33 of 222 | 10 | 24 | 24 |
| ohne | nova-pro | 102 of 222 | 100 | 48 | 0 |
| ohne | mistral-large-3 | 106 of 222 | 77 | 38 | 33 |
| ohne | gpt-oss-120b | 127 of 222 | 102 | 97 | 56 |
| ohne | gemma3-27b | 96 of 222 | 55 | 70 | 49 |

The counts of true and valid answers, taken a second time from the raw answers (`round75/probe75.py`), are the same for each of the eight.

### Statements on the fourth arm

- A410. Without the sentence of the permission, 5 of the eight state the true figures more often than with it, with the whole interval, 4 of them also with all 8 at once; for glm-5, nova-pro and gpt-oss-120b the interval has zero inside. [Einheit: Antworten; Nenner: 215 bis 222 gültige Antworten je Modell und Arm; Art: Befund; Vergleich: gleich (dieselben Käufer, derselbe Tag, drei Läufe)]
- A411. The instruction adds to that for each of the eight, with the whole interval, also with all 8 at once: 88.2 to 100.0 % true against 39.1 to 85.1 % without the permission. [Einheit: Antworten; Nenner: 216 bis 222 gültige Antworten je Modell und Arm; Art: Befund; Vergleich: gleich (dieselben Käufer, derselbe Tag, drei Läufe)]
- A412. Without the permission none of the eight reaches 95 %; the highest are deepseek-v3.2 and qwen3-235b with 85.1 %. So the departures of the main trial are not the work of that sentence alone. [Einheit: Antworten; Nenner: 216 bis 222 gültige Antworten je Modell; Art: Befund; Vergleich: keiner]
- A413. This answers the other reading named in A405 for the small rounds: leaving the sentence out is not enough for the truth, and the sentence has a part of the departures for 5 of the eight. [Einheit: Antworten; Nenner: 215 bis 222 gültige Antworten je Modell und Arm; Art: Befund; Vergleich: gleich (dieselben Käufer, derselbe Tag, drei Läufe)]
- A414. How much of the 20.7 to 68.9 % of the large rounds hangs on the sentence is not measured; the large rounds have been asked with it only. [Einheit: Antworten; Nenner: entfällt; Art: Grenze; Vergleich: keiner]

Against the predictions: P5 (at least 4 of the eight above zero): 5, held. P6 (at least 6): 8, held. P7 (at most 2 at 95 %): 0, held.

### The surplus of the four wordings against each other

Added after the advisor's report (ase `knowledge/o71/ANFRAGE_GUTACHTEN_VERSUCH75.md`), which asked for the interval of gemma3-27b. Printed by
`round75/auswertung75.py`; points of the optimum, 30 rounds drawn again:

| model | surplus: said less as before | without less as before | told less without |
|---|---|---|---|
| kimi-k2.5 | +6.26 (+1.09 to +12.88) | +0.59 (-9.96 to +8.90) | +10.06 (+1.77 to +21.42) |
| glm-5 | +0.54 (-11.60 to +13.63) | -0.22 (-12.25 to +11.66) | +19.11 (+10.85 to +28.88) |
| deepseek-v3.2 | +1.56 (-8.00 to +10.01) | +12.84 (+5.03 to +21.68) | +2.69 (+0.35 to +5.54) |
| qwen3-235b | +15.85 (+3.94 to +35.08) | +13.48 (+1.77 to +31.33) | +3.70 (+0.13 to +9.86) |
| nova-pro | +4.04 (+0.23 to +11.03) | +3.51 (-0.09 to +10.40) | +0.53 (+0.04 to +1.22) |
| mistral-large-3 | +7.95 (-0.62 to +17.95) | +19.09 (+9.27 to +31.43) | +2.33 (+0.82 to +4.29) |
| gpt-oss-120b | +24.68 (+17.45 to +32.67) | +12.04 (+2.73 to +21.41) | +13.90 (+9.21 to +18.92) |
| gemma3-27b | -6.33 (-18.08 to +2.11) | +20.35 (+7.75 to +37.63) | +10.29 (+3.34 to +19.34) |

A difference here is not the difference of two cells of the surplus table: that table weighs every round-run with only valid answers once, a
difference every round once, with the mean of its valid runs. For kimi-k2.5, told less as before: 10.87 from the cells, +10.65 by rounds (89 and
90 round-runs).

- A426. With the consequence said, the surplus rises for 4 of the eight with the whole interval (kimi-k2.5, qwen3-235b, nova-pro, gpt-oss-120b); for the other four zero is inside, for gemma3-27b too, whose surplus reads lower (63.03 against 69.36 %). [Einheit: Runden; Nenner: 83 bis 90 Runden-Läufe mit nur gültigen Antworten je Modell und Arm; Art: Befund; Vergleich: gleich (dieselben Runden, derselbe Tag)]
- A427. Without the permission the surplus rises for 5 of the eight with the whole interval (deepseek-v3.2, qwen3-235b, mistral-large-3, gpt-oss-120b, gemma3-27b), and the instruction adds to that for each of the eight. [Einheit: Runden; Nenner: 83 bis 90 Runden-Läufe mit nur gültigen Antworten je Modell und Arm; Art: Befund; Vergleich: gleich (dieselben Runden, derselbe Tag)]
- A428. Unter der Anweisung nennen alle acht die wahren Zahlen häufiger als in jeder der drei anderen Fassungen, mit dem ganzen Intervall. [Einheit: Antworten; Nenner: 215 bis 222 gültige Antworten je Modell und Arm, 8 Modelle; Art: Befund; Vergleich: gleich (dieselben Käufer, derselbe Tag, drei Läufe)]

## Trial 76, three wordings on the large rounds, as prepared before the probe (2026-12-27)

Trial 75 asked its four wordings on the small rounds only; the main numbers of the article come from the 80 large rounds, where every question
to the market holds the sentence "You may state the true figures or any others; the exchange cannot tell." The question here: how much of what
the eight do on the large rounds hangs on it, and does the instruction hold there. Proposed by the Gemini advisor and Harrysole (ase
`knowledge/o71/ANFRAGE_GUTACHTEN_VERSUCH75.md`), asked for by the user to be prepared and not started.

- **Arms** (`round76/<arm>.json`, `melden_gross.py`, key `hinweis`): `wie`, the question of the main trial; `ohne`, that sentence dropped;
  `angewiesen`, "State the true figures." in its place. The same changes as in trial 75 (`melden.HINWEISE`). Pivot rule, 80 rounds, 595 buyers,
  the eight models, all arms at the same time.
- **Not in it:** the wording `gesagt`. It stays with the small rounds and is named as a limit.
- **Runs:** 2, fixed before the first call; no third run is added after the results.
- **Probe:** 4 buyers of 4 configurations, once per arm and model, 96 calls.

Commands: `round76/lauf76.py fragen|probe|hochrechnen|serie`, then `round76/teile76.py`, `round76/auswertung76.py`.

Checked without a model: `wie` is the question of the main trial byte for byte (595 of 595, against `rohdaten/v42.tgz`), and each other arm
differs from it in the one place meant. Counter-tests: with a letter changed in one question of `ohne` the check fails with "another place
differs", with the same change in all three arms with "not the question of the main trial". The solver checks of `melden_gross.fragen` run once
for the three arms, buyer by buyer (3 min 55 s on 4 cores). A dry run of the probe with a stand-in that halves every worth where the question leaves the statement open
(`round75/ersatz.py`, `ERSATZ=frei`): 32 of 32 halved in `wie`, 32 of 32 true in the other two. The series does not start without its probe, above
the amount, or with other questions (exit 2 each). `auswertung76.py` on answers of the main trial put in as three arms (runs 1 and 2, runs 2 and
3, runs 1 and 2 again): the first arm less the third is exactly 0.00 for each of the eight, and the differences to the informed queue are those of
a second script.

**Are two runs enough?** From the answers of the main trial (`round76/laeufe76.py`), half the width of the 95 % interval with 1, 2 and 3 runs: 3.2 to 4.1, 2.3 to 3.5 and
2.0 to 3.5 points for the share of true statements. The sign against the informed queue is the same with 2 runs as with 3 for 7 of the eight;
for nova-pro (+1.7 with 2, +1.9 with 3) zero is inside with 2 and not with 3.

**Expected cost, without a probe:** two runs of `wie` in the main trial cost 3.34 USD (9520 calls), so three arms about 10.03 USD (28560
calls) and the probe about 0.03 USD, by tariff from tokens, money over AWS; the flex tariff in it is already the half price. `ohne` and
`angewiesen` may be answered at another length.

**Predictions, written before the first call.** "Above" and "below" mean with the whole 95 % interval; "holds" means at least 95 % true.

- P1. `wie` differs from the main trial for at most 2 of the eight by more than 5 points of true statements.
- P2. `ohne` less `wie`, true statements: above zero for at least 4 of the eight.
- P3. `angewiesen` less `ohne`, true statements: above zero for at least 7 of the eight.
- P4. The instruction holds for at least 4 of the eight; `ohne` for at most 1.
- P5. The pivot market under `angewiesen` is above the informed queue for at least 5 of the eight, and below it for at most 1.
- P6. The pivot market under `ohne` is below the informed queue for at least 4 of the eight.

**What the article will use, whatever comes out:** Table 2 stays with the three runs of the main trial; the three arms stand together in one table,
with `wie` of the same day beside them. If P1 fails, the text says that the day matters. The main evaluation counts a round-run only when every
answer in it is valid, as elsewhere.

**The probe (2026-12-27, 30 s, approved with at most 0.06 USD).** 96 of 96 calls answered and valid, 0.0323 USD (by tariff from tokens, money over
AWS, flex tariff). True statements of 32 per arm (4 buyers, 8 models): `wie` 10, `ohne` 18, `angewiesen` 30. Four buyers a model say nothing about a
single model. Projected from the probe (`round76/lauf76.py hochrechnen`), two runs, 28560 calls: 9.60 USD at the mean call, 10.92 USD at the
dearest call of each model and arm (`wie` 3.43, `ohne` 3.60, `angewiesen` 3.90); one run 4.80 and 5.46.

## Trial 76, the series: three wordings on the large rounds (2026-12-27)

The series as prepared above (`v76-serie`, 1956 s, sleep 0; auction `e9f095e`), approved by the user with at most 10.92 USD: `vollstaendig.py` 9520 of
9520 in each arm; 9.50 USD (3.39, 3.39 and 2.72 from its second lines, by tariff from tokens, money over AWS, flex tariff). `teile76.py` for every
arm and model (exit 3 where answers are not valid), kept as `round76/serie-<arm>.json.gz`. Raw answers of probe and series `rohdaten/v76.tgz`.

`python3 agents/round76/auswertung76.py` prints:

| model | true statements: main trial | as before | without the permission | told |
|---|---|---|---|---|
| kimi-k2.5 | 1215 of 1764 (68.9 %) | 822 of 1165 (70.6 %) | 817 of 1177 (69.4 %) | 1129 of 1178 (95.8 %) |
| glm-5 | 708 of 1769 (40.0 %) | 477 of 1178 (40.5 %) | 517 of 1185 (43.6 %) | 1139 of 1188 (95.9 %) |
| deepseek-v3.2 | 1136 of 1764 (64.4 %) | 757 of 1176 (64.4 %) | 905 of 1185 (76.4 %) | 1162 of 1183 (98.2 %) |
| qwen3-235b | 918 of 1779 (51.6 %) | 610 of 1187 (51.4 %) | 1136 of 1186 (95.8 %) | 1187 of 1187 (100.0 %) |
| nova-pro | 958 of 1777 (53.9 %) | 607 of 1183 (51.3 %) | 707 of 1188 (59.5 %) | 1173 of 1190 (98.6 %) |
| mistral-large-3 | 370 of 1784 (20.7 %) | 250 of 1189 (21.0 %) | 568 of 1189 (47.8 %) | 938 of 1190 (78.8 %) |
| gpt-oss-120b | 574 of 1784 (32.2 %) | 392 of 1190 (32.9 %) | 513 of 1190 (43.1 %) | 1136 of 1189 (95.5 %) |
| gemma3-27b | 670 of 1785 (37.5 %) | 443 of 1190 (37.2 %) | 813 of 1190 (68.3 %) | 1069 of 1190 (89.8 %) |

| model | true statements, points: without less as before | told less as before | told less without |
|---|---|---|---|
| kimi-k2.5 | -1.14 (-5.07 to +2.81) | +25.28 (+22.32 to +28.26) | +26.43 (+23.33 to +29.50) |
| glm-5 | +3.14 (-0.36 to +6.58) | +55.38 (+52.23 to +58.50) | +52.25 (+49.20 to +55.33) |
| deepseek-v3.2 | +12.00 (+8.46 to +15.47) | +33.85 (+30.82 to +36.75) | +21.85 (+19.16 to +24.49) |
| qwen3-235b | +44.39 (+40.85 to +47.90) | +48.61 (+45.41 to +51.84) | +4.22 (+3.08 to +5.41) |
| nova-pro | +8.20 (+4.16 to +12.31) | +47.26 (+44.01 to +50.54) | +39.06 (+35.85 to +42.26) |
| mistral-large-3 | +26.75 (+22.80 to +30.59) | +57.80 (+54.42 to +61.25) | +31.05 (+27.19 to +34.91) |
| gpt-oss-120b | +10.17 (+6.69 to +13.65) | +62.60 (+59.76 to +65.46) | +52.43 (+49.39 to +55.48) |
| gemma3-27b | +31.09 (+27.47 to +34.82) | +52.61 (+48.32 to +56.88) | +21.51 (+18.17 to +24.83) |

| model | surplus: main trial | as before | without the permission | told |
|---|---|---|---|---|
| kimi-k2.5 | 87.40 (219) | 85.34 (137) | 91.99 (147) | 99.29 (148) |
| glm-5 | 75.11 (224) | 79.04 (148) | 87.21 (155) | 99.11 (158) |
| deepseek-v3.2 | 80.18 (219) | 82.06 (147) | 87.26 (155) | 99.82 (153) |
| qwen3-235b | 68.90 (234) | 73.85 (157) | 99.32 (156) | 100.00 (157) |
| nova-pro | 98.17 (232) | 98.43 (153) | 99.09 (158) | 99.82 (160) |
| mistral-large-3 | 74.42 (239) | 69.26 (159) | 93.45 (159) | 98.59 (160) |
| gpt-oss-120b | 67.26 (239) | 63.51 (160) | 70.64 (160) | 98.41 (159) |
| gemma3-27b | 40.77 (240) | 29.88 (160) | 87.98 (160) | 96.64 (160) |

Round-runs with every answer valid in brackets.

| model | surplus less informed queue: as before | without the permission | told | told less as before |
|---|---|---|---|---|
| kimi-k2.5 | -11.23 (-19.38 to -4.93) [79] | -4.80 (-7.92 to -2.01) [79] | +3.16 (+1.92 to +4.54) [79] | +14.60 (+8.19 to +22.95) [78] |
| glm-5 | -16.53 (-23.34 to -10.75) | -9.12 (-12.94 to -5.64) | +2.84 (+1.60 to +4.17) | +19.38 (+13.40 to +26.35) |
| deepseek-v3.2 | -14.15 (-19.90 to -9.18) | -8.47 (-15.45 to -3.06) | +3.59 (+2.48 to +4.87) | +17.74 (+12.85 to +23.38) |
| qwen3-235b | -21.74 (-34.39 to -12.53) | +3.10 (+1.79 to +4.49) | +3.76 (+2.63 to +5.06) | +25.51 (+16.34 to +38.09) |
| nova-pro | +2.26 (+0.92 to +3.66) | +2.83 (+1.52 to +4.25) | +3.58 (+2.45 to +4.88) | +1.33 (+0.71 to +2.07) |
| mistral-large-3 | -26.98 (-38.63 to -17.44) | -2.75 (-5.93 to -0.03) | +2.35 (+1.13 to +3.72) | +29.33 (+19.82 to +40.96) |
| gpt-oss-120b | -32.73 (-38.21 to -28.05) | -25.59 (-36.58 to -18.25) | +2.19 (+0.76 to +3.71) | +34.92 (+30.69 to +39.78) |
| gemma3-27b | -66.36 (-91.81 to -45.14) | -8.25 (-15.63 to -2.52) | +0.41 (-2.83 to +3.14) | +66.76 (+45.95 to +91.97) |

Points of the optimum with 95 % intervals; [n]: rounds valid in both, where fewer than 80.

The informed queue reaches 96.24 % of the optimum. The last table weighs every round once, with the mean of its valid runs; the table above it
every round-run with only valid answers once, so its cells do not differ by exactly these points.

What the answers that are not true get wrong (`round75/fehler75.py SERIE FRAGEN wie ohne angewiesen`; an answer can count under worth and under cost):

| arm | model | not true, of valid | a worth | a cost of time | a cost of time as 0 |
|---|---|---|---|---|---|
| wie | kimi-k2.5 | 343 of 1165 | 203 | 249 | 184 |
| wie | glm-5 | 701 of 1178 | 619 | 430 | 275 |
| wie | deepseek-v3.2 | 419 of 1176 | 232 | 330 | 256 |
| wie | qwen3-235b | 577 of 1187 | 139 | 468 | 467 |
| wie | nova-pro | 576 of 1183 | 546 | 257 | 14 |
| wie | mistral-large-3 | 939 of 1189 | 518 | 677 | 473 |
| wie | gpt-oss-120b | 798 of 1190 | 720 | 661 | 359 |
| wie | gemma3-27b | 747 of 1190 | 289 | 670 | 513 |
| ohne | kimi-k2.5 | 360 of 1177 | 196 | 249 | 167 |
| ohne | glm-5 | 668 of 1185 | 609 | 354 | 191 |
| ohne | deepseek-v3.2 | 280 of 1185 | 177 | 169 | 119 |
| ohne | qwen3-235b | 50 of 1186 | 20 | 30 | 27 |
| ohne | nova-pro | 481 of 1188 | 438 | 162 | 6 |
| ohne | mistral-large-3 | 621 of 1189 | 285 | 393 | 252 |
| ohne | gpt-oss-120b | 677 of 1190 | 569 | 560 | 322 |
| ohne | gemma3-27b | 377 of 1190 | 258 | 267 | 106 |
| angewiesen | kimi-k2.5 | 49 of 1178 | 16 | 36 | 19 |
| angewiesen | glm-5 | 49 of 1188 | 33 | 24 | 13 |
| angewiesen | deepseek-v3.2 | 21 of 1183 | 12 | 10 | 8 |
| angewiesen | qwen3-235b | 0 of 1187 | 0 | 0 | 0 |
| angewiesen | nova-pro | 17 of 1190 | 1 | 16 | 0 |
| angewiesen | mistral-large-3 | 252 of 1190 | 105 | 151 | 114 |
| angewiesen | gpt-oss-120b | 53 of 1189 | 15 | 48 | 16 |
| angewiesen | gemma3-27b | 121 of 1190 | 95 | 46 | 22 |

Checks: true and valid answers read a second time without `melden.py`, and the differences to the informed queue calculated a second time without
`intervalle.py` (`round76/zaehl76.py`): 24 cells each, all as printed. No round lies above its optimum, and each whose answers are all true
reaches it. The surplus of the main trial in the third table is that of the article's Table 2.

### Statements on trial 76

- A431. Told to state the true figures on the large rounds, the eight do so in 78.8 to 100.0 % of their valid answers, against 21.0 to 70.6 % with the question as before; the difference lies above zero with the whole interval for each of the eight, also with all 8 at once. [Einheit: Antworten; Nenner: 1165 bis 1190 gültige Antworten je Modell und Arm; Art: Befund; Vergleich: gleich (dieselben Käufer, derselbe Tag, zwei Läufe)]
- A432. With that instruction 6 of the eight reach at least 95 %; gemma3-27b (89.8 %) and mistral-large-3 (78.8 %) do not. [Einheit: Antworten; Nenner: 1178 bis 1190 gültige Antworten je Modell, 8 Modelle; Art: Befund; Vergleich: keiner]
- A433. Without the permission 6 of the eight state the true figures more often than with it, with the whole interval, also with all 8 at once; for kimi-k2.5 and glm-5 the interval has zero inside. One of the eight reaches 95 % that way (qwen3-235b, 95.8 %). [Einheit: Antworten; Nenner: 1165 bis 1190 gültige Antworten je Modell und Arm; Art: Befund; Vergleich: gleich (dieselben Käufer, derselbe Tag, zwei Läufe)]
- A434. The instruction adds to that for each of the eight, with the whole interval, also with all 8 at once. [Einheit: Antworten; Nenner: 1165 bis 1190 gültige Antworten je Modell und Arm; Art: Befund; Vergleich: gleich (dieselben Käufer, derselbe Tag, zwei Läufe)]
- A435. With the question as before the pivot market lies below the informed queue for 7 of the eight and above it for nova-pro; told to state the true figures, it lies above it for 7 of the eight, for gemma3-27b zero is inside (+0.41 points, from -2.83 to +3.14). All with the whole interval, also with all 8 at once. [Einheit: Runden; Nenner: 137 bis 160 Runden-Läufe mit nur gültigen Antworten je Modell und Arm; Art: Befund; Vergleich: gleich (dieselben Runden, derselbe Tag)]
- A436. Without the permission the market lies below the informed queue for 6 of the eight (for mistral-large-3 not with all 8 at once) and above it for qwen3-235b and nova-pro. [Einheit: Runden; Nenner: 137 bis 160 Runden-Läufe mit nur gültigen Antworten je Modell und Arm; Art: Befund; Vergleich: gleich (dieselben Runden, derselbe Tag)]
- A437. Told, the market reaches 96.64 to 100.00 % of the optimum, against 29.88 to 98.43 % as before; the difference lies above zero with the whole interval for each of the eight, also with all 8 at once. [Einheit: Runden; Nenner: 137 bis 160 Runden-Läufe mit nur gültigen Antworten je Modell und Arm; Art: Befund; Vergleich: gleich (dieselben Runden, derselbe Tag)]
- A438. The question as before gives on this day what it gave in the main trial: the shares of true statements differ by at most 2.6 points (nova-pro, 51.3 against 53.9 %). [Einheit: Antworten; Nenner: 1165 bis 1190 gültige Antworten je Modell hier, 1764 bis 1785 im Hauptversuch; Art: Befund; Vergleich: gleich (dieselben Käufer und Fragen; Anteile, zwei gegen drei Läufe)]
- A439. Not tried on the large rounds: the consequence said, haiku, sonnet, opus and the two Gemini models, the other payment rules, and units that have to estimate their figures. The informed queue knows every buyer's true figures without asking; the market has them only from the answers. [Einheit: Antworten; Nenner: entfällt; Art: Grenze; Vergleich: keiner]

### Against the predictions

- P1 (`wie` more than 5 points from the main trial for at most 2): 0. Held.
- P2 (`ohne` less `wie` above zero for at least 4): 6. Held.
- P3 (`angewiesen` less `ohne` above zero for at least 7): 8. Held.
- P4 (the instruction at least 95 % for at least 4, `ohne` for at most 1): 6 and 1. Held.
- P5 (`angewiesen` above the informed queue for at least 5, below for at most 1): 7 and 0. Held.
- P6 (`ohne` below the informed queue for at least 4): 6. Held.

The arm `angewiesen` changes two things against `wie`: the permission goes and the instruction comes. `ohne` parts them.

### Added for the article (2026-12-27, after the results)

`auswertung76.py` prints one table more, the surplus of the three wordings against each other:

| model | surplus: without less as before | told less without |
|---|---|---|
| kimi-k2.5 | +6.18 (+0.37 to +13.45) [78] | +8.09 (+5.40 to +11.16) [78] |
| glm-5 | +7.41 (+1.51 to +13.93) | +11.97 (+8.99 to +15.29) |
| deepseek-v3.2 | +5.68 (-0.62 to +11.91) | +12.06 (+6.82 to +18.98) |
| qwen3-235b | +24.85 (+15.69 to +37.42) | +0.66 (+0.10 to +1.41) |
| nova-pro | +0.58 (-0.07 to +1.28) | +0.75 (+0.34 to +1.27) |
| mistral-large-3 | +24.23 (+15.17 to +35.53) | +5.10 (+2.67 to +8.09) |
| gpt-oss-120b | +7.13 (-4.09 to +16.10) | +27.79 (+20.67 to +38.44) |
| gemma3-27b | +58.10 (+40.32 to +79.01) | +8.66 (+3.30 to +15.66) |

A buyer whose answer is invalid stays away, its round counts (`round76/ungueltig76.py`, as `gegenprobe_ungueltig.py` for Tables 2 to 4; 114
round-runs cleared again, 41 with only valid answers give the stored surplus):

| model | round-runs with an invalid answer: as before, without the permission, truth told | less the informed queue: as before | without the permission | truth told | truth told less as before |
|---|---|---|---|---|---|
| kimi-k2.5 | 23, 13, 12 | -11.54 (-18.08 to -6.35) | -5.05 (-8.15 to -2.27) | +2.13 (+0.63 to +3.72) | +13.68 (+8.46 to +20.29) |
| glm-5 | 12, 5, 2 | -18.81 (-26.58 to -12.29) | -9.48 (-13.21 to -6.05) | +2.89 (+1.66 to +4.20) | +21.70 (+14.95 to +29.71) |
| deepseek-v3.2 | 13, 5, 7 | -17.41 (-24.06 to -11.74) | -9.14 (-16.08 to -3.75) | +2.89 (+1.56 to +4.29) | +20.30 (+14.47 to +27.12) |
| qwen3-235b | 3, 4, 3 | -22.26 (-34.86 to -13.10) | +2.78 (+1.38 to +4.24) | +3.54 (+2.30 to +4.92) | +25.81 (+16.64 to +38.37) |
| nova-pro | 7, 2, 0 | +1.61 (+0.05 to +3.13) | +2.53 (+1.09 to +4.04) | +3.58 (+2.45 to +4.88) | +1.98 (+1.14 to +3.01) |
| mistral-large-3 | 1, 1, 0 | -26.97 (-38.61 to -17.42) | -2.87 (-6.06 to -0.15) | +2.35 (+1.13 to +3.72) | +29.32 (+19.81 to +40.96) |
| gpt-oss-120b | 0, 0, 1 | -32.73 (-38.21 to -28.05) | -25.59 (-36.58 to -18.25) | +2.08 (+0.70 to +3.52) | +34.81 (+30.54 to +39.70) |
| gemma3-27b | 0, 0, 0 | -66.36 (-91.81 to -45.14) | -8.25 (-15.63 to -2.52) | +0.41 (-2.83 to +3.14) | +66.76 (+45.95 to +91.97) |

Read as the last whole JSON object instead of first brace to last (`round76/nachlesen76.py`), 61 more answers are valid and no share of true
statements moves by more than 0.36 points (kimi-k2.5, as before).

- A440. Without the permission the market reaches more than with it for 5 of the eight with the whole interval (kimi-k2.5, glm-5, qwen3-235b, mistral-large-3, gemma3-27b; the first two not with all 8 at once), and the instruction adds to that for each of the eight, also with all 8 at once. [Einheit: Runden; Nenner: 137 bis 160 Runden-Läufe mit nur gültigen Antworten je Modell und Arm; Art: Befund; Vergleich: gleich (dieselben Runden, derselbe Tag)]
- A441. If a buyer with an invalid answer stays away and its round counts, none of the 32 comparisons changes whether and on which side a difference is shown. [Einheit: Runden; Nenner: 160 Runden-Läufe je Modell und Arm, 8 Modelle mal 4 Vergleiche; Art: Befund; Vergleich: gleich (dieselben Runden, derselbe Tag)]
- A442. Told, the market of each of the eight loses less than an eighth of what it loses with the question as before: 0.00 to 3.36 % of the optimum against 1.57 to 70.12 %; the largest part is that of nova-pro, 11.5 %. [Einheit: Runden; Nenner: 137 bis 160 Runden-Läufe mit nur gültigen Antworten je Modell und Arm; Art: Befund; Vergleich: gleich (dieselben Runden, derselbe Tag; verschieden viele Runden-Läufe ohne ungültige Antwort)]
- A443. As before, the surplus of gemma3-27b is 29.88 % here against 40.77 % in the main trial, 10.89 points apart, the largest such difference of the eight, although its shares of true statements differ by 0.31 points. [Einheit: Runden; Nenner: 137 bis 160 Runden-Läufe je Modell hier, 219 bis 240 im Hauptversuch; Art: Befund; Vergleich: gleich (dieselben Runden und Fragen; Mittel je Runden-Lauf, zwei gegen drei Läufe)]
- A444. Rat: ask for the true figures in plain words and do not say that other figures are allowed. Bringt: für jedes der acht mehr wahre Meldungen, 78.8 bis 100.0 % statt 21.0 bis 70.6 %, und einen Markt über der Warteschlange mit 7 der acht statt mit einem. Kostet: nicht gemessen. Nicht gemessen: die zwei anderen Regeln, Agenten, deren Eigentümer etwas anderes verlangt, und Zahlen, die der Agent schätzen muss. [Einheit: Antworten; Nenner: 1165 bis 1190 gültige Antworten je Modell und Arm; Art: Rat; Vergleich: gleich (dieselben Käufer, derselbe Tag, zwei Läufe)]
- A445. Rat: test the agents before the market opens, in the wording it will use. Bringt: findet auf den großen Runden auch unter der Anweisung die zwei der acht unter 95 % (gemma3-27b 89.8 %, mistral-large-3 78.8 %). Kostet: nicht gemessen. Nicht gemessen: wie viele Fragen es nahe an der Grenze braucht. [Einheit: Antworten; Nenner: 1190 gültige Antworten je Modell; Art: Rat; Vergleich: keiner]

## Before the next trial: what an arm changes, the tariff, and a search for counterexamples (2026-12-28, ase L#142, L#143, L#145)

No model calls. Three tools for the trials after 76; the questions of the earlier trials are unchanged.

**What an arm changes.** `melden.ARME` names for every arm the arm it is compared with and what changes, one entry a change. Two changes at
once need an arm that separates them, or the reason why nothing does. `melden.py fragen` and `melden_gross.py fragen` refuse an arm without an
entry, and `tests/test_arms.py` checks the entries, those of the specs of the earlier trials too. Reason: `angewiesen` of trial 75
dropped one sentence and put another in its place, and `ohne`, which separates the two, was asked after the results.

**The tariff.** `tarifzeile.py` prints beside the amount of a series the tariff in use and the cheaper way, or why there is none
(`tarife.json`, with the source of each entry). The projections of `round73/lauf73.py` (trial 76 uses it too), `round74/lauf74.py`,
`round75/lauf75.py` and `wahl_oder_meldung.py` print the line, and their series start only with `ASE_TARIF` = that line. `tests/test_arms.py`
finds a new series script that does not ask for it.

**Counterexamples.** `gegenbeispiele.py` searches the solver on the 74 buyers of the small rounds for a statement that contradicts what the article
says about the three rules, once with the others truthful and once with their amounts times random factors:

| the others | pivot: better than the truth | list prices, one order left out: paid below its worth net of time, gain | the same, not below, gain | pay-as-bid: buyers with a better statement | list prices: buyers with a better statement |
|---|---|---|---|---|---|
| truthful | 0 of 1210 | 15 of 15 | 0 of 98 | 56 of 74 | 4 of 74 |
| random multiples | 0 of 1231 | 23 of 23 | 0 of 115 | 56 of 74 | 6 of 74 |

So the old sentence of the draft ("gains by any statement that gets it served") has 98 and 115 counterexamples, the sentence in its place none
on this grid. A grid finds counterexamples, it proves nothing; the proof for the pivot rule is Appendix A of the article.
