"""Exact matching: equal amount, equal normalized name, dates within N days. Nothing fuzzy."""

from __future__ import annotations

from pathlib import Path

from recon.data import BankLine, BookEntry, load_bank, load_books, load_config, normalize_name
from recon.store import Result, write_results

DEFAULT_DAYS = 5


def exact_matches(bank: list[BankLine], books: list[BookEntry], days: int) -> dict[str, str]:
    """One-to-one exact matches as {line_id: book_id}.

    A pair qualifies on equal amount_pence, equal normalized names and a date gap of at most
    `days` (inclusive). Pairs are taken greedily by smallest gap, ties broken by line id then
    book id, so the result is deterministic.
    """
    pairs: list[tuple[int, str, str]] = []
    book_names = {b.book_id: normalize_name(b.supplier) for b in books}
    for line in bank:
        name = normalize_name(line.description)
        for book in books:
            if book.amount_pence != line.amount_pence or book_names[book.book_id] != name:
                continue
            gap = abs((line.date - book.date).days)
            if gap <= days:
                pairs.append((gap, line.line_id, book.book_id))
    used_lines: set[str] = set()
    used_books: set[str] = set()
    matches: dict[str, str] = {}
    for _gap, line_id, book_id in sorted(pairs):
        if line_id in used_lines or book_id in used_books:
            continue
        used_lines.add(line_id)
        used_books.add(book_id)
        matches[line_id] = book_id
    return matches


def run(run_dir: Path, days: int | None = None, config_path: str | Path = "config.json") -> int:
    run_dir = Path(run_dir)
    if days is None:
        days = int(load_config(config_path).get("match_days", DEFAULT_DAYS))
    bank = load_bank(run_dir / "bank.csv")
    books = load_books(run_dir / "books.csv")
    matches = exact_matches(bank, books, days)

    results = []
    for line in bank:
        if line.line_id in matches:
            results.append(
                Result(
                    line_id=line.line_id,
                    status="cleared",
                    book_ids=[matches[line.line_id]],
                    diff_pence=0,
                    reason=f"exact: amount, name, date within {days} days",
                    source="match",
                )
            )
        else:
            results.append(Result(line_id=line.line_id, status="open", reason="no exact match", source="match"))
    write_results(run_dir / "results.csv", results)

    cleared = len(matches)
    print(
        f"match: {cleared} cleared, {len(bank) - cleared} open "
        f"({len(bank)} bank lines, {len(books)} book entries, {len(books) - cleared} books unmatched)"
    )
    return 0
