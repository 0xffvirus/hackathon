"""Read documents that are not tables: PDF statements, PDF receipts and receipt photos.

PDF text comes from `pdftotext`; photos are read with `tesseract`. Both are
plain local tools: no model reads a figure. OCR results are cached by file hash.
"""
from __future__ import annotations

import hashlib
import re
import subprocess
import sys
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

CACHE = Path("out/.cache")
_missing: set[str] = set()
AMOUNT = re.compile(r"-?£\s?([\d,]+\.\d{2})")
DATE = re.compile(r"\b(\d{2}/\d{2}/\d{4})\b")


def text_of(path: Path) -> str:
    key = hashlib.sha1(path.read_bytes()).hexdigest()
    hit = CACHE / f"{key}.txt"
    if hit.exists():
        return hit.read_text(encoding="utf-8")
    if path.suffix.lower() == ".pdf":
        cmd = ["pdftotext", "-layout", str(path), "-"]
    else:
        cmd = ["tesseract", str(path), "-", "--psm", "6"]
    try:
        out = subprocess.run(cmd, capture_output=True, text=True, timeout=60).stdout
    except subprocess.TimeoutExpired:
        out = ""
    except OSError:  # the tool is not installed: say so once, and do not cache a blank as if the file were read
        if cmd[0] not in _missing:
            _missing.add(cmd[0])
            print(f"wafy: `{cmd[0]}` is not installed, so {path.suffix} files are NOT being read. "
                  "Install poppler (pdftotext) and tesseract, then run again.", file=sys.stderr)
        return ""
    CACHE.mkdir(parents=True, exist_ok=True)
    hit.write_text(out, encoding="utf-8")
    return out


def _date(s: str) -> date | None:
    try:
        return datetime.strptime(s, "%d/%m/%Y").date()
    except ValueError:
        return None


def rel(path: Path, root: Path) -> str:
    try:
        return str(path.resolve().relative_to(root.resolve()))
    except ValueError:
        return str(path)


def read_receipt(path: Path, root: Path) -> dict:
    """Merchant, date and total of one receipt. Fields it cannot read stay None."""
    text = text_of(path)
    lines = [l.strip() for l in text.splitlines() if l.strip()]
    merchant = lines[0] if lines else None
    d = next((_date(m.group(1)) for l in lines for m in [DATE.search(l)] if m and _date(m.group(1))), None)
    total = None
    for l in lines:
        if re.match(r"(?i)^(total|paid)\b", l):
            m = AMOUNT.search(l)
            if m:
                total = Decimal(m.group(1).replace(",", ""))
    return {"file": rel(path, root), "merchant": merchant, "date": d, "total": total,
            "kind": "photo" if path.suffix.lower() in (".jpg", ".jpeg", ".png") else "pdf", "text": text}


def read_card_statement(path: Path, root: Path) -> list[dict]:
    """Purchases on a card statement PDF, each with its page and line."""
    out = []
    for page_no, page in enumerate(text_of(path).split("\f"), start=1):
        for line_no, line in enumerate(page.splitlines(), start=1):
            m = re.match(r"^\s*(\d{2}/\d{2}/\d{4})\s+(.+?)\s+(-?)£([\d,]+\.\d{2})\s*$", line)
            if not m or m.group(3) == "-" or not _date(m.group(1)):
                continue
            out.append({
                "id": f"card-{path.stem[-10:].replace('-', '')}-p{page_no}l{line_no}",
                "date": _date(m.group(1)), "description": m.group(2).strip(),
                "amount": Decimal(m.group(4).replace(",", "")), "account": "Business credit card ending 5678",
                "source": {"file": rel(path, root), "page": page_no, "line": line_no},
            })
    return out


def words(s: str) -> set[str]:
    stop = {"ltd", "co", "the", "card", "uk", "online", "london", "and"}
    return {w for w in re.findall(r"[a-z]+", (s or "").lower()) if len(w) > 2 and w not in stop}
