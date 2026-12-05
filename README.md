<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="brand/logo/wafy-lockup-white.svg">
    <img src="brand/logo/wafy-lockup.svg" alt="Wafy (وفي)" width="360">
  </picture>
</p>

<h3 align="center">Prove it or ask.</h3>

<p align="center">Wafy reconciles the bank against the books. Each line is proved to the penny, or a person is asked.</p>

---

**Wafy (وفي)** is Arabic for "loyal" or "faithful". It is loyal to the numbers: it records no figure it cannot prove. It is loyal to the people: when the proof is missing, it asks the person who knows instead of guessing.

> **Before using this on 5 December:** the event page says "Start building your submission at the hackathon." Ask a mentor at 10:00 whether helper code written beforehand is allowed (prep kit question 4). If it is not, use this only as a reference and rebuild.

## What it does

1. Code matches the bank against the books.
2. A Claude agent proposes explanations, using tools that do every sum.
3. When nothing proves a line, an ElevenLabs voice agent asks the person who knows.
4. n8n holds each answer until a person approves.
5. Errors are planted on purpose, and the screen shows the score: caught, missed, false alarms.

## How it works

```mermaid
flowchart LR
  bank[("Bank lines")] --> match
  books[("Book entries")] --> match
  match["Match by code<br/>zero difference only"] -->|"left open"| agent
  agent["Claude agent<br/>tools do every sum"] -->|"proposed"| verify
  match -->|"cleared"| verify
  verify["Verify<br/>independent re-computation"] --> approve["A person approves<br/>recon approve"]
  agent -->|"nothing proves it"| ask["ElevenLabs voice agent<br/>asks the person who knows"]
  ask -->|"submit_answer"| n8n["n8n holds the answer<br/>until a person approves"]
  n8n -->|"approved"| rule["Rule saved<br/>e.g. a fee rule"]
  rule -->|"next run"| agent
  approve --> score["Score<br/>caught, missed, false alarms"]
```

The model never clears a line on its own word. The code checks every proposal, and a person approves what is recorded.

## The rules the code enforces

1. A line clears only on a zero difference computed by code, or a difference equal to an approved rule. Never on the model's word.
2. Nothing is recorded until a person approves: proposed matches in `recon approve`, voice answers through n8n.
3. Amounts are whole pence everywhere. No floats.
4. Any line still open when the agent stops becomes a question, whatever happens (crash, refusal, API failure).
5. The answer key is written before errors are planted and is only read by `recon score`.
6. A question spoken to a person, or a reason shown to an approver, carries no £ figure the tools did not show for that line.

## Quickstart

You need [uv](https://docs.astral.sh/uv/), Docker and Tailscale. Then:

```bash
make setup    # once per laptop: demo deps, plus a render venv in .render/ for the deck and brand files
cp demo/.env.example demo/.env && chmod 600 demo/.env   # fill in N8N_SECRET; ANTHROPIC_API_KEY is optional
make check    # read-only readiness check: tools, secrets, tests, n8n, funnel, voice page, git
make reset    # fresh practice set, offline run, voice page; prints the evidence page and the score
make up       # starts n8n, the voice page server, tailscale serve and the one-path funnel
```

Without an API key the agent uses an offline policy, so the whole loop runs with no key. `make run LIVE=1` uses Claude.

| Command | Does |
|---|---|
| `make setup` | Once per laptop: `uv sync` for the demo, a render venv in `.render/` and Playwright's Chromium if none is installed |
| `make check` | One-screen readiness check. Read-only. Exits non-zero on any FAIL |
| `make up` / `make down` | Start what is not running / turn off only what `make up` started. `ARGS=--dry-run` shows the plan |
| `make reset` | Known-good state for a recording. `ARGS=--keep-answers` keeps learned rules and answers |
| `make run` | `recon run` on the current data (offline unless `LIVE=1`) |
| `make voice` | Rebuild the voice page and print its tailnet URL |
| `make record` / `make video` | Record the screen (stops at 2:00), then trim, normalise and export 1080p, 120 s at most, with the brand's title and end cards |
| `make deck` / `make brand` | Build the pitch deck and the brand files |
| `make pack` | Clean zip in `dist/`: never `.env`, never `data/run` |
| `make test` | The demo's tests. No network or API key needed |

Only one path is public: the n8n submit webhook, through Tailscale Funnel, and it needs the shared secret. The n8n editor stays on this machine, and the voice page stays on the tailnet. `make check` proves both from the public internet.

More detail: [demo/README.md](demo/README.md) (commands and the voice loop), [demo/SPEC.md](demo/SPEC.md) (the contract) and [demo/n8n/README.md](demo/n8n/README.md) (the approval workflow).

## Repo layout

```
brand/        identity: logo, tokens.css, fonts, build.py
pitch/        the pitch deck and its build
demo/         the working demo: recon package, tests, n8n workflow, voice page
scripts/      demo-day scripts: preflight, up/down, reset, record, finish video, pack
00-our-plan/  the plans made before the day (PDF)
```

Practice data: DSIT spending over £25,000, January 2026 (Open Government Licence v3.0).

## Team

Built at the ALFRD Hackathon, London, 5 December 2026, for the Alfrd x Cognition track "Agents in the Middle", with the ElevenLabs and n8n challenges.

| | Role | |
|---|---|---|
| **Musa** (lead) | Voice agent, n8n workflow, video and pitch | Teaches generative AI at SDAIA Academy. VentureX finalist (top 20 of 1,600+) with an AI agent that settles receivables between companies. |
| **Bahaa** | Matching engine, independent check, Devin sessions | CTO of Raha Pay, a school-payments product. |
| **Ammar** | Data loading, planted errors and tally, evidence screen | KAUST AI finalist (top 100 of about 20,000). |
