# Wafy Chase

A proposal from Bahaa for the team. Route: **Chase**. Nothing here is final until the team agrees.

Wafy reads what a client sent this week, closes what a document proves to the penny, and asks a person about the rest. It asks the client as little as possible.

## Read in this order

| File | What it answers |
|---|---|
| [proposal/01-problem.md](proposal/01-problem.md) | What is wrong with chasing clients today |
| [proposal/02-solution.md](proposal/02-solution.md) | What Wafy does about it, and the rules it never breaks |
| [proposal/03-plan.md](proposal/03-plan.md) | What is built, what is left before 15:00, who does what |
| [proposal/04-open-questions.md](proposal/04-open-questions.md) | Known gaps and decisions the team must make |

## Run it

Needs Python 3.11 or later, `pdftotext` and `tesseract`. No Python packages.

Install them first: `brew install poppler tesseract` (macOS) or `sudo apt install poppler-utils tesseract-ocr`. Without them PDF statements and receipt photos are not read: Larkhall's receipts question stays one item instead of five (`q3a` to `q3e`) and three chase tests fail. If you ran before installing, delete `out/.cache` once.

```sh
# 1. Unzip the Keane & Keith pack into ./pack (it is git-ignored)
# 2. Optional: put ANTHROPIC_API_KEY=<your key> in ./.env (git-ignored)
python3 -m wafy.app --port 8010      # then open http://127.0.0.1:8010/
python3 -m unittest discover -s wafy/tests
```

Sign in as Fiona or Tom. Set `WAFY_PASSCODE` to require a team passcode (do this on any hosted copy).

Without a key the app still runs: routing and wording fall back to code templates.

## Where things are

| Path | What it holds |
|---|---|
| `chase.py` | Finds what is missing, matches replies to items, clears on an exact penny match |
| `agents.py` | The six steps: Finder, Researcher, Triage, Writer, Checker, Reader |
| `app.py` | The local web app and the full audit view (`/detail`) |
| `ui.py` | The chase screen: flow, decision cards, message draft |
| `team.py` | Sign-in and roles (Fiona reviews, Tom keeps the books), the calls Wafy places to them through the ElevenLabs voice agent, and the Books page |
| `readers.py`, `docs.py` | Read CSV, PDF and photo files. No model reads a figure |
| `close.py`, `rules/` | Earlier work on closing a VAT quarter; the chase screen reuses its readers |
| `n8n/` | The test-send workflow (Telegram, our own phone only) |
| `tests/` | 22 tests |
