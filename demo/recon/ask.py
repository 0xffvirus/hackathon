"""Write the voice page: pick an ask, talk to the ElevenLabs agent about it.

The page must be served over HTTPS (or localhost) for the microphone to work.
It is self-contained apart from the widget script: the Wafy tokens, fonts and logo
are inlined from recon/assets (synced from brand/ by brand/sync_demo.py).
"""

from __future__ import annotations

import html
import json
import os
from datetime import date
from pathlib import Path

from recon import assets
from recon.data import load_bank
from recon.money import fmt
from recon.store import read_results

DEFAULT_AGENT_ID = "agent_4001m918tzwnfaj901z2d9t5nkej"
WIDGET_SRC = "https://unpkg.com/@elevenlabs/convai-widget-embed@0.27.1"  # pinned: a new release cannot break the demo

# voice/test.html: one fixed line from the practice set (B003), so the call can be tried with no run.
TEST_ASK = {
    "line_id": "B003",
    "question": "I've got a payment of £25,393 to Ashcombe Digital on the 28th of January that I can't match "
                "to anything in the books. Do you know what it was for?",
    "date": "2026-01-28",
    "description": "ASHCOMBE DIGITAL",
    "amount": "£25,393.00",
}
TEST_NOTE = ("A fixed test line, no run needed. For the real questions from a run, use "
             "<code>recon ask</code>, which writes <code>index.html</code> here.")

CSS = """
:root { --page-max: var(--content-max); }
main { padding-block: var(--space-16) var(--space-32); }
.call, .others, .note { max-width: calc(var(--reading-max) + var(--space-32)); margin-inline: auto; }
.kicker { display: flex; flex-wrap: wrap; align-items: center; gap: var(--space-3);
  color: var(--color-text-secondary); font-size: var(--fs-meta); font-weight: 500; }
.kicker .fig { color: var(--color-text); font-weight: 600; }
h1 { font-size: var(--fs-section); line-height: 1.05; letter-spacing: var(--tracking-tight); margin-top: var(--space-5); text-wrap: balance; }

.line { display: grid; grid-template-columns: minmax(0, 1fr) auto; align-items: center; gap: var(--space-6);
  margin-top: var(--space-10); padding: var(--space-6) var(--space-8);
  background: var(--color-surface); border: 1px solid var(--color-border); border-radius: var(--radius-card); }
.line__meta { color: var(--color-text-secondary); font-size: var(--fs-meta); font-variant-numeric: tabular-nums; }
.line__meta b { color: var(--color-text); font-weight: 600; }
.line__payee { font-size: var(--fs-card); font-weight: 700; line-height: 1.2; margin-top: var(--space-1); overflow-wrap: anywhere; }
.line__amount { font-size: var(--fs-subsection); font-weight: 700; letter-spacing: var(--tracking-tight);
  font-variant-numeric: tabular-nums; white-space: nowrap; text-align: end; }
.line__amount small { display: block; color: var(--color-text-secondary); font-size: var(--fs-label); font-weight: 500;
  letter-spacing: 0; text-transform: uppercase; letter-spacing: var(--tracking-label); }

.ask { margin-top: var(--space-4); padding: var(--space-8); background: var(--color-ask-soft); border-radius: var(--radius-card); }
.ask__label { display: flex; align-items: center; gap: var(--space-2); color: var(--color-ask); font-size: var(--fs-meta); font-weight: 600; }
.ask__label svg { width: 20px; height: 20px; flex: none; }
.ask__q { margin: var(--space-4) 0 0; font-size: var(--fs-subsection); font-weight: 500; line-height: 1.35;
  letter-spacing: -0.01em; color: var(--color-text); quotes: "\\201C" "\\201D"; }
.ask__q::before { content: open-quote; }
.ask__q::after { content: close-quote; }

.steps { list-style: none; margin: var(--space-8) 0 0; padding: 0; display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: var(--space-6); }
.steps li { color: var(--color-text-secondary); font-size: var(--fs-meta); counter-increment: step; }
.steps li::before { content: counter(step); display: inline-grid; place-items: center; width: 28px; height: 28px;
  margin-bottom: var(--space-2); border-radius: var(--radius-pill); border: 1px solid var(--color-border-control);
  color: var(--color-text); font-weight: 600; font-variant-numeric: tabular-nums; }
.steps b { display: block; color: var(--color-text); font-weight: 600; }

.others { margin-top: var(--space-16); }
.others[hidden] { display: none; }
h2 { font-size: var(--fs-card); line-height: 1.2; }
.others p.lead { color: var(--color-text-secondary); font-size: var(--fs-meta); margin-top: var(--space-1); }
.others ul { list-style: none; padding: 0; margin: var(--space-5) 0 0; display: grid; gap: var(--space-3); }
.others li:has(> button[aria-pressed="true"]) { display: none; }
.others li button { width: 100%; min-height: 44px; text-align: start; cursor: pointer; font: inherit; color: inherit;
  display: grid; grid-template-columns: minmax(0, 1fr) auto; gap: var(--space-1) var(--space-6); align-items: baseline;
  padding: var(--space-5) var(--space-6); background: var(--color-surface); border: 1px solid var(--color-border);
  border-radius: var(--radius-card); transition: box-shadow var(--dur-hover) var(--ease), border-color var(--dur-hover) var(--ease); }
.others li button:hover { box-shadow: var(--shadow-hover); border-color: var(--color-border-control); }
.others li button:active { box-shadow: none; }
.others li button[aria-pressed="true"] { border-color: var(--color-ask); box-shadow: 0 0 0 1px var(--color-ask); }
.o-meta { color: var(--color-text-secondary); font-size: var(--fs-meta); font-variant-numeric: tabular-nums; }
.o-meta .o-id { color: var(--color-text); font-weight: 600; }
.o-payee { font-weight: 600; }
.o-amount { grid-row: 1 / 3; grid-column: 2; font-weight: 700; font-variant-numeric: tabular-nums; white-space: nowrap; }
.o-q { grid-column: 1 / -1; color: var(--color-text-secondary); font-size: var(--fs-meta); margin-top: var(--space-2);
  display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; }
.o-go { grid-column: 1 / -1; color: var(--color-ask); font-size: var(--fs-meta); font-weight: 600; margin-top: var(--space-2); }
.note { margin-top: var(--space-12); color: var(--color-text-secondary); font-size: var(--fs-meta); }
.note code, .empty code { font-size: 0.95em; background: var(--color-surface-subtle); padding: 2px var(--space-2); border-radius: var(--radius-pill); }
.empty { max-width: calc(var(--reading-max) + var(--space-32)); margin: var(--space-6) auto 0; color: var(--color-text-secondary); }

@media (max-width: 767px) {
  main { padding-block: var(--space-8) var(--space-32); }
  .line { grid-template-columns: minmax(0, 1fr); gap: var(--space-3); padding: var(--space-5); margin-top: var(--space-8); }
  .line__amount { text-align: start; order: 2; }
  .line__amount small { display: none; }
  .ask { padding: var(--space-6) var(--space-5); }
  .steps { grid-template-columns: minmax(0, 1fr); gap: var(--space-4); margin-top: var(--space-6); }
  .steps li { display: grid; grid-template-columns: 28px minmax(0, 1fr); column-gap: var(--space-3); }
  .steps li::before { margin: 0; grid-row: 1 / 3; }
  .others li button { padding: var(--space-4) var(--space-5); }
  .topbar__end { display: none; }
}
"""

MIC = ('<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" '
       'stroke-linejoin="round" aria-hidden="true"><rect x="9" y="3" width="6" height="11" rx="3"/>'
       '<path d="M5 11a7 7 0 0 0 14 0"/><path d="M12 18v3"/></svg>')

PAGE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<style>{css}</style>
</head>
<body>
<header class="topbar"><div class="wrap"><div class="topbar__pill">
{brand}
<span class="topbar__tag">Prove it or ask</span>
<span class="topbar__end">{header_end}</span>
</div></div></header>
<main class="wrap">
  {items}
</main>
<script type="application/json" id="asks">{asks_json}</script>
<script>
  const asks = JSON.parse(document.getElementById('asks').textContent);
  const agentId = {agent_id_json};
  function show(i) {{  // copy the picked line's already-escaped text into the card
    const b = document.querySelectorAll('li button')[i];
    if (!b) return;
    for (const k of ['id', 'date', 'payee', 'amount', 'q']) {{
      const from = b.querySelector('.o-' + k), to = document.getElementById('c-' + k);
      if (from && to) to.textContent = from.textContent;
    }}
    const pos = document.getElementById('c-pos');
    if (pos) pos.textContent = String(i + 1);
  }}
  function select(i) {{
    document.querySelectorAll('li button').forEach((b, j) => b.setAttribute('aria-pressed', String(i === j)));
    show(i);
    document.querySelectorAll('elevenlabs-convai').forEach(e => e.remove());
    const w = document.createElement('elevenlabs-convai');
    w.setAttribute('agent-id', agentId);
    w.setAttribute('dynamic-variables', JSON.stringify({{ line_id: asks[i].line_id, question: asks[i].question }}));
    document.body.appendChild(w);
  }}
  document.querySelectorAll('li button').forEach((b, i) => b.addEventListener('click', () => {{ select(i); window.scrollTo({{ top: 0, behavior: 'smooth' }}); }}));
  if (asks.length) select({start});
</script>
<script src="{widget_src}" async type="text/javascript"></script>
</body>
</html>
"""


def _day(iso: str) -> str:
    try:
        d = date.fromisoformat(iso)
    except (TypeError, ValueError):
        return iso
    return f"{d.day} {d:%b %Y}"


def _call(a: dict, pos: int, total: int) -> str:
    """The card for the line being asked about, rendered for the start line; the script swaps it on select."""
    e = html.escape
    return (
        '<section class="call" aria-labelledby="call-h">'
        '<p class="kicker"><span class="badge b-ask">ask</span>'
        f'<span>Question <span class="fig" id="c-pos">{pos + 1}</span> of <span class="fig">{total}</span></span></p>'
        '<h1 id="call-h">Wafy has one question about this payment.</h1>'
        '<article class="line" aria-label="The bank line">'
        f'<div><div class="line__meta">Bank line <b id="c-id">{e(a["line_id"])}</b> · <span id="c-date">{e(_day(a.get("date", "")))}</span></div>'
        f'<div class="line__payee" id="c-payee">{e(a.get("description", ""))}</div></div>'
        f'<div class="line__amount"><small>Amount</small><span id="c-amount">{e(a.get("amount", ""))}</span></div>'
        "</article>"
        '<div class="ask">'
        f'<div class="ask__label">{MIC}Asked by voice</div>'
        f'<p class="ask__q" id="c-q">{e(a["question"])}</p>'
        "</div>"
        '<ol class="steps">'
        '<li class="step"><b>Start the call</b>Use the button in the corner and allow the microphone.</li>'
        '<li class="step"><b>Answer in your own words</b>The agent reads your answer back to check it.</li>'
        '<li class="step"><b>A person approves</b>The answer waits in n8n. Nothing is recorded until then.</li>'
        "</ol>"
        "</section>"
    )


def build_page(asks: list[dict], agent_id: str, start: int = 0, *, title: str = "Wafy · Ask by voice",
               note: str = "") -> str:
    """The voice page. `note` is trusted HTML (our own copy), shown under the list."""
    e = html.escape
    start = max(0, min(start, len(asks) - 1)) if asks else 0
    if asks:
        rows = []
        for a in asks:
            rows.append(
                "<li><button type=\"button\" aria-pressed=\"false\">"
                f"<span class=\"o-meta\"><span class=\"o-id\">{e(a['line_id'])}</span> · "
                f"<span class=\"o-date\">{e(_day(a.get('date', '')))}</span> · "
                f"<span class=\"o-payee\">{e(a.get('description', ''))}</span></span>"
                f"<span class=\"o-amount\">{e(a.get('amount', ''))}</span>"
                f"<span class=\"o-q\">{e(a['question'])}</span>"
                "<span class=\"o-go\">Ask this one instead</span></button></li>"
            )
        others_hidden = " hidden" if len(asks) < 2 else ""
        items = (
            _call(asks[start], start, len(asks))
            + f'<section class="others" aria-labelledby="others-h"{others_hidden}>'
            + '<h2 id="others-h">Other open questions</h2>'
            + '<p class="lead">Lines Wafy could not prove from the books. Pick one to ask about it instead.</p>'
            + "<ul>" + "".join(rows) + "</ul></section>"
        )
        header_end = f"{len(asks)} open question{'s' if len(asks) != 1 else ''}"
    else:
        items = ('<section class="call"><h1>Nothing to ask.</h1></section>'
                 '<p class="empty">No open questions. Run <code>recon agent</code> first.</p>')
        header_end = "No open questions"
    if note:
        items += f'<p class="note">{note}</p>'

    def safe(value) -> str:  # JSON that cannot close or comment out the <script> it sits in
        return json.dumps(value).replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")

    asks_json = safe(asks)
    return PAGE.format(
        title=e(title),
        css=assets.styles(CSS),
        brand=assets.lockup(),
        header_end=e(header_end),
        items=items,
        asks_json=asks_json,
        agent_id_json=safe(agent_id),
        start=start,
        widget_src=WIDGET_SRC,
    )


def write_test_page(out: Path = Path("voice/test.html")) -> Path:
    """voice/test.html: the same page for one fixed line, with the default agent."""
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(build_page([TEST_ASK], DEFAULT_AGENT_ID, title="Wafy · Voice ask test", note=TEST_NOTE),
                   encoding="utf-8")
    return out


def collect_asks(run_dir: Path) -> list[dict]:
    bank = {b.line_id: b for b in load_bank(run_dir / "bank.csv")}
    asks = []
    for r in read_results(run_dir / "results.csv"):
        if r.status != "ask" or r.line_id not in bank:
            continue
        line = bank[r.line_id]
        asks.append({
            "line_id": r.line_id,
            "question": r.reason,
            "date": line.date.isoformat(),
            "description": line.description,
            "amount": fmt(line.amount_pence),
        })
    return asks


def run(run_dir: Path, line: str | None = None, out: Path = Path("voice/index.html"), agent_id: str | None = None) -> int:
    asks = collect_asks(run_dir)
    start = 0
    if line:
        ids = [a["line_id"] for a in asks]
        if line not in ids:
            print(f"ask: {line} is not an open question; open questions: {', '.join(ids) or 'none'}")
            return 1
        start = ids.index(line)
    agent_id = agent_id or os.environ.get("ELEVENLABS_AGENT_ID") or DEFAULT_AGENT_ID
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(build_page(asks, agent_id, start), encoding="utf-8")
    print(f"ask: wrote {out} with {len(asks)} question(s)")
    return 0
