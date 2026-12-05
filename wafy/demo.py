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
import shutil
import subprocess
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

from . import chase, gaps, ui, voice

e = html.escape
HERE = Path(__file__).resolve().parent
DEMO = Path("out/demo-pack")
STATE = Path("out/demo-state.json")
STAFF = {"Fiona", "Tom"}
STEPS = ["Raw files in", "Gaps found by code", "Evidence click-through", "Replies arrive",
         "The conflict", "Same pipeline, new input, no code change"]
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
.rail a.demo-go{margin-top:16px;border:1px solid var(--color-border);font-size:14px;font-weight:600;text-align:center;color:var(--color-text)}
"""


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


def step1(folder: str, c: dict, ctx: dict | None, raw_link) -> str:
    base = DEMO / "clients" / folder
    groups = [("Bank", sorted(base.glob("bank/transactions*.json"))), ("USD account", sorted(base.glob("usd/*.pdf"))),
              ("Invoices", sorted(base.glob("invoices/*.xlsx"))), ("Receipts", sorted(p for p in base.glob("receipts/*") if p.is_file())),
              ("Query list", sorted({DEMO / i["asked"]["source"]["file"] for i in c["items"] if i.get("asked") and i["asked"].get("source")}))]
    waiting = sorted(p for p in (DEMO / "this-week" / folder).rglob("*") if p.is_file())
    h = [f"<p class='big'>{len(ctx['bank']) if ctx else 0} bank lines read from {len(groups[0][1])} files, "
         f"{len(ctx['invoices']) if ctx else 0} invoices, {len(ctx['receipts']) if ctx else 0} receipts. "
         f"This week's folder holds {len(waiting)} files.</p>"]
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
    h = [_drop("email", "Deliver the assistant's email", 4, not got_email), _drop("voice", "Deliver Jordan's voice note", 4, got_email and not got_voice)]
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
        h.append("<p class='big'>No conflict in this run. Deliver both replies in step 4 first.</p>")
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
    h = [_drop("bank", "Deliver the same file again" if got else "Deliver this week's bank export", 6),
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
    return "".join(h)


LEADS = [
    "The demo pack was rebuilt just now with this week's folder empty. These are the files the run reads for this client.",
    "Run just now on the raw files only, before any reply. Each gap is found by a rule in code, then compared with the firm's own list.",
    "Every gap carries the file and row that raised it. Open the row to see the untouched source.",
    "Deliver the real replies one at a time. After each, the same run reads the folder again.",
    "Two answers that disagree, with the bank next to them. Words never clear an item, so the decision is Fiona's.",
    "A new file arrives. The same code reads it. Deliver it twice and nothing changes.",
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
    body = (step5(*args, can_decide, decisions, sent, can_send) if step == 5
            else [step1, step2, step3, step4, None, step6][step - 1](*args))
    nav = (f"<div class='steps'><a class='btn' href='/demo?step={step - 1}' {'aria-disabled=true' if step == 1 else ''}>Back</a>"
           f"<span class='n'>Step {step} of {len(STEPS)}</span><span class='sp'></span>"
           f"<a class='btn next' href='/demo?step={step + 1}' {'aria-disabled=true' if step == len(STEPS) else ''}>Next</a></div>")
    return (f"Wafy · Demo · {STEPS[step - 1]}",
            f"{bar_html}<div class='demobar'><span>Demo mode: guided walkthrough of a live run</span><a href='/'>Exit demo</a></div>"
            f"<main class='demo'>{nav}<h1>{e(STEPS[step - 1])}</h1><p class='lead'>{e(c['name'])}. {e(LEADS[step - 1])}</p>{body}</main>")
