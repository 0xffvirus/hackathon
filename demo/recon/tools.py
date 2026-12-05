"""The agent's tools. Code does every sum; the model only chooses what to try.

Each method returns a plain dict so it can be logged, tested and sent to the
model as JSON. The Ledger holds the run's state; a lock makes it safe to share
between worker threads.

Guards in here, not in the prompt:
- propose_match re-computes the difference and refuses anything not explained
  to the penny, any book already used, and any proposal a person rejected;
- ask_person and propose_match refuse a £ figure the tools never showed for
  that line, so a question spoken to a person carries no invented numbers;
- finalize turns every line still open into a question.
"""

from __future__ import annotations

import csv
import json
import re
import threading
from collections import defaultdict
from dataclasses import asdict
from datetime import date
from itertools import combinations
from pathlib import Path

from recon.data import BankLine, BookEntry, load_bank, load_books, name_similarity
from recon.money import fmt, parse_amount
from recon.store import Result, Rule, load_rules, read_results, rule_applies, write_results

MAX_QUESTION_CHARS = 400
PAIR_SEARCH_LIMIT = 400  # books above this count skip the pair search
_MONEY = re.compile(r"£\s?\d[\d,]*(?:\.\d{1,2})?")
_LEGAL = {"LTD", "LIMITED", "PLC", "LLP", "INC", "LTD.", "CO", "CO."}
_SMALL_WORDS = {"THE", "AND", "OF", "FOR", "TO", "IN", "ON", "AT"}


# ---- how things are said out loud -------------------------------------------

def spoken_amount(pence: int) -> str:
    """£25,393 for whole pounds, £42,174.60 otherwise."""
    text = fmt(pence)
    return text[:-3] if text.endswith(".00") else text


def spoken_date(d: date) -> str:
    n = d.day
    suffix = "th" if 11 <= n % 100 <= 13 else {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")
    return f"the {n}{suffix} of {d:%B}"


def spoken_name(text: str, limit: int = 60) -> str:
    """Bank text as a person would say it: 'ASHCOMBE DIGITAL LTD' -> 'Ashcombe Digital'."""
    words = [w for w in text.split() if w.upper().strip(".,") not in _LEGAL] or text.split()
    out = []
    for i, w in enumerate(words):
        letters = re.sub(r"[^A-Za-z]", "", w)
        if w.upper() in _SMALL_WORDS:
            w = w.capitalize() if i == 0 else w.lower()
        elif w.isupper() and len(letters) > 3:
            w = w.capitalize()
        out.append(w)
    name = " ".join(out)
    return name if len(name) <= limit else name[: limit - 1].rsplit(" ", 1)[0]


def default_question(line: BankLine) -> str:
    return (
        f"I've got a payment of {spoken_amount(line.amount_pence)} to {spoken_name(line.description)} "
        f"on {spoken_date(line.date)} that I can't match to anything in the books. "
        "Do you know what it was for?"
    )


def fee_question(line: BankLine, book: BookEntry) -> str:
    diff = line.amount_pence - book.amount_pence
    return (
        f"We paid {spoken_name(line.description)} {spoken_amount(line.amount_pence)} on {spoken_date(line.date)}, "
        f"but their invoice says {spoken_amount(book.amount_pence)}. "
        f"Is that {spoken_amount(diff)} difference a bank charge?"
    )


# ---- approvals ---------------------------------------------------------------

def proposal_signature(result: Result) -> str:
    """What a person approves: this line, these books, this rule, this difference."""
    return f"{result.line_id}|{';'.join(sorted(result.book_ids))}|{result.rule_id}|{result.diff_pence}"


def read_decisions(path: Path) -> dict[str, str]:
    """signature -> latest decision ('approve' or 'reject') from approvals.csv."""
    if not path.exists():
        return {}
    decisions: dict[str, str] = {}
    with path.open(newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            sig, decision = row.get("signature") or "", row.get("decision") or ""
            if sig and decision in ("approve", "reject"):
                decisions[sig] = decision
    return decisions


# ---- the ledger --------------------------------------------------------------

class Ledger:
    def __init__(
        self,
        books: list[BookEntry],
        bank: list[BankLine],
        results: list[Result],
        rules: list[Rule],
        match_days: int = 5,
        decisions: dict[str, str] | None = None,
    ):
        self.books = {b.book_id: b for b in books}
        self.bank = {line.line_id: line for line in bank}
        self.results = {r.line_id: r for r in results}
        self.rules = {r.rule_id: r for r in rules}
        self.match_days = match_days
        self.decisions = decisions or {}
        self.asks: list[dict] = []
        self.figures: dict[str, set[int]] = defaultdict(set)  # line -> £ amounts the tools showed
        self.lock = threading.RLock()

    @classmethod
    def load(cls, run_dir: Path, match_days: int = 5) -> "Ledger":
        return cls(
            books=load_books(run_dir / "books.csv"),
            bank=load_bank(run_dir / "bank.csv"),
            results=read_results(run_dir / "results.csv"),
            rules=load_rules(run_dir / "rules.json"),
            match_days=match_days,
            decisions=read_decisions(run_dir / "approvals.csv"),
        )

    def save(self, run_dir: Path) -> None:
        with self.lock:
            ordered = [self.results[k] for k in sorted(self.results)]
            write_results(run_dir / "results.csv", ordered)
            (run_dir / "asks.json").write_text(json.dumps(self.asks, indent=2) + "\n", encoding="utf-8")

    # ---- state helpers -------------------------------------------------

    def open_lines(self) -> list[BankLine]:
        with self.lock:
            return [self.bank[k] for k in sorted(self.results) if self.results[k].status == "open"]

    def used_book_ids(self) -> set[str]:
        with self.lock:
            return {
                b
                for r in self.results.values()
                if r.status in ("cleared", "proposed")
                for b in r.book_ids
            }

    def _line(self, line_id: str) -> BankLine | None:
        return self.bank.get(line_id.strip())

    def _seen(self, line_id: str, *pence: int) -> None:
        self.figures[line_id].update(abs(p) for p in pence)

    def _unseen_figures(self, line: BankLine, text: str) -> list[str]:
        allowed = self.figures[line.line_id] | {abs(line.amount_pence)}
        bad = []
        for m in _MONEY.findall(text):
            try:
                if abs(parse_amount(m.replace(" ", ""))) not in allowed:
                    bad.append(m)
            except ValueError:
                bad.append(m)
        return bad

    def _book_view(self, book: BookEntry, line: BankLine) -> dict:
        diff = line.amount_pence - book.amount_pence
        self._seen(line.line_id, book.amount_pence, diff)
        return {
            "book_id": book.book_id,
            "date": book.date.isoformat(),
            "supplier": book.supplier,
            "amount": fmt(book.amount_pence),
            "difference": fmt(diff),
            "difference_pence": diff,
            "days_apart": (line.date - book.date).days,
            "name_similarity": round(name_similarity(line.description, book.supplier), 2),
            "ref": book.ref,
        }

    # ---- tools ---------------------------------------------------------

    def find_candidates(self, line_id: str, limit: int = 5) -> dict:
        with self.lock:
            line = self._line(line_id)
            if line is None:
                return {"error": f"Unknown line {line_id}."}
            used = self.used_book_ids()
            free = [b for b in self.books.values() if b.book_id not in used]
            sim = {b.book_id: name_similarity(line.description, b.supplier) for b in free}

            def rank(b: BookEntry) -> tuple:
                diff = abs(line.amount_pence - b.amount_pence)
                return (diff != 0, -sim[b.book_id], diff, abs((line.date - b.date).days), b.book_id)

            singles = [self._book_view(b, line) for b in sorted(free, key=rank)[:limit]]

            pairs = []
            if len(free) <= PAIR_SEARCH_LIMIT:
                for a, b in combinations(sorted(free, key=lambda x: x.book_id), 2):
                    if a.amount_pence + b.amount_pence == line.amount_pence:
                        self._seen(line.line_id, a.amount_pence, b.amount_pence)
                        pairs.append({
                            "book_ids": [a.book_id, b.book_id],
                            "suppliers": [a.supplier, b.supplier],
                            "dates": [a.date.isoformat(), b.date.isoformat()],
                            "amounts": [fmt(a.amount_pence), fmt(b.amount_pence)],
                        })
                        if len(pairs) >= 3:
                            break

            return {
                "line": {"line_id": line.line_id, "date": line.date.isoformat(), "description": line.description, "amount": fmt(line.amount_pence)},
                "candidates": singles,
                "pairs_that_sum_exactly": pairs,
                "already_matched_book_ids": sorted(used)[:50],
            }

    def compute_diff(self, line_id: str, book_ids: list[str]) -> dict:
        with self.lock:
            line = self._line(line_id)
            if line is None:
                return {"error": f"Unknown line {line_id}."}
            missing = [b for b in book_ids if b not in self.books]
            if missing:
                return {"error": f"Unknown book ids: {', '.join(missing)}."}
            total = sum(self.books[b].amount_pence for b in book_ids)
            diff = line.amount_pence - total
            self._seen(line.line_id, total, diff, *(self.books[b].amount_pence for b in book_ids))
            used = self.used_book_ids() & set(book_ids)
            applicable = [r.rule_id for r in self.rules.values() if rule_applies(r, line, diff)]
            return {
                "bank_amount": fmt(line.amount_pence),
                "books_total": fmt(total),
                "difference": fmt(diff),
                "difference_pence": diff,
                "already_used": sorted(used),
                "rules_that_explain_difference": applicable,
            }

    def get_rules(self) -> dict:
        with self.lock:
            return {"rules": [asdict(r) | {"amount": fmt(r.amount_pence)} for r in self.rules.values()]}

    def propose_match(self, line_id: str, book_ids: list[str], reason: str, rule_id: str = "", source: str = "agent") -> dict:
        with self.lock:
            line = self._line(line_id)
            if line is None:
                return {"accepted": False, "message": f"REJECTED: unknown line {line_id}."}
            result = self.results.get(line.line_id)
            if result is None or result.status != "open":
                return {"accepted": False, "message": f"REJECTED: line {line.line_id} is already resolved."}
            book_ids = [b.strip() for b in book_ids if b.strip()]
            if not book_ids:
                return {"accepted": False, "message": "REJECTED: name at least one book entry."}
            if len(set(book_ids)) != len(book_ids):
                return {"accepted": False, "message": "REJECTED: a book entry is listed twice."}
            unknown = [b for b in book_ids if b not in self.books]
            if unknown:
                return {"accepted": False, "message": f"REJECTED: unknown book ids {', '.join(unknown)}."}
            taken = self.used_book_ids() & set(book_ids)
            if taken:
                return {"accepted": False, "message": f"REJECTED: {', '.join(sorted(taken))} already matched to another line (possible duplicate payment). Ask a person instead."}
            diff = line.amount_pence - sum(self.books[b].amount_pence for b in book_ids)
            rule_id = (rule_id or "").strip()
            if diff != 0:
                rule = self.rules.get(rule_id) if rule_id else None
                if rule is None or not rule_applies(rule, line, diff):
                    return {"accepted": False, "message": f"REJECTED: {fmt(diff)} unexplained. No approved rule covers it. Ask a person instead."}
            elif rule_id:
                rule_id = ""  # a zero difference needs no rule
            self._seen(line.line_id, diff, *(self.books[b].amount_pence for b in book_ids))
            bad = self._unseen_figures(line, reason)
            if bad:
                return {"accepted": False, "message": f"REJECTED: the reason mentions {', '.join(bad)}, which no tool gave you. Use only figures from the tools."}
            proposal = Result(
                line_id=line.line_id, status="proposed", book_ids=book_ids, diff_pence=diff,
                rule_id=rule_id, reason=" ".join(reason.split())[:300], source=source,
            )
            if self.decisions.get(proposal_signature(proposal)) == "reject":
                return {"accepted": False, "message": "REJECTED: a person already rejected this exact match. Ask a person instead."}
            self.results[line.line_id] = proposal
            return {"accepted": True, "message": "ACCEPTED: pending human approval. Nothing is recorded until a person approves."}

    def ask_person(self, line_id: str, question: str, source: str = "agent") -> dict:
        with self.lock:
            line = self._line(line_id)
            if line is None:
                return {"queued": False, "message": f"Unknown line {line_id}."}
            result = self.results.get(line.line_id)
            if result is None or result.status != "open":
                return {"queued": False, "message": f"Line {line.line_id} is already resolved."}
            question = " ".join(question.split())
            if not question:
                return {"queued": False, "message": "Write the question."}
            if len(question) > MAX_QUESTION_CHARS:
                return {"queued": False, "message": f"Too long; keep it under {MAX_QUESTION_CHARS} characters, one question."}
            bad = self._unseen_figures(line, question)
            if bad:
                return {"queued": False, "message": f"Not queued: the question mentions {', '.join(bad)}, which no tool gave you. Use only figures from the tools."}
            self._queue(line, question, source)
            return {"queued": True, "message": "QUEUED: a person will be asked by voice."}

    def _queue(self, line: BankLine, question: str, source: str) -> None:
        self.results[line.line_id] = Result(
            line_id=line.line_id, status="ask", book_ids=[], diff_pence=0,
            rule_id="", reason=question, source=source,
        )
        self.asks.append({"line_id": line.line_id, "question": question})

    def finalize(self) -> list[str]:
        """Every line still open becomes an ask, whatever its text. Returns the ids changed."""
        with self.lock:
            changed = []
            for line in self.open_lines():
                self._queue(line, default_question(line), source="harness")
                changed.append(line.line_id)
            return changed
