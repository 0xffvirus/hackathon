from datetime import date
from pathlib import Path

import pytest

from recon import verify
from recon.data import BankLine, BookEntry, write_bank, write_books
from recon.store import Result, Rule, save_rules, write_results

BOOKS = [
    BookEntry("K1", date(2026, 1, 5), "Acme Ltd", 100_000, ""),
    BookEntry("K2", date(2026, 1, 6), "Harbour Print", 40_000, ""),
    BookEntry("K3", date(2026, 1, 6), "Harbour Print", 60_000, ""),
    BookEntry("K4", date(2026, 1, 8), "Orion Facilities", 200_000, ""),
]
BANK = [
    BankLine("B1", date(2026, 1, 5), "ACME LTD", 100_000),
    BankLine("B2", date(2026, 1, 7), "HARBOUR PRINT", 100_000),
    BankLine("B3", date(2026, 1, 9), "ORION FACILITIES", 201_500),
    BankLine("B4", date(2026, 1, 9), "NORTHGATE CONSULTING", 42_500),
]
GOOD = [
    Result("B1", "cleared", ["K1"], 0, "", "exact", "match"),
    Result("B2", "proposed", ["K2", "K3"], 0, "", "bundled", "agent"),
    Result("B3", "proposed", ["K4"], 1_500, "R01", "fee", "agent"),
    Result("B4", "ask", [], 0, "", "no book entry", "agent"),
]
FEE = Rule("R01", "fee", "Orion", 1_500, "SWIFT fee", "approve")


def make(tmp_path: Path, results=GOOD, rules=(FEE,)) -> Path:
    write_books(tmp_path / "books.csv", BOOKS)
    write_bank(tmp_path / "bank.csv", BANK)
    write_results(tmp_path / "results.csv", list(results))
    if rules:
        save_rules(tmp_path / "rules.json", list(rules))
    return tmp_path


def replace(index: int, result: Result) -> list[Result]:
    out = list(GOOD)
    out[index] = result
    return out


def test_good_run_passes(tmp_path, capsys):
    assert verify.run(make(tmp_path)) == 0
    assert "OK, 3 cleared/proposed" in capsys.readouterr().out


def test_planted_and_matched_run_passes(planted):
    assert verify.run(planted(seed=11)) == 0


@pytest.mark.parametrize(
    "results, rules, message",
    [
        (replace(0, Result("B1", "cleared", ["K2"], 60_000, "", "", "agent")), (FEE,), "no rule"),
        (replace(0, Result("B1", "cleared", ["K2"], 0, "", "", "agent")), (FEE,), "recorded diff"),
        (replace(2, Result("B3", "proposed", ["K4"], 1_500, "R01", "", "agent")), (), "not in rules.json"),
        (replace(2, Result("B3", "proposed", ["K4"], 1_500, "R01", "", "agent")),
         (Rule("R01", "fee", "harbour", 1_500, "", ""),), "not explained"),
        (replace(2, Result("B3", "proposed", ["K4"], 1_500, "R01", "", "agent")),
         (Rule("R01", "fee", "orion", 1_000, "", ""),), "not explained"),
        (replace(1, Result("B2", "proposed", ["K1", "K3"], -60_000, "", "", "agent")), (FEE,), "already used"),
        (replace(3, Result("B9", "ask", [], 0, "", "", "agent")), (FEE,), "unknown bank line"),
        (replace(3, Result("B4", "ask", ["K99"], 0, "", "", "agent")), (FEE,), "unknown book"),
        (GOOD + [Result("B1", "cleared", ["K1"], 0, "", "", "match")], (FEE,), "more than one result row"),
        # a rule whose amount equals the whole line must not clear a line with no books
        (replace(3, Result("B4", "cleared", [], 42_500, "R02", "", "agent")),
         (FEE, Rule("R02", "fee", "northgate", 42_500, "", "")), "with no book entries"),
        (replace(3, Result("B4", "proposed", [], 0, "", "", "agent")), (FEE,), "with no book entries"),
    ],
)
def test_failures_are_caught(tmp_path, capsys, results, rules, message):
    assert verify.run(make(tmp_path, results, rules)) == 1
    out = capsys.readouterr().out
    assert "verify FAIL" in out and message in out


def test_missing_results_fails(tmp_path):
    write_books(tmp_path / "books.csv", BOOKS)
    write_bank(tmp_path / "bank.csv", BANK)
    assert verify.run(tmp_path) == 1


def test_verify_is_independent_of_the_package():
    source = Path(verify.__file__).read_text(encoding="utf-8")
    assert "from recon" not in source and "import recon" not in source


def test_open_lines_pass_normally_but_fail_when_final(tmp_path, capsys):
    d = make(tmp_path, replace(3, Result("B4", "open", [], 0, "", "", "match")))
    assert verify.run(d) == 0
    assert verify.run(d, final=True) == 1
    assert "B4: still open at the end of the run" in capsys.readouterr().out


def test_missing_result_row_fails_when_final(tmp_path, capsys):
    d = make(tmp_path, GOOD[:3])
    assert verify.run(d) == 0
    assert verify.run(d, final=True) == 1
    assert "B4: no result row" in capsys.readouterr().out


def test_complete_run_passes_final(tmp_path):
    assert verify.run(make(tmp_path), final=True) == 0


def test_match_output_is_not_final(planted):
    d = planted()
    assert verify.run(d) == 0
    assert verify.run(d, final=True) == 1
