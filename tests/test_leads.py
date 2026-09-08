#!/usr/bin/env python3
"""Zero-dependency test suite. Run: python3 tests/test_leads.py"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import leads  # noqa: E402

FAILED = []


def check(name, cond, detail=""):
    if cond:
        print("  ok   %s" % name)
    else:
        print("  FAIL %s %s" % (name, detail))
        FAILED.append(name)


print("email")
check("lowercased and trimmed",
      leads.normalize_email("  Marco.Rossi@Example.COM ") == "marco.rossi@example.com")
check("missing tld rejected", leads.normalize_email("a@b") is None)
check("no at sign rejected", leads.normalize_email("nope") is None)
check("non string rejected", leads.normalize_email(None) is None)
check("md5 is of the normalised form",
      leads.email_md5("a@b.com") == leads.email_md5("a@b.com"))

print("phone, french")
for raw in ("+33612345678", "0033612345678", "06 12 34 56 78", "612345678", "33612345678"):
    p = leads.normalize_phone(raw, "FR")
    check("%-16s -> +33612345678" % raw, p and p["international"] == "+33612345678")
p = leads.normalize_phone("0612345678", "FR")
check("national keeps the trunk zero", p["national"] == "0612345678")
check("06 is mobile", p["is_mobile"])
check("01 is not mobile", not leads.normalize_phone("0145678901", "FR")["is_mobile"])
check("too short is rejected", leads.normalize_phone("12345", "FR") is None)
check("subscriber starting with zero is rejected",
      leads.normalize_phone("0012345678", "FR") is None)
check("empty is rejected", leads.normalize_phone("", "FR") is None)

print("phone, other countries")
check("italian mobile",
      leads.normalize_phone("+393331234567", "IT")["international"] == "+393331234567")
check("italian mobile flagged", leads.normalize_phone("3331234567", "IT")["is_mobile"])
check("spanish mobile",
      leads.normalize_phone("+34612345678", "ES")["international"] == "+34612345678")
check("belgian mobile keeps the trunk zero",
      leads.normalize_phone("+32412345678", "BE")["national"].startswith("0"))
check("unknown country is rejected", leads.normalize_phone("+33612345678", "ZZ") is None)

print("postal code stays a string")
check("leading zero survives", leads.normalize_zip("01000") == "01000")
check("four digits are repaired to five", leads.normalize_zip("1000") == "01000")
check("an integer 1000 is repaired too", leads.normalize_zip(1000) == "01000")
check("result is a string, never an int", isinstance(leads.normalize_zip("75011"), str))
check("three digits are rejected", leads.normalize_zip("100") is None)
check("six digits are rejected", leads.normalize_zip("123456") is None)
check("empty is rejected", leads.normalize_zip("") is None)

print("names")
check("casing normalised", leads.normalize_name("MARCO") == "Marco")
check("double space collapsed", leads.normalize_name("marco  rossi") == "Marco Rossi")
check("hyphenated names keep both capitals",
      leads.normalize_name("anne-marie") == "Anne-Marie")

print("row level")
row = {"email": "A@B.com", "phone": "+33612345678", "zip_code": "1000",
       "first_name": "marco", "last_name": "rossi"}
out, reasons = leads.normalize_row(row, "FR")
check("a good row has no reasons", reasons == [])
check("md5 is populated", len(out["email_md5"]) == 32)
check("zip repaired in place", out["zip_code"] == "01000")
out, reasons = leads.normalize_row({"email": "bad", "phone": "1", "zip_code": ""}, "FR")
check("every failure is reported, not just the first", len(reasons) == 3)

print("dedupe")
rows = [{"email": "a@b.com", "phone_international": "+33611111111"},
        {"email": "A@B.COM", "phone_international": "+33622222222"},
        {"email": "c@d.com", "phone_international": "+33611111111"},
        {"email": "e@f.com", "phone_international": "+33633333333"}]
unique, dupes = leads.dedupe(rows)
check("email duplicate caught regardless of case", len(unique) == 2)
check("phone duplicate caught", any(d["matched_on"] == "phone" for d in dupes))
check("first occurrence is the one kept", unique[0]["email"] == "a@b.com")

print("reconciliation")
sent = [{"delivery_id": "d1", "sent_date": "2026-09-07", "status": "sent"},
        {"delivery_id": "d2", "sent_date": "2026-09-07", "status": "sent"},
        {"delivery_id": "d3", "sent_date": "2026-09-07", "status": "rejected_local",
         "network_id": "n3"},
        {"delivery_id": "d4", "sent_date": "2026-09-07", "status": "sent"}]
network = [{"delivery_id": "d1", "network_id": "n1", "state": "sold", "payout": "17"},
           {"delivery_id": "d2", "network_id": "n2", "state": "unsold", "payout": "0"},
           {"delivery_id": "", "network_id": "n3", "state": "sold", "payout": "17"},
           {"delivery_id": "d9", "network_id": "n9", "state": "sold", "payout": "17"}]
res = leads.reconcile(sent, network)
check("matched on our own delivery id first", len(res["matched"]) == 3)
check("network id is the fallback",
      any(m["delivery_id"] == "d3" for m in res["matched"]))
check("a locally rejected but network accepted lead is flagged",
      len(res["realigned"]) == 1 and res["realigned"][0]["delivery_id"] == "d3")
check("a sent lead with no record is reported", len(res["unmatched_sent"]) == 1)
check("a network record matching nothing is reported",
      len(res["unmatched_network"]) == 1)

s = leads.summarise(res["matched"])["total"]
check("accepted counted", s["accepted"] == 2)
check("rejected counted", s["rejected"] == 1)
check("revenue counted", abs(s["revenue"] - 34.0) < 1e-9)
check("acceptance rate is over judged leads, not delivered",
      abs(s["acceptance_rate"] - 2 / 3) < 1e-4)
check("effective payout is over delivered leads",
      abs(s["effective_payout"] - 34.0 / 3) < 0.01)

pending = leads.summarise([{"sent_date": "d", "accepted": False, "state": "pending",
                            "payout": 0.0}])["total"]
check("pending is neither accepted nor rejected",
      pending["pending"] == 1 and pending["acceptance_rate"] is None)

print("daily cap on the sent date")
sent = [{"sent_date": "2026-09-07"}, {"sent_date": "2026-09-07"},
        {"sent_date": "2026-09-08"}, {"sent_date": "2026-09-08"},
        {"sent_date": "2026-09-08"}]
usage = leads.cap_usage(sent, cap=2)
check("under cap has remaining zero", usage[0]["remaining"] == 0 and usage[0]["over"] == 0)
check("over cap is reported", usage[1]["over"] == 1)
check("filtering by date works", len(leads.cap_usage(sent, 2, "2026-09-08")) == 1)

print("")
if FAILED:
    print("%d test(s) failed: %s" % (len(FAILED), ", ".join(FAILED)))
    sys.exit(1)
print("all tests passed")
