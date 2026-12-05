"""Readers for the pack's raw files.

A reader is picked by the file's header row, never by its name or folder,
so a new file dropped into the inbox is read without a code change.
Every record keeps the file and row it came from.
"""
from __future__ import annotations

import csv
import io
import json
import re
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

PREFIX = {"larkhall": "lar", "hughes": "hug", "carter": "car",
          "marram-moth": "mam", "jordan-lee": "jor"}


def money(text: str) -> Decimal:
    text = (text or "").replace("£", "").replace(",", "").strip()
    return Decimal(text) if text else Decimal("0")


def _text(path: Path) -> str:
    raw = path.read_bytes()
    for enc in ("utf-8-sig", "cp1252"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("latin-1")


def _rows(path: Path):
    """Yield (row number, dict). The header is row 1, as in the pack's ID scheme."""
    reader = csv.DictReader(io.StringIO(_text(path), newline=""))
    for n, row in enumerate(reader, start=2):
        yield n, row


def _key(path: Path) -> str:
    m = re.search(r"(\d{4})-(\d{2})", path.name)
    return f"{m.group(1)}{m.group(2)}" if m else re.sub(r"\W+", "", path.stem)[-12:]


def _src(path: Path, root: Path, row: int) -> dict:
    try:
        rel = path.resolve().relative_to(root.resolve())
    except ValueError:
        rel = path
    return {"file": str(rel), "row": row}


def read_bank(path: Path, root: Path, prefix: str) -> list[dict]:
    out = []
    for n, r in _rows(path):
        debit, credit = money(r["Debit Amount"]), money(r["Credit Amount"])
        out.append({
            "id": f"{prefix}-bank-{_key(path)}-{n:04d}",
            "date": datetime.strptime(r["Transaction Date"], "%d/%m/%Y").date(),
            "type": r["Transaction Type"],
            "description": r["Transaction Description"].strip(),
            "amount": credit - debit,
            "balance": money(r["Balance"]),
            "source": _src(path, root, n),
        })
    return out


def read_bank_json(path: Path, root: Path, prefix: str) -> list[dict]:
    """An Open Banking transactions export. The row is the transaction's place in the file, counted from 1."""
    out = []
    for n, t in enumerate(json.loads(_text(path))["Data"]["Transaction"], start=1):
        amount = money(t["Amount"]["Amount"])
        info = t.get("TransactionInformation", "").strip()
        out.append({
            "id": f"{prefix}-bank-{_key(path)}-{n:04d}",
            "date": date.fromisoformat(t["BookingDateTime"][:10]),
            "type": t.get("ProprietaryBankTransactionCode", {}).get("Code", ""),
            "description": info,
            "amount": amount if t["CreditDebitIndicator"] == "Credit" else -amount,
            "balance": money(t.get("Balance", {}).get("Amount", {}).get("Amount", "")),
            "reference": t.get("TransactionReference", ""),
            "pending": t.get("Status") != "Booked" or info.startswith("PENDING"),
            "source": _src(path, root, n),
        })
    return out


def read_stripe_payouts(path: Path, root: Path, prefix: str) -> list[dict]:
    out = []
    for n, r in _rows(path):
        out.append({
            "id": r["balance_transaction_id"],
            "payout_id": r["automatic_payout_id"],
            "payout_date": date.fromisoformat(r["automatic_payout_effective_at"][:10]),
            "created_utc": datetime.fromisoformat(r["created"]),
            "description": r["description"],
            "category": r["reporting_category"],
            "gross": money(r["gross"]), "fee": money(r["fee"]), "net": money(r["net"]),
            "currency": r["currency"],
            "source": _src(path, root, n),
        })
    return out


def read_stripe_activity(path: Path, root: Path, prefix: str) -> list[dict]:
    out = []
    for n, r in _rows(path):
        out.append({
            "id": r["balance_transaction_id"],
            "created_utc": datetime.fromisoformat(r["created"]),
            "description": r["description"],
            "category": r["reporting_category"],
            "gross": money(r["gross"]), "fee": money(r["fee"]), "net": money(r["net"]),
            "currency": r["currency"],
            "source": _src(path, root, n),
        })
    return out


def read_till(path: Path, root: Path, prefix: str) -> list[dict]:
    out = []
    for n, r in _rows(path):
        out.append({
            "id": f"{r['Transaction ID']}/{r['SKU']}",
            "date": datetime.strptime(r["Date"], "%d/%m/%Y").date(),
            "time": r["Time"],
            "category": r["Category"],
            "item": r["Item"],
            "qty": r["Qty"],
            "event": r["Event Type"],
            "net_sales": money(r["Net Sales"]),
            "card": r.get("Card Brand", ""),
            "source": _src(path, root, n),
        })
    return out


# Header columns that identify each layout. Order matters: the payout report
# has every column of the activity report plus the payout columns.
LAYOUTS = [
    ("bank", {"Transaction Date", "Transaction Type", "Debit Amount", "Credit Amount", "Balance"}, read_bank),
    ("stripe_payouts", {"automatic_payout_id", "balance_transaction_id", "gross", "fee", "net"}, read_stripe_payouts),
    ("stripe_activity", {"balance_transaction_id", "reporting_category", "gross", "fee", "net"}, read_stripe_activity),
    ("till", {"Transaction ID", "Net Sales", "Category", "Event Type"}, read_till),
]


def sniff(path: Path) -> str | None:
    """Return the layout name for a CSV, or None if no reader knows it."""
    if path.suffix.lower() != ".csv":
        return None
    try:
        header = next(csv.reader(io.StringIO(_text(path))), [])
    except Exception:
        return None
    cols = {c.strip() for c in header}
    for name, need, _ in LAYOUTS:
        if need <= cols:
            return name
    return None


def load(paths: list[Path], root: Path, client: str) -> tuple[dict, list[dict]]:
    """Read every file once. Returns records by layout, and the files nobody could read."""
    prefix = PREFIX.get(client, client[:3])
    data = {name: [] for name, _, _ in LAYOUTS}
    seen: dict[str, set] = {name: set() for name in data}
    unread = []
    for path in sorted(paths):
        kind = sniff(path)
        if kind is None:
            if path.suffix.lower() == ".csv":
                unread.append({"file": str(path), "reason": "Unknown layout: no reader matches its header row."})
            continue
        reader = next(fn for name, _, fn in LAYOUTS if name == kind)
        for rec in reader(path, root, prefix):
            # The same record arriving twice (a file imported again, or a
            # refreshed export) is counted once.
            dedupe = rec["id"] if kind != "bank" else (rec["date"], rec["description"], rec["amount"], rec["balance"])
            if dedupe in seen[kind]:
                continue
            seen[kind].add(dedupe)
            data[kind].append(rec)
    return data, unread
