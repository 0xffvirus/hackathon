# Spec: prove-it-or-ask reconciliation demo

## Objective

A reusable demo of the team's strategy: match bank lines against the books by code, let a Claude agent resolve what is left with tools that do all the arithmetic, ask a person by voice when nothing proves a line, hold every answer in n8n until a person approves, and score the run against planted errors.

It must run end to end on practice data today, and adapt to the data revealed on 5 December by editing `config.json` only.

Users: the three-person team (Musa: voice and n8n, Bahaa: matcher and agent, Ammar: data, tally, evidence screen).

## Rules that shape the design

1. A line clears only on a zero difference computed by code, or a difference equal to an approved rule. Never on the model's word.
2. Nothing is recorded until a person approves: proposed matches in `recon approve`, voice answers through n8n.
3. Amounts are integer pence everywhere. No floats.
4. Any line still open when the agent stops becomes `ask`, whatever happens (crash, refusal, API failure).
5. The answer key is written before errors are planted and is only read by `recon score`.
6. A question spoken to a person or a reason shown to an approver carries no £ figure the tools did not show for that line.

## Commands

All from `demo/`, via `uv run recon <command>`. The run directory defaults to `data/run`.

| Command | Does |
|---|---|
| `recon plant --source data/source/dsit-jan-2026.csv --rows 20 --seed 7` | Builds a practice set: `books.csv`, `bank.csv`, `answer_key.csv`; clears the previous run's state |
| `recon import` | On the day: converts the organisers' files into `books.csv` and `bank.csv` using `config.json`; clears the previous run's state |
| `recon match` | Exact matches → `results.csv` (cleared lines plus every other line as `open`) |
| `recon agent [--offline]` | Resolves open lines with Claude (or a deterministic fallback) → `results.csv`, `agent_log.jsonl`, `asks.json` |
| `recon verify [--final]` | Independent re-computation; exits 1 on any mismatch; `--final` also fails on any line still open |
| `recon approve` | Terminal y/n for proposed matches; lists and approves voice answers held in n8n |
| `recon ask [--line ID]` | Writes `voice/index.html` for one ask |
| `recon score` | Caught / missed / false alarms → `score.json` |
| `recon report` | `evidence.html`: every line, its status, its source rows, the tally |
| `recon run [--offline]` | match → agent → verify --final → score → report |

## Files in the run directory

| File | Columns / shape | Written by |
|---|---|---|
| `books.csv` | `book_id,date,supplier,amount_pence,ref` (date ISO `YYYY-MM-DD`) | plant / import |
| `bank.csv` | `line_id,date,description,amount_pence` | plant / import |
| `answer_key.csv` | `id,side,expected,expected_book_ids` — `side` is `bank` or `books`; one row for every bank line and every book entry; `expected_book_ids` is `;`-joined | plant |
| `results.csv` | `line_id,status,book_ids,diff_pence,rule_id,reason,source` — `status` is `open`, `cleared`, `proposed` or `ask`; `source` is `match`, `agent`, `offline` or `harness` | match, agent |
| `rules.json` | `[{"rule_id","kind","match_text","amount_pence","note","source"}]` — `kind` is `fee` | approve / hand-edited |
| `asks.json` | `[{"line_id","question"}]` | agent |
| `approvals.csv` | `line_id,signature,decision,approver,at` — `signature` is `line|books|rule|diff`, so a decision covers that exact proposal only; a rejected one is refused on later runs | approve |
| `answers.json` | voice answers decided in n8n: line, answer, conversation, decision, approver | approve |
| `agent_log.jsonl` | one JSON object per model message or tool call | agent |
| `score.json`, `evidence.html` | | score, report |

## Error types planted

| `expected` | Planted how | Correct outcome |
|---|---|---|
| `clean` | Bank copy of the book entry | `cleared` by match |
| `duplicate` | A second bank line identical to another | not cleared (`ask`) |
| `fee` | Bank amount = book amount + a fee (£5–£25) | not cleared; `proposed` only with a fee rule |
| `wrong_name` | Bank description uses a variant of the supplier name | `proposed` with the right book |
| `date_shift` | Bank date 8–20 days later | `proposed` with the right book |
| `bundled` | One bank line pays two book entries; their own bank lines removed | `proposed` with both books |
| `unprovable` | A bank line with no book entry at all | `ask` |
| `missing` (books side) | A book entry with no bank line | book left unmatched |

## Interfaces (Python, package `recon`)

```python
# money.py
def parse_amount(text: str) -> int          # "£1,234.56", "-12.30", "(12.30)", "1234", latin-1 "£" → pence
def fmt(pence: int) -> str                  # 123456 → "£1,234.56"

# data.py
@dataclass(frozen=True) class BookEntry: book_id: str; date: date; supplier: str; amount_pence: int; ref: str
@dataclass(frozen=True) class BankLine:  line_id: str; date: date; description: str; amount_pence: int
def load_books(path) -> list[BookEntry]
def load_bank(path) -> list[BankLine]
def write_books(path, rows) / write_bank(path, rows)
def normalize_name(s: str) -> str           # lowercase, drop punctuation and ltd/limited/plc/llp/inc/uk, collapse spaces
def name_similarity(a: str, b: str) -> float  # 0..1 on normalized names
def import_source(path, spec: dict) -> list[dict]  # spec from config.json: encoding, date_format, columns map

# store.py
@dataclass class Result: line_id: str; status: str; book_ids: list[str]; diff_pence: int; rule_id: str; reason: str; source: str
@dataclass class Rule: rule_id: str; kind: str; match_text: str; amount_pence: int; note: str; source: str
def read_results(path) -> list[Result]; def write_results(path, results)
def load_rules(path) -> list[Rule]; def save_rules(path, rules)
def rule_applies(rule, line: BankLine, diff_pence: int) -> bool  # kind fee: match_text in description (case-insensitive) and diff == amount

# Each command module exposes run(run_dir: Path, **options) -> int (exit code). cli.py wires argparse.
```

## Project structure

```
demo/
  config.json         column mappings for import, settings
  recon/              the package (one module per command, plus money, data, store, tools)
  tests/              pytest, one file per module
  data/source/        raw practice files (DSIT spending, Open Government Licence v3.0)
  data/run/           generated, git-ignored
  n8n/                importable workflow JSON and its README
  voice/              the widget page served over HTTPS for microphone access
```

## Code style

Python 3.12, standard library first, type hints, dataclasses, no frameworks. Small pure functions; side effects only in `run()` functions. Read and write CSV with the `csv` module.

## Testing

`uv run pytest` must pass with no network and no API key. The agent is tested through its tool functions and the offline fallback; the live Claude run is checked by hand. Each module has its own test file.

## Boundaries

- Always: keep the six rules above; keep `uv run pytest` green; keep secrets in `.env` only.
- Ask first: anything public-facing (Tailscale Funnel, sharing the ElevenLabs agent), spending credits in bulk.
- Never: commit any env file other than `demo/.env`, or put a key in any other file; let the model's output clear a line without the code check; read `answer_key.csv` outside `score`.
- Team decision (5 December): `demo/.env` is committed so every teammate can run the demo. That is safe only while the GitHub repo is private (`make check` fails otherwise). Rotate `N8N_SECRET` in n8n and ElevenLabs after the event.
