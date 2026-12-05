# Ammar's tasks (from the team plan, pasted 5 Dec) and status at ~13:00
| Time | Task | Status |
|---|---|---|
| 12:45-13:10 | File readers with Devin: `.eml` attachments (14 on the assistant's email) and `Invoices 2025-26.xlsx`; hand both to Bahaa | NOT DONE. `unified/` only records attachment NAMES and skips the xlsx. Devin task written: `scratchpad/devin/d1.md`; blocked until Ammar trusts the folder in Devin |
| 13:10-13:20 | Check the rules' items match Fiona's 4 real questions (Jordan) | DONE, verified: `wafy` gives jordan-lee-q1..q4 and their text equals the 4 queries in the query list (q1 conflict, q2 unverified, q3 acknowledged, q4 unverified) |
| 13:20-14:05 | Review screen: items with status badge, click -> evidence (bank row, file, line) + answers, approve/edit/reject calling Bahaa's API | PARTLY EXISTS in Bahaa's `wafy/ui.py` + `app.py` (`POST /decide`, 2 buttons per card, `/detail`, `/raw`, `/file`). Missing: an `edit` action, and a check that every card shows file+line. Extend his screen, do not rebuild |
| 14:05-14:20 | Connect screen to real API, fix what breaks | Not started |
| 14:20-14:40 | Help record: drive the screen while Musa narrates | Not started |
| side | Bahaa's tests on my machine | 19/22 pass; 3 fail (Larkhall Q3 not split into q3a-e). Waiting for Bahaa: do they pass for him, which pack? |

## How I use Devin (me = brain, Devin = arm)
- I write one prompt file per task (`scratchpad/devin/dN.md`), Devin runs `devin -p --permission-mode smart --prompt-file dN.md` inside `hackathon/` on branch `ammar`, commits, never pushes. I read its report, run the tests once, and push `ammar` myself.
- One-time step by Ammar: in Terminal run `cd ~/Desktop/Hackthon/hackathon && devin`, accept "Trust this folder", exit. (Devin refuses untrusted folders; I will not turn that check off.)

# Ammar's plan (follows Bahaa's `wafy/proposal/03-plan.md`). Branch: `ammar`. Devin codes, Claude plans.

## Rules
- Work only on `ammar`. `git fetch && git merge origin/main` before each Devin task. Never push `main` (Cranl deploys it).
- Devin: `cd ~/Desktop/Hackthon/hackathon && git checkout ammar && devin`. Give ONE task per session, from the list below.
- Freeze 14:00: after that only bug fixes. Money stays integer pence; the model never makes a figure.

## 12:45-13:15 (before team sync)
1. Run Bahaa's app on my machine (brew install poppler tesseract is running; then `python3 -m wafy.app --port 8010` and the unit tests). Two tests failed and one errored in the first run (no tesseract/pdftotext); re-run and report any left.
2. Read `wafy/proposal/` and note objections for 13:15 (my notes: our old query-list had 16 items but Bahaa's Finder says Larkhall alone has 17 open: both can be true, his counts statement gaps).
3. UK rule notes (my 13:30 task): check each `RULE_NOTES` line against gov.uk/HMRC pages and mark it OK / reword. Draft, to be verified: deposit 30 days England = Housing Act 2004; float not an expense; "wholly and exclusively" (HMRC BIM); owner money in = capital introduced. Rule: do not state a rule we have not checked.

## 13:15-14:00 Devin tasks (pick in order, each on branch ammar, small PRs to ammar only)
- D1 Telegram test send: confirm the n8n workflow `wafy/n8n/` sends the drafted message to our own Telegram chat (label "TEST ONLY"); show the send log in the screen. No real client is ever messaged.
- D2 Fresh-folder proof: copy a `this-week/` client into a new folder with a renamed layout and prove `wafy.app` handles it with no code change; save the before/after run log (the Works-5 evidence).
- D3 Idempotency proof: run import twice, assert identical items; add one test.
- D4 Jordan: confirm the £3,000 shows both answers side by side and the assistant's email is "unverified"; screenshot for the video.
- D5 Missing-statement items for Marram (PVA Oct) and Hughes (CIS) if Finder lacks them.

## 13:45-14:00 me
- Ask one Alfrd/Keane & Keith-minded person in the room what they would change; write their exact words in README "Showcase" (Value 5 needs a real quote; do not invent).
- Check README "Already existed before 10:00" lists `demo/`, `brand/`, `pitch/` and `wafy/close.py` earlier work, with Bahaa and Musa.

## After 14:00
- 14:00 freeze, 14:30 record (Musa), 14:45 submit. I do: final run on a clean clone, secrets scan (rotate N8N_SECRET, untrack `demo/.env`), merge `ammar` -> `main` only with Bahaa's OK.
