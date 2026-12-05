"""Resolve open lines with Claude (tool runner) or a deterministic offline policy.

The model never clears anything: propose_match re-computes the difference in
code and rejects anything not explained to the penny. Lines left open when the
agent stops become asks.
"""

from __future__ import annotations

import json
import os
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from recon.money import fmt
from recon.tools import Ledger, default_question, fee_question

MODEL = "claude-opus-5-5"
MAX_ROUNDS = 8  # tool-call rounds per line

SYSTEM = """You reconcile one bank line at a time against a company's books.

Code does every sum. Never compute or estimate a difference yourself: read it from find_candidates or compute_diff.

For the line you are given:
1. Call find_candidates. Look at the candidates, their differences, dates and name similarity, and at any pairs that sum exactly.
2. If an entry (or a pair, for one payment that covers several invoices) matches with a zero difference and the supplier and dates plausibly belong together, call propose_match with the book ids and a one-sentence reason saying what differs (for example the supplier name is abbreviated, or it was paid 12 days later).
3. If the only difference is one a saved rule explains, check with compute_diff and get_rules, then propose_match with that rule_id.
4. Otherwise call ask_person with ONE question for the colleague who knows. It is read aloud on a call, so write it the way a colleague would say it: one or two short sentences, plain and friendly, no jargon or ids. Say the supplier in normal case without "Ltd" or "Limited", the date as day and month ("the 28th of January"), and whole-pound amounts without pence ("£25,393"). Ask the one thing that would settle it, for example what the payment was for, or whether a small difference is a bank charge. Use only figures the tools gave you; the tool refuses any other.

propose_match may reject you: a rejection is final for that option. If an entry is already matched to another line, this may be a duplicate payment: ask a person. Finish with exactly one successful propose_match or ask_person, then stop."""


class _Log:
    def __init__(self, path: Path):
        self.path = path
        self.lock = threading.Lock()
        path.write_text("")

    def write(self, **record) -> None:
        record["at"] = time.strftime("%Y-%m-%dT%H:%M:%S")
        with self.lock, self.path.open("a") as f:
            f.write(json.dumps(record, default=str) + "\n")


def _make_tools(ledger: Ledger, assigned: str, log: _Log):
    """Tools bound to one line: a call about any other line is refused."""
    from anthropic import beta_tool

    def logged(name: str, args: dict, out: dict) -> str:
        log.write(line_id=assigned, kind="tool", tool=name, input=args, output=out)
        return json.dumps(out)

    def wrong_line(name: str, args: dict) -> str | None:
        if args.get("line_id", assigned).strip() != assigned:
            return logged(name, args, {"error": f"You are working on {assigned} only."})
        return None

    @beta_tool
    def find_candidates(line_id: str) -> str:
        """List book entries that could match a bank line, with the difference, days apart and name similarity worked out by code, plus pairs of entries that sum exactly to the bank amount.

        Args:
            line_id: The bank line id, e.g. B007.
        """
        args = {"line_id": line_id}
        return wrong_line("find_candidates", args) or logged("find_candidates", args, ledger.find_candidates(line_id))

    @beta_tool
    def compute_diff(line_id: str, book_ids: list[str]) -> str:
        """Exact difference between a bank line and one or more book entries, and which saved rules explain it.

        Args:
            line_id: The bank line id.
            book_ids: The book entries this line may pay.
        """
        args = {"line_id": line_id, "book_ids": book_ids}
        return wrong_line("compute_diff", args) or logged("compute_diff", args, ledger.compute_diff(line_id, book_ids))

    @beta_tool
    def get_rules() -> str:
        """List the saved rules (approved explanations, such as a known bank fee) that may explain a difference."""
        return logged("get_rules", {}, ledger.get_rules())

    @beta_tool
    def propose_match(line_id: str, book_ids: list[str], reason: str, rule_id: str = "") -> str:
        """Propose clearing a bank line. The harness re-computes the difference and rejects anything not explained to the penny. An accepted proposal still waits for a person to approve it.

        Args:
            line_id: The bank line id.
            book_ids: The book entries this line pays.
            reason: One sentence on why they match and what differs.
            rule_id: The saved rule that explains a non-zero difference, if any.
        """
        args = {"line_id": line_id, "book_ids": book_ids, "reason": reason, "rule_id": rule_id}
        return wrong_line("propose_match", args) or logged("propose_match", args, ledger.propose_match(line_id, book_ids, reason, rule_id))

    @beta_tool
    def ask_person(line_id: str, question: str) -> str:
        """Queue one short spoken question for the colleague who knows. Use it when no evidence settles the line.

        Args:
            line_id: The bank line id.
            question: One question, under 400 characters, using only facts from the tools.
        """
        args = {"line_id": line_id, "question": question}
        return wrong_line("ask_person", args) or logged("ask_person", args, ledger.ask_person(line_id, question))

    return [find_candidates, compute_diff, get_rules, propose_match, ask_person]


def resolve_with_claude(client, ledger: Ledger, line_id: str, log: _Log) -> None:
    line = ledger.bank[line_id]
    prompt = (
        f"Resolve bank line {line.line_id}: {line.date.isoformat()}, "
        f"{line.description}, {fmt(line.amount_pence)}."
    )
    runner = client.beta.messages.tool_runner(
        model=MODEL,
        max_tokens=16000,
        max_iterations=MAX_ROUNDS,
        output_config={"effort": "low"},
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",
        system=SYSTEM,
        tools=_make_tools(ledger, line_id, log),
        messages=[{"role": "user", "content": prompt}],
    )
    for message in runner:
        text = " ".join(b.text for b in message.content if getattr(b, "type", "") == "text").strip()
        log.write(line_id=line_id, kind="model", stop_reason=message.stop_reason, text=text)
        if message.stop_reason == "refusal":
            log.write(line_id=line_id, kind="refusal", details=str(getattr(message, "stop_details", "")))
            return


def resolve_offline(ledger: Ledger, line_id: str, log: _Log) -> None:
    """A deterministic policy over the same tools. Baseline and fallback."""
    found = ledger.find_candidates(line_id)
    log.write(line_id=line_id, kind="tool", tool="find_candidates", input={"line_id": line_id}, output=found)
    line = ledger.bank[line_id]

    def propose(book_ids: list[str], reason: str, rule_id: str = "") -> bool:
        out = ledger.propose_match(line_id, book_ids, reason, rule_id, source="offline")
        log.write(line_id=line_id, kind="tool", tool="propose_match", input={"book_ids": book_ids, "rule_id": rule_id}, output=out)
        return out["accepted"]

    for c in found.get("candidates", []):
        if c["difference_pence"] != 0:
            continue
        close_in_time = abs(c["days_apart"]) <= ledger.match_days
        if c["name_similarity"] >= 0.4 or close_in_time:
            parts = []
            if c["name_similarity"] < 1:
                parts.append(f"supplier name differs ({c['supplier']})")
            if not close_in_time:
                parts.append(f"paid {c['days_apart']} days after the book date")
            if propose([c["book_id"]], "Same amount; " + ("; ".join(parts) or "matched") + "."):
                return

    for c in found.get("candidates", []):
        diff = ledger.compute_diff(line_id, [c["book_id"]])
        for rule_id in diff.get("rules_that_explain_difference", []):
            if propose([c["book_id"]], f"Difference of {diff['difference']} explained by rule {rule_id}.", rule_id):
                return

    for pair in found.get("pairs_that_sum_exactly", []):
        if propose(pair["book_ids"], "One payment covers two invoices; they sum exactly."):
            return

    near = [c for c in found.get("candidates", []) if 0 < c["difference_pence"] <= 5000 and c["name_similarity"] >= 0.6]
    question = fee_question(line, ledger.books[near[0]["book_id"]]) if near else default_question(line)
    out = ledger.ask_person(line_id, question, source="offline")
    log.write(line_id=line_id, kind="tool", tool="ask_person", input={"question": question}, output=out)


def run(run_dir: Path, offline: bool = False, workers: int = 4, match_days: int = 5) -> int:
    ledger = Ledger.load(run_dir, match_days=match_days)
    log = _Log(run_dir / "agent_log.jsonl")
    open_ids = [line.line_id for line in ledger.open_lines()]
    if not open_ids:
        print("agent: no open lines")
        ledger.save(run_dir)
        return 0

    client = None
    if not offline:
        if not os.environ.get("ANTHROPIC_API_KEY") and not os.environ.get("ANTHROPIC_AUTH_TOKEN"):
            print("agent: no ANTHROPIC_API_KEY set; using the offline policy. Pass --offline to silence this.")
            offline = True
        else:
            import anthropic

            client = anthropic.Anthropic(timeout=60.0, max_retries=1)

    mode = "offline policy" if offline else f"{MODEL} via tool runner"
    print(f"agent: {len(open_ids)} open lines, {mode}")
    failed_over = threading.Event()
    say_once = threading.Lock()

    def fail_over(line_id: str, e: Exception) -> None:
        log.write(line_id=line_id, kind="error", error=repr(e))
        with say_once:
            if not failed_over.is_set():
                failed_over.set()
                print(f"agent: Claude API failed ({type(e).__name__}: {str(e)[:160]}); "
                      "switching to the offline policy for the remaining lines")

    def work(line_id: str) -> None:
        try:
            if offline or failed_over.is_set():
                resolve_offline(ledger, line_id, log)
                return
            import anthropic

            try:
                resolve_with_claude(client, ledger, line_id, log)
            except anthropic.APIError as e:  # auth, bad request, rate limit, network, timeout
                fail_over(line_id, e)
                resolve_offline(ledger, line_id, log)
        except Exception as e:  # anything else: log it; finalize turns the line into a question
            log.write(line_id=line_id, kind="error", error=repr(e))
            print(f"agent: {line_id} hit {type(e).__name__}: {str(e)[:160]}; it will be asked instead")

    try:
        with ThreadPoolExecutor(max_workers=max(1, workers)) as pool:
            list(pool.map(work, open_ids))
    finally:
        asked_by_harness = ledger.finalize()
        ledger.save(run_dir)

    statuses = [ledger.results[i].status for i in open_ids]
    print(
        f"agent: proposed {statuses.count('proposed')}, ask {statuses.count('ask')}"
        + (f" ({len(asked_by_harness)} left open by the agent, asked by the harness)" if asked_by_harness else "")
    )
    return 0
