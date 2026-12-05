# For coding agents: the data, what exists, what to watch (written by Ammar's side, 5 Dec 2026)

Read this before touching data or readers. Humans: see `README-FOR-TEAM.md`. Branch with this work: `ammar-devin` (not on `main` yet).

## What exists
- `pack/` (git-ignored) = the Keane & Keith pack (synthetic, CC BY 4.0). Never commit it, never hand-edit or tidy its files ("take files as they come" is a judging rule).
- `wafy/` = Bahaa's engine and screen (`chase.py` finder/matcher/rules, `agents.py` Triage/Writer/Checker, `readers.py` + `docs.py` readers incl. OCR, `app.py` server, `ui.py` screen). THIS is the product. Do not rewrite it.
- `unified/` = a flat copy of the whole pack as ONE file: `unified/data/unified.jsonl` (12,595 records). Rebuild: `python3 unified/unify.py --check` (3 s; must print `second run identical: True`). `unified.db` (SQLite) is built by the same command and git-ignored.
- `demo/`, `brand/`, `pitch/` existed BEFORE 10:00 (submission README must say so).

## Record shape (jsonl, one object per line)
`uid, kind (transaction|document|message|platform_row|query), client (null=firm), period (open|this-week|worked-example|firm), date (ISO), amount_pence (int, + in / - out, null if none), currency, text, attrs{}, source{file,row|line|pages}, file_sha256, also_in[]`.
Query examples: `sqlite3 unified/data/unified.db "select uid,date,amount_pence,substr(text,1,80) from records where client='jordan-lee' and kind='message' and period='this-week'"`.
Filter on `period` before counting: `open` = Sep-Nov, `this-week` = the replies, `worked-example` = solved examples that are NOT client data for the task.

## Rules you must keep (all of them are judged)
1. Money = Decimal or integer pence. Never float. (The starter's `bank_lines.jsonl` amounts are floats: convert via Decimal(str(x)).)
2. No model reads, computes or invents a figure. Code does arithmetic; a model may only route and word, and code checks it.
3. Only a document clears an item (difference exactly 0.00, computed by code). Words (chat, voice note, email) attach to the item and go to the reviewer, they never clear it.
4. Every figure keeps source file + row/line/attachment name.
5. Importing the same file twice must not duplicate anything. Add a test when you add a reader.
6. Mail or chat from Jordan Lee's AI assistant (`assistant@jordanlee.test`, sender contains "assistant") is NOT the client: mark it unverified; two different answers = conflict, show both.
7. Readers choose by file CONTENT, not by name or folder, and must not crash on an unknown file: skip with a clear warning.
8. Anything mocked or test-only must be labelled so (sending is TEST ONLY to the team's own Telegram chat, never to a client).

## Known data facts (verified)
- Query list: 16 open questions (Larkhall 3, Hughes 3, Carter 3, Marram & Moth 3, Jordan 4), file `pack/firm/query-lists/Query lists Nov 2026.xlsx`. (Bahaa's engine counts more "items" per client because it also finds statement gaps: both are right.)
- Larkhall Q3 lists FIVE card payments in one question; Bahaa's tests expect it split into `larkhall-q3a..e`.
- WhatsApp exports repeat the whole history: 218 duplicate messages were dropped in `unified/`.
- Voice notes: `.opus` audio is not read; the matching `.txt` transcript is the content (`this-week/<client>/transcripts/`).
- Jordan's assistant email `pack/this-week/jordan-lee/email/01_2026-12-01_0914_assistant_reply.eml` carries 14 PDF attachments (`Renderforge_RFG-*.pdf`, `Tweenbox_*`, `Splinecraft_*`, `CottonMill_*`, `Pennine_*`, `Bishopsgate_*`). `unified/` records only their names. Readers for them and for `pack/clients/jordan-lee/invoices/Invoices 2025-26.xlsx` are being added by Devin on `ammar-devin` (`wafy/readers.py`, `wafy/tests/test_readers_jordan.py`).
- 202 receipt photos (`.jpg`) are NOT read by `unified/`; `wafy/readers.py` OCRs them (needs `tesseract` and `pdftotext` on PATH: `brew install poppler tesseract`, then `export PATH=/opt/homebrew/bin:$PATH`).
- Amounts of `platform_row` records come from the first of Net/Total/Amount/Gross: not verified per platform.

## Tests
`PATH=/opt/homebrew/bin:$PATH python3 -m unittest discover -s wafy/tests` (needs `./pack`; without it 18 tests are skipped silently, so check the count of skips).
On Ammar's machine 3 fail BEFORE any new work: `test_receipts_still_missing`, `test_photo_clears_only_on_zero_difference`, `test_message_lists_only_what_is_still_needed` (all Larkhall Q3 not split into q3a-e). Do not "fix" them by weakening the tests; ask Bahaa which pack/xlsx version he runs.

## Git and secrets
- `main` auto-deploys (Cranl). NEVER push to `main`. Work on your own branch; merge only with Bahaa's OK.
- Never commit keys. `ANTHROPIC_API_KEY` lives in the repo-root `.env` (git-ignored). `demo/.env` is tracked and must be untracked and its secrets rotated before the repo goes public.
- Freeze is 14:00 (bug fixes only), submission 14:45, hard deadline 15:00.
