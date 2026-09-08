# Lead Delivery Reconciliation

**An Agent Skill for everyone who sells leads to an affiliate network or lead buyer.
"Received" is a format check, not money. This normalises, deduplicates and delivers, then
matches the buyer's register against what you sent and tells you what the day was
actually worth.**

[![License: MIT](https://img.shields.io/badge/License-MIT-2ea44f.svg)](LICENSE)
![Python 3.8+](https://img.shields.io/badge/python-3.8%2B-3776AB?logo=python&logoColor=white)
![Zero dependencies](https://img.shields.io/badge/dependencies-0-6E56CF)

```bash
npx skills add Hiberius/lead-delivery-reconciliation
```

---

## The number nobody computes

```
effective payout per delivered lead = total revenue / delivered leads
```

Contract payout 17, acceptance 62%, so a delivered lead is worth **10.54**. Every CPL
target built on 17 is wrong by 38%, and the platform dashboard cannot see any of it.

```bash
python3 scripts/leads.py reconcile sent.csv network.csv --by-day
```

```
DATE         DELIVERED  ACCEPTED  REJECTED  PENDING   REVENUE    ACCEPT%
2026-09-07           2         1         1        0     17.00      50.0%
2026-09-08           3         2         0        1     34.00     100.0%

effective payout per delivered lead: 10.20
This, not the contract payout, is what a lead is worth to you.

1 lead(s) you rejected locally were registered and judged by the network.
Realign them to delivered, or the payout sits on a rejected row and the day's revenue
never sees it:
  d008  local=rejected_local  network=sold  payout=17.00
```

## Four rules that cost real money

**The postal code is a string.** An API field declared "numeric, 5 digits" still receives
`01000` as `1000` the moment any layer parses it as an integer, and answers 422.
Departments 01 and 04 exist.

**The daily cap is consumed on the sent date.** A lead received at 23:50 and queued past
midnight consumes the next day's slot. Count it on the received date and the cap silently
overshoots one day and underuses the other.

**A lead you rejected locally can still have been paid for.** It reached the buyer, they
judged it, they may owe you. Left unrealigned, the payout sits on a row marked rejected,
both sides look internally consistent, and it runs for a month before anyone notices.

**Pending is not accepted.** Acceptance rate over judged leads, effective payout over
delivered leads. Counting pending as accepted inflates the dashboard until settlement.

## What it does

| Command | What you get |
|---|---|
| `normalize` | Email, phone (10 countries), postal code and names cleaned; rejects split out with reasons, ready to resell |
| `dedupe` | Duplicates by email **and** phone, since the same person submits both a personal and a work address |
| `cap` | Daily cap usage counted on the sent date, with the overshoot named |
| `reconcile` | Accepted, rejected, pending, revenue, acceptance rate and effective payout, per day; realignment candidates; unmatched rows on both sides |

## Phone normalisation

FR, IT, ES, BE, PT, DE, NL, GB, MA, AE. Each with its dial code, subscriber length and a
plausibility rule: a French subscriber number starts with 1 to 9, so a leading zero means
the prefix was cut in the wrong place and the number is not trustworthy. Rejecting it
locally is free; a quality failure at the buyer is not.

## Documentation

- [`SKILL.md`](SKILL.md) — the skill itself, what the agent reads
- [`references/delivery-pipeline.md`](references/delivery-pipeline.md) — stages, rejects as inventory, deterministic delivery jitter, idempotency
- [`references/reconciliation.md`](references/reconciliation.md) — matching rules, the three states, timezones, what to do when acceptance drops

## Related

- [cpa-profit-ops](https://github.com/Hiberius/cpa-profit-ops) — the campaign economics built on these numbers
- [affiliate-tracker-ops](https://github.com/Hiberius/affiliate-tracker-ops) — the click id and postback layer underneath

## License

MIT. No network calls, no telemetry, no dependencies.
