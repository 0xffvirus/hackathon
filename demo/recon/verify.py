"""Independent re-computation of every cleared or proposed line.

Deliberately standalone: it reads the files with the csv/json modules and its own integer
parsing, and imports nothing from the rest of the package, so a bug in money/data/store or
in the agent's tools cannot hide itself here.
"""

from __future__ import annotations

import csv
import json
from pathlib import Path

CLAIMED = ("cleared", "proposed")
STATUSES = ("open", "cleared", "proposed", "ask")


def _int(text: str) -> int:
    s = (text or "").strip()
    body = s[1:] if s[:1] in "+-" else s
    if not body or not all(c in "0123456789" for c in body):
        raise ValueError(f"not an integer: {text!r}")
    value = 0
    for c in body:
        value = value * 10 + (ord(c) - 48)
    return -value if s.startswith("-") else value


def _rows(path: Path) -> list[dict]:
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def check(run_dir: Path, final: bool = False) -> tuple[list[str], int]:
    """(failures, number of cleared/proposed lines checked).

    With final=True (end of a run) every bank line must also have a result, and none may be open.
    """
    run_dir = Path(run_dir)
    failures: list[str] = []
    for name in ("bank.csv", "books.csv", "results.csv"):
        if not (run_dir / name).exists():
            return [f"{name} not found in {run_dir}"], 0

    bank: dict[str, tuple[str, int]] = {}
    for r in _rows(run_dir / "bank.csv"):
        try:
            bank[r["line_id"]] = (r["description"], _int(r["amount_pence"]))
        except ValueError as exc:
            failures.append(f"bank {r.get('line_id')}: {exc}")
    books: dict[str, int] = {}
    for r in _rows(run_dir / "books.csv"):
        try:
            books[r["book_id"]] = _int(r["amount_pence"])
        except ValueError as exc:
            failures.append(f"book {r.get('book_id')}: {exc}")

    rules: dict[str, dict] = {}
    rules_path = run_dir / "rules.json"
    if rules_path.exists():
        try:
            for d in json.loads(rules_path.read_text(encoding="utf-8") or "[]"):
                rules[str(d["rule_id"])] = d
        except (ValueError, KeyError, TypeError) as exc:
            failures.append(f"rules.json unreadable: {exc}")

    seen_lines: set[str] = set()
    book_user: dict[str, str] = {}
    checked = 0
    for r in _rows(run_dir / "results.csv"):
        line_id, status = r.get("line_id", ""), r.get("status", "")
        if line_id not in bank:
            failures.append(f"{line_id}: result for unknown bank line")
            continue
        if line_id in seen_lines:
            failures.append(f"{line_id}: more than one result row")
        seen_lines.add(line_id)
        if status not in STATUSES:
            failures.append(f"{line_id}: unknown status {status!r}")
        if final and status == "open":
            failures.append(f"{line_id}: still open at the end of the run")
        book_ids = [b for b in (r.get("book_ids") or "").split(";") if b]
        unknown = [b for b in book_ids if b not in books]
        if unknown:
            failures.append(f"{line_id}: unknown book id(s) {', '.join(unknown)}")
            continue
        if status not in CLAIMED:
            continue

        checked += 1
        if not book_ids:
            failures.append(f"{line_id}: {status} with no book entries")
            continue
        for b in book_ids:
            if b in book_user and book_user[b] != line_id:
                failures.append(f"{line_id}: book {b} already used by {book_user[b]}")
            book_user.setdefault(b, line_id)
        if len(set(book_ids)) != len(book_ids):
            failures.append(f"{line_id}: same book listed twice")

        description, amount = bank[line_id]
        diff = amount - sum(books[b] for b in book_ids)
        try:
            recorded = _int(r.get("diff_pence") or "0")
        except ValueError as exc:
            failures.append(f"{line_id}: diff_pence {exc}")
            recorded = diff
        if recorded != diff:
            failures.append(f"{line_id}: recorded diff {recorded} but bank - books = {diff}")
        if diff == 0:
            continue
        rule_id = (r.get("rule_id") or "").strip()
        if not rule_id:
            failures.append(f"{line_id}: {status} with difference {diff} and no rule")
            continue
        rule = rules.get(rule_id)
        if rule is None:
            failures.append(f"{line_id}: rule {rule_id} not in rules.json")
            continue
        text = str(rule.get("match_text", "")).strip().lower()
        try:
            rule_amount = _int(str(rule.get("amount_pence", "")))
        except ValueError:
            rule_amount = None
        if rule.get("kind") != "fee" or not text or text not in description.lower() or rule_amount != diff:
            failures.append(f"{line_id}: difference {diff} not explained by rule {rule_id}")
    if final:
        failures += [f"{line_id}: no result row" for line_id in bank if line_id not in seen_lines]
    return failures, checked


def run(run_dir: Path, final: bool = False) -> int:
    failures, checked = check(Path(run_dir), final=final)
    for f in failures:
        print(f"verify FAIL {f}")
    if failures:
        print(f"verify: {len(failures)} failure(s)")
        return 1
    tail = "; every line has a final status" if final else ""
    print(f"verify: OK, {checked} cleared/proposed line(s) recomputed independently{tail}")
    return 0
