# Reconciliation

## "Received" is not "accepted", and neither is "paid"

Most delivery APIs answer something like *waiting to validate the leads*. That response
means one thing: **the payload was well formed**. It is not an economic outcome. The
outcome arrives hours later, sometimes the next day, and nobody sends it to you. You have
to pull their register and match it against what you sent.

Until you do, the day's revenue is a guess. At a real payout per lead, a guess that is
20% off is the difference between scaling and losing money.

## Three states, not two

| State | Meaning | Counts as revenue |
|---|---|---|
| accepted / sold / approved | The buyer took it and owes you | yes |
| rejected / unsold / quality failure | The buyer refused it | no, and it should be resold |
| pending | Not judged yet | **no** |

Counting pending as accepted inflates every dashboard until settlement, at which point
the numbers move and nobody trusts them again. Acceptance rate is computed over
**judged** leads only; effective payout is computed over **delivered** leads. They answer
different questions and both are needed.

## Match on your own id first

Primary key: the delivery reference you sent. Fallback: the network's id.

The fallback matters more than it looks. A lead your own validation rejected can still
appear in their register, because it reached them, they judged it, and they may have
paid for it. Those rows must be realigned to delivered, with the delivery date taken from
**their** record.

Skip that and the row stays `rejected` in your books with a payout sitting on top of it.
The money is real, the day's revenue never sees it, and the discrepancy is invisible
because both sides look internally consistent. This is the single most expensive
reconciliation bug in lead delivery, and it can run for a month before anyone notices.

## The number that matters

```
effective payout per delivered lead = total revenue / delivered leads
```

Not the contract payout. If the contract says 17 and acceptance is 62%, a delivered lead
is worth 10.54, and every CPL target built on 17 is wrong by 38%.

Recompute it weekly per campaign and per geo. It moves.

## When the acceptance rate drops

A rate falling from 78% to 61% in a week is not a tracking problem. In order of
likelihood:

1. New creative or a broadened audience bringing lower-intent traffic
2. A form change that made a qualifying field optional
3. A competitor delivering the same leads first, so yours arrive as duplicates
4. The buyer tightening its own criteria without telling anyone

Ask for the rejection reasons before changing the campaign. Buyers have them, they are
usually willing to share them, and reasons beat theories.

## Unmatched rows are information

- **Sent, no network record.** Usually still pending. Ask before assuming it was lost; a
  lead marked lost and resent becomes a duplicate, which is worse.
- **Network record matching nothing you sent.** Your delivery reference is not arriving
  in the field they key on, or another source of yours is delivering to the same account.
  Both are worth an hour of investigation.

## Timezones and the day boundary

The network settles in its market's timezone; your webhook records server time. Compute
the market date once, at ingest, and **store it as a column**. Converting at query time
means every report silently depends on where the query ran.

## Testing against the buyer's sandbox

A sandbox is almost always a **simulator, not a validator**: it replays the response you
asked it to and does not check your department mapping, your qualifying fields or your
targeting. Passing it proves the format is right and nothing else. Ship one real lead
through production and reconcile it before opening the tap.
