---
name: lead-delivery-reconciliation
description: Use when leads are delivered to an affiliate network, lead buyer or CRM and you need to know what was actually accepted and paid rather than what was sent - reconciling a delivery log against a network register, computing acceptance rate and effective payout, normalising or deduplicating leads before delivery, handling rejects and resale, or debugging why a daily cap overshot or a delivered lead never appeared in the buyer's system.
---

# Lead Delivery Reconciliation

## Overview

A lead buyer answering *received* or *waiting to validate* is telling you the payload was
well formed. It is not an economic outcome. The outcome arrives hours later, nobody sends
it to you, and until you pull their register and match it against what you sent, the
day's revenue is a guess.

**Core principle: a lead is worth the effective payout, not the contract payout.**

```
effective payout per delivered lead = total revenue / delivered leads
```

At a contract payout of 17 with 62% acceptance, a delivered lead is worth 10.54. Every
CPL target built on 17 is wrong by 38%.

## When to use

- Reconciling what you delivered against what a network says it did with it
- Computing acceptance rate, effective payout, or the real revenue of a day
- Normalising or deduplicating leads before delivery
- A daily cap overshot and the daily report says it did not
- A delivered lead never appeared in the buyer's system, or appeared twice
- Deciding what to do with rejects

For the campaign economics built on top of these numbers (profit per country, break-even
CPL, account triage), use `cpa-profit-ops`.

## The pipeline

```
Meta Lead Ads ──► normalise ──► deduplicate ──► qualify ──► cap ──► deliver
                                     │                                 │
                          rejects ──► resale queue        store your delivery id
                                                                       │
                              hourly ──► pull the register ──► reconcile
```

```bash
python3 scripts/leads.py normalize raw.csv --country FR --out clean.csv --rejects resale.csv
python3 scripts/leads.py dedupe clean.csv
python3 scripts/leads.py cap sent.csv --cap 15
python3 scripts/leads.py reconcile sent.csv network.csv --by-day
```

## Four rules that are not obvious

**1. The postal code is a string, end to end.** An API field declared "numeric, 5 digits"
still receives `01000` as `1000` the moment any layer parses it as an integer, and answers
422. Departments 01 and 04 exist. A four-digit code is repaired with a leading zero, not
rejected: it is almost always someone typing `1000`.

**2. The daily cap is consumed on the SENT date, not the received date.** A lead that
arrives at 23:50 and is queued past midnight is delivered the next day and consumes the
next day's slot. Keep both dates on every lead and count caps on the second one, or the
cap silently overshoots on one day and underuses the other.

**3. A lead you rejected locally can still have been accepted and paid.** It reached the
buyer, they judged it, they may have paid. Match on your own delivery id first, the
network's id as fallback, and realign those rows to delivered with **their** delivery
date. Leave it and the payout sits on a row marked rejected: the money is real, the day's
revenue never sees it, and both sides look internally consistent. This one can run for a
month unnoticed.

**4. Pending is not accepted.** Acceptance rate is computed over judged leads; effective
payout over delivered leads. Counting pending as accepted inflates every dashboard until
settlement, and then the numbers move and nobody trusts them again.

## Normalisation, before delivery

| Field | Rule |
|---|---|
| Email | Trim, lowercase, validate the shape. Store the MD5 too: some registers return the hash, not the address, and it is the only key you can match on. |
| Phone | Canonical national and international form, then a plausibility check. A French subscriber number starts with 1 to 9; a leading zero means the prefix was cut wrong. |
| Postal code | String. Repair four digits to five. Never an integer. |
| Names | Collapse whitespace, normalise casing, keep hyphenated names hyphenated. |

Rejecting a doubtful lead is cheaper than sending it. A network that charges for quality
failures makes a rejected lead free and a bad lead expensive.

## Keep the rejects, with the reason

A lead rejected for the wrong department, an out-of-scope postcode or a full cap may suit a
second buyer, but only if the person agreed to be contacted by them. Write rejects to a queue with the reason attached and export
them. Deleting them throws away traffic you already paid for.

## Reference

| Topic | File |
|---|---|
| Pipeline stages, scheduling, jitter, idempotency | `references/delivery-pipeline.md` |
| Matching rules, the three states, what to do when acceptance drops | `references/reconciliation.md` |

## Common mistakes

- **Treating the delivery API's 200 as revenue.** It is a format check.
- **Estimating spend as received leads times CPL** to get a margin. A margin computed on a
  supposed spend is a visible lie the first time someone checks it. Record real spend or
  print "not recorded".
- **Deduplicating on email only.** The same person submits a personal and a work address.
- **Resending a lead marked lost.** It is usually still pending, and the resend arrives as
  a duplicate, which is worse.
- **Trusting the buyer's sandbox.** It is a simulator, not a validator: it replays the
  response you asked for and never checks your targeting or field mapping.
- **Converting the market date at query time.** Compute it once at ingest and store it as
  a column, or every report depends on where it ran.
