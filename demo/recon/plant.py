"""Build a practice set from a public spending file: books, a bank statement with one of each
planted error, and the answer key (written first, read only by `recon score`)."""

from __future__ import annotations

import csv
import random
from dataclasses import dataclass, field
from datetime import date, timedelta
from pathlib import Path

from recon.data import (
    BankLine,
    BookEntry,
    import_source,
    load_config,
    name_similarity,
    normalize_name,
    resolve_path,
    write_bank,
    write_books,
)
from recon.match import DEFAULT_DAYS, exact_matches

ERROR_TYPES = ("duplicate", "fee", "wrong_name", "date_shift", "bundled", "unprovable", "missing")
MIN_ROWS = 7  # bundled pair + fee + wrong_name + date_shift + missing + duplicated clean line
UNDER = 100_000_000  # £1,000,000 in pence: amounts below this read naturally
FEES = list(range(500, 2501, 50))  # £5 to £25 in whole or half pounds
KEY_FIELDS = ["id", "side", "expected", "expected_book_ids"]

UNPROVABLE_NAMES = [
    "NORTHGATE CONSULTING",
    "BRIGHTWATER ADVISORY",
    "KESTREL DATA SERVICES",
    "ASHCOMBE DIGITAL",
    "REDFERN ANALYTICS",
    "MILLBROOK SYSTEMS",
    "THORNBURY ASSOCIATES",
    "HALCYON PROJECT SERVICES",
]

# Bank-statement style abbreviations for the wrong_name variant.
ABBREV = {
    "academy": "ACAD", "agency": "AGCY", "association": "ASSOC", "college": "COLL",
    "community": "CMNTY", "consultancy": "CONSLT", "consulting": "CONSLT", "council": "CNCL",
    "defence": "DEF", "department": "DEPT", "development": "DEV", "digital": "DGTL",
    "engineering": "ENG", "environment": "ENV", "facilities": "FACS", "government": "GOVT",
    "group": "GRP", "insight": "INSGT", "international": "INTL", "management": "MGMT",
    "medical": "MED", "ministry": "MIN", "national": "NATL", "office": "OFC", "partners": "PTNRS",
    "planning": "PLNG", "professionals": "PROFS", "property": "PPTY", "research": "RSRCH",
    "science": "SCI", "services": "SVCS", "society": "SOC", "solutions": "SOLNS",
    "strategy": "STRAT", "systems": "SYS", "technologies": "TECH", "technology": "TECH",
    "university": "UNIV",
}
LEGAL = {"ltd", "limited", "plc", "llp", "inc"}


@dataclass
class _Line:
    date: date
    description: str
    amount_pence: int
    expected: str
    book_ids: list[str] = field(default_factory=list)


STATEMENT_WIDTH = 18  # payee field width many bank statements truncate to


def _variant(supplier: str, taken: set[str], last_resort: bool = False) -> str | None:
    """A recognisable but non-identical bank rendering of a supplier name, or None.

    In order: drop the legal suffix and abbreviate one word ("ALEXANDER MANN SOLNS");
    truncate a long name to the statement width ("DENTONS UK AND MID"); squash a two-word
    name ("MADETECH"). With last_resort, a one-word name is squashed with its suffix
    ("EXPERIANLTD").
    """
    upper = supplier.upper().split()
    words = [w for w in upper if w.lower().strip(".,()") not in LEGAL]
    suffix = [w.strip(".,()") for w in upper if w.lower().strip(".,()") in LEGAL]
    ident = [w for w in words if w.strip("()") not in ("UK", "THE")]
    candidates: list[str] = []
    for i, w in enumerate(words):
        if w.lower() in ABBREV:
            candidates.append(" ".join(words[:i] + [ABBREV[w.lower()]] + words[i + 1 :]))
            break
    core = " ".join(words)
    if len(core) > STATEMENT_WIDTH:
        candidates.append(core[:STATEMENT_WIDTH])
    if len(ident) == 2:
        candidates.append(ident[0] + ident[1])
    if last_resort and len(ident) == 1 and suffix:
        candidates.append(ident[0] + suffix[0])
    original = normalize_name(supplier)
    for v in candidates:
        v = v.rstrip(" ,.-/&(")
        nv = normalize_name(v)
        if nv and nv != original and nv not in taken and name_similarity(v, supplier) >= 0.6:
            return v
    return None


def _sample(raw: list[dict], rows: int, rng: random.Random) -> tuple[list[dict], list[dict]]:
    """(other rows, bundled pair). Distinct ids and amounts; amounts under £1m preferred;
    the bundled pair shares a supplier when the source allows it."""
    usable = [r for r in raw if r["amount_pence"] > 0 and r["id"] and normalize_name(r["party"])]
    small = [r for r in usable if r["amount_pence"] < UNDER]
    big = [r for r in usable if r["amount_pence"] >= UNDER]
    rng.shuffle(small)
    rng.shuffle(big)
    ordered = small + big

    pair: list[dict] = []
    first_by_name: dict[str, dict] = {}
    for r in ordered:
        prev = first_by_name.setdefault(normalize_name(r["party"]), r)
        if prev is not r and prev["id"] != r["id"] and prev["amount_pence"] != r["amount_pence"]:
            pair = [prev, r]
            break

    chosen = list(pair)
    for r in ordered:
        if len(chosen) >= rows:
            break
        if any(r["id"] == c["id"] or r["amount_pence"] == c["amount_pence"] for c in chosen):
            continue
        chosen.append(r)
    if len(chosen) < rows:
        raise ValueError(f"source has only {len(chosen)} usable rows with distinct ids and amounts")
    if not pair:
        pair = chosen[:2]
    others = [r for r in chosen if r is not pair[0] and r is not pair[1]]
    return others, pair


def _write_key(path: Path, bank: list[tuple[str, _Line]], books: list[BookEntry], missing: str) -> None:
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(KEY_FIELDS)
        for line_id, line in bank:
            w.writerow([line_id, "bank", line.expected, ";".join(line.book_ids)])
        for b in books:
            w.writerow([b.book_id, "books", "missing" if b.book_id == missing else "clean", ""])


def run(
    run_dir: Path,
    source: str | Path,
    rows: int = 20,
    seed: int = 7,
    config_path: str | Path = "config.json",
) -> int:
    run_dir = Path(run_dir)
    if rows < MIN_ROWS:
        print(f"plant: --rows must be at least {MIN_ROWS} to hold one of each error")
        return 2
    config = load_config(config_path)
    spec = config.get("source")
    if not spec:
        print(f"plant: no 'source' mapping in {config_path}")
        return 2
    days = int(config.get("match_days", DEFAULT_DAYS))
    rng = random.Random(seed)

    raw = import_source(resolve_path(source), spec)
    try:
        others, pair = _sample(raw, rows, rng)
    except ValueError as exc:
        print(f"plant: {exc}")
        return 2

    # Books: the sampled rows as a ledger, in date order.
    picked = sorted(others + pair, key=lambda r: (r["date"], r["id"]))
    width = max(3, len(str(len(picked))))
    book_of: dict[str, BookEntry] = {}
    books: list[BookEntry] = []
    for i, r in enumerate(picked, start=1):
        b = BookEntry(f"K{i:0{width}d}", r["date"], r["party"], r["amount_pence"], r["ref"])
        books.append(b)
        book_of[r["id"]] = b
    taken_names = {normalize_name(b.supplier) for b in books}

    # Roles. wrong_name needs a supplier with a usable variant.
    wrong_row, variant = None, None
    for last_resort in (False, True):
        for r in others:
            variant = _variant(r["party"], taken_names, last_resort)
            if variant:
                wrong_row = r
                break
        if wrong_row:
            break
    if wrong_row is None:
        print("plant: no sampled supplier has a usable name variant; try another --seed")
        return 2
    rest = [r for r in others if r is not wrong_row]
    fee_row, shift_row, missing_row, dup_row = rest[:4]
    clean_rows = rest[4:]

    used_amounts = {b.amount_pence for b in books}
    lines: list[_Line] = []

    def bank_line(r: dict, expected: str, **change) -> _Line:
        b = book_of[r["id"]]
        line = _Line(b.date, b.supplier.upper(), b.amount_pence, expected, [b.book_id])
        for k, v in change.items():
            setattr(line, k, v)
        return line

    for r in clean_rows:
        lines.append(bank_line(r, "clean"))
    # duplicate: two identical lines; after shuffling, the later one is the duplicate
    lines.append(bank_line(dup_row, "dup_pair"))
    lines.append(bank_line(dup_row, "dup_pair"))

    fee_book = book_of[fee_row["id"]]
    fee = rng.choice(FEES)
    while fee_book.amount_pence + fee in used_amounts:
        fee = rng.choice(FEES)
    lines.append(bank_line(fee_row, "fee", amount_pence=fee_book.amount_pence + fee))

    lines.append(bank_line(wrong_row, "wrong_name", description=variant))

    shift = rng.randint(8, 20)
    lines.append(bank_line(shift_row, "date_shift", date=book_of[shift_row["id"]].date + timedelta(days=shift)))

    b1, b2 = book_of[pair[0]["id"]], book_of[pair[1]["id"]]
    lines.append(
        _Line(
            max(b1.date, b2.date),
            b1.supplier.upper(),
            b1.amount_pence + b2.amount_pence,
            "bundled",
            sorted([b1.book_id, b2.book_id]),
        )
    )

    names = [
        n
        for n in UNPROVABLE_NAMES
        if normalize_name(n) not in taken_names and all(name_similarity(n, b.supplier) < 0.5 for b in books)
    ] or UNPROVABLE_NAMES[:1]
    all_amounts = used_amounts | {l.amount_pence for l in lines}
    amount = rng.randint(12_000, 98_000) * 100 + rng.choice([0, 0, rng.randint(1, 99)])
    while amount in all_amounts:
        amount += 100
    lo, hi = min(b.date for b in books), max(b.date for b in books)
    when = lo + timedelta(days=rng.randint(0, (hi - lo).days))
    lines.append(_Line(when, rng.choice(names), amount, "unprovable", []))

    # Shuffle, renumber so ids leak nothing, then label the duplicate pair by position.
    rng.shuffle(lines)
    width = max(3, len(str(len(lines))))
    numbered: list[tuple[str, _Line]] = []
    seen_pair = False
    for i, line in enumerate(lines, start=1):
        if line.expected == "dup_pair":
            if seen_pair:
                line.expected, line.book_ids = "duplicate", []
            else:
                line.expected = "clean"
            seen_pair = True
        numbered.append((f"B{i:0{width}d}", line))
    bank = [BankLine(lid, l.date, l.description, l.amount_pence) for lid, l in numbered]

    # Self-check before writing: exact matching must clear exactly the clean lines.
    expected_clean = {lid: l.book_ids[0] for lid, l in numbered if l.expected == "clean"}
    if exact_matches(bank, books, days) != expected_clean:
        print("plant: internal check failed (an error line matches exactly); try another --seed")
        return 1

    run_dir.mkdir(parents=True, exist_ok=True)
    _write_key(run_dir / "answer_key.csv", numbered, books, book_of[missing_row["id"]].book_id)
    write_books(run_dir / "books.csv", books)
    write_bank(run_dir / "bank.csv", bank)
    print(
        f"plant: {len(books)} book entries and {len(bank)} bank lines from {Path(source).name} "
        f"(seed {seed}) -> {run_dir}"
    )
    return 0
