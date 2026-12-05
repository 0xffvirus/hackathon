# -*- coding: utf-8 -*-
"""Wafy pitch deck: deck.md (the words) -> deck.html (presenter mode) + Wafy-Pitch-Deck.pdf + previews/*.png

    python pitch/build.py              # everything
    python pitch/build.py --html-only  # just deck.html (no Playwright needed)
    python pitch/build.py --no-score   # ignore score.json, show [placeholders] on the score slide

Copy lives in deck.md. Layout lives here. Colours and fonts come from brand/tokens.css (CSS variables only).
The score slide reads ../demo/data/run/score.json at build time (path set in deck.md). Numbers are never typed by hand.
Logos: brand/logo/wafy-lockup.svg and wafy-lockup-white.svg are inlined when present; otherwise a text wordmark.
Needs: playwright with Chromium (set CHROMIUM=/path/to/chromium, default /usr/bin/chromium), pypdf for the font check.
"""
from __future__ import annotations

import base64
import datetime as dt
import html
import json
import os
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
BRAND = ROOT / "brand"
OUT_HTML = HERE / "deck.html"
OUT_PDF = HERE / "Wafy-Pitch-Deck.pdf"
PREVIEWS = HERE / "previews"
W, H = 1920, 1080


# --------------------------------------------------------------------------- parse deck.md
def parse(path: Path):
    text = path.read_text(encoding="utf-8")
    text = re.sub(r"<!--.*?-->", "", text, flags=re.S)
    meta: dict[str, str] = {}
    m = re.match(r"---\n(.*?)\n---\n", text, flags=re.S)
    if m:
        for line in m.group(1).splitlines():
            if ":" in line:
                k, v = line.split(":", 1)
                meta[k.strip()] = v.strip()
        text = text[m.end():]
    blocks = []
    cur = None
    for raw in text.splitlines():
        line = raw.rstrip()
        if line.startswith("## "):
            cur = {"type": line[3:].strip().lower(), "f": {}, "items": [], "say": []}
            blocks.append(cur)
        elif cur is None or not line.strip():
            continue
        elif line.startswith("- "):
            cur["items"].append([c.strip() for c in line[2:].split("|")])
        elif re.match(r"^[a-z_0-9]+:\s", line + " "):
            k, v = line.split(":", 1)
            k, v = k.strip(), v.strip()
            if k == "say":
                cur["say"].append(v)
            else:
                cur["f"][k] = v
    return meta, blocks


# --------------------------------------------------------------------------- score.json
LABELS = {"duplicate": "duplicate", "fee": "fee", "wrong_name": "wrong name", "date_shift": "date shift",
          "bundled": "bundled payment", "unprovable": "nothing provable", "missing": "missing line"}


def load_score(path: Path | None):
    if not path or not path.exists():
        return {}, None
    s = json.loads(path.read_text(encoding="utf-8"))
    vals = {k: v for k, v in s.items() if isinstance(v, (int, float))}
    clean = s.get("clean") or {}
    vals["clean_lines"] = clean.get("lines", "")
    vals["clean_cleared"] = clean.get("cleared", "")
    types = [f"{LABELS.get(t, t.replace('_', ' '))} ({d['planted']})" for t, d in (s.get("by_type") or {}).items()
             if d.get("planted")]
    if types:
        vals["types_planted"] = ", ".join(types).capitalize() + "."
    when = dt.datetime.fromtimestamp(path.stat().st_mtime).strftime("%-d %B %Y, %H:%M")
    return vals, when


MISSING = {"types_planted": "[error types planted]"}  # every other missing score value shows as [__]


def fill(s: str, vals: dict) -> str:
    return re.sub(r"\{([a-z_]+)\}", lambda m: str(vals[m.group(1)]) if m.group(1) in vals
                  else MISSING.get(m.group(1), "[__]"), s or "")


# --------------------------------------------------------------------------- helpers
def e(s) -> str:
    """Escape, then mark [placeholders] so they stay visible."""
    s = str(s or "")
    s = re.sub(r"(?<=\w)'(?=\w|\s|$)", "\u2019", s)      # apostrophes
    s = re.sub(r'"([^"]*)"', "\u201c\\1\u201d", s)          # double quotes
    out = html.escape(s, quote=False).replace(" // ", "<br>")  # " // " forces a line break
    return re.sub(r"\[([^\]]+)\]", r'<span class="ph">[\1]</span>', out)


def svg_inline(path: Path) -> str | None:
    if not path.exists():
        return None
    s = path.read_text(encoding="utf-8")
    s = re.sub(r"<\?xml.*?\?>", "", s, flags=re.S)
    s = re.sub(r"<!DOCTYPE.*?>", "", s, flags=re.S)
    return s.strip()


def fonts_css() -> str:
    css = (BRAND / "tokens.css").read_text(encoding="utf-8")

    def data_uri(m):
        f = BRAND / m.group(1)
        if not f.exists():
            return m.group(0)
        return 'url("data:font/woff2;base64,' + base64.b64encode(f.read_bytes()).decode() + '")'

    return re.sub(r'url\("(fonts/[^"]+)"\)', data_uri, css)


# --------------------------------------------------------------------------- slides
class Deck:
    def __init__(self, meta, blocks, score, score_when):
        self.meta, self.blocks, self.score, self.score_when = meta, blocks, score, score_when
        base = HERE
        self.logo_light = svg_inline((base / meta.get("logo_light_bg", "")).resolve()) if meta.get("logo_light_bg") else None
        self.logo_dark = svg_inline((base / meta.get("logo_dark_bg", "")).resolve()) if meta.get("logo_dark_bg") else None
        self.n = 0

    def wordmark(self, dark: bool, cls: str = "") -> str:
        svg = self.logo_dark if dark else self.logo_light
        if svg:
            return f'<div class="logo {cls}">{svg}</div>'
        return (f'<div class="wm {cls}"><span class="wm-en">{e(self.meta.get("brand", "Wafy"))}</span>'
                f'<span class="wm-ar" lang="ar" dir="rtl">{e(self.meta.get("brand_ar", ""))}</span></div>')

    def head(self, f, cls="h") -> str:
        out = f'<div class="eyebrow">{e(f.get("eyebrow"))}</div>' if f.get("eyebrow") else ""
        out += f'<h2 class="{cls}">{e(fill(f.get("headline"), self.score))}</h2>' if f.get("headline") else ""
        return out

    # cover --------------------------------------------------------------
    def cover(self, b, f):
        return ("dark", f'''
<div class="cover-main">
  {self.wordmark(True, "xl")}
  <p class="cover-tag">{e(f.get("tagline"))}</p>
  <p class="cover-body">{e(f.get("body"))}</p>
</div>
<div class="cover-foot"><p class="cf1">{e(f.get("footer"))}</p><p class="cf2">{e(f.get("meta"))}</p></div>''')

    # problem ------------------------------------------------------------
    def problem(self, b, f):
        cards = []
        for i, it in enumerate(b["items"]):
            title, body, src = (it + ["", "", ""])[:3]
            big = ""
            m = re.match(r"^(\d[\d,.]*%?)\s+(.*)$", body)
            if m:
                big, body = m.group(1), m.group(2)
            cls = "card ink" if i == 0 else "card"
            fig = f'<div class="fig">{e(big)}</div>' if big else ""
            cards.append(f'<div class="{cls}"><div class="ct">{e(title)}</div>{fig}'
                         f'<div class="cb">{e(body)}</div><div class="cs">{e(src)}</div></div>')
        sub = f'<p class="sub">{e(f.get("sub"))}</p>' if f.get("sub") else ""
        return ("light", f'{self.head(f)}{sub}<div class="row3 problem">{"".join(cards)}</div>')

    # flow ---------------------------------------------------------------
    def flow(self, b, f):
        # 5 columns x 2 rows on the 1920 canvas. Positions are layout, labels come from deck.md.
        x0, cw, gap = 128, 284, 65
        col = lambda i: x0 + i * (cw + gap)
        yA, yB, nh = 470, 760, 150

        def node(key, c, y, cls=""):
            parts = [p.strip() for p in f.get(key, "").split("|")]
            t, s = parts[0], (parts[1] if len(parts) > 1 else "")
            sub = f'<span class="ns">{e(s)}</span>' if s else ""
            return (f'<div class="node {cls}" style="left:{col(c)}px;top:{y}px;width:{cw}px;height:{nh}px">'
                    f'<span class="nt">{e(t)}</span>{sub}</div>')

        nodes = [node("n_data", 0, yA, "data"), node("n_match", 1, yA), node("n_agent", 2, yA),
                 node("n_test", 3, yA, "test"), node("n_approve", 4, yA),
                 node("n_rule", 1, yB, "quiet"), node("n_hold", 2, yB, "hold"), node("n_ask", 3, yB, "ask"),
                 node("n_score", 4, yB, "score")]
        midA, midB = yA + nh / 2, yB + nh / 2

        def arrow(x1, y1, x2, y2, cls="", label="", lx=0, ly=0):
            lab = f'<text x="{lx}" y="{ly}" class="al {cls}">{e(label)}</text>' if label else ""
            return f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" class="ar {cls}" marker-end="url(#m{"-ask" if "ask" in cls else ""})"/>{lab}'

        pad = 10
        arrows = [arrow(col(i) + cw + pad, midA, col(i + 1) - pad - 4, midA) for i in range(3)]
        arrows.append(arrow(col(3) + cw + pad, midA, col(4) - pad - 4, midA, "", f.get("yes", "yes"),
                            col(3) + cw + gap / 2, midA - 18))
        cx3 = col(3) + cw / 2
        arrows.append(arrow(cx3, yA + nh + pad, cx3, yB - pad - 4, "ask", f.get("no", "no"), cx3 + 18, (yA + nh + yB) / 2 + 9))
        arrows.append(arrow(col(3) - pad, midB, col(2) + cw + pad + 4, midB, "ask"))
        arrows.append(arrow(col(2) - pad, midB, col(1) + cw + pad + 4, midB, "ask"))
        cx1 = col(1) + cw / 2
        arrows.append(arrow(cx1, yB - pad, cx1, yA + nh + pad + 4, "ask"))
        cx4 = col(4) + cw / 2
        arrows.append(arrow(cx4, yA + nh + pad, cx4, yB - pad - 4))
        svg = (f'<svg class="flow-svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" aria-hidden="true">'
               '<defs><marker id="m" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">'
               '<path d="M0,0 L10,5 L0,10 z" class="mk"/></marker>'
               '<marker id="m-ask" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">'
               '<path d="M0,0 L10,5 L0,10 z" class="mk ask"/></marker></defs>'
               + "".join(arrows) + "</svg>")
        stages = (f'<div class="stage" style="left:{col(0)}px;top:{yA - 56}px">{e(f.get("stage1"))}</div>'
                  f'<div class="stage ask" style="left:{col(0)}px;top:{yB + 52}px">{e(f.get("stage2"))}</div>'
                  f'<div class="stage" style="left:{col(4)}px;top:{yB + nh + 22}px">{e(f.get("stage3"))}</div>')
        return ("light", f'{self.head(f)}{svg}{"".join(nodes)}{stages}')

    # divider ------------------------------------------------------------
    def divider(self, b, f):
        pills = "".join(
            f'<li class="{"ask" if i == 2 else ""}"><span class="pn">{i + 1}</span>{e(it[0])}</li>'
            for i, it in enumerate(b["items"]))
        return ("dark", f'<div class="div-main">{self.head(f, "hero")}</div><ol class="pills">{pills}</ol>')

    # score --------------------------------------------------------------
    def score_slide(self, b, f):
        tiles = []
        for it in b["items"]:
            label, val, cap = (it + ["", "", ""])[:3]
            v = fill(val, self.score)
            bad = label.lower().startswith(("missed", "false")) and v.isdigit() and int(v) > 0
            tiles.append(f'<div class="tile{" bad" if bad else ""}"><div class="tl">{e(label)}</div>'
                         f'<div class="tv">{e(v)}</div><div class="tc">{e(fill(cap, self.score))}</div></div>')
        src = (f"Source: demo/data/run/score.json, written {self.score_when}." if self.score_when
               else "[No score.json yet: run recon score, then rebuild.]")
        return ("light", f'''{self.head(f)}<p class="sub">{e(f.get("data_label"))}</p>
<div class="row4 tiles">{"".join(tiles)}</div>
<div class="footnote"><p>{e(fill(f.get("foot"), self.score))}</p><p class="src">{e(src)}</p></div>''')

    # rules (dark) and qa (light) share the ruled columns ----------------
    def ruled(self, items):
        cols = "".join(f'<div><div class="rt">{e(it[0])}</div><div class="rb">{e(fill(it[1] if len(it) > 1 else "", self.score))}</div></div>'
                       for it in items)
        return f'<div class="ruled" style="--n:{len(items)}">{cols}</div>'

    def rules(self, b, f):
        return ("dark", f'{self.head(f)}{self.ruled(b["items"])}')

    def qa(self, b, f):
        foot = f'<div class="footnote"><p>{e(f.get("foot"))}</p></div>' if f.get("foot") else ""
        return ("light qa", f'<div class="qa-tag">Backup</div>'
                f'<div class="eyebrow q">{e(f.get("eyebrow"))}</div><h2 class="h">{e(f.get("headline"))}</h2>'
                f'{self.ruled(b["items"])}{foot}')

    # tools --------------------------------------------------------------
    def tools(self, b, f):
        hl = int(f.get("highlight", "0") or 0)
        cards = "".join(
            f'<div class="card{" askcard" if i + 1 == hl else ""}"><div class="tn">{e(it[0])}</div>'
            f'<div class="cb">{e(it[1] if len(it) > 1 else "")}</div></div>'
            for i, it in enumerate(b["items"]))
        return ("light", f'{self.head(f)}<div class="row4 tools">{cards}</div>')

    # team ---------------------------------------------------------------
    def team(self, b, f):
        cards = "".join(
            f'<div class="card person"><div class="pname">{e(it[0])}</div><div class="prole">{e(it[1])}</div>'
            f'<div class="cb">{e(it[2] if len(it) > 2 else "")}</div></div>' for it in b["items"])
        return ("light", f'{self.head(f)}<div class="row3 team">{cards}</div>')

    # close --------------------------------------------------------------
    def close(self, b, f):
        tag, acc = f.get("tagline", ""), f.get("accent", "")
        t = e(tag)
        if acc and tag.endswith(acc):
            t = e(tag[: -len(acc)]) + f'<span class="acc">{e(acc)}</span>'
        return ("light", f'''{self.wordmark(False, "md")}
<div class="close-main"><p class="close-tag">{t}</p><p class="close-body">{e(f.get("body"))}</p></div>
<div class="cover-foot"><p class="cf1">{e(f.get("footer"))}</p></div>''')

    # --------------------------------------------------------------------
    def render(self):
        main = [b for b in self.blocks if b["f"].get("backup") != "yes"]
        backup = [b for b in self.blocks if b["f"].get("backup") == "yes"]
        out = []
        for b in main + backup:
            fn = {"score": self.score_slide}.get(b["type"]) or getattr(self, b["type"], None)
            if fn is None:
                print(f"warning: unknown slide type '{b['type']}', skipped", file=sys.stderr)
                continue
            theme, inner = fn(b, b["f"])
            self.n += 1
            is_backup = b in backup
            foot = "" if b["type"] in ("cover", "close", "divider") else \
                f'<div class="pnum">{self.n}</div>'
            title = fill(b["f"].get("headline") or b["f"].get("tagline") or b["type"], self.score)
            notes = "".join(f"<p>{e(fill(s, self.score))}</p>" for s in b["say"]) or "<p>No notes.</p>"
            out.append(
                f'<section class="slide {theme} t-{b["type"]}" data-title="{html.escape(title)}"'
                f'{" data-backup" if is_backup else ""}>{inner}{foot}'
                f'<aside class="notes">{notes}</aside></section>')
        return "\n".join(out)


# --------------------------------------------------------------------------- page
CSS = r"""
html, body { margin: 0; background: var(--color-text); }
* { box-sizing: border-box; }
.slide { position: relative; width: 1920px; height: 1080px; overflow: hidden; padding: 120px 128px 0;
  font-family: var(--font-sans); color: var(--color-text); background: var(--color-canvas);
  font-feature-settings: "tnum" 1; -webkit-font-smoothing: antialiased; }
.slide.dark { background: var(--color-text); color: var(--color-on-action);
  --dim: color-mix(in srgb, var(--color-on-action) 70%, var(--color-text));
  --line: color-mix(in srgb, var(--color-on-action) 22%, var(--color-text)); }
.slide p { margin: 0; }
.notes { display: none; }

/* type */
.eyebrow { font-size: 26px; font-weight: 600; color: var(--color-text-secondary); margin-bottom: 22px; }
.dark .eyebrow { color: var(--dim); }
.h { font-size: 68px; line-height: 1.08; font-weight: 700; letter-spacing: -0.02em; margin: 0; max-width: 1480px; text-wrap: balance; }
.hero { font-size: 112px; line-height: 1.02; font-weight: 700; letter-spacing: -0.03em; margin: 0; }
.sub { font-size: 30px; line-height: 1.35; color: var(--color-text-secondary); margin-top: 24px !important; max-width: 1400px; }
.ph { background: var(--color-open-soft); color: var(--color-text-secondary); border-radius: 8px; padding: 0 6px;
  box-decoration-break: clone; -webkit-box-decoration-break: clone; }
.dark .ph, .ink .ph { background: transparent; color: inherit; padding: 0; text-decoration: underline dashed 2px; text-underline-offset: 0.22em;
  text-decoration-color: color-mix(in srgb, currentColor 55%, transparent); }
.ink { --line: color-mix(in srgb, var(--color-on-action) 35%, var(--color-text)); }
.pnum { position: absolute; right: 128px; bottom: 56px; font-size: 20px; color: var(--color-text-muted); }
.dark .pnum { color: var(--dim); }

/* wordmark (fallback) and logo */
.wm { display: flex; align-items: baseline; gap: 0.32em; font-weight: 700; letter-spacing: -0.02em; line-height: 1; }
.wm-ar { font-family: var(--font-arabic); font-weight: 700; letter-spacing: 0; }
.wm.xl { font-size: 200px; }
.wm.md { font-size: 56px; }
.logo svg { display: block; width: auto; }
.logo.xl svg { height: 200px; }
.logo.md svg { height: 64px; }

/* cover */
.t-cover { display: flex; flex-direction: column; justify-content: space-between; padding-bottom: 96px; }
.cover-main { margin-top: 150px; }
.cover-tag { font-size: 64px; font-weight: 700; letter-spacing: -0.02em; margin-top: 64px !important; }
.cover-body { font-size: 32px; color: var(--dim); margin-top: 18px !important; }
.cover-foot .cf1 { font-size: 26px; font-weight: 600; }
.cover-foot .cf2 { font-size: 22px; color: var(--dim, var(--color-text-secondary)); margin-top: 10px !important; }

/* cards */
.row3, .row4 { display: grid; gap: 28px; margin-top: 64px; align-items: stretch; }
.row3 { grid-template-columns: repeat(3, 1fr); }
.row4 { grid-template-columns: repeat(4, 1fr); }
.card { background: var(--color-surface); border-radius: var(--radius-card); padding: 40px; box-shadow: var(--shadow-soft);
  display: flex; flex-direction: column; }
.card.ink { background: var(--color-action); color: var(--color-on-action); box-shadow: none; }
.ct { font-size: 24px; font-weight: 600; color: var(--color-text-secondary); }
.ink .ct { color: color-mix(in srgb, var(--color-on-action) 70%, var(--color-action)); }
.fig { font-size: 88px; font-weight: 700; letter-spacing: -0.03em; line-height: 1; margin-top: 26px; }
.cb { font-size: 28px; line-height: 1.38; margin-top: 18px; }
.ink .cb { font-size: 34px; font-weight: 600; line-height: 1.3; margin-top: 26px; }
.cs { font-size: 21px; line-height: 1.35; color: var(--color-text-muted); margin-top: auto; padding-top: 28px; }
.ink .cs { color: color-mix(in srgb, var(--color-on-action) 70%, var(--color-action)); }
.problem .card { min-height: 440px; }

/* flow */
.t-flow .flow-svg { position: absolute; left: 0; top: 0; }
.ar { stroke: var(--color-border-control); stroke-width: 3; }
.ar.ask { stroke: var(--color-ask); }
.mk { fill: var(--color-border-control); } .mk.ask { fill: var(--color-ask); }
.al { font-family: var(--font-sans); font-size: 22px; font-weight: 600; fill: var(--color-text-secondary); text-anchor: middle; }
.al.ask { fill: var(--color-ask); text-anchor: start; }
.node { position: absolute; background: var(--color-surface); border-radius: var(--radius-card); box-shadow: var(--shadow-soft);
  padding: 22px 26px; display: flex; flex-direction: column; justify-content: center; gap: 6px; }
.nt { font-size: 28px; font-weight: 700; line-height: 1.2; letter-spacing: -0.01em; }
.ns { font-size: 21px; line-height: 1.3; color: var(--color-text-secondary); }
.node.test { border-radius: var(--radius-pill); border: 3px solid var(--color-text); box-shadow: none; background: var(--color-canvas);
  align-items: center; text-align: center; }
.node.data { background: var(--color-surface-subtle); box-shadow: none; }
.node.ask { background: var(--color-ask); color: var(--color-on-action); box-shadow: var(--shadow-control); }
.node.ask .ns { color: var(--color-ask-soft); }
.node.hold, .node.quiet { background: var(--color-ask-soft); box-shadow: none; }
.node.score { background: var(--color-action); color: var(--color-on-action); box-shadow: none; }
.node.score .ns { color: color-mix(in srgb, var(--color-on-action) 72%, var(--color-action)); }
.stage { position: absolute; font-size: 24px; font-weight: 700; color: var(--color-text); }
.stage.ask { color: var(--color-ask); }

/* divider */
.t-divider { display: flex; flex-direction: column; justify-content: center; padding-bottom: 120px; }
.t-divider .eyebrow { font-size: 30px; }
.pills { list-style: none; display: flex; flex-wrap: wrap; gap: 18px; padding: 0; margin: 88px 0 0; }
.pills li { display: flex; align-items: center; gap: 16px; font-size: 28px; font-weight: 600; padding: 18px 34px 18px 18px;
  border-radius: var(--radius-pill); border: 2px solid var(--line); }
.pills .pn { display: inline-grid; place-items: center; width: 44px; height: 44px; border-radius: 50%;
  background: var(--line); font-size: 22px; }
.pills li.ask { background: var(--color-ask); border-color: var(--color-ask); }
.pills li.ask .pn { background: var(--color-ask-strong); }

/* score */
.tile { background: var(--color-surface); border-radius: var(--radius-card); box-shadow: var(--shadow-soft); padding: 40px; }
.tl { font-size: 26px; font-weight: 600; }
.tv { font-size: 156px; font-weight: 700; letter-spacing: -0.04em; line-height: 1; margin-top: 28px; }
.tv .ph { font-size: 64px; letter-spacing: 0; vertical-align: middle; }
.tc { font-size: 24px; line-height: 1.35; color: var(--color-text-secondary); margin-top: 18px; }
.tile.bad .tv { color: var(--color-error); }
.footnote { position: absolute; left: 128px; right: 340px; bottom: 56px; font-size: 22px; line-height: 1.4; color: var(--color-text-secondary); }
.footnote .src { color: var(--color-text-muted); margin-top: 6px !important; }

/* ruled columns */
.ruled { display: grid; grid-template-columns: repeat(var(--n), 1fr); gap: 56px; margin-top: 96px; }
.ruled > div { border-top: 2px solid var(--line, var(--color-border)); padding-top: 36px; }
.rt { font-size: 36px; font-weight: 700; letter-spacing: -0.01em; line-height: 1.2; }
.rb { font-size: 28px; line-height: 1.42; margin-top: 18px; color: var(--dim, var(--color-text-secondary)); }
.qa .ruled > div { border-top-color: var(--color-text); }
.qa-tag { position: absolute; top: 56px; right: 128px; font-size: 20px; font-weight: 600; color: var(--color-text-muted);
  border: 2px solid var(--color-border); border-radius: var(--radius-pill); padding: 6px 18px; }
.eyebrow.q { font-size: 30px; font-weight: 700; color: var(--color-text); }

/* tools */
.tools .card { min-height: 360px; }
.tn { font-size: 40px; font-weight: 700; letter-spacing: -0.02em; }
.askcard { background: var(--color-ask-soft); box-shadow: none; outline: 3px solid var(--color-ask); outline-offset: -3px; }
.askcard .tn { color: var(--color-ask); }

/* team */
.pname { font-size: 44px; font-weight: 700; letter-spacing: -0.02em; }
.prole { font-size: 26px; font-weight: 600; color: var(--color-text-secondary); margin-top: 12px; line-height: 1.3; min-height: 2.6em; }
.person .cb { margin-top: 28px; padding-top: 28px; border-top: 2px solid var(--color-border); font-size: 26px; }

/* close */
.t-close { display: flex; flex-direction: column; justify-content: space-between; padding-bottom: 96px; }
.close-tag { font-size: 176px; font-weight: 700; letter-spacing: -0.04em; line-height: 1; }
.close-tag .acc { color: var(--color-ask); }
.close-body { font-size: 36px; line-height: 1.35; color: var(--color-text-secondary); margin-top: 40px !important; max-width: 1400px; text-wrap: balance; }

/* ---------------------------------------------------------------- screen: presenter */
@media screen {
  body { overflow: hidden; height: 100vh; font-family: var(--font-sans); }
  #viewport { position: fixed; left: 0; top: 0; right: 0; bottom: var(--notes-h, 0px); overflow: hidden; }
  #stage { width: 1920px; height: 1080px; position: absolute; left: 50%; top: 50%; transform-origin: center center; }
  #stage > .slide { position: absolute; inset: 0; display: none; }
  #stage > .slide.on { display: block; }
  #stage > .slide.on.t-cover, #stage > .slide.on.t-close, #stage > .slide.on.t-divider { display: flex; }
  #notes { position: fixed; left: 0; right: 0; bottom: 0; height: var(--notes-h, 0px); overflow: auto; display: none;
    background: var(--color-surface); color: var(--color-text); padding: 20px 32px; font-size: 22px; line-height: 1.45;
    border-top: 4px solid var(--color-ask); }
  body.show-notes #notes { display: block; }
  #notes .meta { font-size: 16px; color: var(--color-text-muted); margin-bottom: 8px; display: flex; gap: 24px; }
  #notes p { margin: 0 0 8px; }
  #hud { position: fixed; right: 16px; bottom: calc(var(--notes-h, 0px) + 12px); font-size: 14px; color: var(--color-text-muted);
    opacity: 0; transition: opacity var(--dur-hover); }
  body:hover #hud { opacity: 1; }
}
/* ---------------------------------------------------------------- print: PDF and PNGs */
@page { size: 1920px 1080px; margin: 0; }
@media print {
  html, body { background: var(--color-canvas); }
  #notes, #hud { display: none !important; }
  #viewport, #stage { position: static; transform: none !important; width: auto; height: auto; display: block; }
  #stage > .slide { display: block; break-after: page; page-break-after: always; }
  #stage > .slide.t-cover, #stage > .slide.t-close, #stage > .slide.t-divider { display: flex; }
}
"""

JS = r"""
(() => {
  const slides = [...document.querySelectorAll('#stage > .slide')];
  const stage = document.getElementById('stage'), notes = document.getElementById('notes'), hud = document.getElementById('hud');
  let i = Math.max(0, Math.min(slides.length - 1, (parseInt(location.hash.slice(1), 10) || 1) - 1));
  let t0 = null;
  try { if (localStorage.getItem('wafy-notes') === '1') document.body.classList.add('show-notes'); } catch (e) {}
  function fit() {
    const nh = document.body.classList.contains('show-notes') ? Math.round(window.innerHeight * 0.30) : 0;
    document.documentElement.style.setProperty('--notes-h', nh + 'px');
    const s = Math.min(window.innerWidth / 1920, (window.innerHeight - nh) / 1080);
    stage.style.transform = 'translate(-50%, -50%) scale(' + s + ')';
  }
  function clock() {
    if (!t0) return '0:00';
    const s = Math.floor((Date.now() - t0) / 1000);
    return Math.floor(s / 60) + ':' + String(s % 60).padStart(2, '0');
  }
  function show(n) {
    i = Math.max(0, Math.min(slides.length - 1, n));
    slides.forEach((s, k) => s.classList.toggle('on', k === i));
    const sl = slides[i];
    notes.innerHTML = '<div class="meta"><span>' + (i + 1) + ' / ' + slides.length + (sl.hasAttribute('data-backup') ? ' · backup' : '') +
      '</span><span>' + sl.dataset.title + '</span><span id="clock">' + clock() + '</span><span>N notes · B backup · number + Enter jumps · T restart clock · F full screen</span></div>' +
      sl.querySelector('.notes').innerHTML;
    hud.textContent = (i + 1) + ' / ' + slides.length;
    history.replaceState(null, '', '#' + (i + 1));
  }
  let typed = '';
  document.addEventListener('keydown', ev => {
    const k = ev.key;
    if (/^[0-9]$/.test(k)) { typed += k; ev.preventDefault(); return; }
    if (k === 'Enter' && typed) { show(parseInt(typed, 10) - 1); typed = ''; ev.preventDefault(); return; }
    typed = '';
    if (['ArrowRight', 'PageDown', ' ', 'Enter'].includes(k)) { if (!t0) t0 = Date.now(); show(i + 1); }
    else if (['ArrowLeft', 'PageUp', 'Backspace'].includes(k)) show(i - 1);
    else if (k === 'Home') show(0);
    else if (k === 'End') show(slides.length - 1);
    else if (k === 'n' || k === 'N') { document.body.classList.toggle('show-notes');
      try { localStorage.setItem('wafy-notes', document.body.classList.contains('show-notes') ? '1' : '0'); } catch (e) {} fit(); }
    else if (k === 'b' || k === 'B') { const b = slides.findIndex(s => s.hasAttribute('data-backup')); if (b >= 0) show(b); }
    else if (k === 't' || k === 'T') { t0 = Date.now(); show(i); }
    else if (k === 'f' || k === 'F') { if (!document.fullscreenElement) document.documentElement.requestFullscreen(); else document.exitFullscreen(); }
    else return;
    ev.preventDefault();
  });
  document.addEventListener('click', ev => { if (ev.target.closest('#notes')) return; show(ev.clientX > window.innerWidth / 3 ? i + 1 : i - 1); });
  setInterval(() => { const c = document.getElementById('clock'); if (c) c.textContent = clock(); }, 1000);
  window.addEventListener('resize', fit);
  fit(); show(i);
})();
"""


def page(meta, body: str) -> str:
    return f"""<!doctype html>
<html lang="en-GB">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(meta.get("title", "Wafy"))}</title>
<style>
{fonts_css()}
{CSS}
</style>
</head>
<body>
<div id="viewport"><div id="stage">
{body}
</div></div>
<div id="notes" aria-live="polite"></div>
<div id="hud"></div>
<script>{JS}</script>
</body>
</html>
"""


# --------------------------------------------------------------------------- render
def render_outputs():
    from playwright.sync_api import sync_playwright

    exe = os.environ.get("CHROMIUM", "/usr/bin/chromium")
    PREVIEWS.mkdir(exist_ok=True)
    for old in PREVIEWS.glob("*.png"):
        old.unlink()
    with sync_playwright() as p:
        kw = {"executable_path": exe} if Path(exe).exists() else {}
        browser = p.chromium.launch(**kw)
        pg = browser.new_page(viewport={"width": W, "height": H})
        pg.goto(OUT_HTML.as_uri())
        pg.emulate_media(media="print")
        pg.evaluate("document.fonts.ready")
        pg.wait_for_timeout(300)
        pg.pdf(path=str(OUT_PDF), width=f"{W}px", height=f"{H}px", print_background=True,
               margin={"top": "0", "right": "0", "bottom": "0", "left": "0"}, prefer_css_page_size=True)
        slides = pg.query_selector_all("#stage > .slide")
        for n, el in enumerate(slides, 1):
            kind = (el.get_attribute("class") or "").split("t-")[-1].split()[0]
            el.screenshot(path=str(PREVIEWS / f"{n:02d}-{kind}.png"))
        browser.close()
    return len(slides)


def check_pdf():
    try:
        from pypdf import PdfReader
    except ImportError:
        return "pypdf not installed: font check skipped"
    r = PdfReader(str(OUT_PDF))
    fonts = set()
    for pg in r.pages:
        res = pg.get("/Resources") or {}
        for f in (res.get("/Font") or {}).values():
            f = f.get_object()
            name = str(f.get("/BaseFont", ""))
            desc = f.get("/FontDescriptor")
            if desc is None and "/DescendantFonts" in f:
                desc = f["/DescendantFonts"][0].get_object().get("/FontDescriptor")
            embedded = bool(desc and any(k in desc.get_object() for k in ("/FontFile", "/FontFile2", "/FontFile3")))
            fonts.add((name.split("+")[-1], embedded))
    bad = [n for n, ok in fonts if not ok or "Plex" not in n]
    return f"{len(r.pages)} pages; fonts: " + ", ".join(sorted(n for n, _ in fonts)) + ("" if not bad else f"  WARNING: {bad}")


def main(argv):
    meta, blocks = parse(HERE / "deck.md")
    score_path = (HERE / meta["score_json"]).resolve() if meta.get("score_json") and "--no-score" not in argv else None
    score, when = load_score(score_path)
    deck = Deck(meta, blocks, score, when)
    OUT_HTML.write_text(page(meta, deck.render()), encoding="utf-8")
    print(f"deck.html: {deck.n} slides")
    print("score: " + (f"from {score_path} ({when})" if when else "no score.json, placeholders shown"))
    print("logo: " + ("brand/logo SVGs" if deck.logo_light or deck.logo_dark else "text wordmark (no brand/logo/wafy-lockup*.svg yet)"))
    text = re.sub(r"<!--.*?-->", " ", (HERE / "deck.md").read_text(encoding="utf-8"), flags=re.S)
    phs = sorted(set(re.findall(r"\[[^\]]+\]", fill(text, score))))
    if phs:
        print("placeholders still open: " + " · ".join(phs))
    if "--html-only" in argv:
        return 0
    n = render_outputs()
    print(f"{OUT_PDF.name}: {check_pdf()}")
    print(f"previews/: {n} PNGs")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
