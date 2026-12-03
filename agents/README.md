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
