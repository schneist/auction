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

One binary variable per atomic bid and per operator node of every bid tree.

- **Xor** node: the sum of its children is at most the node.
- **Or** node: each child is at most the node.
- **Procurement**: for every item, the chosen atoms cover at least `quantity`; minimise the total price.
- **Sale**: for every item, the chosen atoms use at most `quantity`; maximise the total price.
- **Payment**: pay-as-bid. Every winner is paid (procurement) or pays (sale) the prices of its winning atoms.

If the bids cannot cover a procurement, the round is `infeasible` and nobody wins.

## Trust

- The award names the hash of `round.json`, and every winner the hash of its bid.
- `check-award` does not use the solver. It checks that every awarded atom is in the
  bid as submitted, that the combination respects the bid's Xor/Or structure, that every
  quantity is covered (procurement) or not exceeded (sale), and that all totals add up, in
  exact integer arithmetic.
- Optimality is the solver's claim (HiGHS with zero gap, one thread, fixed seed, version
  in the award). The tests compare it with brute-force enumeration on 60 random rounds.
- Ties between equally cheap awards are broken by the solver, reproducibly for the same
  input and version, but not by a published rule yet.

## Open

- The thesis's full bid language and model (constraints, volume discounts, per-unit
  prices) and its payment rule.
- Sealed submission (commit-reveal) and a published tie-breaking rule.
