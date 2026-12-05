"""Close one client's quarter: prove each figure from source rows, or ask.

Every amount is added up here, in code, with Decimal. A bank line is "proved"
only when the source rows add up to it with a difference of exactly zero.
Anything else goes to the review queue with one question for one person.
"""
from __future__ import annotations

import json
from collections import defaultdict
from datetime import date, timedelta, timezone
from decimal import ROUND_HALF_UP, Decimal
from fractions import Fraction
from pathlib import Path
from zoneinfo import ZoneInfo

from . import readers

ZERO = Decimal("0")
P = Decimal("0.01")


def pence(x) -> Decimal:
    return Decimal(x).quantize(P, rounding=ROUND_HALF_UP)


def holidays(root: Path) -> set[date]:
    f = root / "reference" / "bank-holidays.json"
    if not f.exists():
        return set()
    events = json.loads(f.read_text(encoding="utf-8"))["england-and-wales"]["events"]
    return {date.fromisoformat(e["date"]) for e in events}


def next_working_day(d: date, hols: set[date]) -> date:
    d += timedelta(days=1)
    while d.weekday() >= 5 or d in hols:
        d += timedelta(days=1)
    return d


def ref(rec: dict) -> dict:
    """The part of a record the screen shows as evidence."""
    out = {"id": rec["id"], "file": rec["source"]["file"], "row": rec["source"]["row"]}
    for k in ("description", "item", "category", "gross", "fee", "net", "net_sales", "amount", "date", "local_date"):
        if k in rec:
            out[k] = rec[k]
    return out


def load_rules(client: str) -> dict:
    return json.loads((Path(__file__).parent / "rules" / f"{client}.json").read_text(encoding="utf-8"))


def run(root: Path, client: str, inbox: list[Path] | None = None, rules: dict | None = None) -> dict:
    rules = rules or load_rules(client)
    start = date.fromisoformat(rules["period"]["start"])
    end = date.fromisoformat(rules["period"]["end"])
    tz = ZoneInfo(rules["timezone"])
    hols = holidays(root)

    paths = [p for s in rules["sources"] for p in (root / s).rglob("*.csv")]
    inbox = [p for p in (inbox or []) if p.is_file()]
    data, unread = readers.load(paths + inbox, root, client)

    bank_folder = (root / rules["bank_folder"]).resolve()
    inbox_set = {p.resolve() for p in inbox}

    def in_scope(b):  # bank lines of the open quarter, plus anything new in the inbox
        f = (root / b["source"]["file"]).resolve()
        return f.parent == bank_folder or f in inbox_set or Path(b["source"]["file"]).resolve() in inbox_set

    bank = sorted((b for b in data["bank"] if in_scope(b)), key=lambda b: (b["date"], b["source"]["file"], b["source"]["row"]))
    checks, queue = [], []

    # 1. The bank export itself: each balance must follow from the line before.
    breaks = []
    by_file = defaultdict(list)
    for b in bank:
        by_file[b["source"]["file"]].append(b)
    for rows in by_file.values():
        rows.sort(key=lambda b: b["source"]["row"])
        for prev, cur in zip(rows, rows[1:]):
            if prev["balance"] + cur["amount"] != cur["balance"]:
                breaks.append(ref(cur))
    checks.append({"name": "Bank balance runs line to line", "ok": not breaks,
                   "detail": f"{len(bank)} bank lines in {len(by_file)} files; {len(breaks)} breaks.", "rows": breaks})

    used: set[str] = set()

    # 2. Online: Stripe payout -> its sales, refunds, disputes and fees -> bank credit.
    on = rules["online"]
    groups = defaultdict(list)
    for t in data["stripe_payouts"]:
        groups[t["payout_id"]].append(t)
    stripe_bank = [b for b in bank if on["bank_description"] in b["description"]]
    payouts = []
    for pid, rows in sorted(groups.items(), key=lambda kv: kv[1][0]["payout_date"]):
        pdate = rows[0]["payout_date"]
        comp = {
            "sales": sum((r["gross"] for r in rows if r["category"] == "charge"), ZERO),
            "refunds": sum((r["gross"] for r in rows if r["category"] == "refund"), ZERO),
            "disputes": sum((r["gross"] for r in rows if r["category"] == "dispute"), ZERO),
            "other": sum((r["gross"] for r in rows if r["category"] not in ("charge", "refund", "dispute")), ZERO),
            "fees": -sum((r["fee"] for r in rows), ZERO),
        }
        net = sum((r["net"] for r in rows), ZERO)
        adds_up = sum(comp.values(), ZERO) == net
        hit = next((b for b in stripe_bank if b["id"] not in used and b["date"] == pdate and b["amount"] == net), None)
        near = None
        if hit:
            used.add(hit["id"])
        else:
            near = next((b for b in stripe_bank if b["id"] not in used and abs((b["date"] - pdate).days) <= 4), None)
        in_window = start <= pdate <= end or hit is not None
        status = "proved" if hit and adds_up else "open"
        p = {"payout_id": pid, "date": pdate, "components": comp, "net": net, "status": status,
             "bank": ref(hit) if hit else None, "difference": ZERO if hit else (near["amount"] - net if near else None),
             "near": ref(near) if near else None, "rows": [ref(r) for r in rows], "count": len(rows)}
        if in_window or near:
            payouts.append(p)
        if status == "open" and (in_window or near):
            queue.append({
                "id": f"payout:{pid}", "kind": "payout", "risk": "high", "amount": net, "ask": rules["people"]["reviewer"],
                "title": f"Stripe payout {pid} does not match the bank",
                "why": (f"Stripe says {money_str(net)} was paid out on {pdate:%d %b %Y}. "
                        + (f"The closest bank credit is {money_str(near['amount'])}: a difference of {money_str(near['amount'] - net)}." if near
                           else "No bank credit from Stripe is near that date.")),
                "question": "Is a bank file missing, or did Stripe hold money back from this payout?",
                "evidence": [ref(r) for r in rows[:3]] + ([ref(near)] if near else []),
            })
        for r in rows:
            if r["category"] == "dispute" and (in_window):
                queue.append({
                    "id": f"dispute:{r['id']}", "kind": "dispute", "risk": "high", "amount": r["net"], "ask": rules["people"]["client"],
                    "title": "A customer's bank reversed a card payment (chargeback)",
                    "why": (f"{r['description']}. Stripe took back {money_str(-r['gross'])} and charged a {money_str(r['fee'])} dispute fee. "
                            f"It is inside payout {pid}, which is why that payout is smaller. The records do not say whether Maya is contesting it."),
                    "question": "Did you send the order, and are you contesting this chargeback with Stripe?",
                    "evidence": [ref(r)] + ([ref(hit)] if hit else []),
                })
    for b in stripe_bank:
        if b["id"] not in used:
            queue.append({
                "id": f"bank:{b['id']}", "kind": "payout", "risk": "high", "amount": b["amount"], "ask": rules["people"]["reviewer"],
                "title": "A Stripe credit in the bank has no payout report behind it",
                "why": f"{money_str(b['amount'])} arrived on {b['date']:%d %b %Y}, but no Stripe payout report explains it, so its sales, refunds and fees are unknown.",
                "question": "Can Maya export the Stripe payout reconciliation report for this date?",
                "evidence": [ref(b)],
            })

    # 3. Market stall: one Saturday's card takings -> less the fee -> next working day's credit.
    mk = rules["market"]
    rate = Decimal(mk["fee_rate"])
    days = defaultdict(list)
    for t in data["till"]:
        days[t["date"]].append(t)
    till_bank = [b for b in bank if mk["bank_description"] in b["description"]]
    settlements = []
    for d, rows in sorted(days.items()):
        takings = sum((r["net_sales"] for r in rows), ZERO)
        fee = pence(takings * rate)
        expected = takings - fee
        due = next_working_day(d, hols)
        hit = next((b for b in till_bank if b["id"] not in used and b["date"] == due and b["amount"] == expected), None)
        near = None
        if hit:
            used.add(hit["id"])
        else:
            near = next((b for b in till_bank if b["id"] not in used and b["date"] == due), None)
        if not hit and not near and not (start <= due <= end):
            continue  # an earlier quarter's market day, already closed
        s = {"market_date": d, "due": due, "takings": takings, "fee": -fee, "expected": expected,
             "status": "proved" if hit else "open", "bank": ref(hit) if hit else None,
             "near": ref(near) if near else None, "difference": ZERO if hit else (near["amount"] - expected if near else None),
             "rows": [ref(r) for r in rows], "count": len(rows)}
        settlements.append(s)
        if not hit:
            if near:
                used.add(near["id"])
            queue.append({
                "id": f"till:{d.isoformat()}", "kind": "settlement", "risk": "medium", "amount": expected, "ask": rules["people"]["reviewer"],
                "title": f"Market card takings for {d:%d %b} do not match the bank",
                "why": (f"The till shows {money_str(takings)} of card sales. Less the 1.75% fee, {money_str(expected)} should arrive on {due:%d %b}. "
                        + (f"The bank shows {money_str(near['amount'])}: a difference of {money_str(near['amount'] - expected)}." if near else "Nothing arrived.")),
                "question": "Was there a refund or a fee change at TillPoint for this day?",
                "evidence": [ref(r) for r in rows[:3]] + ([ref(near)] if near else []),
            })
    for b in till_bank:
        if b["id"] not in used:
            queue.append({
                "id": f"bank:{b['id']}", "kind": "settlement", "risk": "medium", "amount": b["amount"], "ask": rules["people"]["client"],
                "title": "A TillPoint credit has no till export behind it",
                "why": f"{money_str(b['amount'])} arrived on {b['date']:%d %b %Y}, but no till export covers the market day before it.",
                "question": "Can you export the TillPoint item report for that market day?",
                "evidence": [ref(b)],
            })

    # 4. Cash: the bank shows deposits, but no record in the pack's CSVs says what was sold.
    cash = [b for b in bank if rules["cash"]["bank_description"] in b["description"]]
    if cash:
        total = sum((b["amount"] for b in cash), ZERO)
        queue.append({
            "id": "cash:market", "kind": "cash", "risk": "medium", "amount": total, "ask": rules["people"]["client"],
            "title": f"{len(cash)} cash deposits have no sales record",
            "why": (f"{money_str(total)} of market cash was banked this quarter. The till export covers card sales only, so nothing shows "
                    "how much of this cash was hot drinks (20% VAT) and how much was beans (0%). Wafy will not guess the split."),
            "question": "For the market cash, what share is hot drinks and what share is bags of beans? A photo of the cash sheet is enough.",
            "evidence": [ref(b) for b in cash],
        })
        for b in cash:
            used.add(b["id"])

    # 5. The draft figures. Online sales are taken at their tax point in UK time.
    act = []
    for t in data["stripe_activity"]:
        local = t["created_utc"].replace(tzinfo=timezone.utc).astimezone(tz).date()
        act.append({**t, "local_date": local})
    in_q = [t for t in act if start <= t["local_date"] <= end]
    q_sales = [t for t in in_q if t["category"] == "charge"]
    q_refunds = [t for t in in_q if t["category"] == "refund"]
    q_disputes = [t for t in in_q if t["category"] == "dispute"]
    shifted = [t for t in q_sales if not (start <= t["created_utc"].date() <= end)]
    paid_on = {t["id"]: t["payout_date"] for t in data["stripe_payouts"]}
    in_transit = [t for t in in_q if paid_on.get(t["id"]) is None or paid_on[t["id"]] > end]
    payout_rows_q = [t for p in payouts if p["status"] == "proved" for t in data["stripe_payouts"] if t["payout_id"] == p["payout_id"]]
    earlier = [t for t in payout_rows_q
               if t["created_utc"].replace(tzinfo=timezone.utc).astimezone(tz).date() < start]

    till_q = [t for t in data["till"] if start <= t["date"] <= end]
    hot = [t for t in till_q if t["category"] in mk["standard_rated"]]
    beans = [t for t in till_q if t["category"] in mk["zero_rated"]]
    other_till = [t for t in till_q if t not in hot and t not in beans]
    frac = Fraction(mk["vat_fraction"])
    hot_gross = sum((t["net_sales"] for t in hot), ZERO)
    hot_vat = pence(hot_gross * frac.numerator / frac.denominator)
    beans_gross = sum((t["net_sales"] for t in beans), ZERO)
    online_net_sales = sum((t["gross"] for t in q_sales + q_refunds), ZERO)

    if other_till:
        queue.append({
            "id": "till:category", "kind": "rule", "risk": "medium", "ask": rules["people"]["reviewer"],
            "amount": sum((t["net_sales"] for t in other_till), ZERO),
            "title": "Till items with no VAT rule", "why": "These till categories are not in the client's rules, so no VAT rate was applied.",
            "question": "What is the VAT rate for these items?", "evidence": [ref(t) for t in other_till[:5]],
        })

    figures = [
        {"key": "online_sales", "label": "Online sales (Stripe), zero-rated", "amount": online_net_sales, "box": "Box 6",
         "rule": on["rule"], "rule_source": on["source"],
         "parts": [
             {"label": "Card sales with a tax point in the quarter", "amount": sum((t["gross"] for t in q_sales), ZERO), "rows": [ref(t) for t in q_sales]},
             {"label": "Refunds", "amount": sum((t["gross"] for t in q_refunds), ZERO), "rows": [ref(t) for t in q_refunds]},
         ],
         "notes": ([f"{len(shifted)} sale(s) fall in a different quarter by UK time than by Stripe's UTC timestamp. Wafy used UK time."] if shifted else [])
                  + ([f"Chargebacks of {money_str(-sum((t['gross'] for t in q_disputes), ZERO))} are not deducted. They wait in the review queue."] if q_disputes else [])},
        {"key": "market_hot", "label": "Market hot drinks, card (standard-rated), net of VAT", "amount": hot_gross - hot_vat, "box": "Box 6",
         "rule": mk["rule"], "rule_source": mk["source"],
         "parts": [{"label": "Hot drinks, price paid", "amount": hot_gross, "rows": [ref(t) for t in hot]},
                   {"label": "Less VAT at 1/6", "amount": -hot_vat, "rows": []}], "notes": []},
        {"key": "market_vat", "label": "VAT due on market hot drinks, card", "amount": hot_vat, "box": "Box 1",
         "rule": mk["rule"], "rule_source": mk["source"],
         "parts": [{"label": f"{money_str(hot_gross)} x 1/6", "amount": hot_vat, "rows": [ref(t) for t in hot]}], "notes": []},
        {"key": "market_beans", "label": "Market beans, card (zero-rated)", "amount": beans_gross, "box": "Box 6",
         "rule": mk["rule"], "rule_source": mk["source"],
         "parts": [{"label": "Bags of beans", "amount": beans_gross, "rows": [ref(t) for t in beans]}], "notes": []},
    ]

    # 6. The bridge: sales by tax point must tie back to the money that reached the bank.
    received = sum((p["net"] for p in payouts if p["status"] == "proved"), ZERO)
    bridge = [
        {"label": "Stripe credits in the bank, proved", "amount": received},
        {"label": "Less: sales before the quarter, paid out in it", "amount": -sum((t["net"] for t in earlier), ZERO), "rows": [ref(t) for t in earlier]},
        {"label": "Add: quarter's activity not yet paid out at the quarter end", "amount": sum((t["net"] for t in in_transit), ZERO), "rows": [ref(t) for t in in_transit]},
    ]
    activity_net = sum((t["net"] for t in in_q), ZERO)
    bridge_total = sum((b["amount"] for b in bridge), ZERO)
    checks.append({"name": "Stripe activity for the quarter ties to the bank", "ok": bridge_total == activity_net,
                   "detail": f"Bridge {money_str(bridge_total)} against activity report {money_str(activity_net)}: difference {money_str(bridge_total - activity_net)}.",
                   "rows": []})
    orphan = [t for t in data["stripe_payouts"] if t["id"] not in {a["id"] for a in data["stripe_activity"]}]
    checks.append({"name": "Every paid-out Stripe row is in an activity report", "ok": not orphan,
                   "detail": f"{len(data['stripe_payouts'])} payout rows checked; {len(orphan)} missing.", "rows": [ref(t) for t in orphan[:10]]})

    for u in unread:
        queue.append({"id": f"file:{u['file']}", "kind": "file", "risk": "medium", "amount": None, "ask": rules["people"]["preparer"],
                      "title": f"A file Wafy cannot read: {Path(u['file']).name}", "why": u["reason"],
                      "question": "What is this file, and which system exported it?", "evidence": [{"id": "file", "file": u["file"], "row": 1}]})

    proved = [b for b in bank if b["id"] in used and b["id"] not in {x["id"] for x in cash}]
    not_covered = [b for b in bank if b["id"] not in used]
    order = {"high": 0, "medium": 1, "low": 2}
    queue.sort(key=lambda q: (order[q["risk"]], -(abs(q["amount"]) if q["amount"] is not None else ZERO)))
    return {
        "client": rules["name"], "slug": client, "period": rules["period"], "people": rules["people"],
        "checks": checks, "payouts": payouts, "settlements": settlements, "figures": figures,
        "bridge": {"rows": bridge, "total": bridge_total, "target": activity_net},
        "queue": queue,
        "coverage": {
            "bank_lines": len(bank),
            "proved": len(proved), "proved_amount": sum((b["amount"] for b in proved), ZERO),
            "asked": len(cash), "asked_amount": sum((b["amount"] for b in cash), ZERO),
            "not_covered": len(not_covered),
        },
        "inputs": {"files": sorted({r["source"]["file"] for k in data for r in data[k]}), "inbox": [str(p) for p in inbox]},
    }


def money_str(x) -> str:
    x = Decimal(x)
    return f"{'-' if x < 0 else ''}£{abs(x):,.2f}"
