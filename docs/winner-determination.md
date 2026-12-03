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
they bid on. Locally: `python3 site/build.py _site` and `python3 -m http.server -d _site`.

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
