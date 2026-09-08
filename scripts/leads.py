#!/usr/bin/env python3
"""leads - normalise, deduplicate and reconcile lead deliveries.

An affiliate network answering "received" tells you the format was valid. It says
nothing about whether the lead was accepted, and nothing about whether you were paid.
That answer arrives hours later and nobody sends it to you: you have to ask, match it
to what you sent, and only then do you know what the day was worth.

  leads.py normalize  raw.csv --country FR --out clean.csv --rejects rejects.csv
  leads.py dedupe     clean.csv --window-days 30
  leads.py reconcile  sent.csv network.csv --by-day
  leads.py cap        sent.csv --cap 15 --date 2026-09-08

Pure standard library, Python 3.8+. No network, no dependencies.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
import sys
from collections import defaultdict

EMAIL_RE = re.compile(r"^[^\s@]+@[^\s@.]+(\.[^\s@.]+)+$")
DIGITS = re.compile(r"\D+")


def digits_only(value):
    return DIGITS.sub("", str(value or ""))


# --------------------------------------------------------------------------
# normalisation
# --------------------------------------------------------------------------

def normalize_email(raw):
    if not isinstance(raw, str):
        return None
    email = raw.strip().lower()
    if not email or len(email) > 255:
        return None
    return email if EMAIL_RE.match(email) else None


# Per country: dial code, subscriber length, allowed first digit of the
# subscriber, and which first digits mean mobile.
PHONE_RULES = {
    "FR": {"cc": "33", "length": 9, "first": "123456789", "mobile": "67", "trunk": "0"},
    "IT": {"cc": "39", "length": (9, 10), "first": "0356789", "mobile": "3", "trunk": ""},
    "ES": {"cc": "34", "length": 9, "first": "6789", "mobile": "67", "trunk": ""},
    "BE": {"cc": "32", "length": (8, 9), "first": "123456789", "mobile": "4", "trunk": "0"},
    "PT": {"cc": "351", "length": 9, "first": "2379", "mobile": "9", "trunk": ""},
    "DE": {"cc": "49", "length": (9, 11), "first": "123456789", "mobile": "1", "trunk": "0"},
    "NL": {"cc": "31", "length": 9, "first": "123456789", "mobile": "6", "trunk": "0"},
    "GB": {"cc": "44", "length": 10, "first": "1237", "mobile": "7", "trunk": "0"},
    "MA": {"cc": "212", "length": 9, "first": "56789", "mobile": "67", "trunk": "0"},
    "AE": {"cc": "971", "length": 9, "first": "2345679", "mobile": "5", "trunk": "0"},
}


def normalize_phone(raw, country):
    """Return {national, subscriber, international, is_mobile} or None.

    Rejecting a doubtful number is better than sending it. A network that charges you
    for quality failures makes a rejected lead free and a bad lead expensive.
    """
    rule = PHONE_RULES.get((country or "").upper())
    if rule is None or raw in (None, ""):
        return None
    d = digits_only(raw)
    cc = rule["cc"]
    lengths = rule["length"] if isinstance(rule["length"], tuple) else (rule["length"],)
    trunk = rule["trunk"]

    sub = None
    if d.startswith("00" + cc):
        sub = d[len(cc) + 2:]
    elif d.startswith(cc) and len(d) - len(cc) in lengths:
        sub = d[len(cc):]
    elif trunk and d.startswith(trunk) and len(d) - len(trunk) in lengths:
        sub = d[len(trunk):]
    elif len(d) in lengths:
        sub = d

    if sub is None or len(sub) not in lengths or not sub:
        return None
    # A leading zero here means the prefix was cut in the wrong place.
    if sub[0] not in rule["first"]:
        return None

    return {
        "subscriber": sub,
        "national": (trunk + sub) if trunk else sub,
        "international": "+%s%s" % (cc, sub),
        "is_mobile": sub[0] in rule["mobile"],
    }


def normalize_zip(raw, length=5):
    """The postal code must stay a STRING from end to end.

    An API that declares the field "numeric" still receives "01000" as 1000 once any
    layer parses it as an integer, and answers 422. Departments 01 and 04 exist; this
    is not a hypothetical.
    """
    if raw in (None, ""):
        return None
    d = digits_only(raw)
    if not d:
        return None
    if len(d) == length - 1:
        d = "0" + d          # someone typed 1000 for 01000
    return d if len(d) == length else None


def normalize_name(raw):
    if not isinstance(raw, str):
        return None
    cleaned = re.sub(r"\s+", " ", raw).strip()
    if not cleaned or len(cleaned) > 100:
        return None
    return "-".join(w.capitalize() for w in cleaned.split("-")) if "-" in cleaned \
        else " ".join(w.capitalize() for w in cleaned.split(" "))


def email_md5(email):
    return hashlib.md5(email.encode("utf-8")).hexdigest() if email else None


def normalize_row(row, country, zip_length=5):
    """Return (clean_row, [reasons]). A row with reasons must not be delivered."""
    reasons = []
    out = dict(row)

    email = normalize_email(row.get("email"))
    if email is None:
        reasons.append("invalid_email")
    out["email"] = email or ""
    out["email_md5"] = email_md5(email) or ""

    phone = normalize_phone(row.get("phone"), country)
    if phone is None:
        reasons.append("invalid_phone")
        out["phone"] = ""
        out["phone_international"] = ""
        out["is_mobile"] = ""
    else:
        out["phone"] = phone["national"]
        out["phone_international"] = phone["international"]
        out["is_mobile"] = "1" if phone["is_mobile"] else "0"

    zip_code = normalize_zip(row.get("zip_code"), zip_length)
    if zip_code is None:
        reasons.append("invalid_zip")
    out["zip_code"] = zip_code or ""

    for field in ("first_name", "last_name"):
        if field in row:
            value = normalize_name(row.get(field))
            if value is None:
                reasons.append("invalid_%s" % field)
            out[field] = value or ""

    return out, reasons


# --------------------------------------------------------------------------
# deduplication
# --------------------------------------------------------------------------

def dedupe(rows):
    """Duplicates by email, then by phone. Networks reject on both and charge you
    for neither, but a duplicate you catch first is a lead you can resell."""
    seen_email, seen_phone = {}, {}
    unique, dupes = [], []
    for i, r in enumerate(rows):
        email = (r.get("email") or "").strip().lower()
        phone = (r.get("phone_international") or r.get("phone") or "").strip()
        hit = None
        if email and email in seen_email:
            hit = ("email", seen_email[email])
        elif phone and phone in seen_phone:
            hit = ("phone", seen_phone[phone])
        if hit:
            dupes.append({"row": i, "matched_on": hit[0], "first_seen_row": hit[1]})
            continue
        if email:
            seen_email[email] = i
        if phone:
            seen_phone[phone] = i
        unique.append(r)
    return unique, dupes


# --------------------------------------------------------------------------
# reconciliation
# --------------------------------------------------------------------------

ACCEPTED = {"sold", "accepted", "approved", "valid", "paid", "ok"}
REJECTED = {"unsold", "rejected", "invalid", "duplicate", "quality_failure", "ko"}


def reconcile(sent, network):
    """Match what you sent against what the network says it did with it.

    Primary key is your own delivery id. The network's id is the fallback, because a
    lead you rejected locally can still appear in their register: they received it,
    judged it, and possibly paid for it. That row must be realigned to delivered, or
    it stays 'rejected' in your books with a payout sitting on top of it and the day's
    numbers never see the money.
    """
    by_delivery = {}
    by_network = {}
    for r in network:
        did = (r.get("delivery_id") or "").strip()
        nid = (r.get("network_id") or "").strip()
        if did:
            by_delivery[did] = r
        if nid:
            by_network[nid] = r

    matched, unmatched_sent, realigned = [], [], []
    consumed = set()
    for s in sent:
        did = (s.get("delivery_id") or "").strip()
        nid = (s.get("network_id") or "").strip()
        n = by_delivery.get(did) or (by_network.get(nid) if nid else None)
        if n is None:
            unmatched_sent.append(s)
            continue
        consumed.add(id(n))
        state = (n.get("state") or "").strip().lower()
        payout = float(n.get("payout") or 0)
        row = {
            "delivery_id": did,
            "sent_date": s.get("sent_date") or s.get("market_date") or "",
            "network_date": n.get("date") or "",
            "local_status": (s.get("status") or "").strip().lower(),
            "state": state,
            "accepted": state in ACCEPTED,
            "payout": payout,
            "failure": n.get("failure") or "",
        }
        if row["local_status"].startswith("rejected") and state:
            row["realign_to"] = "sent"
            realigned.append(row)
        matched.append(row)

    # Match by object identity: a network row can legitimately carry no delivery id
    # and still have been matched through its own id.
    unmatched_network = [n for n in network if id(n) not in consumed]
    return {
        "matched": matched,
        "realigned": realigned,
        "unmatched_sent": unmatched_sent,
        "unmatched_network": unmatched_network,
    }


def summarise(matched, by_day=False):
    def blank():
        return {"delivered": 0, "accepted": 0, "rejected": 0, "pending": 0, "revenue": 0.0}

    buckets = defaultdict(blank)
    for m in matched:
        key = m["sent_date"] if by_day else "total"
        b = buckets[key]
        b["delivered"] += 1
        if m["accepted"]:
            b["accepted"] += 1
            b["revenue"] += m["payout"]
        elif m["state"] in REJECTED:
            b["rejected"] += 1
        else:
            b["pending"] += 1
    for b in buckets.values():
        judged = b["accepted"] + b["rejected"]
        b["acceptance_rate"] = round(b["accepted"] / judged, 4) if judged else None
        b["effective_payout"] = round(b["revenue"] / b["delivered"], 2) if b["delivered"] else None
        b["revenue"] = round(b["revenue"], 2)
    return dict(buckets)


# --------------------------------------------------------------------------
# daily cap
# --------------------------------------------------------------------------

def cap_usage(sent, cap, date=None):
    """The cap is consumed on the date the lead was SENT, not the date it arrived.

    A lead received at 23:50 and queued past midnight is delivered the next day and
    consumes the next day's slot. Counting it on the received date silently overshoots
    the cap on one day and underuses it on the other.
    """
    per_day = defaultdict(int)
    for s in sent:
        day = (s.get("sent_date") or "").strip()
        if day:
            per_day[day] += 1
    out = []
    for day in sorted(per_day):
        if date and day != date:
            continue
        used = per_day[day]
        out.append({"date": day, "sent": used, "cap": cap,
                    "remaining": max(0, cap - used), "over": max(0, used - cap)})
    return out


# --------------------------------------------------------------------------
# cli
# --------------------------------------------------------------------------

def read_csv(path):
    with open(path, newline="", encoding="utf-8-sig") as fh:
        return [{(k or "").strip(): (v or "").strip() for k, v in r.items()}
                for r in csv.DictReader(fh)]


def write_csv(path, rows):
    if not rows:
        open(path, "w").close()
        return
    keys = list(rows[0].keys())
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=keys)
        w.writeheader()
        w.writerows(rows)


def cmd_normalize(args):
    rows = read_csv(args.source)
    clean, rejects = [], []
    for r in rows:
        out, reasons = normalize_row(r, args.country, args.zip_length)
        if reasons:
            out["reject_reason"] = ";".join(reasons)
            rejects.append(out)
        else:
            clean.append(out)
    if args.out:
        write_csv(args.out, clean)
    if args.rejects:
        write_csv(args.rejects, rejects)
    reasons = defaultdict(int)
    for r in rejects:
        for reason in r["reject_reason"].split(";"):
            reasons[reason] += 1
    print("%d in, %d deliverable, %d rejected" % (len(rows), len(clean), len(rejects)))
    for reason, n in sorted(reasons.items(), key=lambda x: -x[1]):
        print("  %-20s %d" % (reason, n))
    if rejects and not args.rejects:
        print("\nRejects were not written. Pass --rejects to keep them: they are the "
              "resale queue, not waste.")
    return 0


def cmd_dedupe(args):
    rows = read_csv(args.source)
    unique, dupes = dedupe(rows)
    print("%d in, %d unique, %d duplicates" % (len(rows), len(unique), len(dupes)))
    by_field = defaultdict(int)
    for d in dupes:
        by_field[d["matched_on"]] += 1
    for field, n in sorted(by_field.items()):
        print("  matched on %-8s %d" % (field, n))
    if args.out:
        write_csv(args.out, unique)
    return 0


def cmd_reconcile(args):
    result = reconcile(read_csv(args.sent), read_csv(args.network))
    summary = summarise(result["matched"], by_day=args.by_day)
    if args.json:
        print(json.dumps({"summary": summary,
                          "realigned": result["realigned"],
                          "unmatched_sent": len(result["unmatched_sent"]),
                          "unmatched_network": len(result["unmatched_network"])},
                         indent=2))
        return 0
    print("%-12s %9s %9s %9s %8s %9s %10s"
          % ("DATE", "DELIVERED", "ACCEPTED", "REJECTED", "PENDING", "REVENUE", "ACCEPT%"))
    for key in sorted(summary):
        b = summary[key]
        rate = "-" if b["acceptance_rate"] is None else "%.1f%%" % (b["acceptance_rate"] * 100)
        print("%-12s %9d %9d %9d %8d %9.2f %10s"
              % (key, b["delivered"], b["accepted"], b["rejected"], b["pending"],
                 b["revenue"], rate))
    total = summarise(result["matched"])["total"] if result["matched"] else None
    if total and total["effective_payout"] is not None:
        print("\neffective payout per delivered lead: %.2f" % total["effective_payout"])
        print("This, not the contract payout, is what a lead is worth to you.")
    if result["realigned"]:
        print("\n%d lead(s) you rejected locally were registered and judged by the "
              "network." % len(result["realigned"]))
        print("Realign them to delivered, or the payout sits on a rejected row and the "
              "day's revenue never sees it:")
        for r in result["realigned"][:10]:
            print("  %s  local=%s  network=%s  payout=%.2f"
                  % (r["delivery_id"], r["local_status"], r["state"], r["payout"]))
    if result["unmatched_sent"]:
        print("\n%d sent lead(s) with no network record. Ask before assuming they were "
              "lost: they are usually still pending." % len(result["unmatched_sent"]))
    if result["unmatched_network"]:
        print("%d network record(s) matching nothing you sent. Check the id you send as "
              "the delivery reference." % len(result["unmatched_network"]))
    return 0


def cmd_cap(args):
    for row in cap_usage(read_csv(args.sent), args.cap, args.date):
        flag = "  OVER BY %d" % row["over"] if row["over"] else ""
        print("%s  sent %d / cap %d  remaining %d%s"
              % (row["date"], row["sent"], row["cap"], row["remaining"], flag))
    return 0


def main(argv=None):
    p = argparse.ArgumentParser(prog="leads", description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd")

    n = sub.add_parser("normalize", help="clean a lead file and split out the rejects")
    n.add_argument("source")
    n.add_argument("--country", required=True, choices=sorted(PHONE_RULES))
    n.add_argument("--zip-length", type=int, default=5)
    n.add_argument("--out")
    n.add_argument("--rejects")
    n.set_defaults(func=cmd_normalize)

    d = sub.add_parser("dedupe", help="find duplicates by email and phone")
    d.add_argument("source")
    d.add_argument("--out")
    d.add_argument("--window-days", type=int, default=30)
    d.set_defaults(func=cmd_dedupe)

    r = sub.add_parser("reconcile", help="match what you sent against what was paid")
    r.add_argument("sent")
    r.add_argument("network")
    r.add_argument("--by-day", action="store_true")
    r.add_argument("--json", action="store_true")
    r.set_defaults(func=cmd_reconcile)

    c = sub.add_parser("cap", help="daily cap usage, counted on the sent date")
    c.add_argument("sent")
    c.add_argument("--cap", type=int, required=True)
    c.add_argument("--date")
    c.set_defaults(func=cmd_cap)

    args = p.parse_args(argv)
    if not getattr(args, "func", None):
        p.print_help()
        return 2
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
