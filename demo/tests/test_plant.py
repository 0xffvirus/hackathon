import re
from collections import Counter
from datetime import date

import pytest
from conftest import CONFIG, SOURCE, read_csv

from recon import plant
from recon.data import name_similarity, normalize_name
from recon.plant import ERROR_TYPES

def load(d):
    key = read_csv(d / "answer_key.csv")
    bank = {r["line_id"]: r for r in read_csv(d / "bank.csv")}
    books = {r["book_id"]: r for r in read_csv(d / "books.csv")}
    results = {r["line_id"]: r for r in read_csv(d / "results.csv")}
    return key, bank, books, results


@pytest.mark.parametrize("seed", [7, 2026])
def test_each_error_once_and_clean_lines_match_exactly(planted, seed):
    d = planted(seed=seed)
    key, bank, books, results = load(d)

    bank_key = [k for k in key if k["side"] == "bank"]
    book_key = [k for k in key if k["side"] == "books"]
    assert [k["id"] for k in bank_key] == list(bank)  # one row per bank line, in order
    assert [k["id"] for k in book_key] == list(books)  # one row per book entry, in order

    kinds = Counter(k["expected"] for k in bank_key) + Counter(
        k["expected"] for k in book_key if k["expected"] != "clean"
    )
    for error in ERROR_TYPES:
        assert kinds[error] == 1, error
    assert set(kinds) == set(ERROR_TYPES) | {"clean"}
    assert len(books) == 20

    for k in bank_key:
        r = results[k["id"]]
        if k["expected"] == "clean":
            assert r["status"] == "cleared" and r["source"] == "match"
            assert r["book_ids"] == k["expected_book_ids"]
        else:
            assert r["status"] == "open", k
    missing = next(k["id"] for k in book_key if k["expected"] == "missing")
    assert all(missing not in r["book_ids"].split(";") for r in results.values())


@pytest.mark.parametrize("seed", [7, 2026])
def test_planted_errors_are_realistic(planted, seed):
    d = planted(seed=seed, matched=False)
    key = read_csv(d / "answer_key.csv")
    bank = {r["line_id"]: r for r in read_csv(d / "bank.csv")}
    books = {r["book_id"]: r for r in read_csv(d / "books.csv")}
    by_type = {k["expected"]: k for k in key if k["expected"] != "clean"}

    def line(t):
        return bank[by_type[t]["id"]]

    def booked(t):
        return [books[b] for b in by_type[t]["expected_book_ids"].split(";")]

    fee = int(line("fee")["amount_pence"]) - int(booked("fee")[0]["amount_pence"])
    assert 500 <= fee <= 2500 and fee % 50 == 0

    wrong, supplier = line("wrong_name")["description"], booked("wrong_name")[0]["supplier"]
    assert normalize_name(wrong) != normalize_name(supplier)
    assert name_similarity(wrong, supplier) >= 0.6

    shift = date.fromisoformat(line("date_shift")["date"]) - date.fromisoformat(booked("date_shift")[0]["date"])
    assert 8 <= shift.days <= 20

    pair = booked("bundled")
    assert len(pair) == 2
    assert int(line("bundled")["amount_pence"]) == sum(int(b["amount_pence"]) for b in pair)

    unprovable = line("unprovable")
    assert by_type["unprovable"]["expected_book_ids"] == ""
    assert normalize_name(unprovable["description"]) not in {normalize_name(b["supplier"]) for b in books.values()}
    assert int(unprovable["amount_pence"]) not in {int(b["amount_pence"]) for b in books.values()}

    dup = line("duplicate")
    twins = [l for l in bank.values() if l is not dup and (l["date"], l["description"], l["amount_pence"]) ==
             (dup["date"], dup["description"], dup["amount_pence"])]
    assert len(twins) == 1 and twins[0]["line_id"] < dup["line_id"]

    missing = next(k["id"] for k in key if k["expected"] == "missing")
    assert missing in books


def test_ids_are_renumbered_and_sources_distinct(planted):
    d = planted(matched=False)
    bank = read_csv(d / "bank.csv")
    books = read_csv(d / "books.csv")
    assert [b["line_id"] for b in bank] == [f"B{i:03d}" for i in range(1, len(bank) + 1)]
    assert [b["book_id"] for b in books] == [f"K{i:03d}" for i in range(1, len(books) + 1)]
    assert [b["date"] for b in books] == sorted(b["date"] for b in books)
    assert len({b["amount_pence"] for b in books}) == len(books)
    assert all(int(b["amount_pence"]) < 100_000_000 for b in books)  # under £1m: plenty in the source
    assert all(re.fullmatch(r"\d{4}-\d{2}-\d{2}", r["date"]) for r in bank + books)


def test_deterministic_for_a_seed(tmp_path):
    outputs = []
    for name, seed in (("a", 7), ("b", 7), ("c", 8)):
        d = tmp_path / name
        assert plant.run(d, source=SOURCE, seed=seed, config_path=CONFIG) == 0
        outputs.append([(d / f).read_bytes() for f in ("books.csv", "bank.csv", "answer_key.csv")])
    assert outputs[0] == outputs[1]
    assert outputs[0] != outputs[2]


def test_summary_reveals_nothing(tmp_path, capsys):
    plant.run(tmp_path, source=SOURCE, config_path=CONFIG)
    out = capsys.readouterr().out
    assert out.count("\n") == 1
    for word in ERROR_TYPES + ("clean", "B0", "K0", "fee", "shift"):
        assert word not in out


def test_too_few_rows_is_refused(tmp_path, capsys):
    assert plant.run(tmp_path, source=SOURCE, rows=6, config_path=CONFIG) == 2
    assert not (tmp_path / "answer_key.csv").exists()


def test_minimum_rows_still_plants_everything(planted):
    d = planted(rows=7)
    key = read_csv(d / "answer_key.csv")
    assert Counter(k["expected"] for k in key if k["expected"] != "clean") == Counter(ERROR_TYPES)
