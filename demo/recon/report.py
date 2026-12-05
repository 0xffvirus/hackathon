"""evidence.html: the tally, every bank line with its status and source rows, unmatched books.

One self-contained file: the Wafy tokens, fonts and logo are inlined from recon/assets
(synced from brand/ by brand/sync_demo.py), so it opens offline from anywhere.
"""

from __future__ import annotations

import json
from datetime import date, datetime
from html import escape
from pathlib import Path

from recon import assets
from recon.data import BookEntry, load_bank, load_books
from recon.money import fmt
from recon.store import Result, load_rules, read_results

CLAIMED = ("cleared", "proposed")
STATUS_ORDER = ("cleared", "proposed", "ask", "open")
# The data says "cleared"; the screen says what it means: proved to the penny by code.
STATUS_LABEL = {"cleared": "proved", "proposed": "proposed", "ask": "ask", "open": "open"}
STATUS_CHIP = {"cleared": "proved", "proposed": "waiting for approval", "ask": "need a person", "open": "open"}

CSS = """
:root { --page-max: calc(var(--content-max) + var(--space-32) * 2); }
main { padding-block: var(--space-12) var(--space-24); }
.muted { color: var(--color-text-muted); }
.nw { white-space: nowrap; }

/* Hero: the title on the left, the score on the right. */
.hero { display: grid; grid-template-columns: minmax(0, 5fr) minmax(0, 7fr); gap: var(--space-12); align-items: end; }
.hero--solo { grid-template-columns: minmax(0, 1fr); }
.kicker { color: var(--color-text-secondary); font-size: var(--fs-meta); font-weight: 600;
  text-transform: uppercase; letter-spacing: var(--tracking-label); margin-bottom: var(--space-3); }
h1 { font-size: var(--fs-section); line-height: 1.05; letter-spacing: var(--tracking-tight); font-weight: 700; text-wrap: balance; }
.meta { color: var(--color-text-secondary); font-size: var(--fs-meta); margin-top: var(--space-4); overflow-wrap: anywhere; }
.counts { display: flex; flex-wrap: wrap; gap: var(--space-2); margin-top: var(--space-6); }
.chip { display: inline-flex; align-items: baseline; gap: var(--space-2); padding: var(--space-2) var(--space-4);
  border-radius: var(--radius-pill); font-size: var(--fs-meta); font-weight: 500; white-space: nowrap; border: 1px solid transparent; }
.chip b { font-size: 1rem; font-weight: 700; font-variant-numeric: tabular-nums; }
.chip.b-proved { color: var(--color-proved); background: var(--color-proved-soft); }
.chip.b-proposed { color: var(--color-proposed); background: var(--color-proposed-soft); border-color: var(--color-proposed); }
.chip.b-ask { color: var(--color-ask); background: var(--color-ask-soft); }
.chip.b-open { color: var(--color-open); background: var(--color-open-soft); }

.tally { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr));
  background: var(--color-surface); border: 1px solid var(--color-border); border-radius: var(--radius-card); }
.tile { padding: var(--space-6) var(--space-8) var(--space-8); min-width: 0; }
.tile + .tile { border-inline-start: 1px solid var(--color-border); }
.tile .l { font-size: var(--fs-body); font-weight: 600; }
.tile .n { font-size: var(--fs-hero); font-weight: 700; line-height: 1; letter-spacing: var(--tracking-tight);
  font-variant-numeric: tabular-nums; margin: var(--space-4) 0 var(--space-3); white-space: nowrap; }
.tile .c { color: var(--color-text-secondary); font-size: var(--fs-meta); }
.tile.bad .n, .tile.bad .l { color: var(--color-error); }
.sub { color: var(--color-text-secondary); font-size: var(--fs-meta); margin-top: var(--space-4); }
.sub b { color: var(--color-text); font-weight: 600; font-variant-numeric: tabular-nums; }

/* Sections and tables */
section.block { margin-top: var(--space-16); }
h2 { font-size: var(--fs-subsection); letter-spacing: var(--tracking-tight); line-height: 1.2; margin-bottom: var(--space-2); }
.lead { color: var(--color-text-secondary); font-size: var(--fs-meta); margin-bottom: var(--space-6); }
.sheet { background: var(--color-surface); border: 1px solid var(--color-border); border-radius: var(--radius-card);
  padding: var(--space-2) var(--space-6); }
table { width: 100%; border-collapse: collapse; font-size: var(--fs-meta); line-height: 1.45; }
th, td { text-align: start; vertical-align: top; padding: var(--space-4) var(--space-3); }
th:first-child, td:first-child { padding-inline-start: 0; }
th:last-child, td:last-child { padding-inline-end: 0; }
thead th { color: var(--color-text-muted); font-size: var(--fs-label); font-weight: 600; text-transform: uppercase;
  letter-spacing: var(--tracking-label); padding-block: var(--space-4) var(--space-3); border-bottom: 1px solid var(--color-border); white-space: nowrap; }
tbody tr + tr td { border-top: 1px solid var(--color-border); }
th.num, td.num { text-align: end; }
td.num { font-variant-numeric: tabular-nums; white-space: nowrap; }
td.num .v { font-size: var(--fs-body); font-weight: 600; }
td.diff .v { font-weight: 500; }
td.diff .zero { color: var(--color-text-muted); }
td.id { white-space: nowrap; font-variant-numeric: tabular-nums; }
td.id .v { font-weight: 600; }
td.id .d, td.date { color: var(--color-text-secondary); font-weight: 400; font-variant-numeric: tabular-nums; white-space: nowrap; }
td.payee .v { font-size: var(--fs-body); font-weight: 500; }
td.why { min-width: 16rem; }
td.bk { min-width: 17rem; }
td.payee { min-width: 11rem; }
td.rule { min-width: 5rem; }
.src { color: var(--color-text-secondary); font-size: var(--fs-label); margin-top: var(--space-1); }
.state { color: var(--color-text-secondary); font-size: var(--fs-label); margin-top: var(--space-2); white-space: nowrap; }
.state.ok::before { content: "✓ "; color: var(--color-proved); font-weight: 700; }
.state.no { color: var(--color-error); }
.rule .v > b { font-weight: 600; }
.answer { margin-top: var(--space-2); padding: var(--space-2) var(--space-3); border-radius: var(--radius-small);
  background: var(--color-ask-soft); font-size: var(--fs-label); }
.answer .who { color: var(--color-ask); font-weight: 600; }
.answer q { display: block; color: var(--color-text); margin-top: var(--space-1); }
tr.is-ask td.why .v { color: var(--color-text); }
tr.is-ask td:first-child { position: relative; }
tr.is-ask td:first-child::before { content: ""; position: absolute; inset-block: var(--space-4); inset-inline-start: calc(var(--space-6) * -1);
  width: 3px; border-radius: var(--radius-pill); background: var(--color-ask); }

.books { margin: 0; padding: 0; list-style: none; display: grid; gap: var(--space-2); }
.books li { display: grid; grid-template-columns: auto minmax(0, 1fr) auto; column-gap: var(--space-2); align-items: baseline; }
.books .bid { color: var(--color-text-muted); font-weight: 600; font-variant-numeric: tabular-nums; }
.books .who { overflow-wrap: break-word; min-width: 0; }
.books .amt { font-variant-numeric: tabular-nums; font-weight: 600; white-space: nowrap; }
.books .when { grid-column: 2 / 4; color: var(--color-text-secondary); font-size: var(--fs-label); font-variant-numeric: tabular-nums; }
.empty { color: var(--color-text-secondary); padding: var(--space-6) 0; }
.foot { margin-top: var(--space-16); padding-top: var(--space-6); border-top: 1px solid var(--color-border);
  color: var(--color-text-muted); font-size: var(--fs-label); overflow-wrap: anywhere; }
.foot code { font-family: inherit; color: var(--color-text-secondary); font-weight: 500; }

@media (max-width: 1279px) {
  .hero { grid-template-columns: minmax(0, 1fr); gap: var(--space-8); align-items: start; }
  .sheet { padding-inline: var(--space-4); }
  tr.is-ask td:first-child::before { inset-inline-start: calc(var(--space-4) * -1); }
  td.why { min-width: 12rem; }
  td.bk { min-width: 15rem; }
  td.payee { min-width: 9rem; }
}
@media (max-width: 1023px) {
  /* Too narrow for nine columns: each line becomes a card of label / value pairs. */
  table, thead, tbody, tr, td { display: block; width: 100%; }
  thead { display: none; }
  .sheet { background: transparent; border: 0; padding: 0; }
  tbody { display: grid; gap: var(--space-3); }
  tbody tr { background: var(--color-surface); border: 1px solid var(--color-border); border-radius: var(--radius-card);
    padding: var(--space-3) var(--space-5); position: relative; overflow: hidden; }
  tbody tr + tr td { border-top: 0; }
  td, td:first-child, td:last-child { display: grid; grid-template-columns: 7rem minmax(0, 1fr); gap: var(--space-3);
    padding: var(--space-2) 0; text-align: start; }
  td + td { border-top: 1px solid var(--color-border); }
  td::before { content: attr(data-label); color: var(--color-text-muted); font-size: var(--fs-label); font-weight: 600;
    text-transform: uppercase; letter-spacing: var(--tracking-label); padding-top: 2px; }
  td.num, td.why, td.bk, td.payee, td.rule { text-align: start; min-width: 0; }
  td.id, td.num { white-space: normal; }
  tr.is-ask td:first-child { position: static; }
  tr.is-ask td:first-child::before { content: attr(data-label); position: static; width: auto; background: none; border-radius: 0; inset: auto; }
  tr.is-ask { box-shadow: inset 4px 0 0 var(--color-ask); }
}
@media (max-width: 767px) {
  main { padding-block: var(--space-8) var(--space-16); }
  .tile { padding: var(--space-4) var(--space-4) var(--space-5); }
  .tile .n { font-size: var(--fs-statement); }
  .tile .l { font-size: var(--fs-meta); }
  .tile .c { font-size: var(--fs-label); }
  section.block { margin-top: var(--space-12); }
  td, td:first-child, td:last-child { grid-template-columns: 5.5rem minmax(0, 1fr); }
  .topbar__end .long { display: none; }
}
@media (max-width: 399px) {
  .tile { padding-inline: var(--space-3); }
}

@media print {
  @page { size: A4 landscape; margin: 12mm; }
  :root { --page-max: 100%; --gutter: 0px; }
  body { font-size: 10pt; }
  main { padding-block: var(--space-6) 0; }
  .hero { grid-template-columns: minmax(0, 5fr) minmax(0, 7fr); gap: var(--space-8); }
  h1 { font-size: 24pt; }
  .tally { break-inside: avoid; }
  .tile { padding: var(--space-3) var(--space-4) var(--space-4); }
  .tile .n { font-size: 36pt; margin: var(--space-2) 0; }
  .sheet { border: 0; padding: 0; border-radius: 0; }
  section.block { margin-top: var(--space-8); }
  h2 { font-size: 14pt; break-after: avoid; }
  table { font-size: 8pt; }
  td.num .v, td.payee .v { font-size: 9pt; }
  th, td { padding: var(--space-2) var(--space-2); }
  thead { display: table-header-group; }
  tr { break-inside: avoid; }
  td.why, td.bk, td.payee, td.rule { min-width: 0; }
  tr.is-ask td:first-child::before { inset-inline-start: calc(var(--space-2) * -1); }
  .answer, tr.is-ask td:first-child::before { -webkit-print-color-adjust: exact; print-color-adjust: exact; }
  .badge { font-size: 8pt; padding: 0 var(--space-2); }
  .chip { font-size: 9pt; padding: var(--space-1) var(--space-3); }
  .chip b { font-size: 10pt; }
  .foot { margin-top: var(--space-6); }
}
"""


def _day(d: date) -> str:
    return f"{d.day} {d:%b %Y}"


def _td(label: str, content: str, cls: str = "") -> str:
    c = f' class="{cls}"' if cls else ""
    return f'<td data-label="{escape(label)}"{c}><div class="v">{content}</div></td>'


def _badge(status: str) -> str:
    s = status if status in STATUS_ORDER else "open"
    label = STATUS_LABEL.get(status, status)
    return f'<span class="badge b-{STATUS_LABEL[s]}">{escape(label)}</span>'


def _book_list(ids: list[str], books: dict[str, BookEntry]) -> str:
    if not ids:
        return '<span class="muted">none</span>'
    items = []
    for bid in ids:
        b = books.get(bid)
        if b is None:
            items.append(f'<li><span class="bid">{escape(bid)}</span><span class="who muted">(unknown book)</span></li>')
        else:
            items.append(
                f'<li><span class="bid">{escape(b.book_id)}</span>'
                f'<span class="who">{escape(b.supplier)}</span>'
                f'<span class="amt">{escape(fmt(b.amount_pence))}</span>'
                f'<span class="when"><time datetime="{escape(b.date.isoformat())}">{escape(_day(b.date))}</time></span></li>'
            )
    return '<ul class="books">' + "".join(items) + "</ul>"


def _tally(score: dict | None) -> str:
    if not score:
        return ""
    planted = score.get("errors_planted", 0)
    missed, false_alarms = score.get("missed", 0), score.get("false_alarms", 0)
    clean = (score.get("clean") or {}).get("lines")
    tiles = [
        ("good", "Caught", f"{score.get('caught', 0)}/{planted}", "planted errors kept from clearing"),
        ("bad" if missed else "good", "Missed", str(missed), "planted errors that cleared"),
        ("bad" if false_alarms else "good", "False alarms", str(false_alarms),
         f"of {clean} clean lines not cleared" if clean is not None else "clean lines not cleared"),
    ]
    html = '<section class="tally" aria-label="Score against the planted errors">' + "".join(
        f'<div class="tile {cls}"><div class="l">{escape(l)}</div><div class="n">{escape(n)}</div>'
        f'<div class="c">{escape(c)}</div></div>'
        for cls, l, n, c in tiles
    ) + "</section>"
    return html + (
        f'<p class="sub">Routed correctly: <b>{escape(str(score.get("routed_correctly", 0)))}/{escape(str(planted))}</b> '
        f"planted errors · <b>{escape(str(score.get('bank_lines', '')))}</b> bank lines, "
        f"<b>{escape(str(score.get('book_entries', '')))}</b> book entries</p>"
    )


def build(run_dir: Path) -> str:
    run_dir = Path(run_dir)
    bank = load_bank(run_dir / "bank.csv")
    books_list = load_books(run_dir / "books.csv")
    books = {b.book_id: b for b in books_list}
    results_path = run_dir / "results.csv"
    results: dict[str, Result] = (
        {r.line_id: r for r in read_results(results_path)} if results_path.exists() else {}
    )
    rules = {r.rule_id: r for r in load_rules(run_dir / "rules.json")}
    score = None
    if (run_dir / "score.json").exists():
        score = json.loads((run_dir / "score.json").read_text(encoding="utf-8"))
    asks: dict[str, str] = {}
    if (run_dir / "asks.json").exists():
        try:
            asks = {str(a["line_id"]): str(a.get("question", "")) for a in json.loads((run_dir / "asks.json").read_text(encoding="utf-8"))}
        except (ValueError, KeyError, TypeError):
            asks = {}

    from recon.tools import proposal_signature, read_decisions  # local: keeps report importable on its own

    decisions = read_decisions(run_dir / "approvals.csv")
    answers: dict[str, dict] = {}
    if (run_dir / "answers.json").exists():
        try:
            for a in json.loads((run_dir / "answers.json").read_text(encoding="utf-8")):
                answers[str(a.get("line_id", ""))] = a  # latest decision per line wins
        except (ValueError, TypeError, AttributeError):
            answers = {}

    counts = {s: 0 for s in STATUS_ORDER}
    rows = []
    for line in bank:
        r = results.get(line.line_id) or Result(line.line_id, "open", reason="no result yet")
        status = r.status if r.status in counts else "open"
        counts[status] += 1
        if r.book_ids or r.status in CLAIMED:
            zero = ' class="zero"' if r.diff_pence == 0 else ""
            diff = f"<span{zero}>{escape(fmt(r.diff_pence))}</span>"
        else:
            diff = '<span class="muted">—</span>'
        rule = rules.get(r.rule_id)
        rule_html = ""
        if r.rule_id:
            rule_html = f"<b>{escape(r.rule_id)}</b>"
            if rule:
                rule_html += (
                    f'<div class="src">{escape(rule.kind)}: "{escape(rule.match_text)}" '
                    f"{escape(fmt(rule.amount_pence))}</div>"
                )
        reason = escape(r.reason)
        if asks.get(r.line_id) and asks[r.line_id].strip() != r.reason.strip():
            reason += f'<div class="src">Question: {escape(asks[r.line_id])}</div>'
        if r.source:
            reason += f'<div class="src">by {escape(r.source)}</div>'
        a = answers.get(r.line_id)
        if a:
            verdict = "approved" if a.get("decision") == "approve" else "rejected"
            reason += (f'<div class="answer"><span class="who">Answer ({verdict} by {escape(str(a.get("approver", "")))}):</span> '
                       f'<q>{escape(str(a.get("answer", "")))}</q></div>')
        status_html = _badge(r.status)
        if r.status == "proposed":
            state = decisions.get(proposal_signature(r))
            label = {"approve": "approved", "reject": "rejected"}.get(state or "", "waiting for approval")
            cls = {"approve": " ok", "reject": " no"}.get(state or "", "")
            status_html += f'<div class="state{cls}">{label}</div>'
        rows.append(
            f'<tr class="is-{STATUS_LABEL[status]}">'
            + _td("Line", f'{escape(line.line_id)}<div class="d"><time datetime="{escape(line.date.isoformat())}">'
                  f"{escape(_day(line.date))}</time></div>", "id")
            + _td("Payee", escape(line.description), "payee")
            + _td("Amount", escape(fmt(line.amount_pence)), "num")
            + _td("Status", status_html, "status")
            + _td("Book rows", _book_list(r.book_ids, books), "bk")
            + _td("Difference", diff, "num diff")
            + _td("Rule", rule_html or '<span class="muted">—</span>', "rule")
            + _td("Reason", reason or '<span class="muted">—</span>', "why")
            + "</tr>"
        )

    used = {b for r in results.values() if r.status in CLAIMED for b in r.book_ids}
    unmatched = [b for b in books_list if b.book_id not in used]
    book_rows = "".join(
        "<tr>"
        + _td("Book", escape(b.book_id), "id")
        + _td("Date", f'<time datetime="{escape(b.date.isoformat())}">{escape(_day(b.date))}</time>', "date")
        + _td("Supplier", escape(b.supplier), "payee")
        + _td("Amount", escape(fmt(b.amount_pence)), "num")
        + _td("Ref", escape(b.ref))
        + "</tr>"
        for b in unmatched
    )

    status_chips = "".join(
        f'<span class="chip b-{STATUS_LABEL[s]}"><b>{counts[s]}</b> {escape(STATUS_CHIP[s])}</span>'
        for s in STATUS_ORDER if counts[s]
    )
    now = datetime.now()
    generated = f"{now.day} {now:%b %Y}, {now:%H:%M}"
    bank_table = (
        '<div class="sheet"><table><thead><tr><th>Line</th><th>Payee</th><th class="num">Amount</th><th>Status</th>'
        '<th>Book rows</th><th class="num">Difference</th><th>Rule</th><th>Reason</th></tr></thead>'
        f"<tbody>{''.join(rows)}</tbody></table></div>"
        if rows
        else '<p class="empty">No bank lines.</p>'
    )
    books_table = (
        '<div class="sheet"><table><thead><tr><th>Book</th><th>Date</th><th>Supplier</th><th class="num">Amount</th>'
        f"<th>Ref</th></tr></thead><tbody>{book_rows}</tbody></table></div>"
        if unmatched
        else '<p class="empty">Every book entry is matched.</p>'
    )
    tally = _tally(score)
    if not bank:
        headline = "No bank lines yet."
    else:
        headline = f"{counts['cleared']} of {len(bank)} lines proved to the penny."
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Wafy · Reconciliation evidence</title>
<style>{assets.styles(CSS)}</style>
</head>
<body>
<header class="topbar"><div class="wrap"><div class="topbar__pill">
{assets.nav_brand()}
<span class="topbar__tag">Prove it or ask</span>
<span class="topbar__end"><span class="long">Run generated </span><b><time datetime="{escape(now.isoformat(timespec='minutes'))}">{escape(generated)}</time></b></span>
</div></div></header>
<main class="wrap">
<div class="hero{'' if tally else ' hero--solo'}">
<div class="hero__title">
<p class="kicker">Reconciliation evidence</p>
<h1>{escape(headline)}</h1>
<p class="meta">Amounts in GBP. Difference = bank − books.</p>
<div class="counts">{status_chips}</div>
</div>
<div class="hero__score">{tally}</div>
</div>
<section class="block" aria-labelledby="bank-h">
<h2 id="bank-h">Bank lines ({len(bank)})</h2>
<p class="lead">Each bank line, its status, the book rows behind it and the reason.</p>
{bank_table}
</section>
<section class="block" aria-labelledby="books-h">
<h2 id="books-h">Unmatched book entries ({len(unmatched)})</h2>
<p class="lead">Book entries no proved or proposed line uses.</p>
{books_table}
</section>
<footer class="foot">Run directory <code>{escape(str(run_dir))}</code> · generated {escape(generated)} by <code>recon report</code></footer>
</main>
</body>
</html>
"""


def run(run_dir: Path) -> int:
    run_dir = Path(run_dir)
    out = run_dir / "evidence.html"
    out.write_text(build(run_dir), encoding="utf-8")
    print(f"report: wrote {out}")
    return 0
