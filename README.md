<p><a href="#install"><picture><source media="(max-width: 767px)" srcset=".github/cover-phone.webp"><img src=".github/cover.webp" width="100%" alt="Leads sold. Leads paid? Three contact cards pegged to a pink line. Anna and Sofia are marked paid, Marco is marked not paid."></picture></a></p>

# Check which of your leads the buyer accepted

The buyer says received. That only means the form was filled in correctly: the money is decided hours later. This skill cleans your leads before you send them, then compares your list with the buyer’s and finds the ones they accepted and you had given up on.

<p><picture><source media="(max-width: 767px)" srcset=".github/steps-phone.webp"><img src=".github/steps.webp" width="100%" alt="Three steps: Give it the leads you sent and the buyer’s replies. It matches them one by one. It finds the lead you had given up on and they accepted."></picture></p>

```bash
npx skills add Hiberius/lead-delivery-reconciliation
```

Works with Claude Code, Claude Desktop, Codex, Cursor and any agent that reads a `SKILL.md`. Python 3.8 or later, no dependencies, no network calls, 52 tests, MIT.

## What a delivered lead is worth

```
effective payout per delivered lead = total revenue / delivered leads
```

An example: the buyer pays 17 for each lead they accept and accepts 62% of them, so a delivered
lead is worth **10.54**. A target built on 17 is wrong by 38%, and no ad dashboard will tell you.

A lead buyer answering *received* or *waiting to validate* is telling you the payload was
well formed. Whether they pay is decided hours later, nobody sends it to you, and until you pull their register and match it against what you sent, the day's
revenue is a guess.

## What it does

| Command | What you get |
|---|---|
| `normalize` | Email, phone (10 countries), postal code and names cleaned; rejects set aside, each with its reason |
| `dedupe` | Duplicates by email **and** phone, since the same person submits both a personal and a work address |
| `cap` | Daily cap usage counted on the sent date, with the overshoot named |
| `reconcile` | Accepted, rejected, pending, revenue, acceptance rate and effective payout, per day; realignment candidates; unmatched rows on both sides |

## How it works inside

<p><picture><source media="(max-width: 767px)" srcset=".github/how-phone.webp"><img src=".github/how.webp" width="100%" alt="Deliver on your own id, then go and ask what happened to it: meta lead ad, normalise, dedupe and cap, deliver, resale queue, buyer register, reconcile, effective payout"></picture></p>

## What a day was actually worth

```bash
python3 scripts/leads.py reconcile templates/sent.example.csv templates/network.example.csv --by-day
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

## Phone normalisation

FR, IT, ES, BE, PT, DE, NL, GB, MA, AE. Each with its dial code, subscriber length and a
plausibility rule: a French subscriber number starts with 1 to 9, so a leading zero means
the prefix was cut in the wrong place and the number is not trustworthy. Rejecting it
locally is free; a quality failure at the buyer is not.

## Install

One skill:

```bash
npx skills add Hiberius/lead-delivery-reconciliation
```

Or all ten, from inside Claude Code:

```
/plugin marketplace add Hiberius/hiberius-skills
```

## Documentation

- [`SKILL.md`](SKILL.md): the skill itself, what the agent reads
- [`references/delivery-pipeline.md`](references/delivery-pipeline.md): stages, what to do with rejects, deterministic delivery jitter, idempotency
- [`references/reconciliation.md`](references/reconciliation.md): matching rules, the three states, timezones, what to do when acceptance drops

## Related skills

- **[cpa-profit-ops](https://github.com/Hiberius/cpa-profit-ops)**: the campaign economics built on the effective payout
- **[affiliate-tracker-ops](https://github.com/Hiberius/affiliate-tracker-ops)**: the click id layer that got the lead here
- **[whatsapp-receptionist-builder](https://github.com/Hiberius/whatsapp-receptionist-builder)**: the other pipeline where an idempotency key decides everything

## Who makes this

[Generation L](https://generationl.agency/?utm_source=github&utm_campaign=lead-delivery-reconciliation) is a lead generation agency in València, run by Christian Calabrò, in design and marketing since 2009. We draw the ads, build the pages and write the code. Lead generation is our day job: campaigns, forms, checks and delivery.

**[Get a proposal](https://generationl.agency/get-a-proposal?utm_source=github&utm_campaign=lead-delivery-reconciliation)** or write to [christian@generationl.agency](mailto:christian@generationl.agency). Christian answers.

## Contributing

Issues and pull requests are welcome.

## License

MIT.
