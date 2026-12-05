<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="brand/logo/wafy-lockup-white.svg">
    <img src="brand/logo/wafy-lockup.svg" alt="Wafy (وفي)" width="360">
  </picture>
</p>

<h3 align="center">Prove it or ask.</h3>

<p align="center">Wafy chases a client's missing paperwork. It closes what a document proves to the penny, and asks the right person about the rest.</p>

<p align="center"><b>Live demo: <a href="https://wafy-imhpz6.cranl.net">wafy-imhpz6.cranl.net</a></b></p>

---

**Wafy (وفي)** is Arabic for "loyal" or "faithful". It records nothing it cannot prove, and when the proof is missing it asks the person who knows.

| | |
|---|---|
| Event, track | ALFRD Hackathon, London, 5 December 2026. Alfrd x Cognition "Agents in the Middle", with the ElevenLabs and n8n challenges |
| Route, level | **Chase**, level **2 with Level 3 touches** |
| Client | **Jordan Lee**, open quarter September to November |
| Live | https://wafy-imhpz6.cranl.net (choose Fiona or Jordan Lee, no password) |
| Showcase | yes |

## What it does

Wafy reads Jordan's raw bank lines, invoices and receipts, finds the gaps with rules in code, and drafts one message with the evidence behind each question. It then reads the replies (his AI assistant's email and his own voice note), calls Jordan about what only he can answer, runs the same checks again and hands Fiona, the accountant, the decisions it cannot prove.

## How it works

**The pipeline.** The same run reads the folder every time; a new file needs no code change.

```mermaid
flowchart TD
  raw[("Bank lines, invoices, receipts")] --> rules["Gap rules in code<br/>R1 to R4"]
  rules --> items["Open items<br/>each with its file and row"]
  items --> draft["One drafted message<br/>every amount checked against the items"]
  draft --> fiona1{"Fiona<br/>approve, edit, reject"}
  fiona1 -->|approved| n8n["n8n test send<br/>our own Telegram"]
  week[("This week's replies<br/>assistant email with 14 attachments,<br/>Jordan's voice note")] --> read["Read the replies<br/>ElevenLabs speech-to-text"]
  n8n -.-> week
  read --> check["Match each answer to an item<br/>check it against the bank"]
  items --> check
  check --> ring["Wafy calls Jordan<br/>ElevenLabs voice agent"]
  ring --> own["His answer saved on the item<br/>as his own words"]
  own --> rerun["Same checks run again"]
  rerun --> summary["Summary for Fiona<br/>what he said, before and after,<br/>what proof cleared"]
  summary --> fiona2{"Fiona decides<br/>what Wafy cannot prove"}
```

**What happens to one item.** Words move an item, but only a document clears it.

```mermaid
stateDiagram-v2
  [*] --> open: a gap rule finds it
  open --> cleared: a document matches to the penny
  open --> unverified: only the assistant answered
  open --> answered: Jordan answered himself
  open --> still_open: the reply proves nothing
  unverified --> answered: Jordan confirms on a call or in writing
  unverified --> conflict: Jordan says something different
  answered --> conflict: two answers disagree
  [*] --> needs_fiona: a request outside the engagement
  answered --> accepted: Fiona accepts
  conflict --> accepted: Fiona decides, with the bank evidence
  needs_fiona --> accepted: Fiona decides
  still_open --> open: asked again in the next message
  cleared --> [*]
  accepted --> [*]
```

**Who talks to whom.** Wafy calls the client only. Fiona gets a screen, never a call.

```mermaid
sequenceDiagram
  participant F as Fiona (accountant)
  participant W as Wafy
  participant A as Jordan's AI assistant
  participant J as Jordan (client)
  W->>F: Drafted message with the evidence
  F->>W: Approve
  W->>J: Message (test send through n8n to our own Telegram)
  A->>W: Email reply, 14 attachments
  Note over W: Marked unverified, the sender is not the client
  J->>W: Voice note
  Note over W: Transcribed, checked against the bank, conflict on the £3,000
  W->>J: Voice call about what only he can answer
  J->>W: His own words, on the call or typed
  Note over W: Same checks run again
  W->>F: Summary on screen and the decisions left
  F->>W: Accept or reject, with a note
```

Rules the code keeps:

1. Words never clear an item. Only a document that matches to the penny does.
2. An answer from the assistant is marked unverified until Jordan confirms it himself.
3. Two answers that disagree become a conflict, shown with the bank evidence, and Fiona decides.
4. Every amount Wafy writes or speaks comes from an item.
5. The same file delivered twice changes nothing.

## Check it yourself

Start from Fiona's query list, `clients/jordan-lee/email/25_2026-11-27_1125_fiona_query_list.eml`. Wafy finds her 4 questions from the raw files on its own, plus 16 more.

| Item | Rule | Expected status | Source to check |
|---|---|---|---|
| q1 £3,000 from J LEE, 6 Nov | R1: money in, no matching invoice | **conflict**, not booked. The assistant says client income, Jordan says his own savings, the bank supports Jordan | `clients/jordan-lee/bank/transactions-2026-11.json`, row 25, and the earlier `FPO J LEE SAVINGS POT` lines |
| q2 Grocers, takeaway, gym | R3: repeated personal-looking card spend | **unverified**: only the assistant answered | The three merchants' card lines in the bank files |
| q3 Parallax JL-2026-062, $4,000 | R2: invoice past due, not paid | **still open**: "in hand" is not a payment | `clients/jordan-lee/invoices/Invoices 2025-26.xlsx` and the Creekway FX statements |
| q4 Missing receipts | R4: business spend with no receipt | **still open** for what no PDF matches to the penny | The 14 PDFs on the assistant's email |
| q5 Limited company and contract review | Request in the reply | **needs Fiona**: outside the engagement | `this-week/jordan-lee/email/01_2026-12-01_0914_assistant_reply.eml` |

Jordan's voice note is `this-week/jordan-lee/whatsapp/WhatsApp Chat - Jordan Lee/00000004-AUDIO-2026-12-03-22-14-00.opus`.

In the app, sign in as Fiona and open **▶ Demo**: a nine-step tour that runs the real pipeline on a pack whose week starts empty. Every "Open" link shows the untouched source file at the row.

## Run it

Needs Python 3.11 or later, `pdftotext` and `tesseract` (`brew install poppler tesseract` or `sudo apt install poppler-utils tesseract-ocr`). No Python packages.

```sh
# 1. Unzip the Keane & Keith pack into ./pack (git-ignored)
# 2. Optional keys in ./.env (git-ignored):
#      ANTHROPIC_API_KEY=<your key>        wording and routing; without it, code templates
#      ELEVENLABS_API_KEY=<your key>       speech-to-text on the voice note; without it, the pack's transcript
#      ELEVENLABS_AGENT_ID=<your agent>    the voice call to Jordan
#      WAFY_SEND_WEBHOOK=<your n8n webhook> and N8N_SECRET=<your secret>   the test send to Telegram
python3 -m wafy.app --port 8010            # then open http://127.0.0.1:8010/
python3 -m unittest discover -s wafy/tests
```

Sign in as **Fiona** (accountant: decides and sends) or **Jordan Lee** (client: takes Wafy's call or types his own answer). The n8n workflow is in `wafy/n8n/`.

## Built today, reused, mocked

- **Built today:** everything in `wafy/`: the gap rules, reply matching, the conflict and scope checks, the readers for `.xlsx` and `.eml` attachments, the review screen, the client page, the call, the demo tour and the tests.
- **Reused:** the brand in `brand/`, the pitch in `pitch/`, and `demo/`, a bank reconciliation prototype written before the day. The submission does not run it.
- **Mocked:** the data is synthetic. A teammate plays Jordan on the call. Messages go only to our own Telegram chat; no real client is contacted and no money moves.

## Team

- **Musa** (lead): ElevenLabs speech-to-text and voice agent, n8n, prompts, video and submission.
- **Bahaa:** backend and logic: gap rules, reply matching, statuses, bank evidence, the call flow and the demo tour.
- **Ammar:** data and frontend: file readers, the review screen, evidence click-through, UK rule notes.

**How Devin was used.** Ammar wrote one prompt file per task and ran Devin on his own branch, one small ticket with a test each. Devin wrote the readers for the invoice register (`.xlsx`) and for the 14 attachments on the assistant's email (`wafy/readers.py`, `wafy/tests/test_readers_jordan.py`). A person read each report, ran the tests and merged the branch.

## Repo layout

```
wafy/         the submission: chase, gap rules, readers, app, demo tour, tests, n8n workflow
ICE.md        the plan for the day: pipeline, scope, expected results
brand/        identity: logo, tokens, fonts
pitch/        the pitch deck
demo/         earlier reconciliation prototype (not part of the run)
```

Credit: Keane & Keith synthetic data, Alfrd.
