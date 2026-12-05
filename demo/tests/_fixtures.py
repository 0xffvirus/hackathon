"""A tiny hand-made run directory with one line of each kind."""

from __future__ import annotations

from datetime import date
from pathlib import Path

from recon.data import BankLine, BookEntry, write_bank, write_books
from recon.store import Result, Rule, save_rules, write_results

BOOKS = [
    BookEntry("K001", date(2026, 1, 5), "Acme Software Ltd", 1_250_000, "Licences"),
    BookEntry("K002", date(2026, 1, 7), "Capita Business Services Ltd", 4_000_000, "Outsourcing"),
    BookEntry("K003", date(2026, 1, 9), "Bluefin Analytics Limited", 3_000_000, "Data"),
    BookEntry("K004", date(2026, 1, 9), "Harbour Print Ltd", 450_000, "Print run"),
    BookEntry("K005", date(2026, 1, 9), "Harbour Print Ltd", 550_000, "Print run 2"),
    BookEntry("K006", date(2026, 1, 12), "Orion Facilities Ltd", 2_000_000, "Cleaning"),
    BookEntry("K007", date(2026, 1, 14), "Delta Travel Ltd", 710_000, "Travel"),
]

BANK = [
    BankLine("B001", date(2026, 1, 6), "ACME SOFTWARE", 1_250_000),        # clean, cleared by match
    BankLine("B002", date(2026, 1, 8), "CBS LTD", 4_000_000),              # wrong_name -> K002
    BankLine("B003", date(2026, 1, 24), "BLUEFIN ANALYTICS", 3_000_000),   # date_shift -> K003
    BankLine("B004", date(2026, 1, 10), "HARBOUR PRINT", 1_000_000),       # bundled -> K004+K005
    BankLine("B005", date(2026, 1, 13), "ORION FACILITIES", 2_001_500),    # fee £15 -> K006
    BankLine("B006", date(2026, 1, 15), "NORTHGATE CONSULTING", 425_000),  # unprovable
    BankLine("B007", date(2026, 1, 6), "ACME SOFTWARE", 1_250_000),        # duplicate of B001
]


def make_run(tmp: Path, rules: list[Rule] | None = None) -> Path:
    write_books(tmp / "books.csv", BOOKS)
    write_bank(tmp / "bank.csv", BANK)
    results = [Result("B001", "cleared", ["K001"], 0, "", "exact", "match")]
    results += [Result(b.line_id, "open", [], 0, "", "", "match") for b in BANK[1:]]
    write_results(tmp / "results.csv", results)
    if rules:
        save_rules(tmp / "rules.json", rules)
    return tmp


FEE_RULE = Rule("R01", "fee", "orion facilities", 1_500, "SWIFT fee", "test")
