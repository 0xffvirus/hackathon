"""Turn open items into ONE short message for the client (max 3 questions), each question carrying its evidence.
Statutory items (HMRC) go to Fiona, never to the client. Deterministic: no model, so no invented figures."""
import re, sys, json
import discover as X
GBP = lambda a: f"£{abs(a):,.2f}"

def classify(i):
    d = i["description"].upper()
    if "HMRC" in d: return "fiona"
    if d.startswith("CARD"): return "receipt"
    if re.search(r"DLA|REPAY|TRANSFER|TRF", d): return "person"
    return "invoice"

def group(items):
    g = {"receipt": [], "person": [], "invoice": [], "fiona": []}
    for i in items:
        if i["status"] in ("missing", "weak"): g[classify(i)].append(i)
    return g

def merchant(i): return re.sub(r"^CARD \d{4} ", "", i["description"]).title()

def questions(items):
    g = group(items); qs = []
    if g["person"]:
        p = g["person"]; tot = sum(abs(i["amount"]) for i in p)
        qs.append(dict(kind="person", prio=tot, text=f"{len(p)} transfers of {GBP(p[0]['amount'])} to {p[0]['description'].title()} ({', '.join(i['date'] for i in p)}): is this you paying yourself back for something, or something else? I haven't booked them.", evidence=p))
    if g["invoice"]:
        v = g["invoice"]
        qs.append(dict(kind="invoice", prio=sum(abs(i["amount"]) for i in v), text="Could you send the invoices for: " + "; ".join(f"{i['date']} {merchant(i)} {GBP(i['amount'])}" for i in v) + "?", evidence=v))
    if g["receipt"]:
        r = g["receipt"]
        qs.append(dict(kind="receipt", prio=sum(abs(i["amount"]) for i in r) / 4, text=f"Receipts for these {len(r)} card payments (card ending 3456): " + "; ".join(f"{i['date']} {merchant(i)} {GBP(i['amount'])}" for i in r) + ". A photo is fine.", evidence=r))
    qs.sort(key=lambda q: -q["prio"]); return qs[:3], g["fiona"]

def draft(client="marram-moth", name="Ellie"):
    items = X.discover(client); qs, fiona = questions(items)
    msg = f"Hi {name}, it's Keane & Keith. {len(qs)} things and the quarter is ready for Fiona:\n" + "\n".join(f"{n}. {q['text']}" for n, q in enumerate(qs, 1)) + "\nReply here or send a voice note, whichever's easier."
    return dict(client=client, message=msg, questions=[dict(q, evidence=[e["bank_id"] for e in q["evidence"]]) for q in qs],
                for_fiona=[dict(bank_id=i["bank_id"], text=f"{i['date']} {i['description']} {GBP(i['amount'])}: statutory payment, check against the CT filing") for i in fiona])

if __name__ == "__main__":
    out = draft(*(sys.argv[1:3] or []))
    print(out["message"]); print("\nFOR FIONA:", json.dumps(out["for_fiona"], indent=1)); print("\nEVIDENCE:", {q["kind"]: q["evidence"] for q in out["questions"]})
