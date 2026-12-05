"""Checks that need more than a bank line: platform payouts that don't look like plain sales, and statements a customs entry implies."""
import csv, glob, os, re, collections
import docs as D
PACK = D.PACK
def money(s): return round(float(s) * 100)

def shopify_flags(client):
    base = os.path.join(PACK, "clients", client, "shopify"); out = []
    p = os.path.join(base, "payouts_export_1.csv")
    if not os.path.exists(p): return out
    tx = list(csv.DictReader(open(os.path.join(base, "payment_transactions_export_1.csv"), encoding="utf-8-sig")))
    for n, r in enumerate(csv.DictReader(open(p, encoding="utf-8-sig")), 2):
        adj, ref = money(r["Adjustments"]), money(r["Refunds"]); tot = money(r["Total"])
        if r["Payout Date"] <= "2026-11-30" and (tot < 0 or adj or r["Status"] != "paid"):
            rows = [t for t in tx if t.get("Payout ID") == r["Bank Reference"] or t.get("Payout Reference") == r["Bank Reference"]]
            kinds = collections.Counter(t["Type"] for t in rows)
            out.append(dict(kind="payout", payout=r["Bank Reference"], date=r["Payout Date"], total=tot, source=f"clients/{client}/shopify/payouts_export_1.csv:{n}",
                            parts=dict(charges=money(r["Charges"]), refunds=ref, adjustments=adj, fees=money(r["Fees"])),
                            related=[t.get("Order") or t.get("Name") for t in rows if t["Type"] in ("chargeback", "adjustment", "refund")][:6], types=dict(kinds)))
    return out

def missing_statements(client):
    """Postponed VAT accounting: every month with a customs entry should have a PVA statement (published ~10th working day after month end)."""
    fr = glob.glob(os.path.join(PACK, "clients", client, "freight", "CDS_Entry_26GB*.pdf"))
    months = sorted({"2026-" + os.path.basename(f)[14:16] for f in fr})
    have = {re.search(r"(\d{4}-\d{2})", os.path.basename(f)).group(1) for f in glob.glob(os.path.join(PACK, "clients", client, "pva", "*.pdf"))}
    out = []
    for m in months:
        if m in have: continue
        due = "not yet published (month not over + 10 working days)" if m >= "2026-11" else "should exist by now"
        out.append(dict(kind="statement", month=m, due=due, ask_client=(m < "2026-11")))
    return out
if __name__ == "__main__":
    import json, sys; c = sys.argv[1] if len(sys.argv) > 1 else "marram-moth"
    print(json.dumps(shopify_flags(c), indent=1)); print(missing_statements(c))
