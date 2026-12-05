"""Demo mode: a guided walkthrough of a live run, for the judges' video.

The demo has its own pack, out/demo-pack: the real pack with this-week/<client>
empty. Each button drops one real file from the pack into it, the way it would
arrive on Monday, and the same chase.run reads the folder again. Nothing on the
page is typed in: every number, name, status and quote is read from the run.

Files are hard-linked, so the pack itself is never written to and paths in the
demo pack are the paths in the pack (the /raw links keep working).
"""
from __future__ import annotations

import hashlib
import html
import json
import os
import re
import shutil
import subprocess
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

from . import chase, gaps, team, ui, voice

e = html.escape
HERE = Path(__file__).resolve().parent
DEMO = Path("out/demo-pack")
STATE = Path("out/demo-state.json")
STAFF = {"Fiona", "Tom"}
STEPS = ["The idea", "Raw files in", "Gaps found by code", "Evidence click-through", "One message, checked", "Replies arrive",
         "The conflict", "Wafy calls Jordan", "Same pipeline, new input, no code change"]
SHORT = ["Idea", "Files", "Gaps", "Evidence", "Message", "Replies", "Conflict", "Call", "Re-run"]
DROPS = {  # what each button delivers, as a glob inside this-week/<client>
    "email": ("email/*.eml", "the assistant's email"),
    "voice": ("whatsapp/*", "Jordan's voice note"),
    "bank": ("bank/transactions*.json", "this week's bank export"),
}


def _link(src: Path, dst: Path) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    if dst.exists():
        dst.unlink()
    try:
        os.link(src, dst)
    except OSError:  # another disk: copy instead
        shutil.copy2(src, dst)


def _tree(src: Path, dst: Path) -> None:
    for p in src.rglob("*"):
        if p.is_file() and p.suffix != ".zip":
            _link(p, dst / p.relative_to(src))


def reset(pack: Path, folder: str) -> dict:
    """Rebuild the demo pack with this-week/<client> empty, and start the run log again."""
    if DEMO.exists():
        shutil.rmtree(DEMO)
    for p in pack.iterdir():
        if p.is_dir() and p.name != "this-week":
            _tree(p, DEMO / p.name)
        elif p.is_file() and p.suffix != ".zip":
            _link(p, DEMO / p.name)
    for p in (pack / "this-week").iterdir():
        if p.is_dir() and p.name != folder:
            _tree(p, DEMO / "this-week" / p.name)
    (DEMO / "this-week" / folder).mkdir(parents=True, exist_ok=True)
    STATE.unlink(missing_ok=True)
    return record(folder, "Reset: raw files only")


def ready(pack: Path, folder: str) -> None:
    if not (DEMO / "clients" / folder).exists() or not runs():
        reset(pack, folder)


def deliver(pack: Path, folder: str, what: str) -> dict:
    """Copy one real input from the pack into the demo pack, then read the folder again."""
    pattern, label = DROPS[what]
    base = pack / "this-week" / folder
    sources = sorted(base.glob(pattern))
    again = any((DEMO / "this-week" / folder / p.relative_to(base)).exists() for p in sources)
    for p in sources:
        if p.is_dir():
            _tree(p, DEMO / "this-week" / folder / p.relative_to(base))
        else:
            _link(p, DEMO / "this-week" / folder / p.relative_to(base))
    if what == "voice" and not any(heard(folder)):  # no speech-to-text here: fall back to the pack's transcript, and say so
        _tree(base / "transcripts", DEMO / "this-week" / folder / "transcripts")
    return record(folder, f"Delivered {label}" + (" again" if again else ""), what)


def delivered(folder: str, what: str) -> bool:
    return any((DEMO / "this-week" / folder).glob(DROPS[what][0]))


# ---- the run and its log -------------------------------------------------------------------

def live(folder: str) -> tuple[dict, dict | None]:
    """One real run on the demo pack: the client's state and the raw records behind it."""
    s = chase.run(DEMO, folder, with_calls=False)  # the walkthrough shows the pack's files only
    return s["clients"][0], gaps.load(DEMO, folder)


def commit() -> str:
    try:
        return subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=HERE.parent, capture_output=True, text=True,
                              timeout=5).stdout.strip()
    except (OSError, subprocess.TimeoutExpired):
        return ""


def runs() -> list[dict]:
    return json.loads(STATE.read_text()) if STATE.exists() else []


def record(folder: str, label: str, what: str = "") -> dict:
    c, ctx = live(folder)
    snap = {"at": datetime.now(timezone.utc).strftime("%H:%M:%S"), "label": label, "what": what, "commit": commit(),
            "bank_lines": len(ctx["bank"]) if ctx else 0,
            "week": {l["id"]: gaps.evidence(l) for l in ctx["week"]} if ctx else {},
            "replies": c["replies_read"],
            "items": {i["id"]: {"title": i["title"], "status": i["status"]} for i in c["items"]}}
    log = runs() + [snap]
    STATE.parent.mkdir(exist_ok=True)
    STATE.write_text(json.dumps(log, indent=1, default=str))
    return snap


def diff(a: dict, b: dict) -> dict:
    """What one run changed against the run before it."""
    return {"lines": [v for k, v in b["week"].items() if k not in a["week"]],
            "items": [(k, v) for k, v in b["items"].items() if k not in a["items"]],
            "moved": [(k, a["items"][k]["status"], v) for k, v in b["items"].items()
                      if k in a["items"] and a["items"][k]["status"] != v["status"]],
            "replies": b["replies"] - a["replies"]}


def changes(d: dict) -> int:
    return len(d["lines"]) + len(d["items"]) + len(d["moved"]) + d["replies"]


def heard(folder: str) -> list[tuple[Path, dict | None]]:
    """Each voice note in the demo pack with what speech-to-text returned for it (None: not transcribed here)."""
    base = DEMO / "this-week" / folder
    return [(p, voice.transcribe(p, DEMO)) for p in sorted(base.glob("whatsapp/*/*")) if p.suffix.lower() in voice.AUDIO]


def replies(folder: str) -> list[dict]:
    mine = [q for q in chase.query_list(DEMO) if chase.folder_for(DEMO, q["client"]) == folder]
    since = min((q["sent_on"] for q in mine if q["sent_on"]), default=None)
    return chase.read_replies(DEMO, folder, since, STAFF)


# ---- the screens ---------------------------------------------------------------------------

CSS = """
.demobar{background:var(--color-text);color:var(--color-surface);font-size:14px;padding:8px 16px;border-radius:var(--radius-small);margin:0 0 16px;display:flex;gap:16px;align-items:center}
.demobar a{color:inherit;margin-left:auto}
.steps{display:flex;gap:12px;align-items:center;margin:0 0 24px}
.steps .n{color:var(--color-text-secondary);font-size:14px;font-variant-numeric:tabular-nums}
.steps .sp{flex:1}
.steps a.btn{font-weight:600;text-decoration:none;padding:8px 20px;border-radius:var(--radius-pill);border:1px solid var(--color-border-control);color:var(--color-text)}
.steps a.btn.next{background:var(--color-action);border-color:var(--color-action);color:var(--color-on-action)}
.steps a.btn[aria-disabled]{opacity:.4;pointer-events:none}
.demo h1{font-size:32px;letter-spacing:-.02em;margin:0 0 8px;line-height:1.1}
.demo .lead{color:var(--color-text-secondary);margin:0 0 24px;max-width:70ch}
.demo h2{margin:32px 0 12px}
.demo .panel{background:var(--color-surface);border:1px solid var(--color-border);border-radius:var(--radius-card);padding:8px 24px;margin:0 0 16px}
.demo .panel .rows{margin:0;border:0}.demo .panel .rows>div:last-child{border:0}
.demo .rows .k{width:120px}
.demo .mono{font-family:var(--font-mono);font-size:13px;color:var(--color-text-secondary)}
.demo .big{font-size:20px;font-weight:600;margin:0 0 16px}
.demo form.drop{display:inline-block;margin:0 8px 16px 0}
.demo .moved{color:var(--color-ask-strong);font-weight:600}
.demo .zero{font-size:20px;font-weight:600;color:var(--color-proved)}
.tour{display:grid;grid-template-columns:repeat(9,1fr);gap:6px;margin:0 0 32px;view-transition-name:tour}
.tour a{position:relative;display:flex;gap:6px;align-items:baseline;text-decoration:none;color:var(--color-text-secondary);font-size:12.5px;padding-top:10px;border-top:3px solid var(--color-border);transition:color .2s}
.tour a:hover{color:var(--color-text)}.tour a b{font-variant-numeric:tabular-nums;font-weight:600}
.tour a.done{border-top-color:var(--color-text)}.tour a.on{color:var(--color-text);font-weight:600}
.tour a.on::before{content:'';position:absolute;left:0;right:0;top:-3px;height:3px;background:var(--color-action);transform-origin:left;animation:grow .6s cubic-bezier(.2,.7,.2,1) both}
.demo .kicker{font-size:13px;color:var(--color-text-secondary);margin:0 0 8px;font-variant-numeric:tabular-nums}
.demo .hero{font-size:56px;letter-spacing:-.03em;line-height:1;margin:16px 0 16px}
.demo .tiles{display:grid;grid-template-columns:repeat(auto-fit,minmax(140px,1fr));gap:12px;margin:0 0 24px}
.demo .tiles div{background:var(--color-surface);border:1px solid var(--color-border);border-radius:var(--radius-card);padding:16px 20px}
.demo .tiles b{display:block;font-size:32px;letter-spacing:-.02em;font-variant-numeric:tabular-nums;line-height:1.1}
.demo .tiles span{font-size:13px;color:var(--color-text-secondary)}
.demo .cols{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:12px;margin:0 0 8px}
.demo .cols div{background:var(--color-surface);border:1px solid var(--color-border);border-radius:var(--radius-card);padding:20px 24px}
.demo .cols h3{margin:0 0 8px;font-size:15px}.demo .cols p{margin:0;color:var(--color-text-secondary);font-size:14.5px;line-height:1.5}
.demo .how{border-left:3px solid var(--color-action);padding:4px 0 4px 16px;margin:0 0 24px;color:var(--color-text-secondary);font-size:14.5px;max-width:72ch}
.demo .how b{color:var(--color-text)}
.demo .bubble{white-space:pre-wrap;background:var(--color-surface);border:1px solid var(--color-border);border-radius:20px 20px 20px 6px;padding:20px 24px;max-width:60ch;margin:0 0 16px;line-height:1.5}
.demo>*{animation:rise .5s cubic-bezier(.2,.7,.2,1) both}.demo .panel .rows>div,.demo .tiles>div,.demo .cols>div{animation:rise .45s cubic-bezier(.2,.7,.2,1) both}
.demo .steps a.btn{transition:transform .15s,background .2s}.demo .steps a.btn:hover{transform:translateY(-1px)}
@view-transition{navigation:auto}
::view-transition-old(root){animation:fade-out .18s ease both}::view-transition-new(root){animation:rise .35s cubic-bezier(.2,.7,.2,1) both}
@keyframes fade-out{to{opacity:0}}
@media(max-width:800px){.tour a span{display:none}.demo .hero{font-size:40px}}
.rail a.demo-go{margin-top:16px;border:1px solid var(--color-border);font-size:14px;font-weight:600;text-align:center;color:var(--color-text)}
"""

JS = """<script>
(() => {
  const still = matchMedia('(prefers-reduced-motion: reduce)').matches;
  const go = sel => { const a = document.querySelector(sel); if (a && !a.hasAttribute('aria-disabled')) location.href = a.href; };
  addEventListener('keydown', ev => {
    if (ev.target.closest('input,textarea,button,select') || ev.metaKey || ev.ctrlKey || ev.altKey) return;
    if (ev.key === 'ArrowRight') go('.steps a.next');
    if (ev.key === 'ArrowLeft') go('.steps a.back');
  });
  if (still) return;
  document.querySelectorAll('main.demo > *').forEach((el, i) => el.style.animationDelay = Math.min(i * 60, 480) + 'ms');
  document.querySelectorAll('.demo .rows, .demo .tiles, .demo .cols').forEach(g =>
    [...g.children].forEach((el, i) => el.style.animationDelay = Math.min(200 + i * 45, 900) + 'ms'));
  document.querySelectorAll('[data-n]').forEach(el => {
    const to = +el.dataset.n, t0 = performance.now();
    const tick = t => { const k = Math.min((t - t0) / 700, 1); el.textContent = Math.round(to * (1 - Math.pow(1 - k, 3))).toLocaleString('en-GB'); if (k < 1) requestAnimationFrame(tick); };
    requestAnimationFrame(tick);
  });
})();
</script>"""


def _tiles(pairs: list[tuple[int, str]]) -> str:
    return "<div class='tiles'>" + "".join(f"<div><b data-n='{n}'>{n:,}</b><span>{e(label)}</span></div>" for n, label in pairs) + "</div>"


def _size(n: int) -> str:
    return f"{n:,} bytes" if n < 1024 else f"{n / 1024:,.1f} KB"


def _row(k: str, v: str, link: str = "") -> str:
    return f"<div><span class='k'>{e(k)}</span><span class='v'>{v}</span>{link}</div>"


def _panel(rows: list[str], empty: str = "Nothing to show.") -> str:
    return f"<div class='panel'><div class='rows'>{''.join(rows) or _row('', e(empty))}</div></div>"


def _file_row(p: Path, kind: str, raw_link) -> str:
    rel = str(p.relative_to(DEMO))
    return _row(kind, f"{e(p.name)} <span class='mono'>· {_size(p.stat().st_size)} · sha256 {hashlib.sha256(p.read_bytes()).hexdigest()[:12]}</span>",
                raw_link({"file": rel}, "Open"))


def _status(st: str) -> str:
    return e(st.replace("_", " ").replace("needs fiona", "needs Fiona"))


def _drop(what: str, label: str, step: int, on: bool = True) -> str:
    return (f"<form class='drop' method='post' action='/demo'><input type='hidden' name='step' value='{step}'>"
            f"<button name='do' value='{what}' {'' if on else 'disabled'}>{e(label)}</button></form>")


def _moves(d: dict, snap: dict) -> str:
    """Before and after, for every item in the run."""
    moved = {k: was for k, was, _ in d["moved"]}
    new = {k for k, _ in d["items"]}
    rows = [_row(f"Item {n}", f"{e(v['title'])} <span class='mono'>· {e(k)}</span>",
                 f"<span class='moved'>new → {_status(v['status'])}</span>" if k in new else
                 f"<span class='moved'>{_status(moved[k])} → {_status(v['status'])}</span>" if k in moved else
                 f"<span class='mono'>{_status(v['status'])}, no change</span>")
            for n, (k, v) in enumerate(snap["items"].items(), start=1)]
    return _panel(rows)


def intro(folder: str, c: dict, ctx: dict | None, raw_link) -> str:
    cols = [("The problem", "Every quarter the firm chases clients for receipts and explanations. Now a client's AI assistant answers for him, and its answers can be wrong."),
            ("What Wafy does", "Reads the raw bank lines, invoices and receipts, finds the gaps with rules in code, drafts one message, reads the replies, and calls the client about what only he can answer."),
            ("The rule", "Words never clear an item. A document that matches to the penny does. Everything else goes to the accountant with the evidence next to it.")]
    people = [_row(m["title"], f"<b>{e(m['name'])}</b><br>{e(m['does'])}") for m in team.MEMBERS.values()]
    people += [_row("AI assistant", "<b>The client's own assistant</b><br>Answers email for him. Wafy marks its answers unverified until he confirms them."),
               _row("Wafy", "<b>The firm's agent</b><br>Finds, asks, checks and reports. It never books anything on words alone.")]
    return (_tiles([(len(ctx["bank"]) if ctx else 0, "bank lines read"), (len(ctx["invoices"]) if ctx else 0, "invoices"),
                    (len(ctx["receipts"]) if ctx else 0, "receipts"), (len(c["items"]), "open items found")])
            + "<div class='cols'>" + "".join(f"<div><h3>{e(t)}</h3><p>{e(x)}</p></div>" for t, x in cols) + "</div>"
            + f"<h2>Who is in it</h2>{_panel(people)}"
            + f"<h2>The tour ({len(STEPS) - 1} steps, all live)</h2>"
            + _panel([_row(f"Step {n}", f"<b>{e(STEPS[n - 1])}</b><br>{e(LEADS[n - 1])}", f"<a href='/demo?step={n}'>Go</a>") for n in range(2, len(STEPS) + 1)]))


def message(folder: str, c: dict, ctx: dict | None, raw_link) -> str:
    """The drafted message, with every amount in it traced back to an item of this run."""
    text = c["first_message"]
    known = " ".join(f"{i['title']} {i['question']} {chase.gbp(i['amount']) if i['amount'] is not None else ''}" for i in c["items"])
    amounts = sorted(set(re.findall(r"[£$€][\d,]+(?:\.\d\d)?", text)))
    ok = [a for a in amounts if a in known]
    asked = [i for i in c["items"] if i["question"] and i["question"] in text or i["title"] in text]
    return (f"<p class='big'>{len(ok)} of {len(amounts)} amounts in the message trace to an item</p>"
            f"<div class='bubble'>{e(text)}</div>"
            f"<h2>Amounts checked ({len(amounts)})</h2>"
            + _panel([_row("Traced" if a in ok else "Not traced", e(a)) for a in amounts], "The message names no amounts.")
            + f"<h2>Questions it carries ({len(asked)})</h2>"
            + _panel([_row(f"Rule {i['rule']}" if i.get("rule") else "Query list", e(i["title"]), f"<b>{ui.money(i)}</b>") for i in asked]))


def call(folder: str, c: dict, ctx: dict | None, raw_link) -> str:
    """Who Wafy would ring and about what, and, once the client has answered, what the re-run changed."""
    after = chase.run(DEMO, folder)["clients"][0]  # the same run, with the client's own answers included
    s = {"clients": [after]}
    team.attach_calls(s)
    by_role = {m["role"]: m for m in team.MEMBERS.values()}
    client, firm = by_role.get("client"), by_role.get("reviewer")
    asks = team.calls_for(s, client) if client else []
    kept = [i for i in after["items"] if i["status"] == "needs_fiona"]
    summary = team.call_summary(after, c, raw_link)
    h = [f"<p class='big'>{len(asks)} questions for {e((after['contact'] or after['name']).split()[0])}, "
         f"{len(team.calls_for(s, firm)) if firm else 0} calls to {e(firm['name']) if firm else 'the firm'}</p>",
         f"<h2>What Wafy asks out loud ({len(asks)})</h2>",
         _panel([_row(k["why"], f"<b>{e(k['title'])}</b><br>{e(k['question'])}", f"<b>{e(k['amount'] or '')}</b>") for k in asks],
                "Nothing left to ask: every open item has an answer in his own words."),
         f"<h2>Never asked on a call ({len(kept)})</h2>",
         _panel([_row("For Fiona", e(i["title"])) for i in kept], "No item is for the accountant only.")]
    h.append("<h2>After the call</h2>" + (summary or "<p class='lead'>No answer from the client yet. Sign in as him in another window, pick up the call or type an answer, "
                                                     "then come back: this page reads the same log.</p>"))
    return "".join(h)


def step1(folder: str, c: dict, ctx: dict | None, raw_link) -> str:
    base = DEMO / "clients" / folder
    groups = [("Bank", sorted(base.glob("bank/transactions*.json"))), ("USD account", sorted(base.glob("usd/*.pdf"))),
              ("Invoices", sorted(base.glob("invoices/*.xlsx"))), ("Receipts", sorted(p for p in base.glob("receipts/*") if p.is_file())),
              ("Query list", sorted({DEMO / i["asked"]["source"]["file"] for i in c["items"] if i.get("asked") and i["asked"].get("source")}))]
    waiting = sorted(p for p in (DEMO / "this-week" / folder).rglob("*") if p.is_file())
    h = [f"<p class='big'>{len(ctx['bank']) if ctx else 0} bank lines read from {len(groups[0][1])} files, "
         f"{len(ctx['invoices']) if ctx else 0} invoices, {len(ctx['receipts']) if ctx else 0} receipts. "
         f"This week's folder holds {len(waiting)} files.</p>"]
    h.append(_tiles([(len(files), kind) for kind, files in groups if files]))
    for kind, files in groups:
        if files:
            h.append(f"<h2>{e(kind)} ({len(files)})</h2>" + _panel([_file_row(p, kind, raw_link) for p in files]))
    return "".join(h)


def step2(folder: str, c: dict, ctx: dict | None, raw_link) -> str:
    g = c.get("gaps")
    if not g:
        return "<p class='big'>The gap rules did not run: no bank export was found for this client.</p>"
    rows = [_row(f"Rule {i['rule']}" if i.get("rule") else "No rule", f"{e(i['title'])} <span class='mono'>· {e(i.get('rule_text', 'on the query list only'))}"
                 f" · {_status(i['status'])}</span>", f"<b>{ui.money(i)}</b>") for i in c["items"]]
    extra = [_row(f"Rule {x['rule']}", f"{e(x['title'])} <span class='mono'>· {e(x['why'])}</span>",
                  f"<b>{chase.gbp(x['amount']) if x['amount'] is not None else ''}</b> {raw_link(x['evidence'][0], 'Open')}") for x in g["extra"]]
    return (f"<p class='big'>Wafy found {g['matched']} of Fiona's {g['asked']} questions, plus {len(g['extra'])} more</p>"
            f"<h2>On Fiona's list ({len(c['items'])})</h2>{_panel(rows)}"
            f"<h2>Not on her list ({len(g['extra'])})</h2>{_panel(extra, 'Nothing beyond her list.')}")


def step3(folder: str, c: dict, ctx: dict | None, raw_link) -> str:
    hits = sorted((i for i in c["items"] if i.get("rule") == "R1" and i.get("findings")), key=lambda i: -(i["amount"] or 0))
    if not hits:
        return "<p class='big'>This run found no money in without an invoice, so there is no bank row to open.</p>"
    i, f = hits[0], hits[0]["findings"][0]
    line = f["lines"][0]
    src = gaps.evidence(line)
    return (f"<p class='big'>{e(i['title'])} · {ui.money(i)}</p><p class='lead'>{e(i['question'])}</p>"
            f"<h2>The bank row behind it</h2>"
            + _panel([_row("Rule " + i["rule"], e(i["rule_text"].capitalize())),
                      _row(src["where"].capitalize(), f"{e(src['label'])} <span class='mono'>· {e(src['file'])}</span>", raw_link(src, "Open the row"))])
            + f"<h2>Payments out to the same name ({len(f['related'])})</h2>"
            + _panel([_row(x["where"].capitalize(), f"{e(x['label'])} <span class='mono'>· {e(x['file'])}</span>", raw_link(x, "Open"))
                      for x in map(gaps.evidence, f["related"])], "The bank shows no payments out to this name."))


def step4(folder: str, c: dict, ctx: dict | None, raw_link) -> str:
    log = runs()
    got_email, got_voice = delivered(folder, "email"), delivered(folder, "voice")
    h = [_drop("email", "Deliver the assistant's email", 6, not got_email), _drop("voice", "Deliver Jordan's voice note", 6, got_email and not got_voice)]
    read = replies(folder)
    if not read:
        return "".join(h) + "<p class='big'>No replies yet. This week's folder is empty.</p>"
    h.append(f"<h2>What was read ({len(read)})</h2>" + _panel([
        _row(r["channel"], f"<b>{e(r['who'].split('<')[0].strip())}</b> <span class='mono'>· {r['when']:%d %b %H:%M}"
             + (f" · {len(r['attachments'])} attachments" if r.get("attachments") else "") + f"</span><br>{e(ui.short(r['text'], 200))}",
             raw_link(r["source"], "Open")) for r in read]))
    for audio, t in heard(folder):
        src = {"file": str(audio.relative_to(DEMO))}
        fallback = next((r for r in read if r.get("kind") == "voice" or r["source"]["file"].endswith(audio.stem + ".txt")), None)
        h.append("<h2>The voice note</h2>" + _panel([
            _row("Audio", f"{e(audio.name)} <span class='mono'>· {_size(audio.stat().st_size)}</span>", raw_link(src, "Play")),
            _row("Transcribed by", e(t["by"]) if t else "pack transcript (fallback)"),
            _row("Transcript", e(t["text"]) if t else e(fallback["text"]) if fallback else "No transcript could be read.")]))
    for what in ("email", "voice"):  # the first run after each delivery, against the run before it
        n = next((n for n, r in enumerate(log) if r["what"] == what and n), None)
        if n:
            h.append(f"<h2>Before → after: {e(log[n]['label'][0].lower() + log[n]['label'][1:])}</h2>" + _moves(diff(log[n - 1], log[n]), log[n]))
    return "".join(h)


def step5(folder: str, c: dict, ctx: dict | None, raw_link, can_decide: bool, decisions: dict, sent: dict | None, can_send: bool) -> str:
    conflicts = [i for i in c["items"] if i["status"] == "conflict"]
    scope = [i for i in c["items"] if i["status"] == "needs_fiona"]
    h = []
    if not conflicts:
        h.append("<p class='big'>No conflict in this run. Deliver both replies in step 6 first.</p>")
    for n, i in enumerate(conflicts + scope):
        d = decisions.get(i["id"])
        if i in conflicts:
            h.append(f"<p class='big'>Not booked. Fiona decides.</p>")
        elif n == len(conflicts):
            h.append(f"<h2>Outside the engagement ({len(scope)})</h2>")
        h.append(ui.decision_card({**i, "calls": i.get("calls", [])}, n, raw_link, can_decide and not d))
        if d:
            h.append(f"<p class='big'>Fiona decided: {e(d['action'])} at {e(d['at'])} UTC.</p>")
    if any(decisions.get(i["id"]) for i in conflicts + scope):
        h.append("<h2>Test send through n8n</h2>" + _panel(
            ([_row("Last send", f"n8n accepted the test for {e(sent['client'])} at {e(sent['at'][:19].replace('T', ' '))} UTC (Telegram, our own chat)"),
              _row("Text", e(ui.short(sent["text"], 300)))] if sent else [_row("Last send", "Nothing sent yet.")])
            if can_send else [_row("n8n", "n8n not configured")])
            + ("<form class='drop' method='post' action='/send'><input type='hidden' name='week' value='1'>"
               f"<input type='hidden' name='client' value='{e(folder)}'><button>Send a test to our phone</button></form>" if can_send else ""))
    return "".join(h)


def step6(folder: str, c: dict, ctx: dict | None, raw_link) -> str:
    log = runs()
    got = delivered(folder, "bank")
    h = [_drop("bank", "Deliver the same file again" if got else "Deliver this week's bank export", 9),
         _drop("reset", "Reset demo", 1)]
    commits = {r["commit"] for r in log}
    code = (f"Commit {e(log[-1]['commit'])}, the same on all {len(log)} runs: the code did not change" if len(commits) == 1 and log[-1]["commit"]
            else "This copy is not a git checkout, so there is no commit to show" if commits == {""} else "The commit changed between runs")
    h.append(f"<p class='big'>{code}</p>")
    h.append(f"<h2>Runs ({len(log)})</h2>" + _panel([
        _row(r["at"] + " UTC", f"{e(r['label'])} <span class='mono'>· commit {e(r['commit'] or 'none')} · {r['bank_lines']} quarter lines · "
             f"{len(r['week'])} new this week · {r['replies']} replies · {len(r['items'])} items</span>") for r in log]))
    if got and len(log) >= 2:
        d = diff(log[-2], log[-1])
        n = changes(d)
        h.append(f"<h2>What the last run changed</h2><p class='{'zero' if not n else 'big'}'>{n} changes</p>")
        if d["lines"]:
            h.append(f"<h2>New bank lines ({len(d['lines'])})</h2>" + _panel([_row(x["where"].capitalize(), e(x["label"]), raw_link(x, "Open")) for x in d["lines"]]))
        if d["items"] or d["moved"]:
            h.append("<h2>Items</h2>" + _moves(d, log[-1]))
    h.append("<h2>What is real, what is not</h2><div class='cols'>"
             "<div><h3>Real</h3><p>The gap rules, the bank evidence, the speech-to-text, the voice call, the test send through n8n to our own Telegram, and every number on these pages.</p></div>"
             "<div><h3>Not real</h3><p>The data is the synthetic Keane &amp; Keith pack from Alfrd. A teammate plays the client. No real client is contacted and no money moves.</p></div>"
             "<div><h3>Next</h3><p>The tour ends here. The product is the same code without the guide.</p><p><a href='/'>Open the product</a></p></div></div>")
    return "".join(h)


LEADS = [
    "Wafy chases a client's missing paperwork for a small accounting firm. It closes what a document proves to the penny, and asks the right person about the rest.",
    "The demo pack starts with this week's folder empty. These are the files the run reads for this client.",
    "Run just now on the raw files only, before any reply. Each gap is found by a rule in code, then compared with the firm's own list.",
    "Every gap carries the file and row that raised it. Open the row to see the untouched source.",
    "One short message for everything still open. Code checks each amount in it against the items before anyone sees it.",
    "Deliver the real replies one at a time. After each, the same run reads the folder again.",
    "Two answers that disagree, with the bank next to them. Words never clear an item, so the decision is Fiona's.",
    "Wafy rings only the client, about what only he can answer. His words are saved on the item, the run repeats, and Fiona gets the summary on screen.",
    "A new file arrives. The same code reads it. Deliver it twice and nothing changes.",
]
HOW = [
    "",
    "The Case page reads these same files on every load. Pick a client from the rail on the left.",
    "These are the cards on the Case page. Each one names the rule that raised it.",
    "Every Open link on a card shows the untouched file at the row.",
    "Fiona edits, approves or rejects the message on the Case page. Approving sends a test through n8n to our own Telegram.",
    "Replies are read from this week's folder: email with attachments, WhatsApp, and voice notes through ElevenLabs speech-to-text.",
    "Each decision card has Accept, Reject and a note. The decision is saved with its time.",
    "Sign in as the client. Wafy rings; he answers out loud or types a correction. Fiona's Case page then opens with the summary.",
    "Nothing to configure. Drop a file in the folder and reload.",
]


def render(step: int, pack: Path, folder: str, bar_html: str, raw_link, can_decide: bool, decisions: dict,
           sent: dict | None = None, can_send: bool = False) -> tuple[str, str]:
    step = min(max(step, 1), len(STEPS))
    if step == 1:
        reset(pack, folder)
    else:
        ready(pack, folder)
    c, ctx = live(folder)
    args = (folder, c, ctx, raw_link)
    body = (step5(*args, can_decide, decisions, sent, can_send) if step == 7
            else [intro, step1, step2, step3, message, step4, None, call, step6][step - 1](*args))
    tour = "<nav class='tour' aria-label='Tour'>" + "".join(
        f"<a href='/demo?step={n}' class='{'on' if n == step else 'done' if n < step else ''}' {'aria-current=step' if n == step else ''}>"
        f"<b>{n}</b><span>{e(SHORT[n - 1])}</span></a>" for n in range(1, len(STEPS) + 1)) + "</nav>"
    nav = (f"<div class='steps'><a class='btn back' href='/demo?step={step - 1}' {'aria-disabled=true' if step == 1 else ''}>Back</a>"
           f"<span class='n'>Step {step} of {len(STEPS)} · use ← →</span><span class='sp'></span>"
           f"<a class='btn next' href='/demo?step={step + 1}' {'aria-disabled=true' if step == len(STEPS) else ''}>{'Start the tour' if step == 1 else 'Next'}</a></div>")
    head = (f"<h1 class='hero'>Prove it, or ask.</h1><p class='lead'>{e(LEADS[0])}</p>" if step == 1 else
            f"<p class='kicker'>{step:02d} · {e(c['name'])}</p><h1>{e(STEPS[step - 1])}</h1><p class='lead'>{e(LEADS[step - 1])}</p>"
            f"<p class='how'><b>In the product.</b> {e(HOW[step - 1])}</p>")
    return (f"Wafy · Demo · {STEPS[step - 1]}",
            f"{bar_html}<div class='demobar'><span>Demo mode: guided walkthrough of a live run</span><a href='/'>Exit demo</a></div>"
            f"{tour}<main class='demo'>{nav}{head}{body}</main>{JS}")
