"""On the day: turn the organisers' files into books.csv and bank.csv.

Edit the "books" and "bank" sections of config.json (path, encoding, date
format, column names), then run `recon import`.
"""

from __future__ import annotations

import json
from pathlib import Path

from recon.data import BankLine, BookEntry, import_source, write_bank, write_books


SIGNS = ("auto", "abs", "as_is", "negate")


def _sign(spec: dict, rows: list[dict]) -> str:
    """How to read a file's amounts. 'auto' (default): the file's usual direction counts as
    positive, so payments come out positive and refunds or credits stay negative."""
    sign = spec.get("sign") or ("as_is" if spec.get("keep_sign") else "auto")
    if sign not in SIGNS:
        raise ValueError(f"sign must be one of {', '.join(SIGNS)}, not {sign!r}")
    if sign == "auto":
        negatives = sum(1 for r in rows if r["amount_pence"] < 0)
        sign = "negate" if negatives > len(rows) / 2 else "as_is"
    return sign


def _apply(sign: str, pence: int) -> int:
    return abs(pence) if sign == "abs" else (-pence if sign == "negate" else pence)


def _rows(spec: dict, base: Path) -> list[dict]:
    path = Path(spec["path"])
    if not path.is_absolute():
        path = base / path
    if not path.exists():
        raise FileNotFoundError(f"{path} not found; set its path in config.json")
    return import_source(path, spec)


def run(run_dir: Path, config_path: Path = Path("config.json")) -> int:
    config = json.loads(config_path.read_text())
    base = config_path.parent
    run_dir.mkdir(parents=True, exist_ok=True)
    try:
        book_rows = _rows(config["books"], base)
        bank_rows = _rows(config["bank"], base)
    except (FileNotFoundError, KeyError, ValueError) as e:
        print(f"import: {e}")
        return 1

    books_sign, bank_sign = _sign(config["books"], book_rows), _sign(config["bank"], bank_rows)
    books = [
        BookEntry(book_id=str(r["id"] or f"K{i:03d}"), date=r["date"], supplier=r["party"],
                  amount_pence=_apply(books_sign, r["amount_pence"]), ref=r.get("ref", ""))
        for i, r in enumerate(book_rows, 1)
    ]
    bank = [
        BankLine(line_id=str(r["id"] or f"B{i:03d}"), date=r["date"], description=r["party"] or r.get("ref", ""),
                 amount_pence=_apply(bank_sign, r["amount_pence"]))
        for i, r in enumerate(bank_rows, 1)
    ]
    reversed_ = sum(1 for x in bank if x.amount_pence < 0) + sum(1 for x in books if x.amount_pence < 0)
    if reversed_:
        print(f"import: {reversed_} row(s) go the other way (refunds or credits); they stay negative, so they can only "
              "match a negative entry and otherwise become questions")
    for name, ids in (("books", [b.book_id for b in books]), ("bank", [b.line_id for b in bank])):
        if len(set(ids)) != len(ids):
            print(f"import: {name} ids are not unique; map a unique column as \"id\" or leave it empty to number rows")
            return 1
    write_books(run_dir / "books.csv", books)
    write_bank(run_dir / "bank.csv", bank)
    print(f"import: {len(books)} book entries, {len(bank)} bank lines → {run_dir}")
    return 0
