from datetime import date

import pytest
from conftest import CONFIG, SOURCE

from recon.data import (
    BankLine,
    BookEntry,
    import_source,
    load_bank,
    load_books,
    load_config,
    name_similarity,
    normalize_name,
    write_bank,
    write_books,
)


@pytest.mark.parametrize(
    "raw, norm",
    [
        ("Accenture (Uk) Ltd", "accenture"),
        ("Smith & Sons Limited", "smith and sons"),
        ("The Royal Society", "royal society"),
        ("Zendesk, Inc", "zendesk"),
        ("  KPMG   LLP ", "kpmg"),
        ("Capgemini Uk Plc", "capgemini"),
        ("Widget Co.", "widget"),
        ("King's College London", "kings college london"),
        ("Ukri - Medical Research Council", "ukri medical research council"),
        ("Program Planning Professionals Limited T/A Migso-pcubed", "program planning professionals t a migso pcubed"),
    ],
)
def test_normalize_name(raw, norm):
    assert normalize_name(raw) == norm


def test_bank_style_upper_case_normalizes_equal():
    assert normalize_name("MADE TECH LTD") == normalize_name("Made Tech Ltd")
    assert normalize_name("SMITH AND SONS") == normalize_name("Smith & Sons Ltd")


def test_name_similarity():
    assert name_similarity("MADE TECH LTD", "Made Tech Ltd") == 1.0
    assert name_similarity("", "") == 1.0
    assert name_similarity("ALEXANDER MANN SOLNS", "Alexander Mann Solutions Ltd") > 0.8
    assert name_similarity("NORTHGATE CONSULTING", "Made Tech Ltd") < 0.5
    s = name_similarity("Fujitsu Services", "Experian")
    assert 0.0 <= s < 1.0


def test_books_and_bank_round_trip(tmp_path):
    books = [
        BookEntry("K001", date(2026, 1, 5), "Acme, \"Quoted\" Ltd", 123456, "ref, with comma"),
        BookEntry("K002", date(2026, 1, 6), "Beta", -500, ""),
    ]
    bank = [BankLine("B001", date(2026, 1, 7), "ACME", 123456)]
    write_books(tmp_path / "books.csv", books)
    write_bank(tmp_path / "bank.csv", bank)
    assert load_books(tmp_path / "books.csv") == books
    assert load_bank(tmp_path / "bank.csv") == bank
    lines = (tmp_path / "books.csv").read_text(encoding="utf-8").splitlines()
    assert lines[0] == "book_id,date,supplier,amount_pence,ref"
    assert lines[1].startswith("K001,2026-01-05,")
    assert (tmp_path / "bank.csv").read_text(encoding="utf-8").splitlines() == [
        "line_id,date,description,amount_pence",
        "B001,2026-01-07,ACME,123456",
    ]


def test_write_accepts_import_source_dicts(tmp_path):
    row = {"id": "X1", "date": date(2026, 1, 2), "party": "Acme", "amount_pence": 100, "ref": "r"}
    write_books(tmp_path / "books.csv", [row])
    write_bank(tmp_path / "bank.csv", [row])
    assert load_books(tmp_path / "books.csv") == [BookEntry("X1", date(2026, 1, 2), "Acme", 100, "r")]
    assert load_bank(tmp_path / "bank.csv") == [BankLine("X1", date(2026, 1, 2), "Acme", 100)]


SPEC = {
    "encoding": "latin-1",
    "date_format": "%d/%m/%Y",
    "columns": {"id": "Txn", "date": "Paid On", "party": "Supplier", "amount": "Amount", "ref": "Notes"},
}


def _raw_file(tmp_path):
    text = (
        "Department   ,Paid On , Supplier,Txn,Amount,Notes\r\n"
        'DSIT,02/01/2026,Acme Ltd,1001,"£1,234.56",First\r\n'
        "DSIT,03/01/2026,Empty Amount Ltd,1002,,Skipped\r\n"
        "DSIT,04/01/2026,Zero Ltd,1003,£0.00,Skipped\r\n"
        ",,,,,\r\n"
        'DSIT,05/01/2026,Refund Ltd,1004,"(£12.30)",Credit\r\n'
    )
    path = tmp_path / "raw.csv"
    path.write_bytes(text.encode("latin-1"))
    return path


def test_import_source_strips_headers_and_skips_empty_or_zero(tmp_path, capsys):
    rows = import_source(_raw_file(tmp_path), SPEC)
    assert "import: skipped 2 rows with empty or zero amounts in" in capsys.readouterr().out
    assert rows == [
        {"id": "1001", "date": date(2026, 1, 2), "party": "Acme Ltd", "amount_pence": 123456, "ref": "First"},
        {"id": "1004", "date": date(2026, 1, 5), "party": "Refund Ltd", "amount_pence": -1230, "ref": "Credit"},
    ]


def test_import_source_unmapped_id_and_ref_are_empty(tmp_path):
    spec = {**SPEC, "columns": {"date": "Paid On", "party": "Supplier", "amount": "Amount", "id": "", "ref": ""}}
    rows = import_source(_raw_file(tmp_path), spec)
    assert [(r["id"], r["ref"]) for r in rows] == [("", ""), ("", "")]


def test_import_source_names_the_missing_column(tmp_path):
    spec = {**SPEC, "columns": {**SPEC["columns"], "amount": "Value"}}
    with pytest.raises(ValueError, match="Value"):
        import_source(_raw_file(tmp_path), spec)


def _one_row(tmp_path, date_cell, amount_cell):
    path = tmp_path / "one.csv"
    path.write_text(f"Paid On,Supplier,Txn,Amount,Notes\n{date_cell},Acme,1,{amount_cell},x\n", encoding="latin-1")
    return path


@pytest.mark.parametrize("cell", ["02/01/2026 00:00", "02/01/2026 14:30:05", "02/01/2026T00:00:00"])
def test_import_source_accepts_a_trailing_time(tmp_path, cell):
    assert import_source(_one_row(tmp_path, cell, "5.00"), SPEC)[0]["date"] == date(2026, 1, 2)


def test_import_source_accepts_iso_timestamps_with_an_iso_format(tmp_path):
    spec = {**SPEC, "date_format": "%Y-%m-%d"}
    for cell in ("2026-01-02", "2026-01-02T00:00:00", "2026-01-02T00:00:00Z", "2026-01-02 09:15"):
        assert import_source(_one_row(tmp_path, cell, "5.00"), spec)[0]["date"] == date(2026, 1, 2)


def test_bad_date_names_file_row_and_column(tmp_path):
    path = _one_row(tmp_path, "2026-01-02", "5.00")
    with pytest.raises(ValueError) as err:
        import_source(path, SPEC)
    msg = str(err.value)
    assert str(path) in msg and "row 2" in msg and "'Paid On'" in msg and "'2026-01-02'" in msg


def test_bad_amount_names_file_row_and_column(tmp_path):
    path = _one_row(tmp_path, "02/01/2026", "$5.00")
    with pytest.raises(ValueError) as err:
        import_source(path, SPEC)
    msg = str(err.value)
    assert str(path) in msg and "row 2" in msg and "'Amount'" in msg and "$5.00" in msg


def test_relative_config_path_is_taken_from_the_project_root(tmp_path, monkeypatch):
    (tmp_path / "config.json").write_text('{"match_days": 99}')
    monkeypatch.chdir(tmp_path)
    assert load_config("config.json") == load_config(CONFIG)
    assert load_config("config.json")["match_days"] == 5


def test_import_real_source_file():
    rows = import_source(SOURCE, load_config(CONFIG)["source"])
    assert len(rows) == 210
    first = rows[0]
    assert first["id"] == "751501"
    assert first["date"] == date(2026, 1, 2)
    assert first["party"] == "Ukri - Science And Technology Facilities Council"
    assert first["amount_pence"] == 14_500_000_000
    assert all(isinstance(r["amount_pence"], int) and r["amount_pence"] > 0 for r in rows)


def test_config_has_the_documented_sections():
    config = load_config(CONFIG)
    for section in ("source", "books", "bank"):
        assert set(config[section]["columns"]) == {"id", "date", "party", "amount", "ref"}
        assert {"path", "encoding", "date_format"} <= set(config[section])
    assert config["match_days"] == 5
