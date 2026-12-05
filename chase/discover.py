"""Find what is missing for one client: bank lines (Sep-Nov) with no supporting document.
Every item keeps the bank line id + source file/row as evidence. Code decides; no model involved."""
import json, os, re, sys
import docs as D
PACK = D.PACK
EXT = re.compile(r"\b(EUR|USD)\s+(\d+(?:,\d{3})*\.\d{2})")
RULES = [  # (regex on description, reason) - fixed-fee / statutory lines that need no receipt
    (re.compile(r"INTL PAY FEE"), "international payment fee (fixed £9.50 rule)"),
    (re.compile(r"THAMESIDE BANK|BANK CHARGES|CHARGES|MONTHLY ACCOUNT FEE"), "bank charge"),
    (re.compile(r"^(SHOPIFY|ETSY)"), None),  # payouts handled separately
]

def bank_lines(client, since="2026-09-01"):
    return [json.loads(l) for l in open(os.path.join(PACK, "starter/data/bank_lines.jsonl"))
            if json.loads(l)["client"] == client and json.loads(l)["date"] >= since]

def name_tokens(cp): return [t for t in re.findall(r"[a-z]{4,}", cp.lower()) if t not in {"ltd", "limited", "bank"}]

def find_doc(line, docs):
    amt = abs(round(line["amount"] * 100)); targets = {amt}
    m = EXT.search(line["description"])
    if m: targets.add(D.pence(m.group(2)))
    hits = []
    for d in docs:
        if targets & set(d["amounts"]):
            toks = name_tokens(line.get("counterparty") or "")
            score = 2 + (1 if any(t in d["text"].lower() for t in toks) else 0)
            hits.append((score, d["file"]))
    hits.sort(reverse=True)
    return hits

def hmrc_hit(client, amount):
    """Statutory payments are proved by the firm's HMRC API files, not by a receipt."""
    import glob
    want = {f"{abs(amount):.2f}", f"{abs(amount):.1f}", f"{abs(amount):.0f}"}
    for f in glob.glob(os.path.join(PACK, "firm/hmrc-api", f"*{client}*.json")):
        txt = open(f).read()
        if any(re.search(r"(?<![\d.])" + re.escape(w) + r"(?!\d)", txt) for w in want): return os.path.relpath(f, PACK)
    return None

def bundle(line, docs):
    """A foreign-currency payment that pays several supplier invoices: subset-sum over the documents' totals."""
    import itertools
    m = EXT.search(line["description"])
    if not m: return None
    target = D.pence(m.group(2)); toks = name_tokens(line.get("counterparty") or "")
    pool = [d for d in docs if d["amounts"] and any(t in d["text"].lower() for t in toks) and d["kind"] in ("suppliers", "bills")]
    pool = [(d, max(d["amounts"])) for d in pool]
    for n in range(1, 6):
        for combo in itertools.combinations(pool, n):
            if sum(t for _, t in combo) == target: return [d["file"] for d, _ in combo]
    return None

def discover(client):
    docs = D.load(client); items = []
    for l in bank_lines(client):
        src = l["source"]; ev = dict(bank_id=l["id"], source=f'{src.get("file")}:{src.get("row", src.get("page"))}', date=l["date"],
                                     description=l["description"], amount=l["amount"])
        if l["type"] == "payout" or l["amount"] > 0:
            items.append(dict(ev, status="platform", reason="platform payout: check against the Shopify/Etsy export")); continue
        rule = next((r for p, r in RULES if p.search(l["description"].upper()) and r), None)
        if rule: items.append(dict(ev, status="rule", reason=rule)); continue
        if "HMRC" in l["description"].upper():
            h = hmrc_hit(client, l["amount"])
            if h: items.append(dict(ev, status="supported", doc=h, reason="matches an HMRC record in firm/hmrc-api")); continue
        b = bundle(l, docs)
        if b: items.append(dict(ev, status="supported", doc=b, reason=f"one payment covers {len(b)} supplier invoices (sum of their totals)")); continue
        hits = find_doc(l, docs)
        if hits and hits[0][0] >= 3: items.append(dict(ev, status="supported", doc=hits[0][1], reason="amount and supplier found in document"))
        elif hits: items.append(dict(ev, status="weak", doc=hits[0][1], reason="amount found, supplier name not in document: confirm"))
        else: items.append(dict(ev, status="missing", reason="no document in the files contains this amount"))
    return items

if __name__ == "__main__":
    c = sys.argv[1] if len(sys.argv) > 1 else "marram-moth"; it = discover(c)
    import collections; print(c, collections.Counter(i["status"] for i in it))
    for i in it:
        if i["status"] in ("missing", "weak"): print(i["status"].upper(), i["bank_id"], i["date"], i["description"], i["amount"], i.get("doc", ""))
