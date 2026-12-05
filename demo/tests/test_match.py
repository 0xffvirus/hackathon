from datetime import date

from conftest import CONFIG, read_csv

from recon import match
from recon.data import BankLine, BookEntry, write_bank, write_books
from recon.match import exact_matches


def book(bid, day, name, amount):
    return BookEntry(bid, date(2026, 1, day), name, amount, "")


def line(lid, day, desc, amount):
    return BankLine(lid, date(2026, 1, day), desc, amount)


def test_exact_needs_amount_name_and_date_window():
    books = [book("K1", 10, "Acme Ltd", 1000), book("K2", 10, "Beta Ltd", 2000), book("K3", 10, "Gamma", 3000)]
    bank = [
        line("B1", 10, "ACME LIMITED", 1000),  # name differs only by legal suffix and case
        line("B2", 10, "BETA LTD", 2001),  # amount off by 1p
        line("B3", 10, "GAMA", 3000),  # name differs
    ]
    assert exact_matches(bank, books, 5) == {"B1": "K1"}


def test_date_window_is_inclusive():
    books = [book("K1", 10, "Acme", 1000), book("K2", 10, "Beta", 2000)]
    bank = [line("B1", 15, "ACME", 1000), line("B2", 4, "BETA", 2000)]
    assert exact_matches(bank, books, 5) == {"B1": "K1"}
    assert exact_matches(bank, books, 6) == {"B1": "K1", "B2": "K2"}


def test_greedy_smallest_gap_one_to_one():
    books = [book("K1", 7, "Acme", 1000), book("K2", 9, "Acme", 1000)]
    bank = [line("B1", 10, "ACME", 1000), line("B2", 6, "ACME", 1000)]
    # B1-K2 (gap 1) and B2-K1 (gap 1) beat B1-K1 (3) and B2-K2 (3)
    assert exact_matches(bank, books, 5) == {"B1": "K2", "B2": "K1"}


def test_tie_break_by_line_id_then_book_id():
    books = [book("K2", 10, "Acme", 1000), book("K1", 10, "Acme", 1000)]
    bank = [line("B2", 10, "ACME", 1000), line("B1", 10, "ACME", 1000), line("B3", 10, "ACME", 1000)]
    assert exact_matches(bank, books, 5) == {"B1": "K1", "B2": "K2"}


def test_duplicate_bank_line_leaves_the_later_one_open():
    books = [book("K1", 10, "Acme", 1000)]
    bank = [line("B7", 10, "ACME", 1000), line("B3", 10, "ACME", 1000)]
    assert exact_matches(bank, books, 5) == {"B3": "K1"}


def test_run_writes_results(tmp_path, capsys):
    write_books(tmp_path / "books.csv", [book("K1", 10, "Acme Ltd", 1000), book("K2", 11, "Beta", 500)])
    write_bank(tmp_path / "bank.csv", [line("B1", 12, "ACME LTD", 1000), line("B2", 11, "NOBODY", 700)])
    assert match.run(tmp_path, config_path=CONFIG) == 0
    rows = read_csv(tmp_path / "results.csv")
    assert rows == [
        {"line_id": "B1", "status": "cleared", "book_ids": "K1", "diff_pence": "0", "rule_id": "",
         "reason": "exact: amount, name, date within 5 days", "source": "match"},
        {"line_id": "B2", "status": "open", "book_ids": "", "diff_pence": "0", "rule_id": "",
         "reason": "no exact match", "source": "match"},
    ]
    assert "1 cleared, 1 open" in capsys.readouterr().out


def test_run_days_override(tmp_path):
    write_books(tmp_path / "books.csv", [book("K1", 1, "Acme", 1000)])
    write_bank(tmp_path / "bank.csv", [line("B1", 9, "ACME", 1000)])
    match.run(tmp_path, days=8)
    assert read_csv(tmp_path / "results.csv")[0]["reason"] == "exact: amount, name, date within 8 days"


def test_run_reads_the_project_config_whatever_the_current_directory(tmp_path, monkeypatch):
    (tmp_path / "config.json").write_text('{"match_days": 0}')
    monkeypatch.chdir(tmp_path)
    write_books(tmp_path / "books.csv", [book("K1", 1, "Acme", 1000)])
    write_bank(tmp_path / "bank.csv", [line("B1", 4, "ACME", 1000)])
    match.run(tmp_path)  # default "config.json" means demo/config.json (match_days 5)
    assert read_csv(tmp_path / "results.csv")[0]["status"] == "cleared"
