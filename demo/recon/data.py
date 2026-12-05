"""Normalized books and bank files, name helpers, and the raw-source importer."""

from __future__ import annotations

import csv
import json
import re
from dataclasses import dataclass
from datetime import date, datetime
from difflib import SequenceMatcher
from pathlib import Path
from typing import Any, Iterable

from recon.money import parse_amount

BOOK_FIELDS = ["book_id", "date", "supplier", "amount_pence", "ref"]
BANK_FIELDS = ["line_id", "date", "description", "amount_pence"]

# Tokens that carry no identity: legal suffixes and filler.
_DROP_TOKENS = {"ltd", "limited", "plc", "llp", "inc", "uk", "the", "co"}


@dataclass(frozen=True)
class BookEntry:
    book_id: str
    date: date
    supplier: str
    amount_pence: int
    ref: str


@dataclass(frozen=True)
class BankLine:
    line_id: str
    date: date
    description: str
    amount_pence: int


# ---------------------------------------------------------------- names


def normalize_name(s: str) -> str:
    """Lowercase, "&" -> "and", drop punctuation and legal/filler tokens, collapse spaces."""
    s = s.lower().replace("&", " and ")
    s = re.sub(r"['’.]", "", s)  # "king's" -> "kings", "s.t.f.c." -> "stfc"
    s = re.sub(r"[^\w\s]|_", " ", s)  # other punctuation separates words
    return " ".join(t for t in s.split() if t not in _DROP_TOKENS)


def name_similarity(a: str, b: str) -> float:
    """0..1 similarity of two names after normalization; 1.0 when they normalize equal."""
    na, nb = normalize_name(a), normalize_name(b)
    if na == nb:
        return 1.0
    return SequenceMatcher(None, na, nb).ratio()


# ---------------------------------------------------------------- normalized files


def _to_date(value: Any) -> date:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    return date.fromisoformat(str(value).strip())


def _pick(row: dict, *keys: str, default: Any = "") -> Any:
    for k in keys:
        if k in row and row[k] is not None:
            return row[k]
    return default


def _as_book(row: BookEntry | dict) -> BookEntry:
    if isinstance(row, BookEntry):
        return row
    return BookEntry(
        book_id=str(_pick(row, "book_id", "id")),
        date=_to_date(_pick(row, "date")),
        supplier=str(_pick(row, "supplier", "party")),
        amount_pence=int(_pick(row, "amount_pence")),
        ref=str(_pick(row, "ref")),
    )


def _as_bank(row: BankLine | dict) -> BankLine:
    if isinstance(row, BankLine):
        return row
    return BankLine(
        line_id=str(_pick(row, "line_id", "id")),
        date=_to_date(_pick(row, "date")),
        description=str(_pick(row, "description", "party")),
        amount_pence=int(_pick(row, "amount_pence")),
    )


def load_books(path: str | Path) -> list[BookEntry]:
    with open(path, newline="", encoding="utf-8") as f:
        return [
            BookEntry(
                book_id=r["book_id"],
                date=date.fromisoformat(r["date"]),
                supplier=r["supplier"],
                amount_pence=int(r["amount_pence"]),
                ref=r.get("ref") or "",
            )
            for r in csv.DictReader(f)
        ]


def load_bank(path: str | Path) -> list[BankLine]:
    with open(path, newline="", encoding="utf-8") as f:
        return [
            BankLine(
                line_id=r["line_id"],
                date=date.fromisoformat(r["date"]),
                description=r["description"],
                amount_pence=int(r["amount_pence"]),
            )
            for r in csv.DictReader(f)
        ]


def write_books(path: str | Path, rows: Iterable[BookEntry | dict]) -> None:
    """Write books.csv. Rows are BookEntry, or dicts with file columns or import_source keys."""
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(BOOK_FIELDS)
        for b in map(_as_book, rows):
            w.writerow([b.book_id, b.date.isoformat(), b.supplier, b.amount_pence, b.ref])


def write_bank(path: str | Path, rows: Iterable[BankLine | dict]) -> None:
    """Write bank.csv. Rows are BankLine, or dicts with file columns or import_source keys."""
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(BANK_FIELDS)
        for b in map(_as_bank, rows):
            w.writerow([b.line_id, b.date.isoformat(), b.description, b.amount_pence])


# ---------------------------------------------------------------- config and raw source import

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def resolve_path(path: str | Path) -> Path:
    """A relative path as given if it exists from the current directory, else from demo/."""
    p = Path(path)
    if p.is_absolute() or p.exists():
        return p
    alt = PROJECT_ROOT / p
    return alt if alt.exists() else p


def load_config(path: str | Path = "config.json") -> dict:
    """config.json as a dict; a missing file gives {}. A relative path is taken from demo/
    (the project root), never from the current directory."""
    p = Path(path)
    if not p.is_absolute():
        p = PROJECT_ROOT / p
    if not p.exists():
        return {}
    with open(p, encoding="utf-8") as f:
        return json.load(f)


# A time of day after the date: "02/01/2026 00:00", "2026-01-02T00:00:00", "...Z", "...+01:00".
_TRAILING_TIME = re.compile(r"[T ]\d{1,2}:\d{2}(?::\d{2}(?:\.\d+)?)?(?:\s*(?:Z|[+-]\d{2}:?\d{2}))?$")


def _parse_date(value: str, date_format: str) -> date:
    try:
        return datetime.strptime(value, date_format).date()
    except ValueError:
        day = _TRAILING_TIME.sub("", value).strip()
        if day == value:
            raise
        return datetime.strptime(day, date_format).date()


def import_source(path: str | Path, spec: dict) -> list[dict]:
    """Read a raw CSV described by a config.json mapping.

    spec = {"encoding": "latin-1", "date_format": "%d/%m/%Y",
            "columns": {"id": ..., "date": ..., "party": ..., "amount": ..., "ref": ...}}
    Headers are matched after .strip(). An unmapped (missing or empty) "id" or "ref" gives "".
    A date may carry a trailing time ("02/01/2026 00:00"). Rows with an empty or zero amount are
    skipped, and the count is printed. Signs are kept as in the file. A bad date or amount raises
    ValueError naming the file, row (the header is row 1) and column.
    Returns dicts with keys id, date (datetime.date), party, amount_pence, ref.
    """
    columns: dict = spec.get("columns", {})
    date_format = spec.get("date_format", "%d/%m/%Y")
    out: list[dict] = []
    with open(path, newline="", encoding=spec.get("encoding", "utf-8-sig")) as f:
        reader = csv.reader(f)
        header = next(reader, None)
        if header is None:
            return []
        index = {h.strip().lstrip("\ufeff").strip(): i for i, h in enumerate(header)}

        def col(key: str, required: bool) -> int | None:
            name = (columns.get(key) or "").strip()
            if not name:
                if required:
                    raise ValueError(f"config columns has no mapping for {key!r}")
                return None
            if name not in index:
                raise ValueError(
                    f"column {name!r} (for {key!r}) not in {path}; headers are {sorted(index)}"
                )
            return index[name]

        i_id, i_ref = col("id", False), col("ref", False)
        i_date, i_party, i_amount = col("date", True), col("party", True), col("amount", True)

        skipped = 0
        for n, row in enumerate(reader, start=2):
            if not any(cell.strip() for cell in row):
                continue

            def cell(i: int | None) -> str:
                return row[i].strip() if i is not None and i < len(row) else ""

            def where(key: str) -> str:
                return f"{path}, row {n}, column {columns[key].strip()!r}"

            raw_amount = cell(i_amount)
            try:
                pence = parse_amount(raw_amount) if raw_amount else 0
            except ValueError as exc:
                raise ValueError(f"{where('amount')}: {exc}") from None
            if pence == 0:
                skipped += 1
                continue
            raw_date = cell(i_date)
            try:
                when = _parse_date(raw_date, date_format)
            except ValueError:
                raise ValueError(f"{where('date')}: bad date {raw_date!r} (expected {date_format})") from None
            out.append(
                {
                    "id": cell(i_id),
                    "date": when,
                    "party": cell(i_party),
                    "amount_pence": pence,
                    "ref": cell(i_ref),
                }
            )
    if skipped:
        print(f"import: skipped {skipped} rows with empty or zero amounts in {path}")
    return out
