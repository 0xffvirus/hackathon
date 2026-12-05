# How we used Devin (Ammar)

I used the Devin CLI as a coding arm and Claude Code as the planner and reviewer. Devin got one task per run, written as a prompt file with our rules. Claude read Devin's diff, ran the tests and decided what to commit.

## What Devin built
One task, on my branch `ammar-devin`: two new file readers for Jordan Lee's data.
- Attachments inside an `.eml`: the assistant's email carries 14 PDFs. Devin extracts them and reads them with the repo's existing PDF code. Each one is marked as coming from the client's assistant, so it is unverified.
- `Invoices 2025-26.xlsx`: read with the Python standard library only, one record per invoice row, amounts as Decimal.
It touched `wafy/readers.py`, `wafy/docs.py` and `wafy/chase.py` (about 200 added lines) and added `wafy/tests/test_readers_jordan.py` (9 tests).

## The rules we gave it
Money is Decimal, never float. No model reads a figure. Only a document can clear an item, words never do. Importing twice gives the same result. An unknown file is skipped with a warning, never a crash. Do not change the decision rules in `chase.py`. No push, no `main`.

## What Devin did not do, and what we checked
- Devin could not run the test suite (its permission mode blocked the command), so Claude ran it: 31 tests, the 9 new ones pass. 3 older tests (Larkhall Q3) fail on my machine before and after; we did not touch them.
- Claude reviewed the diff: the change to `chase.py` only plugs in the new evidence, the decision rules are unchanged. We ran Jordan's four items before and after: statuses are identical (conflict, unverified, acknowledged, unverified), nothing was cleared by the new files.
- Six of the 14 attachments are image-only scans with no text, so they come back as empty records with a warning. We did not OCR them.

## What Claude did without Devin (so the credit is clear)
- A single flat data file for the whole pack (`unified/`, 12,595 records, rebuilds to the same bytes twice) and `unified/AGENTS.md`, a data guide for teammates' coding agents.
- Review screen changes: status badge, Edit note, Reject, and each question in the draft message links to its proof.
- A fix for a model-cache file that two processes could corrupt.
- Written UI prompts for Bahaa's agent (`UI-PROMPTS-FOR-BAHAA.md`).
Bahaa's engine and screen (`wafy/`) are his work; we extended them.
