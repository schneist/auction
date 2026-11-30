# Bid language

A bid is a small, strict JSON document. It has no variables, no expressions and no
floating-point numbers. Every valid bid is a finite tree, so checking it always
terminates. `python3 bin/auction.py validate AUCTION BID` is the reference checker:
whatever it accepts is a valid bid, whatever it rejects is not.

Status: generic OR/XOR bid language. Extensions from the underlying thesis model
(e.g. additional constraints or price rules) are still to be added.

## Auction announcement (`auction.json`)

| field        | type                           | meaning |
|--------------|--------------------------------|---------|
| `id`         | id                             | auction identifier |
| `title`      | string                         | human-readable title |
| `kind`       | `"procurement"` \| `"sale"`    | procurement: bidders offer to supply; sale: bidders offer to buy |
| `currency`   | 3 capital letters              | e.g. `EUR` |
| `minorUnits` | integer 0–4                    | prices are integers in this many decimal places (`2` → cents) |
| `items`      | list of items, at least one    | what is auctioned |
| `rules`      | object                         | limits for bids |

Item: `{ "id": id, "name": string, "unit": string, "quantity": integer ≥ 1 }`. In a
procurement, `quantity` is what the auctioneer needs; in a sale, what is on offer. It is
also the largest quantity of this item one atomic bid may contain.

Rules: `{ "maxDepth": 0–8, "maxAtoms": 1–10000, "operators": ["Or", "Xor"] }`.
`maxDepth` counts nested operators (an atomic bid alone has depth 0).

An id matches `^[a-z0-9][a-z0-9-]{0,39}$`.

## Bid (`bid.json`)

```json
{ "auction": "<auction id>", "bidder": "<id>", "bid": <expr> }
```

`<expr>` is one of:

| type     | fields                                       | meaning |
|----------|----------------------------------------------|---------|
| `Atomic` | `bundle`: item id → quantity, `price`: integer ≥ 1 | the whole bundle for this total price, all or nothing |
| `Xor`    | `bids`: list of at least two exprs           | at most one of them can win |
| `Or`     | `bids`: list of at least two exprs           | any combination of them can win, each at its own price |

- `price` is the **total** for the bundle, in minor units. 10 loads at 950.00 EUR each
  is `"price": 950000`.
- Quantities are integers from 1 to the item's `quantity`.
- Every object has exactly the listed fields: unknown fields, missing fields,
  duplicate keys, floats, `NaN`, booleans in place of numbers are all errors.

## Checks and error codes

`validate` reports every issue as `error <Code> at <file>:<json path>: <message>` and
exits with 1. Codes: `InvalidJson`, `FloatNotAllowed`, `DuplicateKey`, `WrongType`,
`UnknownField`, `MissingField`, `InvalidValue`, `OutOfRange`, `EmptyList`,
`DuplicateItem`, `UnknownItem`, `OperatorNotAllowed`, `TooDeep`, `TooManyAtoms`,
`AuctionMismatch`, `FileUnreadable`, `FileUnwritable`.

## Hash

The bid hash is `sha256:` + SHA-256 of the canonical JSON of the bid file (keys
sorted, no whitespace, UTF-8). For this language that equals RFC 8785 (JCS), the
form agentic-step-engine uses for its term hash. Key order and formatting do not
change the hash; any change of content does. The bidder confirms a bid by
committing exactly this hash.

## From natural language to a bid

The bidder writes a free-text request (`inbox/<bidder>/request.md`). An agent step
in agentic-step-engine translates it into `bids/<bidder>/bid.json` and may only write
under that folder. The translation is accepted only if `validate` passes; the
bidder then reads `explain.md` and confirms the hash. Rules for the translation:

- Per-unit prices are multiplied out into the bundle's total price.
- "Either … or", "instead", "only one of" → `Xor`. "Also", "in addition", "either
  way" → `Or`.
- If the request is ambiguous or needs something the language cannot express, the
  agent writes `bids/<bidder>/questions.md` instead of guessing, and no bid is
  produced.
