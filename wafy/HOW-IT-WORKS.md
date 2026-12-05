# How Wafy works

A technical walk-through for the team. For the problem and the pitch, read [proposal/01-problem.md](proposal/01-problem.md) and [proposal/02-solution.md](proposal/02-solution.md).

## What it does, in one paragraph

An accounting firm cannot close a client's books until every payment on the bank statement has paperwork behind it. Today a bookkeeper chases the client for each missing receipt, by hand, and often asks things the firm already knows. Wafy reads the statements and everything the client sent this week, closes every payment a document proves **to the penny**, and for the rest it works out who to ask: the reviewer inside the firm, or the client, in one short message. The rule is **prove it or ask**.

## The three rules the code enforces

1. **Only a document clears an item.** The document total must equal the statement line exactly. Code does the comparison.
2. **Words never clear an item.** A typed reply, a voice note or a call with Wafy is attached to the item and sent to the reviewer.
3. **The model never produces a figure and never closes anything.** It only chooses who to ask and how to word it. Code checks both.

## The whole system

```mermaid
flowchart LR
  subgraph Inputs["Client pack (files)"]
    ST[Bank and card statements<br>CSV, PDF]
    QL[Firm's query list<br>XLSX]
    RP[This week's replies<br>chats, emails, photos, voice notes]
    BK[Last quarter's books<br>and working papers]
    UN[unified.jsonl<br>Ammar's single data file]
  end

  subgraph Wafy["Wafy (Python, no packages)"]
    RD[Readers<br>readers.py, docs.py]
    CH[Matcher<br>chase.py]
    AG[Six steps<br>agents.py]
    APP[Web app<br>app.py, ui.py, team.py]
  end

  subgraph Outside["Outside services"]
    LLM[Claude Sonnet<br>routes and words only]
    EL[ElevenLabs voice agent<br>asks one question]
    N8N[n8n workflow<br>test send to our own Telegram]
  end

  ST --> RD
  QL --> RD
  RP --> RD
  BK --> AG
  RD --> CH --> AG --> APP
  UN --> APP
  AG <--> LLM
  APP <--> EL
  APP --> N8N
  APP --> F[Fiona, reviewer]
  APP --> T[Tom, bookkeeper]
```

Tools used for reading: `pdftotext` for PDFs and `tesseract` for photos. Both run locally, and their output is cached by file hash in `out/.cache`.

## The six steps

Each run goes through six steps. Four are plain code; two use the model, and a code step checks the model's output.

```mermaid
flowchart TD
  A[1. Finder · CODE<br>payments with no document,<br>including ones not on the firm's list] --> B[2. Reader · CODE<br>match each reply to an item]
  B --> C{Document total equals<br>the line, to the penny?}
  C -- yes --> D[Cleared<br>with a link to the source line]
  C -- no --> E[3. Researcher · CODE<br>what the firm already holds:<br>last quarter, working papers, profile]
  E --> G[4. Triage · AI<br>ask the client, or send to the reviewer?]
  G --> H{5. Checker · CODE<br>does the cited record exist?}
  H -- no --> I[Route dropped:<br>item stays with the client]
  H -- yes --> J[Proposed to the reviewer<br>with the evidence]
  I --> K[6. Writer · AI<br>one message, at most 5 questions]
  K --> L{Checker · CODE<br>every amount in the message<br>is on an item?}
  L -- no --> M[Message dropped,<br>code template used]
  L -- yes --> N[Draft shown to the team]
```

| Step | File and function | Done by |
|---|---|---|
| Finder | `chase.items_for` | code |
| Reader | `chase.apply_replies` | code |
| Researcher | `agents.research` | code |
| Triage | `agents.triage` | model |
| Writer | `agents.write_message` | model |
| Checker | `agents._valid_route`, `agents._figures_ok` | code |

Model replies are cached by a hash of the input, so a rerun gives the same result. Without an API key the app still runs: routing and wording fall back to code templates.

## The life of one item

```mermaid
stateDiagram-v2
  [*] --> Open: payment has no document
  Open --> Cleared: a document matches to the penny (code)
  Open --> Proposed: the firm's own records explain it (model routes, code checks)
  Open --> Asked: goes in the message to the client
  Open --> Conflict: two different answers
  Open --> Unverified: answer from someone who is not the client contact
  Asked --> Cleared: client sends a matching document
  Asked --> Open: client replies in words only
  Proposed --> Decided: Fiona accepts or rejects
  Conflict --> Decided: Fiona chooses
  Unverified --> Decided: Fiona chooses
  Cleared --> [*]
  Decided --> [*]
```

There is no arrow from words to Cleared. That is the trust rule.

## People and roles

Sign-in is a signed cookie (`wafy_user=<member>.<HMAC>`), with an optional team passcode. The server checks the role on every action.

| Member | Role | Can do |
|---|---|---|
| Fiona | Reviewer | Decide on items, send the test message |
| Tom | Bookkeeper | Send the test message; sees decisions read-only |

Tom calling `/decide` gets a 403 from the server, not just a hidden button.

## A call from Wafy

When an item needs a person, Wafy "calls" the right team member inside the platform. The voice agent asks one question and nothing else.

```mermaid
sequenceDiagram
  participant W as Wafy app
  participant P as Fiona or Tom (browser)
  participant E as ElevenLabs agent
  participant S as Server (/call)

  W->>P: Ringing card: "Wafy is calling about £X"
  P->>E: Answer (voice or text)
  Note over P,E: Only three values are sent:<br>line_id, question, channel
  E->>P: Asks the one question
  P->>E: Answers in their own words
  P->>S: Transcript posted
  S->>S: Saved to out/calls.json<br>status is NOT changed
  S->>P: Quote shown on the item:<br>"on a call with Wafy · words, not proof"
```

Who gets called: Fiona for conflicts and unverified answers; Tom for payments Wafy found that are not on his list.

## Sending the message

```mermaid
sequenceDiagram
  participant U as Fiona or Tom
  participant A as Wafy app (/send)
  participant N as n8n webhook
  participant T as Our own Telegram

  U->>A: Send a test
  A->>A: Role check
  A->>N: POST message + shared secret header
  N->>N: Reject if the secret is wrong (403)
  N->>T: Deliver to the team's test chat
  A->>U: "Sent to our phone at HH:MM. Test only."
```

Nothing is sent to a real client. The only destination is an account the team controls.

## The Books page

Uses Ammar's `unified/data/unified.jsonl` (12,595 records, every source file in one shape). For each client it shows bank lines, messages and documents next to Wafy's items, with:

- money in and money out, added in whole pence by code;
- a status for each line, taken only from Wafy's own checks (otherwise "On the statement");
- a link from every row to its source file and line;
- filters, search, sorting and a CSV download.

Worked examples from the pack are excluded.

## Where it runs

```mermaid
flowchart LR
  GH[GitHub<br>branch cranl-deploy] -->|Dockerfile build| CR[CranL, Frankfurt<br>wafy-imhpz6.cranl.net]
  CR -->|HTTPS + secret| FN[Tailscale funnel<br>port 8443]
  FN --> N8[n8n on Bahaa's laptop]
  N8 --> TG[Telegram test chat]
  CR <--> EL[ElevenLabs agent]
  CR <--> AN[Anthropic API]
```

- The image is `python:3.13-slim` plus `poppler-utils` and `tesseract-ocr`. No Python packages.
- Keys are set as environment variables on the host and are never in the image.
- Decisions and call records live on the server's disk and reset on a redeploy.
- The send step only works while the laptop and n8n are running.

## What is real, and what is not

| Part | State |
|---|---|
| Finding, matching, clearing, routing, checking | Real, runs on the pack, covered by 27 tests |
| Data | Synthetic pack from the organisers |
| ElevenLabs voice agent | Real; the agent itself was set up before the event |
| Sending | Real, but to our own Telegram only |
| UK rule notes on decision cards | Written for the demo; need a qualified person to check |

## Files

| Path | What it holds |
|---|---|
| `chase.py` | Finder, Reader, the penny match |
| `agents.py` | Researcher, Triage, Writer, Checker |
| `readers.py`, `docs.py` | CSV, XLSX, PDF and photo readers |
| `app.py` | Web server and routes |
| `ui.py` | Chase screen, decision cards, message draft |
| `team.py` | Sign-in, roles, calls, Books page |
| `n8n/` | The test-send workflow |
| `tests/` | 27 tests |
