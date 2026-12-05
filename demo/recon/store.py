"""results.csv and rules.json, and the one rule that may explain a non-zero difference."""

from __future__ import annotations

import csv
import json
from dataclasses import asdict, dataclass, field
from pathlib import Path

from recon.data import BankLine

RESULT_FIELDS = ["line_id", "status", "book_ids", "diff_pence", "rule_id", "reason", "source"]
STATUSES = ("open", "cleared", "proposed", "ask")


@dataclass
class Result:
    line_id: str
    status: str
    book_ids: list[str] = field(default_factory=list)
    diff_pence: int = 0
    rule_id: str = ""
    reason: str = ""
    source: str = ""


@dataclass
class Rule:
    rule_id: str
    kind: str
    match_text: str
    amount_pence: int
    note: str = ""
    source: str = ""


def read_results(path: str | Path) -> list[Result]:
    with open(path, newline="", encoding="utf-8") as f:
        return [
            Result(
                line_id=r["line_id"],
                status=r["status"],
                book_ids=[b for b in (r.get("book_ids") or "").split(";") if b],
                diff_pence=int(r.get("diff_pence") or 0),
                rule_id=r.get("rule_id") or "",
                reason=r.get("reason") or "",
                source=r.get("source") or "",
            )
            for r in csv.DictReader(f)
        ]


def write_results(path: str | Path, results: list[Result]) -> None:
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(RESULT_FIELDS)
        for r in results:
            w.writerow(
                [r.line_id, r.status, ";".join(r.book_ids), r.diff_pence, r.rule_id, r.reason, r.source]
            )


def load_rules(path: str | Path) -> list[Rule]:
    """rules.json as a list of Rule; a missing file means no rules."""
    p = Path(path)
    if not p.exists():
        return []
    raw = json.loads(p.read_text(encoding="utf-8") or "[]")
    return [
        Rule(
            rule_id=str(d["rule_id"]),
            kind=str(d["kind"]),
            match_text=str(d.get("match_text", "")),
            amount_pence=int(d["amount_pence"]),
            note=str(d.get("note", "")),
            source=str(d.get("source", "")),
        )
        for d in raw
    ]


def save_rules(path: str | Path, rules: list[Rule]) -> None:
    Path(path).write_text(json.dumps([asdict(r) for r in rules], indent=2) + "\n", encoding="utf-8")


def rule_applies(rule: Rule, line: BankLine, diff_pence: int) -> bool:
    """A fee rule explains a difference when its text is in the bank description
    (case-insensitive, non-empty) and the difference equals its amount exactly."""
    text = rule.match_text.strip().lower()
    return (
        rule.kind == "fee"
        and bool(text)
        and text in line.description.lower()
        and diff_pence == rule.amount_pence
    )
