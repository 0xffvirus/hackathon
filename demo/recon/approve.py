"""A person approves before anything is recorded.

Proposed matches are approved here at the terminal. Each decision is tied to
the exact proposal (line, books, rule, difference), so a re-run that proposes
something different asks again, and a rejected proposal is refused by the
agent's tools on every later run.

Voice answers wait in n8n; this lists them and approves or rejects each through
its resume URL. An approved answer can become a rule the agent uses next run.
"""

from __future__ import annotations

import csv
import getpass
import json
import os
import re
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Callable

from recon.data import load_bank, load_books
from recon.money import fmt, parse_amount
from recon.store import Result, Rule, load_rules, read_results, save_rules, write_results
from recon.tools import default_question, proposal_signature, read_decisions

ANSWERS_PATH = "/webhook/recon/answers"
APPROVAL_FIELDS = ["line_id", "signature", "decision", "approver", "at"]


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%S")


def read_approvals(path: Path) -> list[dict]:
    if not path.exists():
        return []
    with path.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def append_approval(path: Path, result: Result, decision: str, approver: str) -> None:
    new = not path.exists()
    with path.open("a", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        if new:
            w.writerow(APPROVAL_FIELDS)
        w.writerow([result.line_id, proposal_signature(result), decision, approver, _now()])


def _prompt(ask: Callable[[str], str], text: str) -> str | None:
    """None means stop: quit, end of input or Ctrl-C."""
    try:
        choice = ask(text)
    except (EOFError, KeyboardInterrupt):
        print()
        return None
    return choice.strip()


def _request(url: str, secret: str, body: dict | None = None, timeout: float = 15) -> dict:
    data = None if body is None else json.dumps(body).encode()
    req = urllib.request.Request(url, data=data, method="GET" if body is None else "POST")
    req.add_header("Content-Type", "application/json")
    if secret:
        req.add_header("X-Recon-Secret", secret)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.read().decode(errors="replace")
    try:
        return json.loads(raw) if raw.strip() else {}
    except json.JSONDecodeError:
        return {"raw": raw}  # a 2xx that is not JSON still took the decision


def fetch_answers(base_url: str, secret: str) -> list[dict]:
    out = _request(base_url.rstrip("/") + ANSWERS_PATH, secret)
    answers = out.get("answers", []) if isinstance(out, dict) else []
    return [a for a in answers if isinstance(a, dict)]


def decide_answer(resume_url: str, decision: str, approver: str, secret: str = "") -> dict:
    """POST the decision to the waiting execution. The Wait node checks the same secret header."""
    body = {"decision": decision, "approver": approver}
    try:
        return _request(resume_url, secret, body)
    except urllib.error.HTTPError as e:
        if e.code != 409:
            raise
        time.sleep(1.2)  # n8n answers 409 while the execution is still resuming; one retry
        return _request(resume_url, secret, body)


def review_proposals(run_dir: Path, approver: str, ask: Callable[[str], str] = input) -> int:
    results = read_results(run_dir / "results.csv")
    books = {b.book_id: b for b in load_books(run_dir / "books.csv")}
    bank = {b.line_id: b for b in load_bank(run_dir / "bank.csv")}
    approvals_path = run_dir / "approvals.csv"
    decided = read_decisions(approvals_path)
    pending = [r for r in results if r.status == "proposed" and proposal_signature(r) not in decided]
    approved = sum(1 for r in results if r.status == "proposed" and decided.get(proposal_signature(r)) == "approve")
    if not pending:
        print(f"approve: no proposed matches waiting ({approved} already approved)")
        return 0

    by_id = {r.line_id: r for r in results}
    for r in pending:
        line = bank[r.line_id]
        print()
        print(f"{line.line_id}  {line.date}  {line.description}  {fmt(line.amount_pence)}")
        for b in r.book_ids:
            e = books[b]
            print(f"   pays {e.book_id}  {e.date}  {e.supplier}  {fmt(e.amount_pence)}  {e.ref}")
        rule = f", rule {r.rule_id}" if r.rule_id else ""
        print(f"   difference {fmt(r.diff_pence)}{rule}. {r.reason}")
        choice = _prompt(ask, "   [a]pprove  [r]eject  [s]kip  [q]uit > ")
        if choice is None or choice.lower().startswith("q"):
            break
        if choice.lower().startswith("a"):
            append_approval(approvals_path, r, "approve", approver)
        elif choice.lower().startswith("r"):
            append_approval(approvals_path, r, "reject", approver)
            by_id[r.line_id] = Result(
                line_id=r.line_id, status="ask", book_ids=[], diff_pence=0, rule_id="",
                reason=f"Proposal rejected by {approver}. " + default_question(line), source="harness",
            )
            write_results(run_dir / "results.csv", [by_id[k] for k in sorted(by_id)])
    return 0


def _next_rule_id(rules: list[Rule]) -> str:
    numbers = [int(m.group(1)) for r in rules if (m := re.fullmatch(r"R(\d+)", r.rule_id))]
    return f"R{max(numbers, default=0) + 1:02d}"


def review_answers(run_dir: Path, approver: str, base_url: str, secret: str, ask: Callable[[str], str] = input) -> int:
    try:
        answers = fetch_answers(base_url, secret)
    except Exception as e:  # network, auth, bad JSON: say so and carry on
        print(f"approve: could not reach n8n at {base_url} ({e})")
        return 1
    pending = [a for a in answers if a.get("status") == "pending"]
    pending.sort(key=lambda a: (str(a.get("received_at", "")), str(a.get("id", ""))))  # oldest first
    print(f"\napprove: {len(pending)} voice answer(s) waiting in n8n")
    bank = {b.line_id: b for b in load_bank(run_dir / "bank.csv")}
    questions = {r.line_id: r.reason for r in read_results(run_dir / "results.csv") if r.status == "ask"}
    rules = load_rules(run_dir / "rules.json")
    store = run_dir / "answers.json"
    kept = json.loads(store.read_text(encoding="utf-8")) if store.exists() else []
    trusted = base_url.rstrip("/") + "/"

    def save() -> None:
        store.write_text(json.dumps(kept, indent=2) + "\n", encoding="utf-8")
        save_rules(run_dir / "rules.json", rules)

    for a in pending:
        line_id = str(a.get("line_id") or "")
        answer = str(a.get("answer") or "")
        conversation = str(a.get("conversation_id") or "")
        line = bank.get(line_id)
        print()
        if line is not None:
            print(f"{line.line_id}  {line.date}  {line.description}  {fmt(line.amount_pence)}")
        else:
            print(f"{line_id}  (not a line in this run)")
        if line_id in questions:
            print(f"   asked:  {questions[line_id]}")
        print(f"   answer: \"{answer}\"  (conversation {conversation})")
        choice = _prompt(ask, "   [a]pprove  [r]eject  [s]kip  [q]uit > ")
        if choice is None or choice.lower().startswith("q"):
            break
        if not choice.lower()[:1] in ("a", "r"):
            continue
        decision = "approve" if choice.lower().startswith("a") else "reject"
        resume_url = str(a.get("resume_url") or "")
        if not resume_url.startswith(trusted):
            print(f"   resume URL is not on {base_url}; not sending the secret there. Nothing recorded.")
            continue
        try:
            decide_answer(resume_url, decision, approver, secret)
        except Exception as e:
            print(f"   n8n did not take the decision ({e}); nothing recorded")
            continue
        kept.append({"line_id": line_id, "answer": answer, "conversation_id": conversation,
                     "decision": decision, "approver": approver, "at": _now()})
        save()  # n8n has recorded it; keep our copy in step even if the loop stops next
        if decision == "approve" and line is not None:
            fee = _prompt(ask, "   Save as a fee rule? Fee amount in £ (blank to skip) > ")
            if not fee:
                continue
            try:
                pence = parse_amount(fee)
            except ValueError:
                print("   not an amount; no rule saved")
                continue
            if pence <= 0:
                print("   a fee must be more than zero; no rule saved")
                continue
            rule = Rule(
                rule_id=_next_rule_id(rules), kind="fee", match_text=line.description.lower(),
                amount_pence=pence, note=answer[:200], source=f"voice:{conversation}",
            )
            rules.append(rule)
            save()
            print(f"   saved {rule.rule_id}: {fmt(pence)} fee on lines described '{line.description}'")
    save()
    return 0


def run(run_dir: Path, approver: str | None = None, answers_only: bool = False) -> int:
    approver = approver or os.environ.get("RECON_APPROVER") or getpass.getuser()
    code = 0
    if not answers_only:
        code |= review_proposals(run_dir, approver)
    base, secret = os.environ.get("N8N_BASE_URL", ""), os.environ.get("N8N_SECRET", "")
    if base:
        code |= review_answers(run_dir, approver, base, secret)
    elif answers_only:
        print("approve: set N8N_BASE_URL and N8N_SECRET in .env to review voice answers")
        code = 1
    return code
