# Prove it or ask: reconciliation demo

Code matches the bank against the books. A Claude agent works through what is left with tools that do every sum. When nothing proves a line, a voice agent asks the person who knows. n8n holds each answer until a person approves. A score shows the errors caught, missed and falsely flagged.

> **Before using this on 5 December:** the event page says "Start building your submission at the hackathon." Ask a mentor at 10:00 whether helper code written beforehand is allowed (prep kit question 4). If it is not, use this only as a reference and rebuild.

The plan behind it: [00-our-plan/voice-agent-demo-plan.pdf](../00-our-plan/voice-agent-demo-plan.pdf).

## Run it in two minutes (no API key needed)

```bash
cd demo
uv sync
uv run recon plant            # 20 practice lines from real DSIT spending, 7 planted errors
uv run recon run --offline    # match → agent (offline policy) → verify → score → report
open data/run/evidence.html   # or: python3 -m http.server -d data/run 8001
```

## Run it with Claude

```bash
cp .env.example .env          # add ANTHROPIC_API_KEY
uv run recon run              # Claude Opus 5.5 at low effort, 4 lines in parallel
uv run recon approve          # y/n on each proposed match
```

Without a key, `recon agent` says so and uses the offline policy. If the API rejects the key mid-run, it switches to the offline policy and says so.

## The voice loop

1. `uv run recon ask` writes `voice/index.html` with every open question, phrased the way a colleague would say it. (`voice/test.html` is a fixed test line that needs no run.)
2. Serve it over HTTPS (the microphone needs it):
   `python3 -m http.server -d voice 8002` and `tailscale serve --bg --https=9443 http://127.0.0.1:8002` (tailnet only), then open `https://<machine>.<tailnet>.ts.net:9443`.
3. Pick a line, start the call, answer. The agent reads the answer back, then calls `submit_answer`, which posts to n8n.
4. n8n replies at once ("recorded, pending approval") and waits. Nothing is recorded yet.
5. `uv run recon approve --answers-only` lists the waiting answers and approves or rejects each through n8n. Approving one can save a fee rule.
6. `uv run recon run` again: the rule now explains the fee, and the line is proposed instead of asked.

With a local n8n, ElevenLabs reaches the submit webhook through Tailscale Funnel, which exposes that one path publicly and nothing else: `tailscale funnel --bg --https=8443 --set-path=/webhook/recon/submit-answer http://127.0.0.1:5678/webhook/recon/submit-answer`. The ElevenLabs `submit_answer` tool points at `https://<machine>.<tailnet>.ts.net:8443/webhook/recon/submit-answer`; on n8n Cloud, change its URL to the Cloud production URL.

n8n setup on Cloud: [n8n/README.md](n8n/README.md). To rehearse without Cloud, `./n8n/local.sh` starts n8n in Docker, imports and publishes the workflow with the secret from `.env`, and prints the `N8N_BASE_URL` to use (`http://localhost:5678`). ElevenLabs cannot reach a local n8n, so locally you post answers with curl (the commands are in the n8n README) instead of speaking them. The ElevenLabs agent is "Wafy voice agent (rehearsal)" in Bahaa's ElevenLabs workspace. It introduces itself as Wafy; a pronunciation dictionary ("Wafy names") makes it say wah-FEE.

## On the day

1. Put the organisers' files in `data/source/`.
2. Edit the `books` and `bank` sections of `config.json` (path, encoding, date format, column names). `sign: auto` treats each file's usual direction as positive, so refunds stay negative and cannot clear against an invoice.
3. `uv run recon import`, then `uv run recon run`.
4. No answer key comes with real data: plant errors in a copy (Ammar), or skip `score`.

If the task is not bank against books, keep the loop and change the rules: `match.py` (what counts as exact), `tools.py` (what the agent may look at), and the agent's system prompt in `agent.py`.

## Commands

| Command | Does |
|---|---|
| `recon plant [--rows 20 --seed 7]` | Practice set: `books.csv`, `bank.csv`, `answer_key.csv` |
| `recon import` | The organisers' files → `books.csv`, `bank.csv` (via `config.json`) |
| `recon match` | Exact matches by code |
| `recon agent [--offline]` | Claude (or the offline policy) proposes or asks for each open line |
| `recon verify` | Independent re-computation; exit 1 on any mismatch |
| `recon approve [--answers-only]` | Approve proposals; approve voice answers held in n8n |
| `recon ask [--line B007]` | Voice page for the open questions |
| `recon score` | Caught, missed, false alarms |
| `recon report` | `evidence.html` |
| `recon run [--offline]` | match → agent → verify → score → report |

Everything lands in `data/run/` (git-ignored). `--run-dir` points elsewhere.

## The rules the code enforces

- A line clears only on a zero difference computed by code, or one an approved rule explains. `propose_match` re-computes and rejects anything else; `verify` checks again independently.
- Nothing is recorded until a person approves: proposals in `recon approve`, voice answers in n8n.
- Amounts are whole pence. Each agent's tools only work on the line it was given.
- A line the agent leaves open becomes a question, even if the agent crashes or the API fails (it then switches to the offline policy once and says so).
- A spoken question or a proposal's reason cannot contain a £ figure the tools never showed for that line.
- An approval covers that exact proposal (line, books, rule, difference). If a re-run proposes something different, you are asked again; a rejected proposal is refused on every later run.
- `plant` and `import` clear the previous run's rules, approvals and answers, so practice state never leaks into real data.

## Tests

```bash
uv run pytest -q
```

No network or API key needed. The live Claude run and the voice call are checked by hand.

## Layout

```
SPEC.md          the contract: commands, files, interfaces
config.json      column mappings for import
recon/           one module per command, plus money, data, store, tools
tests/           pytest
data/source/     DSIT spending over £25,000, January 2026 (Open Government Licence v3.0)
n8n/             importable workflow and its setup notes
voice/           the voice page
```
