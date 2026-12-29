# The delivery pipeline

```
Meta Lead Ads ──► webhook / Make ──► normalise ──► deduplicate ──► qualify
                                                              │
                                       rejects ──► resale queue
                                                              │
                                          cap and schedule ──► deliver ──► store delivery_id
                                                                              │
                                          hourly ──► pull the network's register ──► reconcile
```

Every stage exists because of a failure the previous one cannot catch.

## Normalise before you deliver

A network that charges for quality failures makes a rejected lead free and a bad lead
expensive. Reject locally rather than sending something doubtful.

- **Email**: trim, lowercase, validate the shape. Store the MD5 as well: some networks
  return the hash rather than the address in their register, and it is the only key you
  can match on.
- **Phone**: normalise to the country's canonical form, then sanity check. A French
  subscriber number starts with 1 to 9; a leading zero means the prefix was cut in the
  wrong place and the number is not trustworthy.
- **Postal code**: keep it a **string** end to end. This is not pedantry. An API field
  declared "numeric, 5 digits" still receives `01000` as `1000` the moment any layer
  parses it as an integer, and answers 422. Departments 01 and 04 exist.
- **Names**: collapse whitespace, normalise casing, keep hyphenated names hyphenated.

## Deduplicate on more than the email

Networks reject duplicates and pay for neither copy. Check the email **and** the phone;
the same person often submits both a personal and a work address. A duplicate you catch
before delivery costs you nothing.

Duplicates within a window are not the same problem as duplicates across networks. Keep
the window explicit and long enough to cover the network's own deduplication period,
which is usually longer than yours.

## Keep the rejects, with the reason

A lead rejected for the wrong department, an out-of-scope postcode or a full cap may
suit a second buyer, but only if the person agreed to be contacted by them. Write rejects to a queue with the reason
attached, and export them. Deleting them is throwing away paid traffic.

## The daily cap is consumed on the SENT date

A lead received at 23:50 and queued past midnight is delivered the next day. It consumes
the **next** day's slot. Counting it on the received date overshoots the cap on one day
and underuses it on the other, and both mistakes are invisible in a daily report keyed
on the received date.

Keep two dates on every lead: when it arrived and when it left. Count caps on the second.

## Delivery scheduling

Firing every lead the moment it arrives produces a delivery pattern no human buyer
believes, and a burst at 09:00 that the network's own systems throttle. Spread deliveries
across the buyer's working hours with a **deterministic** jitter, derived from a hash of
the lead id, so the same lead always gets the same slot and a replay does not reshuffle
the day.

Caps that change for a few days should expire on their own: an override table keyed by
date beats a code change, and it beats a second code change to put the normal cap back.

## Idempotency

Send your own id as the delivery reference. It is the primary key when reconciling, it
survives the network losing its own record, and it makes a retry safe: send the same
lead twice with the same reference and a well-built receiver treats the second as a
replay.

Store the network's id too when it comes back; it is the fallback key for rows where
your reference never made it into their system.
