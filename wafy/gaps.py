"""Gap rules: what a client's own bank lines, invoices and receipts leave unexplained.

R1 money in with no matching invoice. R2 an invoice past due and not paid.
R3 repeated personal-looking card spend. R4 business spend with no receipt.
Every rule is code. Each finding carries the file and row behind it, and
nothing here clears an item unless a document equals a line to the penny.
"""
from __future__ import annotations

import re
from datetime import date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

from . import docs, readers

RULES = {"R1": "money in, no matching invoice", "R2": "invoice past due, not paid",
         "R3": "repeated personal-looking card spend", "R4": "business spend with no receipt"}
OWN_MONEY = re.compile(r"own (savings|money)|my savings|moving my own", re.I)
SCOPE = [  # services a bookkeeping engagement usually excludes, as the client would ask for them
    (r"limited company|incorporat", "set up a limited company", r"limited company|incorporation"),
    (r"(review|check|look over)\b[^.]*\bcontract|contract review", "review a contract", r"contract review"),
    (r"vat regist", "register for VAT", r"VAT registration"),
    (r"payroll", "set up payroll", r"payroll"),
]


def amt(x: Decimal, currency: str = "GBP") -> str:
    return f"{'$' if currency == 'USD' else '£'}{abs(x):,.2f}"


def _day(s: str) -> date | None:
    for f in ("%Y-%m-%d", "%d/%m/%Y"):
        try:
            return datetime.strptime(s.strip(), f).date()
        except ValueError:
            pass
    return None


def read_invoices(root: Path, folder: str) -> list[dict]:
    from .chase import read_xlsx
    base, out = root / "clients" / folder / "invoices", []
    for path in sorted(base.glob("*.xlsx")) if base.exists() else []:
        rows = read_xlsx(path)
        head = next((c for _, c in rows if "Invoice Number" in c.values()), None)
        if not head:
            continue
        col = {v: k for k, v in head.items()}
        for n, c in rows:
            number, d = c.get(col["Invoice Number"], ""), _day(c.get(col.get("Date", ""), ""))
            if not re.match(r"^[A-Z]+-\d{4}-\d+$", number) or not d:
                continue
            pdf = base / f"{number}.pdf"
            due = re.search(r"Due Date\s+(\d{2}/\d{2}/\d{4})", docs.text_of(pdf)) if pdf.exists() else None
            out.append({"number": number, "date": d, "client": c.get(col.get("Client", ""), ""),
                        "currency": c.get(col.get("Currency", ""), "GBP"),
                        "amount": readers.money(c.get(col.get("Amount", ""), "")),
                        "paid": c.get(col.get("Date Paid", ""), "").strip(),
                        "due": _day(due.group(1)) if due else d + timedelta(days=30),
                        "pdf": docs.rel(pdf, root) if pdf.exists() else None,
                        "source": {"file": docs.rel(path, root), "row": n}})
    return out


def load(root: Path, folder: str) -> dict | None:
    """The client's raw records, when the bank comes as Open Banking JSON. None for other clients."""
    base = root / "clients" / folder
    files = sorted((base / "bank").glob("transactions*.json")) if (base / "bank").exists() else []
    if not files:
        return None
    prefix = readers.PREFIX.get(folder, folder[:3])
    read = lambda paths, p: [{**l, "account": "Bank current account", "currency": "GBP"}
                             for f in paths for l in readers.read_bank_json(f, root, p)]
    rdir = base / "receipts"
    bank = read(files, prefix)
    same = lambda l: (l["date"], l["amount"], l["description"], l["reference"])
    known = {same(l) for l in bank}  # this week's export overlaps the last days of the quarter
    return {"bank": bank,
            "week": [l for l in read(sorted((root / "this-week" / folder / "bank").glob("transactions*.json")), prefix + "-week")
                     if same(l) not in known],
            "usd": [l for p in sorted((base / "usd").glob("*.pdf")) for l in docs.read_usd_statement(p, root)],
            "usd_files": [docs.rel(p, root) for p in sorted((base / "usd").glob("*.pdf"))],
            "receipts": [docs.read_receipt(p, root) for p in sorted(rdir.iterdir())] if rdir.exists() else [],
            "invoices": read_invoices(root, folder)}


def evidence(l: dict) -> dict:
    s = l["source"]
    where = f"row {s['row']}" if "row" in s else f"page {s['page']}, line {s['line']}"
    return {"label": f"{l['account']}: {l['date']:%d/%m/%Y} {l['description']} {amt(l['amount'], l['currency'])}",
            "where": where, "line_id": l["id"], **s}


def proves(doc: dict, line: dict) -> bool:
    """A document proves a line when the totals are equal to the penny, in the same currency,
    and the document number is the line's reference, or the merchant and the date agree."""
    if doc["total"] is None or doc["total"] != abs(line["amount"]) or doc.get("currency", "GBP") != line["currency"]:
        return False
    number, ref = doc.get("number") or "", line.get("reference") or ""
    if number and ref and number.split("-")[0] == ref.split("-")[0]:
        return number == ref
    if line["currency"] != "GBP":
        return False
    if not docs.words(doc["merchant"]) & docs.words(line["description"]):
        return False
    return doc["date"] is None or abs((doc["date"] - line["date"]).days) <= 4


def payee(l: dict) -> str:
    return re.sub(r"\s+(MANCHESTER|LONDON)$", "", re.sub(r"^(PENDING |CARD \d+ |CARD USD - |DD |FPI |FPO |SO )+", "", l["description"])).split(" (")[0]


def find(ctx: dict) -> list[dict]:
    """Run R1 to R4 over the raw records. Returns findings, each with the lines and evidence behind it."""
    bank, usd, invoices = ctx["bank"], ctx["usd"], ctx["invoices"]
    as_of = max(l["date"] for l in bank)
    out = []
    numbers = {i["number"] for i in invoices}
    own_fx = {l["reference"] for l in usd if l["direction"] == "out" and l["reference"]}
    for l in bank:  # R1
        if l["amount"] > 0 and not l["pending"] and l["reference"] not in numbers and l["reference"] not in own_fx:
            name = payee(l)
            related = [x for x in bank + ctx["week"] if x["amount"] < 0 and name in x["description"]]
            out.append({"rule": "R1", "key": l["id"], "title": f"{amt(l['amount'])} in from {name}, {l['date']:%d %b}",
                        "amount": l["amount"], "lines": [l], "related": related, "payer": name,
                        "evidence": [evidence(l)] + [evidence(x) for x in related],
                        "why": "No invoice number on the payment and no invoice for this amount from this payer."})
    credits = {l["reference"] for l in bank + ctx["week"] + usd if l.get("direction", "in") == "in" and l["amount"] > 0}
    for i in invoices:  # R2
        if not i["paid"] and i["due"] < as_of and i["number"] not in credits:
            ev = [{"label": f"Invoice list: {i['number']} {i['client']} {amt(i['amount'], i['currency'])}, date paid is empty",
                   "where": f"row {i['source']['row']}", **i["source"]}]
            if i["pdf"]:
                ev.append({"label": f"Invoice {i['number']}, due {i['due']:%d/%m/%Y}", "where": "page 1", "file": i["pdf"], "page": 1, "line": 1})
            ev += [{"label": f"{f.split('/')[-1]}: no credit carries {i['number']}", "where": "page 1", "file": f, "page": 1, "line": 1}
                   for f in ctx["usd_files"] if i["currency"] == "USD"]
            out.append({"rule": "R2", "key": i["number"], "title": f"{i['client']} {i['number']}, {amt(i['amount'], i['currency'])}, due {i['due']:%d %b}",
                        "amount": i["amount"], "currency": i["currency"], "invoice": i, "lines": [], "evidence": ev,
                        "why": f"Due {i['due']:%d/%m/%Y}. No payment with this number in the bank or the USD account up to {as_of:%d/%m/%Y}."})
    spend = [l for l in bank if l["amount"] < 0 and l["type"] in ("DEB", "DD") and not l["pending"]] + \
            [l for l in usd if l["direction"] == "out" and l["description"].startswith("CARD")]
    used = set()
    for l in spend:
        hit = next((r for r in ctx["receipts"] if r["file"] not in used and proves(r, l)), None)
        l["document"] = hit
        if hit:
            used.add(hit["file"])
    # a payee is business when the client has filed a receipt for it, or it is paid from the USD business account
    claimed = {payee(l) for l in spend if l["document"] or l["currency"] != "GBP"}
    groups: dict[str, list[dict]] = {}
    for l in spend:
        if payee(l) not in claimed:
            groups.setdefault(payee(l), []).append(l)
    for name, ls in sorted(groups.items(), key=lambda g: sum(l["amount"] for l in g[1])):  # R3
        if len(ls) >= 3:
            out.append({"rule": "R3", "key": name, "title": f"{name.title()} × {len(ls)}", "payee": name,
                        "amount": -sum(l["amount"] for l in ls), "lines": ls, "evidence": [evidence(l) for l in ls],
                        "why": f"{len(ls)} payments, no receipt ever filed for this payee, from the one account used for business and personal spending."})
    business = [l for l in spend if payee(l) in claimed]
    missing = [l for l in business if not l["document"]]
    if missing:  # R4
        out.append({"rule": "R4", "key": "receipts", "title": f"{len(missing)} business payments with no receipt",
                    "amount": None, "lines": missing, "evidence": [evidence(l) for l in missing], "business": business,
                    "why": f"{len(business)} business payments read, {len(business) - len(missing)} have a receipt that equals the line to the penny."})
    return out


# ---------- the firm's list against what the rules found ----------

def attach(items: list[dict], findings: list[dict]) -> dict:
    """Give each question on the firm's list the finding that covers it. Returns the comparison."""
    extra, hit = [], set()
    for f in findings:
        for i in items:
            q = i["question"]
            ok = {"R1": i["amount"] is not None and i["amount"] == f["amount"] and f["payer"] in q.upper(),
                  "R2": f["key"] in q,
                  "R3": len(docs.words(f["key"]) & docs.words(q)) >= 2,
                  "R4": "receipt" in q.lower() and not i.get("rule")}[f["rule"]]
            if not ok or i.get("rule", f["rule"]) != f["rule"]:
                continue
            i["rule"], i["rule_text"] = f["rule"], RULES[f["rule"]]
            i["evidence"] = [x for x in f["evidence"] if x not in i["evidence"]] + i["evidence"]
            i.setdefault("findings", []).append(f)
            hit.add(id(f))
            break
        else:
            extra.append({"rule": f["rule"], "title": f["title"], "amount": f["amount"], "why": f["why"], "evidence": f["evidence"]})
    for i in items:  # one line of each finding first, so the card opens on the row that raised it
        first = [f["evidence"][0] for f in i.get("findings", [])]
        place = lambda x: (x.get("file"), x.get("row"), x.get("page"), x.get("line"))
        seen, once = set(), []
        for x in first + [x for x in i["evidence"] if x not in first]:  # the same row cited twice shows once
            if place(x) not in seen or not x.get("file"):
                seen.add(place(x)); once.append(x)
        i["evidence"] = once
    asked = [i for i in items if i["origin"] == "query list"]
    found = [i for i in asked if i.get("rule")]
    return {"asked": len(asked), "matched": len(found), "extra": extra,
            "summary": f"Wafy found {'all ' if len(found) == len(asked) else ''}{len(found)} of Fiona's {len(asked)} questions "
                       f"from the raw files, plus {len(extra)} more she did not ask about."}


# ---------- what the replies change ----------

def scope_requests(root: Path, folder: str, client_name: str, replies: list[dict]) -> list[dict]:
    """Requests in a reply for work the engagement letter excludes. They go to the reviewer, never accepted here."""
    letter = next(iter(sorted((root / "firm" / "engagement-letters").glob(f"{client_name}*.pdf"))), None)
    lines = docs.text_of(letter).splitlines() if letter else []
    out = []
    for r in replies:
        if r["kind"] != "text":
            continue
        for sentence in re.split(r"(?<=[.!?])\s+|\n+", r["text"]):
            asks = [(label, term) for pattern, label, term in SCOPE if re.search(pattern, sentence, re.I)]
            if not asks or not re.search(r"would (also )?like|please|can you|could you|want", sentence, re.I):
                continue
            ev = [{"label": f"{r['channel'].capitalize()} from {r['who'].split('<')[0].strip()}, {r['when']:%d/%m/%Y}", "where": "the message", **r["source"]}]
            excluded = [n for n, l in enumerate(lines, start=1) if any(re.search(term, l, re.I) for _, term in asks)]
            if letter:
                n = next((n for n in excluded), 1)
                ev.append({"label": "Engagement letter: " + ("this work is excluded, a separate engagement and fee quote is required"
                                                               if excluded else "the agreed scope"),
                           "where": f"page 1, line {n}", "file": docs.rel(letter, root), "page": 1, "line": n})
            out.append({"reply": r, "quote": sentence.strip(), "asks": [a for a, _ in asks], "evidence": ev, "excluded": bool(excluded)})
    return out


def after_replies(root: Path, folder: str, client_name: str, contact: str, items: list[dict], replies: list[dict], ctx: dict) -> None:
    first = (contact or client_name).split()[0]
    for i in items:
        said = [r for r in i["replies"] if r.get("quote")]
        for f in i.get("findings", [])[:1]:
            if f["rule"] == "R1" and i["status"] == "conflict":
                line = f["lines"][0]
                earlier = [x for x in f["related"] if x["date"] < line["date"]]
                owner = next((r for r in said if OWN_MONEY.search(r["quote"])), None)
                names = client_name.upper().split()
                same = f["payer"].split()[-1] == names[-1] and f["payer"][0] == names[0][0]
                if owner and same:
                    i["bank_view"] = {"supports": owner["who"].split("<")[0].strip(), "lines": [line["id"]] + [x["id"] for x in f["related"]],
                                      "text": (f"The bank supports {owner['who'].split('<')[0].strip()}: the {amt(line['amount'])} came from {f['payer']} "
                                               f"with no invoice reference"
                                               + (f", and {amt(sum(x['amount'] for x in earlier))} went out to {payee(earlier[0])} in "
                                                  f"{len(earlier)} earlier transfers" if earlier else "")
                                               + ". Not booked as income or as capital. Fiona decides.")}
                    i["conflict"] = "Two people gave different answers. Wafy does not choose between them. " + i["bank_view"]["text"]
            if f["rule"] == "R2" and said and not any(r.get("is_answer") for r in said):
                i["status"] = "still_open"
                i["note"] = (f"“{said[-1]['quote']}” does not prove payment. {f['why']} Chase again.")
                i["asked_question"] = i["question"]
                inv = f["invoice"]
                i["question"] = (f"{inv['client']}'s invoice {inv['number']} still shows unpaid. "
                                 f"Can you send the remittance, or the date they will pay?")
            if f["rule"] == "R4":
                _receipts(i, f, replies, ctx)
    numbers = [int(m.group(1)) for i in items for m in [re.search(r"-q(\d+)", i["id"])] if m]
    asked = next((i["asked"] for i in items if i.get("asked")), None)
    for n, s in enumerate(scope_requests(root, folder, client_name, replies), start=max(numbers, default=0) + 1):
        r = s["reply"]
        who = r["who"].lower()
        note = {"when": r["when"], "who": r["who"], "channel": r["channel"], "text": r["text"], "source": r["source"],
                "verified_sender": first.lower() in who and "assistant" not in who, "quote": s["quote"], "is_answer": False}
        items.append({"id": f"{folder}-q{n}", "origin": "request in a reply", "asked": None, "kind": "request",
                      "title": "Request: " + " and ".join(s["asks"]), "amount": None, "question": s["quote"], "line": None,
                      "evidence": s["evidence"], "replies": [note], "proof": None, "status": "needs_fiona",
                      "client": client_name, "folder": folder, "rule": "scope", "rule_text": "request in the reply",
                      "conflict": ("Outside the engagement: the letter covers bookkeeping and Self Assessment only. "
                                   "Wafy has not accepted or quoted for this. "
                                   + ("" if note["verified_sender"] else f"It was asked by {r['who'].split('<')[0].strip()}, not by {first}; "
                                      "a change of scope must come from the client directly."))})


def _receipts(i: dict, f: dict, replies: list[dict], ctx: dict) -> None:
    """Match each attached document to one payment. A payment is cleared only when the totals are equal to the penny."""
    on_file = {(r["number"], r["total"]): r["file"] for r in ctx["receipts"] if r.get("number")}
    open_lines = {l["id"]: l for l in f["lines"]}
    checks, seen = [], set()
    for r in replies:
        for d in r.get("attachments", []):
            c = {"name": d["name"], "merchant": d["merchant"], "total": d["total"], "currency": d["currency"], "number": d["number"],
                 "date": d["date"], "source": r["source"]}
            line = next((l for l in open_lines.values() if proves(d, l)), None)
            key = (d["number"], d["total"])
            if d["number"] and (key in on_file or key in seen):
                c["result"], c["note"] = "duplicate", (f"Same document number and total as {on_file[key].split('/')[-1]}, already on file. It clears nothing new."
                                                         if key in on_file else "Sent twice in the same reply. Counted once.")
            elif line:
                del open_lines[line["id"]]
                c["result"], c["line"], c["line_source"] = "cleared", line["id"], line["source"]
                c["note"] = (f"{amt(d['total'], d['currency'])} − {line['account']} {line['date']:%d/%m/%Y} {amt(line['amount'], line['currency'])} "
                             f"= difference {amt(Decimal('0.00'), d['currency'])}. Checked by code.")
            else:
                c["result"], c["note"] = "no match", "No open payment equals this total to the penny."
            seen.add(key)
            checks.append(c)
    if not checks:
        return
    cleared = [c for c in checks if c["result"] == "cleared"]
    left = list(open_lines.values())
    i["receipt_checks"], i["lines_cleared"], i["lines_open"] = checks, [c["line"] for c in cleared], [l["id"] for l in left]
    i["evidence"] = [evidence(l) for l in left] + [x for x in i["evidence"] if x.get("line_id") not in {l["id"] for l in f["lines"]}]
    i["note"] = (f"{len(checks)} documents attached: {len(cleared)} equal a payment to the penny and clear it, "
                 f"{sum(c['result'] == 'duplicate' for c in checks)} already on file, "
                 f"{sum(c['result'] == 'no match' for c in checks)} match nothing. {len(left)} of {len(f['lines'])} payments still have no receipt.")
    i["conflict"] = None  # documents were checked on their own totals, whoever sent them
    if left:
        i["status"] = "still_open"
        i["asked_question"] = i["question"]
        i["question"] = ("Thanks for the receipts. Still missing: "
                         + "; ".join(f"{payee(l).title()} {l['date']:%d/%m/%Y} {amt(l['amount'], l['currency'])}" for l in left[:6]) + ".")
    else:
        i["status"], i["conflict"] = "cleared", None
        i["proof_note"] = "Every payment has a document that equals it to the penny."
