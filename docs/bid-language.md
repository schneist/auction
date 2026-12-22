# Bid language: LESS

The bidding language is LESS from S. Schneider, *Compact Bidding Languages and Supplier
Selection for Markets with Economies of Scale and Scope*, TUM 2011
([mediaTUM 1070477](https://mediatum.ub.tum.de/1070477)), chapter 3. A supplier describes a
price function instead of listing packages: a base unit price and a maximum quantity per item,
plus rules that grant discounts or charge markups when conditions on quantity or spend hold.

`python3 bin/auction.py validate AUCTION BID` is the reference checker: whatever it accepts is
a valid bid, whatever it rejects is not. All amounts are integers in minor units (cents); there
are no floating-point numbers anywhere.

## Auction announcement (`auction.json`)

```json
{ "id": "lanes-2027-q1", "title": "…", "currency": "EUR", "minorUnits": 2,
  "items": [ { "id": "muc-vie", "name": "Truckload Munich to Vienna", "unit": "loads/week", "quantity": 20 } ],
  "rules": { "maxRules": 8, "maxConditions": 3 } }
```

- `quantity` is the demand W_i the buyer needs; it is also the largest `max` a bid may offer.
- `maxRules` (0–16) and `maxConditions` (1–8) bound each bid. The bound on rules keeps the
  exact price evaluation (by enumeration of discount choices) small.
- An id matches `^[a-z0-9][a-z0-9-]{0,39}$`.
- `requirements` (optional) are conditions of the buyer on what is awarded, beyond price:

  ```json
  "requirements": [
    { "id": "frist", "attribute": "millis", "combine": "sum", "max": 60000, "items": ["reparatur", "bericht"] },
    { "id": "quote", "attribute": "success-ppm", "combine": "product", "min": 950000, "items": ["reparatur", "bericht"] } ]
  ```

  `sum`: the attribute times the awarded quantity, added up over the items, is at most `max`.
  `product`: the attribute is a rate in parts per million (the language has no floats); the rates
  of the awarded units multiply to at least `min`. An attribute is combined the same way in every
  requirement that names it. A bid on one of the items states the attribute per unit:
  `"muc-vie": { "price": 95000, "max": 20, "attributes": { "millis": 21397 } }`, exactly the
  attributes required for that item, no others. `explain` shows them; the winner determination
  awards only what meets every requirement, and `check-award` checks that in exact arithmetic.
  An auction without `requirements` and its bids are unchanged, hashes included.
  With `"missCost": 500000` a requirement may be missed: the buyer counts that amount (minor units)
  for an award that misses it, and the winner determination minimises payments plus these amounts.
  The award then lists the missed requirements under `missed`; nobody is paid a `missCost`.
  With `"overCost": { "per": 1000, "amount": 19 }` a `sum` requirement may be exceeded by degrees: the
  buyer counts `amount` for every started `per` above the bound (here 19 per started second late).
  The award lists the started steps under `over`, `{ "<requirement>": <steps> }`. Not together with
  `missCost`, not for a `product`.
  With `"repeat": "success-ppm"` a `sum` requirement counts what an item takes until it is accepted:
  its attribute x 1000000 / the named rate, rounded up (21400 ms at 900000 count as 23778 ms). The
  bids then state that rate for the items of the requirement, also when no `product` requirement
  asks for it. It goes with payment on acceptance: the bidder repeats a failed unit at its own cost
  and asks its price until accepted; the price is not divided by the auction.
  What a bid states is a claim of the bidder. Where the auctioneer has measured an attribute, the
  requirements count the worse of claim and measurement: the larger value under `sum`, the smaller
  rate under `product`. `solve AUCTION ROUND OUT MEASURED` takes the measurements,
  `{ "<bidder>": { "<item>": { "<attribute>": <integer> } } }`, and writes them into the award, so
  `check-award` decides on the same values and `report` shows stated, measured and counted. A claim
  better than the measurement gains nothing; a claim worse than it binds the bidder; without a
  measurement the claim stands. The bid, its hash and the payment do not change.

## Workflows (exchange, optional)

```json
"workflows": [ { "id": "reparatur-bericht", "stages": ["reparatur", "bericht"] } ]
```

An announcement with `workflows` also takes orders of buyers (below). A workflow is a course of
work: its stages, one after the other; a stage is an item of the auction, at most 8, none twice.
Suppliers bid on the items as before, so a rule over quantities of an item is a discount over the
stages of many orders. An announcement without `workflows` is unchanged.

## Order of a buyer (`order.json`)

```json
{ "auction": "agenten-2026-12", "buyer": "kunde-a",
  "orders": [ { "id": "a", "workflow": "reparatur-bericht", "value": 2500,
                "waiting": { "per": 1000, "amount": 2 }, "minSuccess": 950000, "untilAccepted": true } ] }
```

The second kind of bid. An order is one run of a workflow, taken whole or not at all.

| field | meaning |
|---|---|
| `value` | what the finished run is worth to the buyer (minor units, at least 1). Payments and waiting together never exceed it; above it the order stays undone |
| `waiting` | `{ "per": ms, "amount": n }`: every started `per` milliseconds until acceptance costs the buyer `amount` |
| `deadline` | `{ "max": ms, "lateCost": n }`: being later than `max` costs the buyer `lateCost`, once |
| `minSuccess` | the least rate (parts per million) at which a run may be expected to be accepted |
| `untilAccepted` | `true`: a stage is paid when accepted, its supplier repeats it until then |

At most one of `waiting` and `deadline`; with neither the buyer does not mind when. Up to 64
orders; a buyer may not order more of a stage than the auction announces of it.
`validate-order`, `explain-order`, `confirm-order` and `check-confirm-order` do for an order what
`validate`, `explain`, `confirm` and `check-confirm` do for a bid; the confirmation reads
`auction <id>`, `buyer <id>`, `hash sha256:<hex>`. Example: `examples/agents/`.

### Contracts of a buyer (`contracts/<buyer>.json`)

```json
{ "auction": "agenten-2026-12", "buyer": "kunde-a",
  "orders": [ { "id": "b", "workflow": "nur-bericht",
                "income": [ { "from": "client", "amount": 400 } ],
                "deadline": { "max": 60000, "costs": [ { "for": "penalty to the client", "amount": 110 },
                                                       { "for": "lost follow-up order", "amount": 40 } ] } } ] }
```

`derive-order AUCTION CONTRACTS OUT` works the order out from them, without a model: `value` is the sum of
`income`, the `amount` of `waiting` and the `lateCost` of `deadline` the sums of their `costs` (1 to 32 parts
each, every amount at least 1); all other fields are taken over. The result passes the checks of an order or
nothing is written, and OUT has to be `<buyer>/order.json`, the folder `close-orders` reads. A worth stated
beside the contracts is refused. The result is the buyer's true statement: with fixed prices of the suppliers
and the pivot payment (`settle`) no other statement leaves the buyer better off; under pay-as-bid this does
not hold. Example: `examples/agents/contracts/`.

The flow [ase/order.flow.json](../ase/order.flow.json) does this and submits, with no agent step: it stops if an
order is already there, checks the announcement, derives, explains and confirms the order and checks the
confirmation, in `auctions/<auction>/orders/<buyer>/`. Unlike the bid flow it confirms by itself, since no
model translated anything; read the contracts before you approve its hash (the hash covers the steps and the
two names, not what is in the contracts).

```
ase plan --flow ase/order.flow.json auction=A buyer=B --envelope ase/envelope.json --config ase/runner.json --workspace . --out P
ase run --plan P --envelope ase/envelope.json --config ase/runner.json --workspace . --record R
```

[ase/order-model.flow.json](../ase/order-model.flow.json) is the same with one agent step: a model reads the contracts as
sentences in `answers/<buyer>/question.txt` and states the figures (`answer.json`), `check-answer` checks their form and
`state-order` builds the order. It is for asking what a model states; to submit the true figures use the flow above.

[ase/order-answer.flow.json](../ase/order-answer.flow.json) has no agent step: the model is asked directly, outside ase,
its answer goes into `answers/<buyer>/answer.json`, and the flow checks the form, builds, confirms and submits the order.
The model costs what the direct call costs, without the text of ase before the question.
`agents/bieten.py` does both for a model in Bedrock: it asks, asks once more if the form is wrong, and starts the flow, for one
buyer or for all buyers of a round at once.

In an announcement with workflows every offer on a stage states `millis` (milliseconds per attempt)
and `success-ppm` (the rate at which an attempt is accepted); `requirements` and `workflows` do not
go together, the conditions come with the orders.

State 2026-12-06: orders are checked, explained, confirmed, closed and cleared against the bids
(`docs/winner-determination.md`, "Clearing an exchange"). The clearing pays the suppliers their
bids; a buyer pays what its presence costs the others (`docs/winner-determination.md`, "Settling an
exchange"), which with discounts need not cover what the suppliers get.

## Bid (`bid.json`)

```json
{ "auction": "lanes-2027-q1", "bidder": "acme",
  "items": { "muc-vie": { "price": 95000, "max": 20 } },
  "rules": [ { "id": "volume-mv",
               "if":   [ { "type": "MinQuantity", "items": ["muc-vie"], "atLeast": 10 } ],
               "then": { "type": "TotalQuantityDiscount", "items": ["muc-vie"], "perUnit": 5000 } } ],
  "exclusive": [] }
```

| part | thesis | meaning |
|---|---|---|
| `items.<id>.price` | P_i,s | base price per unit |
| `items.<id>.max` | E_i,s | the most the supplier can deliver; the buyer may award 0 to `max` |
| `rules[]` | discount rule F (Def. 12) | `if` all conditions hold, `then` the effect |
| `exclusive[]` | disjunctions K (Def. 13) | at most one rule of each group applies |

**Conditions** (`if`, joined by AND, at least one):

| type | holds when |
|---|---|
| `MinQuantity` | the awarded quantity of `items` together is at least `atLeast` |
| `MinSpend` | the spend on `items` is at least `atLeast` (see below) |

**Effects** (`then`):

| type | fields | effect on the price |
|---|---|---|
| `TotalQuantityDiscount` | `items`, `perUnit` | minus `perUnit` for **every** unit of `items` |
| `IncrementalDiscount` | `items`, `perUnit`, `above` ≥ 1 | minus `perUnit` for each unit of `items` **above** `above` |
| `Markup` | `items`, `perUnit`, `above` ≥ 0 | plus `perUnit` for each unit above `above` (0: every unit) |
| `LumpSumDiscount` | `amount` | minus `amount` once |
| `LumpSumMarkup` | `amount` | plus `amount` once |

A bid may limit what the bidder can deliver over several items together (optional):

```json
"capacity": [ { "id": "slots", "items": ["a-reparatur", "a-bericht", "b-bericht"], "max": 2 } ]
```

At most `max` units are awarded over these items in total. A bid without `capacity` keeps its hash.

In an auction with workflows a capacity may state `places` (1 to 16):

```json
"capacity": [ { "id": "plaetze", "items": ["reparatur", "bericht"], "max": 12, "places": 1 } ]
```

The units of these items then run on that many places, one after the other on each. Which stage
runs when is decided by the clearing; an order waits for the place and for its own stage before.
An item belongs to the places of at most one capacity of a bid (`TwoPlaces`); without workflows
`places` is refused (`NoWorkflows`). A capacity without `places` is a number of units and keeps
its hash.

A capacity with places may also state `busyUntil`, one time for every place in milliseconds from
the start of the round (0 to 10^10): the place still runs earlier work and is free only from then.

```json
"capacity": [ { "id": "plaetze", "items": ["reparatur", "bericht"], "max": 12, "places": 2, "busyUntil": [90000, 0] } ]
```

Refused: `busyUntil` without `places` (`NoPlaces`), another number of times than places
(`InvalidValue`), a time outside the range (`OutOfRange`), anything but integers (`WrongType`).
A bid without `busyUntil` keeps its hash.

## Semantics

For awarded quantities x the bid asks

  p(x) = Σ price·x − Σ fired discounts + Σ fired markups

where a set of fired rules is allowed when every fired rule's conditions hold, every markup
whose conditions hold is fired, and no exclusive group has two fired rules.

- **Discounts are optional for the buyer**: of all allowed sets, the buyer takes the cheapest.
  `explain` shows which rules that is at example quantities.
- **Markups are not optional**: they apply whenever their conditions hold. A markup takes only
  `MinQuantity` conditions (thesis, constraint 8m), so whether it applies depends on the
  quantities alone.
- **Spend** on a set of items is their base price times quantity, minus fired per-unit
  discounts and plus fired markups whose `items` lie within that set; lump sums are not
  counted (thesis, constraint 6). A discount can therefore remove its own spend condition;
  such a choice is not allowed.
- **Exclusive groups** may only contain discounts; the buyer picks at most one of them.

## Checks

Beyond types and fields, `validate` rejects:

- items not in the auction, `max` above the auction's `quantity`, rules on items the bid does
  not offer, unknown rule ids in `exclusive`, duplicate ids;
- per-unit discounts on an item that together reach its base price (`DiscountTooHigh`);
- a lump-sum discount without a `MinSpend` condition above all lump-sum discounts together,
  so a bid can never ask a negative price (`DiscountTooHigh`);
- markups with `MinSpend` conditions, markups in exclusive groups;
- a capacity over items the bid does not offer, duplicate capacity ids;
- a required attribute missing from an offer (`MissingAttribute`), an attribute the auction does
  not require for that item (`UnknownAttribute`), a rate outside 1 to 1000000 (`OutOfRange`).

Every issue is reported as `error <Code> at <file>:<json path>: <message>`, exit code 1.

## Hash

The bid hash is `sha256:` + SHA-256 of the canonical JSON of the bid file (keys sorted, no
whitespace, UTF-8). For this language that equals RFC 8785 (JCS), the form
agentic-step-engine uses for its term hash. The bidder confirms a bid by committing exactly
this hash.

## From natural language to a bid

The supplier writes a free-text request; an agent step in agentic-step-engine translates it
into `bid.json` (see [bidding.md](bidding.md)). The translation is accepted only if `validate`
passes, and the supplier then checks `explain`: the rules in sentences and the price at
example quantities. The hardest distinction is total versus incremental discount ("from 10
loads, 50 less per load"): when the request does not say, the agent asks instead of guessing.
