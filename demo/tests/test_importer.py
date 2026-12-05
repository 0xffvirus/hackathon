import json

from recon import importer
from recon.data import load_bank, load_books


def write(path, text):
    path.write_text(text, encoding="utf-8")
    return path


def config(tmp_path, bank_sign=None):
    write(tmp_path / "books.csv", "Ref,Date,Supplier,Amount\nINV1,02/01/2026,Acme Ltd,\"£1,200.00\"\nINV2,03/01/2026,Orion Ltd,500.00\n")
    write(tmp_path / "bank.csv", "Date,Details,Amount\n02/01/2026,ACME LTD,-1200.00\n04/01/2026,ORION,-500.00\n05/01/2026,ACME REFUND,1200.00\n")
    cols = {"date": "Date", "amount": "Amount", "ref": ""}
    bank = {"path": "bank.csv", "encoding": "utf-8", "date_format": "%d/%m/%Y", "columns": {**cols, "id": "", "party": "Details"}}
    if bank_sign:
        bank["sign"] = bank_sign
    c = {
        "books": {"path": "books.csv", "encoding": "utf-8", "date_format": "%d/%m/%Y", "columns": {**cols, "id": "Ref", "party": "Supplier"}},
        "bank": bank,
    }
    return write(tmp_path / "config.json", json.dumps(c))


def test_auto_sign_makes_payments_positive_and_keeps_refunds_negative(tmp_path):
    run_dir = tmp_path / "run"
    assert importer.run(run_dir, config_path=config(tmp_path)) == 0
    bank = load_bank(run_dir / "bank.csv")
    assert [b.amount_pence for b in bank] == [120_000, 50_000, -120_000]
    assert [b.line_id for b in bank] == ["B001", "B002", "B003"]
    books = load_books(run_dir / "books.csv")
    assert [b.book_id for b in books] == ["INV1", "INV2"] and books[0].amount_pence == 120_000


def test_abs_sign_is_still_available(tmp_path):
    run_dir = tmp_path / "run"
    importer.run(run_dir, config_path=config(tmp_path, bank_sign="abs"))
    assert [b.amount_pence for b in load_bank(run_dir / "bank.csv")] == [120_000, 50_000, 120_000]


def test_missing_file_is_a_message_not_a_crash(tmp_path, capsys):
    c = config(tmp_path)
    (tmp_path / "bank.csv").unlink()
    assert importer.run(tmp_path / "run", config_path=c) == 1
    assert "not found" in capsys.readouterr().out
