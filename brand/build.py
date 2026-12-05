# -*- coding: utf-8 -*-
"""
Wafy (وفي) brand build. One command re-renders every brand file:

    /tmp/claude-1000/-home-bahaa-Documents-hack/03fcec9c-d912-480d-929f-c12e413d8bfd/scratchpad/venv/bin/python brand/build.py [logo|sheet|assets|all|agent|agent-loops|agent-stage]

Copy lives in content.py. Colours come from tokens.css (parsed here), so a palette swap is
one edit to tokens.css plus a rerun. Needs: uharfbuzz, fontTools, pillow, playwright (+ /usr/bin/chromium),
rsvg-convert, pypdf.
"""
import base64, math, os, re, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import content as C  # noqa: E402

LOGO = os.path.join(HERE, "logo")
PREV = os.path.join(HERE, "previews")
ASSETS = os.path.join(HERE, "assets")
PATTERNS = os.path.join(HERE, "patterns")
TTF = os.path.join(HERE, "fonts", "ttf")
CHROMIUM = os.environ.get("CHROMIUM", "/usr/bin/chromium")  # unset or missing: Playwright's own Chromium

# ------------------------------------------------------------------ tokens
def read_tokens():
    css = open(os.path.join(HERE, "tokens.css"), encoding="utf-8").read()
    root = css[css.index(":root"):]
    return {k: v.strip() for k, v in re.findall(r"--([\w-]+):\s*([^;]+);", root)}

T = read_tokens()
INK = T["color-text"].upper()
ASK = T["color-ask"].upper()
ASK_DARK = T.get("color-ask-on-dark", "#8FA0FF").upper()
WHITE = "#FFFFFF"


def f2(v):
    s = f"{v:.2f}".rstrip("0").rstrip(".")
    return "0" if s in ("-0", "") else s


# ------------------------------------------------------------------ contrast (WCAG 2.x)
def _lin(c):
    c /= 255
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def lum(hexc):
    h = hexc.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    return 0.2126 * _lin(r) + 0.7152 * _lin(g) + 0.0722 * _lin(b)


def contrast(a, b):
    la, lb = sorted((lum(a), lum(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


# ------------------------------------------------------------------ the mark
# "Tick and ask". Built on one unit U = the stroke width.
#   short arm 1.5U long (centre line), long arm 3.4U, at 90 degrees, round caps and join;
#   the ask dot has diameter 1.2U (optically equal to the stroke) and sits on the long arm's
#   axis, one U clear of its cap. The dot is the only accent.
U = 18.0
SHORT_ANGLE = math.radians(45)     # the short arm drops down-right at 45 degrees
LONG_ANGLE = math.radians(-50)     # the long arm rises up-right
SHORT_LEN, LONG_LEN = 1.5 * U, 3.0 * U
DOT_D = 1.45 * U
DOT_GAP = 0.72 * U


def _tick_geometry():
    ax, ay = 0.0, 0.0
    bx, by = ax + SHORT_LEN * math.cos(SHORT_ANGLE), ay + SHORT_LEN * math.sin(SHORT_ANGLE)
    cx, cy = bx + LONG_LEN * math.cos(LONG_ANGLE), by + LONG_LEN * math.sin(LONG_ANGLE)
    ux, uy = math.cos(LONG_ANGLE), math.sin(LONG_ANGLE)
    t = U / 2 + DOT_GAP + DOT_D / 2
    dx, dy = cx + ux * t, cy + uy * t
    return (ax, ay), (bx, by), (cx, cy), (dx, dy)


def capsule(p, q, w):
    (x1, y1), (x2, y2) = p, q
    L = math.hypot(x2 - x1, y2 - y1)
    nx, ny = -(y2 - y1) / L * w / 2, (x2 - x1) / L * w / 2
    r = f2(w / 2)
    return (f"M{f2(x1 + nx)} {f2(y1 + ny)}L{f2(x2 + nx)} {f2(y2 + ny)}"
            f"A{r} {r} 0 0 0 {f2(x2 - nx)} {f2(y2 - ny)}L{f2(x1 - nx)} {f2(y1 - ny)}"
            f"A{r} {r} 0 0 0 {f2(x1 + nx)} {f2(y1 + ny)}Z")


def circle(cx, cy, r):
    return (f"M{f2(cx - r)} {f2(cy)}A{f2(r)} {f2(r)} 0 1 0 {f2(cx + r)} {f2(cy)}"
            f"A{f2(r)} {f2(r)} 0 1 0 {f2(cx - r)} {f2(cy)}Z")


_FA_DOT = None


def fa_dot_d(cx, cy, w):
    """The dot of the ف in وفي (Plex Sans Arabic Bold), redrawn centred on (cx, cy) at width w."""
    global _FA_DOT
    from fontTools.pens.svgPathPen import SVGPathPen
    from fontTools.pens.transformPen import TransformPen
    if _FA_DOT is None:
        cs, _ = outline(C.NAME_AR, AR_FONT, 100, 0, 0, rtl=True, split_dots=True)
        # the fa dot: the small contour above the x-height (most negative y) in the fa's cluster
        _FA_DOT = min((c for c in cs if (c[1][2] - c[1][0]) < 20), key=lambda c: c[1][1])
    d, (x0, y0, x1, y1), _, ops = _FA_DOT
    k = w / (x1 - x0)
    sp = SVGPathPen(None, ntos=f2)
    tp = TransformPen(sp, (k, 0, 0, k, cx - (x0 + x1) / 2 * k, cy - (y0 + y1) / 2 * k))
    for o, a in ops:
        getattr(tp, o)(*a)
    return sp.getCommands()


DOT_SHAPE = "fa"   # "fa" (the ف dot from the font) or "circle"


def mark_parts(size=100.0, pad=0.0):
    """Path data for (tick, dot), fitted into a size x size square with pad, optically centred."""
    a, b, c, d = _tick_geometry()
    r, rd = U / 2, DOT_D / 2
    xs = [a[0] - r, b[0] - r, c[0] + r, d[0] + rd, a[0] + r]
    ys = [a[1] - r, b[1] + r, c[1] - r, d[1] - rd, b[1] - r]
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    w, h = x1 - x0, y1 - y0
    s = (size - 2 * pad) / max(w, h)
    ox = pad + ((size - 2 * pad) - w * s) / 2 - x0 * s
    oy = pad + ((size - 2 * pad) - h * s) / 2 - y0 * s
    P = lambda p: (ox + p[0] * s, oy + p[1] * s)
    A, B, Cc, D = P(a), P(b), P(c), P(d)
    tick = capsule(A, B, U * s) + capsule(B, Cc, U * s)
    dot = fa_dot_d(D[0], D[1], DOT_D * s) if DOT_SHAPE == "fa" else circle(D[0], D[1], rd * s)
    return tick, dot, {"scale": s, "stroke": U * s, "dot": DOT_D * s, "A": A, "B": B, "C": Cc, "D": D}


def svg_doc(w, h, body, title="Wafy", extra=""):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {f2(w)} {f2(h)}" width="{f2(w)}" height="{f2(h)}"'
            f' role="img" aria-label="{title}"{extra}><title>{title}</title>{body}</svg>\n')


def mark_svg(ink="currentColor", dot=None, size=100, pad=4, tile=None, tile_r=0.0, title="Wafy"):
    tick, dotd, _ = mark_parts(size, pad)
    body = ""
    if tile:
        body += f'<rect width="{size}" height="{size}" rx="{f2(tile_r)}" fill="{tile}"/>'
    body += f'<path fill="{ink}" d="{tick}"/><path fill="{dot or ink}" d="{dotd}"/>'
    return svg_doc(size, size, body, title)


# ------------------------------------------------------------------ text as outlines (HarfBuzz + fontTools)
_FONTS = {}


def _font(fname):
    if fname not in _FONTS:
        import uharfbuzz as hb
        from fontTools.ttLib import TTFont
        p = os.path.join(TTF, fname)
        _FONTS[fname] = (hb.Font(hb.Face(open(p, "rb").read())), TTFont(p))
    return _FONTS[fname]


def outline(text, fname, size, x=0.0, baseline=0.0, rtl=False, split_dots=False):
    """Shape with HarfBuzz, draw with fontTools. Returns (path d, bounds). With split_dots, returns a list of
    contours (d, bounds) so single dots can be recoloured."""
    import uharfbuzz as hb
    from fontTools.pens.svgPathPen import SVGPathPen
    from fontTools.pens.transformPen import TransformPen
    from fontTools.pens.boundsPen import BoundsPen
    from fontTools.pens.recordingPen import DecomposingRecordingPen
    font, tt = _font(fname)
    upm = tt["head"].unitsPerEm
    buf = hb.Buffer()
    buf.add_str(text)
    buf.guess_segment_properties()
    if rtl:
        buf.direction = "rtl"
    hb.shape(font, buf, {"kern": True, "liga": True})
    gs, order, k = tt.getGlyphSet(), tt.getGlyphOrder(), size / upm
    pen, bpen = SVGPathPen(gs, ntos=f2), BoundsPen(gs)
    contours = []
    cx = 0
    for info, pos in zip(buf.glyph_infos, buf.glyph_positions):
        name = order[info.codepoint]
        t = (k, 0, 0, -k, x + (cx + pos.x_offset) * k, baseline - pos.y_offset * k)
        gs[name].draw(TransformPen(pen, t))
        gs[name].draw(TransformPen(bpen, t))
        if split_dots:
            rec = DecomposingRecordingPen(gs)
            gs[name].draw(TransformPen(rec, t))
            cur = []
            for op, args in rec.value:
                cur.append((op, args))
                if op in ("closePath", "endPath"):
                    sp, bp = SVGPathPen(None, ntos=f2), BoundsPen(None)
                    for o, a in cur:
                        getattr(sp, o)(*a)
                        getattr(bp, o)(*a)
                    contours.append((sp.getCommands(), bp.bounds, info.cluster, list(cur)))
                    cur = []
        cx += pos.x_advance
    if split_dots:
        return contours, bpen.bounds
    return pen.getCommands(), bpen.bounds


EN_FONT, AR_FONT = "IBMPlexSans-Bold.ttf", "IBMPlexSansArabic-Bold.ttf"


def lockup_svg(ink, dot, divider, kind="horizontal", title="Wafy وفي"):
    """Mark + 'Wafy' + 'وفي', all outlined. Horizontal: mark | Wafy  وفي. Stacked: mark over the two names."""
    M = 100.0                                      # mark box
    if kind == "horizontal":
        en_size = 64.0
        cap = 0.698 * en_size                      # Plex Sans cap height = 698/1000
        base = M / 2 + cap / 2                     # centre the cap height on the mark
        gap = 0.20 * M
        d_en, (x0, y0, x1, y1) = outline(C.NAME_EN, EN_FONT, en_size, 0, base)
        d_en, b_en = outline(C.NAME_EN, EN_FONT, en_size, M + gap - x0, base)
        ar_size = 70.0
        d_ar, b0 = outline(C.NAME_AR, AR_FONT, ar_size, 0, base, rtl=True)
        rule_x = b_en[2] + 0.22 * M
        ar_x = rule_x + 0.22 * M - b0[0]
        d_ar, b_ar = outline(C.NAME_AR, AR_FONT, ar_size, ar_x, base, rtl=True)
        top, bottom = min(0, b_en[1], b_ar[1]), max(M, b_en[3], b_ar[3])
        W = b_ar[2]
        tick, dotd, _ = mark_parts(M, 6)
        body = (f'<path fill="{ink}" d="{tick}"/><path fill="{dot}" d="{dotd}"/>'
                f'<path fill="{ink}" d="{d_en}"/>'
                f'<rect x="{f2(rule_x)}" y="{f2(M * 0.24)}" width="2.4" height="{f2(M * 0.52)}" fill="{divider}"/>'
                f'<path fill="{ink}" d="{d_ar}"/>')
        pad = 4
        return svg_doc(W + 2 * pad, bottom - top + 2 * pad,
                       f'<g transform="translate({pad} {f2(pad - top)})">{body}</g>', title)
    # stacked
    en_size, ar_size = 56.0, 60.0
    MK = 1.45 * M
    d_en, b = outline(C.NAME_EN, EN_FONT, en_size, 0, 0)
    d_ar, a = outline(C.NAME_AR, AR_FONT, ar_size, 0, 0, rtl=True)
    gap = 0.16 * M
    rule_w = 2.4
    words_w = (b[2] - b[0]) + gap * 2 + rule_w + (a[2] - a[0])
    W = max(MK, words_w)
    base = MK + 0.30 * M + 0.698 * en_size
    ex = (W - words_w) / 2 - b[0]
    d_en, b = outline(C.NAME_EN, EN_FONT, en_size, ex, base)
    rx = b[2] + gap
    d_ar, a = outline(C.NAME_AR, AR_FONT, ar_size, 0, base, rtl=True)
    d_ar, a = outline(C.NAME_AR, AR_FONT, ar_size, rx + rule_w + gap - a[0], base, rtl=True)
    tick, dotd, _ = mark_parts(MK, 6)
    mx = (W - MK) / 2
    body = (f'<g transform="translate({f2(mx)} 0)"><path fill="{ink}" d="{tick}"/><path fill="{dot}" d="{dotd}"/></g>'
            f'<path fill="{ink}" d="{d_en}"/>'
            f'<rect x="{f2(rx)}" y="{f2(base - 0.698 * en_size)}" width="{rule_w}" height="{f2(0.698 * en_size)}" fill="{divider}"/>'
            f'<path fill="{ink}" d="{d_ar}"/>')
    bottom = max(b[3], a[3])
    pad = 4
    return svg_doc(W + 2 * pad, bottom + 2 * pad, f'<g transform="translate({pad} {pad})">{body}</g>', title)


def lockup_en_svg(ink, dot, title="Wafy"):
    """Latin-only lockup: the mark and "Wafy", no Arabic. Same proportions as the horizontal lockup.
    For places where only Latin text belongs, such as the demo's top bar."""
    M, en_size = 100.0, 64.0
    base = M / 2 + 0.698 * en_size / 2             # centre the cap height on the mark
    _, (x0, _, _, _) = outline(C.NAME_EN, EN_FONT, en_size, 0, base)
    d_en, b_en = outline(C.NAME_EN, EN_FONT, en_size, M + 0.20 * M - x0, base)
    tick, dotd, _ = mark_parts(M, 6)
    top, bottom = min(0, b_en[1]), max(M, b_en[3])
    body = f'<path fill="{ink}" d="{tick}"/><path fill="{dot}" d="{dotd}"/><path fill="{ink}" d="{d_en}"/>'
    pad = 4
    return svg_doc(b_en[2] + 2 * pad, bottom - top + 2 * pad, f'<g transform="translate({pad} {f2(pad - top)})">{body}</g>', title)


def rsvg(svg_path, png_path, width, height=None):
    cmd = ["rsvg-convert", "-w", str(width), svg_path, "-o", png_path]
    if height:
        cmd[3:3] = ["-h", str(height)]
    subprocess.run(cmd, check=True)


def build_logo():
    os.makedirs(LOGO, exist_ok=True)
    W = lambda n, s: open(os.path.join(LOGO, n), "w", encoding="utf-8").write(s)
    W("wafy-mark.svg", mark_svg("currentColor", "currentColor"))
    W("wafy-mark-color.svg", mark_svg(INK, ASK))
    W("wafy-mark-white.svg", mark_svg(WHITE, ASK_DARK))
    W("wafy-lockup.svg", lockup_svg(INK, ASK, T["color-border-control"].upper()))
    W("wafy-lockup-white.svg", lockup_svg(WHITE, ASK_DARK, "#6B6B6B"))
    W("wafy-lockup-stacked.svg", lockup_svg(INK, ASK, T["color-border-control"].upper(), "stacked"))
    W("wafy-lockup-stacked-white.svg", lockup_svg(WHITE, ASK_DARK, "#6B6B6B", "stacked"))
    W("wafy-lockup-mono.svg", lockup_svg("currentColor", "currentColor", "currentColor"))
    W("wafy-lockup-en.svg", lockup_en_svg(INK, ASK))
    W("wafy-lockup-en-white.svg", lockup_en_svg(WHITE, ASK_DARK))
    # favicon / app icons: white rounded tile with a hairline so it holds on light and dark tabs
    fav = mark_svg(INK, ASK, size=64, pad=9, tile=WHITE, tile_r=14)
    fav = fav.replace('fill="#FFFFFF"/>', f'fill="#FFFFFF" stroke="{T["color-border"]}" stroke-width="1"/>', 1)
    W("favicon.svg", fav)
    sq = os.path.join(PREV, "_icon_square.svg")
    os.makedirs(PREV, exist_ok=True)
    open(sq, "w").write(mark_svg(INK, ASK, size=512, pad=104, tile=WHITE, tile_r=0))
    rd = os.path.join(PREV, "_icon_round.svg")
    open(rd, "w").write(mark_svg(INK, ASK, size=512, pad=92, tile=WHITE, tile_r=112))
    rsvg(sq, os.path.join(LOGO, "apple-touch-icon.png"), 180)
    rsvg(sq, os.path.join(LOGO, "icon-512.png"), 512)
    rsvg(rd, os.path.join(LOGO, "icon-512-rounded.png"), 512)
    fp = os.path.join(LOGO, "favicon.svg")
    for px in (16, 32, 48):
        rsvg(fp, os.path.join(LOGO, f"favicon-{px}.png"), px)
    from PIL import Image
    imgs = [Image.open(os.path.join(LOGO, f"favicon-{px}.png")).convert("RGBA") for px in (16, 32, 48)]
    imgs[2].save(os.path.join(LOGO, "favicon.ico"), sizes=[(16, 16), (32, 32), (48, 48)], append_images=imgs[:2])
    for n in ("wafy-lockup", "wafy-lockup-white", "wafy-lockup-stacked", "wafy-mark-color"):
        rsvg(os.path.join(LOGO, n + ".svg"), os.path.join(LOGO, n + ".png"), 1600 if "lockup" in n else 1024)
    os.remove(sq), os.remove(rd)
    print("logo: ok")



# ------------------------------------------------------------------ rendering helpers
def b64(path, mime="image/png"):
    return f"data:{mime};base64," + base64.b64encode(open(path, "rb").read()).decode()


def svg_uri(svg_text):
    return "data:image/svg+xml;base64," + base64.b64encode(svg_text.encode()).decode()


def render(jobs):
    """jobs: list of (html_path, out_path, w, h, kind) with kind 'png', 'png-alpha' or 'pdf'."""
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        br = p.chromium.launch(**({"executable_path": CHROMIUM} if os.path.exists(CHROMIUM) else {}))
        for html, out, w, h, kind in jobs:
            pg = br.new_page(viewport={"width": w, "height": h}, device_scale_factor=1)
            pg.goto("file://" + html)
            pg.evaluate("document.fonts.ready")
            pg.wait_for_timeout(150)
            if kind == "pdf":
                pg.pdf(path=out, width=f"{w}px", height=f"{h}px", print_background=True,
                       margin={"top": "0", "bottom": "0", "left": "0", "right": "0"})
            else:
                pg.screenshot(path=out, full_page=kind == "png-full", omit_background=kind == "png-alpha",
                              clip=None if kind == "png-full" else {"x": 0, "y": 0, "width": w, "height": h})
            pg.close()
        br.close()


# ------------------------------------------------------------------ mark exploration (contact sheet)
def _ledger_svg(ink, dot, size=100):
    w, r = 15.0, 7.5
    rows = [(14, 86, 22), (14, 86, 50), (14, 52, 78)]
    d = "".join(capsule((x0, y), (x1, y), w) for x0, x1, y in rows)
    dd = fa_dot_d(78, 78, 18) if DOT_SHAPE == "fa" else circle(78, 78, 9)
    return svg_doc(size, size, f'<path fill="{ink}" d="{d}"/><path fill="{dot}" d="{dd}"/>')


def _monogram_svg(ink, dot, size=100):
    cs, (x0, y0, x1, y1) = outline(C.NAME_AR, AR_FONT, 100, 0, 0, rtl=True, split_dots=True)
    fa = min((c for c in cs if (c[1][2] - c[1][0]) < 20), key=lambda c: c[1][1])
    w, h = x1 - x0, y1 - y0
    k = (size - 16) / max(w, h)
    tx, ty = (size - w * k) / 2 - x0 * k, (size - h * k) / 2 - y0 * k
    body = "".join(f'<path fill="{dot if c is fa else ink}" d="{c[0]}"/>' for c in cs)
    return svg_doc(size, size, f'<g transform="translate({f2(tx)} {f2(ty)}) scale({f2(k)})" fill-rule="nonzero">{body}</g>')


def build_marks_sheet():
    import tempfile
    tmp = tempfile.mkdtemp()
    dirs = [
        ("A", "Tick and ask", "An accountant's tick (verified) followed by the blue ف dot: the line it could not prove, handed to a person.",
         lambda i, d: mark_svg(i, d)),
        ("B", "Ledger line", "Three ledger rows. Two are complete; the last stops short and ends in the ask.",
         lambda i, d: _ledger_svg(i, d)),
        ("C", "وفي monogram", "The name itself, with the ف dot in blue.",
         lambda i, d: _monogram_svg(i, d)),
    ]
    cols = []
    for key, name, why, fn in dirs:
        col = fn(INK, ASK)
        fav = os.path.join(tmp, f"{key}.svg")
        tile = col.replace("<title>Wafy</title>", f'<title>Wafy</title><rect width="100" height="100" rx="22" fill="#FFFFFF"/>')
        tile = tile.replace('viewBox="0 0 100 100"', 'viewBox="-12 -12 124 124"')
        open(fav, "w").write(tile)
        smalls = ""
        for px in (16, 32):
            out = os.path.join(tmp, f"{key}-{px}.png")
            rsvg(fav, out, px)
            smalls += f'<figure><img src="{b64(out)}" style="width:{px}px"><figcaption>{px}</figcaption></figure>'
        z = os.path.join(tmp, f"{key}-16.png")
        smalls += f'<figure><img src="{b64(z)}" style="width:96px;image-rendering:pixelated"><figcaption>16 px, zoomed</figcaption></figure>'
        cols.append(f'''
        <section>
          <div class="k">{key} · {name}</div>
          <p>{why}</p>
          <div class="row">
            <div class="tile light"><img src="{svg_uri(col)}"></div>
            <div class="tile dark"><img src="{svg_uri(fn(WHITE, ASK_DARK))}"></div>
            <div class="tile light"><img src="{svg_uri(fn(INK, INK))}"></div>
          </div>
          <div class="cap"><span>Colour</span><span>On ink</span><span>One colour</span></div>
          <div class="smalls">{smalls}</div>
        </section>''')
    html = f'''<!doctype html><html><head><meta charset="utf-8"><link rel="stylesheet" href="{HERE}/tokens.css">
<style>
body{{margin:0;background:var(--color-canvas);font-family:var(--font-sans);color:var(--color-text);}}
.page{{width:1800px;padding:56px 64px;box-sizing:border-box}}
h1{{font-size:44px;letter-spacing:-0.02em;margin:0 0 8px}} .lead{{color:var(--color-text-secondary);font-size:20px;margin:0 0 40px}}
.grid{{display:grid;grid-template-columns:repeat(3,1fr);gap:32px}}
section{{background:var(--color-surface);border-radius:var(--radius-card);padding:32px;box-shadow:var(--shadow-soft)}}
.k{{font-weight:700;font-size:24px}} section p{{color:var(--color-text-secondary);font-size:16px;line-height:1.5;min-height:48px}}
.row{{display:grid;grid-template-columns:repeat(3,1fr);gap:12px}}
.tile{{aspect-ratio:1;border-radius:16px;display:grid;place-items:center;border:1px solid var(--color-border)}}
.tile img{{width:62%}} .light{{background:var(--color-surface)}} .dark{{background:var(--color-text)}}
.cap{{display:grid;grid-template-columns:repeat(3,1fr);gap:12px;font-size:13px;color:var(--color-text-muted);margin:8px 0 24px}}
.smalls{{display:flex;gap:28px;align-items:flex-end;background:var(--color-canvas);border-radius:16px;padding:20px}}
figure{{margin:0;display:flex;flex-direction:column;align-items:center;gap:8px}} figcaption{{font-size:12px;color:var(--color-text-muted)}}
.pick{{margin-top:28px;font-size:18px;line-height:1.5}}
</style></head><body><div class="page">
<h1>Three directions for the mark</h1>
<p class="lead">Each must read at 16 px, work in one colour, and keep blue to one small accent: the ask.</p>
<div class="grid">{"".join(cols)}</div>
<p class="pick"><b>Chosen: A, Tick and ask.</b> It says the product rule in one glance (prove it, or ask), holds its shape at 16 px, and the blue stays a single dot. B reads as a menu icon when small. C is beautiful at large sizes but becomes a blot at 16 px and only speaks to Arabic readers.</p>
</div></body></html>'''
    hp = os.path.join(PREV, "marks.html")
    open(hp, "w", encoding="utf-8").write(html)
    render([(hp, os.path.join(PREV, "marks.png"), 1800, 1000, "png-full")])
    os.remove(hp)
    print("marks sheet: ok")


# ------------------------------------------------------------------ shared page CSS (uses token variables only)
def logo_inline(name, fallback_lang="en"):
    """Inline a logo SVG from brand/logo/, or fall back to a text wordmark when it is missing."""
    p = os.path.join(LOGO, name)
    if os.path.exists(p):
        s = open(p, encoding="utf-8").read()
        return re.sub(r'\s(width|height)="[^"]*"', "", s, count=2)
    return f'<span class="wm-fallback"><b>{C.NAME_EN}</b> <b lang="ar">{C.NAME_AR}</b></span>'


BASE_CSS = """
*{box-sizing:border-box} html,body{margin:0}
body{font-family:var(--font-sans);color:var(--color-text);background:var(--color-canvas);-webkit-font-smoothing:antialiased}
html[dir=rtl] body{font-family:var(--font-arabic)}
.num{font-variant-numeric:tabular-nums}
.eyebrow{font-size:15px;font-weight:600;letter-spacing:var(--tracking-label);text-transform:uppercase;color:var(--color-text-muted)}
html[dir=rtl] .eyebrow{letter-spacing:0;text-transform:none;font-weight:700;font-size:17px}
h1,h2,h3{margin:0;font-weight:700;letter-spacing:var(--tracking-tight)}
html[dir=rtl] h1,html[dir=rtl] h2,html[dir=rtl] h3{letter-spacing:0;line-height:1.45}
p{margin:0}
[lang=ar]{font-family:var(--font-arabic)}
.badge{display:inline-flex;align-items:center;gap:8px;height:34px;padding:0 16px;border-radius:var(--radius-pill);font-size:15px;font-weight:600;border:1.5px solid transparent;white-space:nowrap}
.badge i{width:8px;height:8px;border-radius:50%;background:currentColor;display:block}
.b-proved{color:var(--color-proved);background:var(--color-proved-soft)}
.b-proposed{color:var(--color-proposed);background:var(--color-proposed-soft);border-color:var(--color-proposed)}
.b-ask{color:var(--color-ask);background:var(--color-ask-soft)}
.b-open{color:var(--color-open);background:var(--color-open-soft)}
.b-error{color:var(--color-error);background:var(--color-error-soft)}
.btn{display:inline-flex;align-items:center;gap:10px;height:52px;padding:0 26px;border-radius:var(--radius-pill);font-family:inherit;font-weight:600;font-size:17px;line-height:1;border:0;box-shadow:var(--shadow-control)}
.btn-primary{background:var(--color-action);color:var(--color-on-action)}
.btn-ask{background:var(--color-ask);color:var(--color-on-action)}
.btn-ghost{background:var(--color-surface);color:var(--color-text);border:1.5px solid var(--color-border-control);box-shadow:none}
.card{background:var(--color-surface);border-radius:var(--radius-card);box-shadow:var(--shadow-soft)}
.ph{color:var(--color-text-muted)}
"""


def page_shell(lang, title, body, css, w=1920, h=1080):
    d = "rtl" if lang == "ar" else "ltr"
    return f"""<!doctype html><html lang="{lang}" dir="{d}"><head><meta charset="utf-8"><title>{title}</title>
<link rel="stylesheet" href="{os.path.relpath(os.path.join(HERE, 'tokens.css'), os.path.dirname(css['_where']))}">
<style>{BASE_CSS}
@page{{size:{w}px {h}px;margin:0}}
.page{{width:{w}px;height:{h}px;position:relative;overflow:hidden;page-break-after:always}}
{css['css']}</style></head><body>{body}</body></html>"""


def tagline(lang):
    return C.TAGLINES[C.RECOMMENDED][lang]


# ------------------------------------------------------------------ brand sheet
SHEET_CSS = """
.page{padding:88px 104px 72px;display:flex;flex-direction:column}
.foot{position:absolute;inset-inline:104px;bottom:40px;display:flex;justify-content:space-between;font-size:14px;color:var(--color-text-muted)}
.head{display:flex;flex-direction:column;gap:14px;margin-bottom:48px}
.head h2{font-size:64px;line-height:1.05}
html[dir=rtl] .head h2{font-size:58px;line-height:1.35}
.head .lead{font-size:22px;line-height:1.5;color:var(--color-text-secondary);max-width:1000px}
html[dir=rtl] .head .lead{line-height:1.8}
/* p1 */
.p1{display:grid;grid-template-columns:1.08fr 1fr;gap:72px;flex:1}
.logo-card{display:flex;flex-direction:column;gap:24px}
.logo-hero{flex:1;display:grid;place-items:center;padding:56px}
.logo-hero svg{width:100%;height:auto;max-height:260px}
.logo-row{display:grid;grid-template-columns:repeat(3,1fr);gap:24px;height:210px}
.logo-row>div{border-radius:var(--radius-card);display:grid;place-items:center;position:relative}
.logo-row svg{width:46%;height:auto}
.logo-row .cap{position:absolute;bottom:14px;inset-inline-start:20px;font-size:13px;color:var(--color-text-muted)}
.on-ink{background:var(--color-text)} .on-ink .cap{color:#9a9a9a}
.on-white{background:var(--color-surface);box-shadow:var(--shadow-soft)}
.story h2{font-size:72px;line-height:1.02;margin:16px 0 22px}
html[dir=rtl] .story h2{font-size:66px;line-height:1.35}
.story .lead{font-size:23px;line-height:1.5;color:var(--color-text-secondary);margin-bottom:36px}
html[dir=rtl] .story .lead{line-height:1.8}
.pts{display:flex;flex-direction:column;gap:24px}
.pt{display:grid;grid-template-columns:40px 1fr;gap:16px;align-items:start}
.pt .n{font-weight:700;font-size:16px;width:36px;height:36px;border-radius:50%;display:grid;place-items:center;background:var(--color-surface-subtle)}
.pt h3{font-size:24px;margin-bottom:6px;letter-spacing:-0.01em}
.pt p{font-size:18px;line-height:1.55;color:var(--color-text-secondary)}
html[dir=rtl] .pt p{line-height:1.85}
.markstory{margin-top:36px;padding:26px 30px;border-radius:var(--radius-card);background:var(--color-surface);box-shadow:var(--shadow-soft);display:grid;grid-template-columns:76px 1fr;gap:24px;align-items:center}
.markstory svg{width:76px;height:76px}
.markstory h3{font-size:22px;margin-bottom:6px}
.markstory p{font-size:16.5px;line-height:1.55;color:var(--color-text-secondary)}
html[dir=rtl] .markstory p{line-height:1.85}
/* p2 */
.p2{display:grid;grid-template-columns:1fr 1fr;gap:72px;flex:1}
.sw{display:grid;grid-template-columns:repeat(4,1fr);gap:18px}
.s{border-radius:18px;overflow:hidden;background:var(--color-surface);box-shadow:var(--shadow-soft)}
.s .chip{height:104px;border-bottom:1px solid var(--color-border)}
.s .meta{padding:14px 16px 16px;display:flex;flex-direction:column;gap:3px}
.s b{font-size:16px} .s .hex{font-size:14px;color:var(--color-text-secondary)} .s .role{font-size:13px;line-height:1.4;color:var(--color-text-muted)}
html[dir=rtl] .s .role{line-height:1.7}
.s .cr{font-size:13px;font-weight:600}
.ratio{margin-top:34px}
.ratio .bar{display:flex;height:56px;border-radius:14px;overflow:hidden;margin-top:12px;border:1px solid var(--color-border)}
.ratio .bar div{display:flex;align-items:flex-end;gap:6px;padding:8px 10px;font-size:13px;font-weight:600}
.ts{display:flex;flex-direction:column;gap:20px}
.ts .row{display:grid;grid-template-columns:200px 1fr;gap:20px;align-items:baseline;border-bottom:1px solid var(--color-border);padding-bottom:16px}
.ts .lab{font-size:13px;color:var(--color-text-muted)}
.t-hero{font-size:112px;font-weight:700;line-height:1;letter-spacing:var(--tracking-tight)}
.t-statement{font-size:64px;font-weight:700;line-height:1.05;letter-spacing:var(--tracking-tight)}
.t-section{font-size:52px;font-weight:700;line-height:1.1;letter-spacing:var(--tracking-tight)}
.t-lead{font-size:22px;line-height:1.5;color:var(--color-text-secondary)}
.t-body{font-size:18px;line-height:1.55}
.t-label{font-size:12px;font-weight:600;letter-spacing:var(--tracking-label)}
html[dir=rtl] .ts [class^=t-]{letter-spacing:0}
html[dir=rtl] .t-hero{line-height:1.3} html[dir=rtl] .t-statement,html[dir=rtl] .t-section{line-height:1.45}
html[dir=rtl] .t-lead,html[dir=rtl] .t-body{line-height:1.8}
.fig{font-size:15px;color:var(--color-text-secondary);margin-top:4px}
.fonts{font-size:15px;color:var(--color-text-secondary);line-height:1.6}
/* p3 */
.p3{display:grid;grid-template-columns:1.15fr 1fr;gap:56px;flex:1}
.states{display:flex;flex-direction:column;gap:0}
.st{display:grid;grid-template-columns:200px 1fr 170px;gap:24px;align-items:center;padding:20px 0;border-bottom:1px solid var(--color-border)}
.st:first-child{border-top:1px solid var(--color-border)}
.st p{font-size:18px;color:var(--color-text-secondary)}
.st code{font-family:var(--font-sans);font-weight:500;font-size:14px;color:var(--color-text-muted);text-align:end}
html[dir=rtl] .st code{direction:ltr;text-align:start}
.comp{display:flex;flex-direction:column;gap:24px}
.ledger{padding:24px 28px}
.ledger .lt{font-size:15px;font-weight:600;color:var(--color-text-secondary);margin-bottom:10px}
.lr{display:grid;grid-template-columns:1fr 120px 150px;gap:16px;align-items:center;padding:12px 0;border-top:1px solid var(--color-border);font-size:17px}
.lr .amt{text-align:end;font-variant-numeric:tabular-nums}
html[dir=rtl] .lr .amt{direction:ltr;text-align:start}
.lr .badge{justify-self:end;height:30px;font-size:14px}
.row2{display:grid;grid-template-columns:1fr 1fr;gap:24px}
.tally{padding:26px 28px;display:flex;flex-direction:column;gap:8px}
.tally .k{font-size:15px;color:var(--color-text-secondary)}
.tally .v{font-size:40px;font-weight:700;letter-spacing:var(--tracking-tight);font-variant-numeric:tabular-nums;white-space:nowrap;margin:10px 0}
html[dir=rtl] .tally .v{letter-spacing:0;font-size:36px;line-height:1.5}
.tally .m{font-size:15px;color:var(--color-text-muted)}
.btns{padding:26px 28px;display:flex;flex-direction:column;gap:16px;align-items:flex-start}
/* p5 */
.p5{display:flex;flex-direction:column;gap:30px;flex:1}
.pfs{display:grid;grid-template-columns:repeat(5,1fr);gap:22px}
.pf{overflow:hidden;display:flex;flex-direction:column}
.pf img{display:block;width:100%;aspect-ratio:3/2;border-bottom:1px solid var(--color-border)}
.pb{padding:18px 20px 22px;display:flex;flex-direction:column;gap:8px}
.pn{display:flex;align-items:baseline;gap:10px}
.pn .num{font-size:14px;font-weight:600;color:var(--color-text-muted)}
.pn h3{font-size:22px}
.pb p{font-size:15px;line-height:1.5;color:var(--color-text-secondary)}
.pb .job{color:var(--color-text)}
.pb .dont{color:var(--color-text-muted)}
.pb b{font-weight:600;color:var(--color-text)}
html[dir=rtl] .pb p{line-height:1.75}
.prules{display:grid;grid-template-columns:220px 1fr;gap:24px;align-items:start;border-top:1px solid var(--color-border);padding-top:24px}
.prules ol{margin:0;padding-inline-start:22px;columns:2;column-gap:64px;font-size:16px;line-height:1.45}
.prules li{break-inside:avoid;margin-bottom:8px}
html[dir=rtl] .prules ol{line-height:1.8}
/* p6 */
svg.art{display:block;font-family:var(--font-mono);font-weight:700;text-anchor:middle;overflow:visible}
svg.art rect{shape-rendering:crispEdges}
.p6{--fg:var(--color-text);display:grid;grid-template-columns:1fr 1fr;grid-template-rows:auto auto;gap:22px 28px;margin-bottom:24px}
.term{background:var(--color-text);border-radius:var(--radius-card);padding:30px 36px 22px;display:flex;flex-direction:column;align-items:flex-start}
.term .gap{height:18px}
.term .tlab{margin-top:16px;font-family:var(--font-mono);font-size:13px;color:#9a9a9a}
html[dir=rtl] .term .tlab{font-family:var(--font-arabic);font-size:14px;align-self:stretch;text-align:right;direction:rtl}
.p6 .card{padding:22px 28px}
.p6 h3{font-size:16px;font-weight:600;color:var(--color-text-muted);letter-spacing:0;margin-bottom:14px}
.sets .row{display:flex;align-items:flex-end;justify-content:space-between;padding-inline-end:12px}
.p6 figure{margin:0;display:flex;flex-direction:column;gap:8px;align-items:flex-start}
.p6 figcaption{font-size:13px;color:var(--color-text-muted);display:flex;flex-direction:column;gap:2px}
.p6 figcaption b{font-weight:600;color:var(--color-text);font-size:14px}
.p6 figcaption code{font-family:var(--font-mono);font-size:12px}
.sets p{margin-top:14px;font-size:15px;line-height:1.5;color:var(--color-text-secondary)}
html[dir=rtl] .sets p{line-height:1.75}
.pres{grid-column:1/-1}
.pres .grid{display:grid;grid-template-columns:repeat(8,1fr);gap:16px}
.trules{padding-top:20px}
/* p4 */
.p4{display:grid;grid-template-columns:1.6fr 1fr;gap:64px;flex:1;align-items:start}
.vt{width:100%;border-collapse:collapse}
.vt th{font-size:14px;font-weight:600;color:var(--color-text-muted);text-align:start;padding:0 18px 12px 0}
html[dir=rtl] .vt th{padding:0 0 12px 18px}
.vt td{padding:18px 18px 18px 0;border-top:1px solid var(--color-border);vertical-align:top;font-size:18px;line-height:1.45}
html[dir=rtl] .vt td{padding:18px 0 18px 18px;line-height:1.8}
.vt td:first-child{font-weight:700;width:26%}
.vt .do{color:var(--color-text)} .vt .dont{color:var(--color-text-muted)}
.vt .dont::before{content:"";display:inline-block;width:8px;height:8px;border-radius:50%;background:var(--color-error);margin-inline-end:10px;vertical-align:middle}
.vt .do::before{content:"";display:inline-block;width:8px;height:8px;border-radius:50%;background:var(--color-proved);margin-inline-end:10px;vertical-align:middle}
.side{display:flex;flex-direction:column;gap:22px}
.side .card{padding:26px 28px}
.side h3{font-size:16px;font-weight:600;color:var(--color-text-muted);letter-spacing:0;margin-bottom:12px}
.side ol{margin:0;padding-inline-start:22px;display:flex;flex-direction:column;gap:8px;font-size:17px;line-height:1.45}
html[dir=rtl] .side ol{line-height:1.8}
.tl{display:flex;flex-direction:column;gap:12px}
.tl div{font-size:19px;font-weight:600;line-height:1.35}
html[dir=rtl] .tl div{line-height:1.7}
.tl .rec{font-size:30px;font-weight:700}
.tl .rec span{display:inline-block;margin-inline-start:12px;vertical-align:middle;font-size:12px;font-weight:600;color:var(--color-proposed);border:1.5px solid var(--color-proposed);padding:3px 10px;border-radius:var(--radius-pill)}
"""


def build_sheet(lang):
    S, L = C.SHEET[lang], C.LABELS[lang]
    st, ms = C.STORY[lang], C.MARK_STORY[lang]
    pages = []
    foot = f'<div class="foot"><span>{S["footer"]}</span><span class="num">{{n}}</span></div>'
    # p1 logo + story
    pts = "".join(f'<div class="pt"><div class="n num">{i + 1}</div><div><h3>{h}</h3><p>{p}</p></div></div>'
                  for i, (h, p) in enumerate(st["points"]))
    pages.append(f'''<section class="page"><div class="p1">
      <div class="logo-card">
        <div class="logo-hero card">{logo_inline("wafy-lockup.svg")}</div>
        <div class="logo-row">
          <div class="on-white">{logo_inline("wafy-mark-color.svg")}</div>
          <div class="on-ink">{logo_inline("wafy-mark-white.svg")}</div>
          <div class="on-white" style="color:var(--color-text)">{logo_inline("wafy-mark.svg")}</div>
        </div>
      </div>
      <div class="story">
        <div class="eyebrow">{st["eyebrow"]}</div>
        <h2>{st["headline"]}</h2>
        <p class="lead">{st["lead"]}</p>
        <div class="pts">{pts}</div>
        <div class="markstory">{logo_inline("wafy-mark-color.svg")}<div><h3>{ms["headline"]}</h3><p>{ms["body"]}</p></div></div>
      </div></div>{foot.format(n="01")}</section>''')
    # p2 colour + type
    sw = ""
    for var, name, role in L["colour_roles"]:
        hx = T["color-" + var].upper()
        bgish = var in ("canvas", "surface", "border")
        cr = contrast(T["color-text"], hx) if bgish else contrast(hx, T["color-surface"])
        crl = L["ink_on"] if bgish else L["on_white"]
        sw += (f'<div class="s"><div class="chip" style="background:var(--color-{var})"></div><div class="meta"><b>{name}</b>'
               f'<span class="hex num" dir="ltr">{hx}</span><span class="role">{role}</span>'
               f'<span class="cr num">{cr:.1f}:1 {crl}</span></div></div>')
    ratio = ""
    for var, name, pct in L["ratios"]:
        fg = "var(--color-on-action)" if var in ("text", "ask", "proved") else "var(--color-text-secondary)"
        ratio += f'<div style="flex:{pct};background:var(--color-{var});color:{fg}">{name if pct > 3 else ""} <span class="num">{pct}%</span></div>'
    ts = "".join(f'<div class="row"><div class="lab">{lab}</div><div class="t-{k}">{txt}</div></div>' for lab, k, txt in L["type"])
    fonts = ("IBM Plex Sans and IBM Plex Sans Arabic (OFL). Bold for headlines, Regular for text. Arabic body line-height 1.8."
             if lang == "en" else "IBM Plex Sans Arabic و IBM Plex Sans (رخصة OFL). العريض للعناوين والعادي للنصوص. ارتفاع السطر العربي 1.8.")
    pages.append(f'''<section class="page"><div class="head"><div class="eyebrow">{S["p2_eyebrow"]}</div><h2>{S["p2_headline"]}</h2><p class="lead">{S["p2_lead"]}</p></div>
      <div class="p2"><div><div class="sw">{sw}</div>
        <div class="ratio"><div class="eyebrow">{S["ratio_label"]}</div><div class="bar">{ratio}</div></div></div>
        <div><div class="eyebrow" style="margin-bottom:18px">{S["type_label"]}</div><div class="ts">{ts}</div>
        <p class="fig num">{L["figures"]}</p><p class="fonts" style="margin-top:10px">{fonts}</p></div>
      </div>{foot.format(n="02")}</section>''')
    # p3 status + components
    rows = ""
    for s_ in C.STATUSES:
        rows += (f'<div class="st"><span class="badge b-{s_["key"]}"><i></i>{s_[lang]}</span>'
                 f'<p>{s_["meaning_" + lang]}</p><code>--color-{s_["var"]}</code></div>')
    lab = {s_["key"]: s_[lang] for s_ in C.STATUSES}
    led = "".join(f'<div class="lr"><span class="ph">{p}</span><span class="amt ph">{a}</span><span class="badge b-{k}"><i></i>{lab[k]}</span></div>'
                  for p, a, k in L["ledger"])
    pages.append(f'''<section class="page"><div class="head"><div class="eyebrow">{S["p3_eyebrow"]}</div><h2>{S["p3_headline"]}</h2><p class="lead">{S["p3_lead"]}</p></div>
      <div class="p3"><div class="states">{rows}</div>
        <div class="comp">
          <div class="card ledger"><div class="lt">{L["ledger_title"]}</div>{led}</div>
          <div class="row2">
            <div class="card tally"><div class="k">{S["tally_label"]}</div><div class="v ph">{S["tally_value"]}</div><div class="m">{S["tally_meta"]}</div></div>
            <div class="card btns"><button class="btn btn-primary">{S["button"]}</button><button class="btn btn-ask">{S["button_ask"]}</button><button class="btn btn-ghost">{lab["open"]}</button></div>
          </div>
        </div>
      </div>{foot.format(n="03")}</section>''')
    # p4 voice
    vr = "".join(f'<tr><td>{a}</td><td class="do">{b}</td><td class="dont">{c}</td></tr>' for a, b, c in C.VOICE_PAIRS[lang])
    rules = "".join(f"<li>{r}</li>" for r in C.VOICE_RULES[lang])
    tl = ""
    for i, t in enumerate(C.TAGLINES):
        tl += (f'<div class="rec">{t[lang]}<span>{L["recommended"]}</span></div>' if i == C.RECOMMENDED else f'<div>{t[lang]}</div>')
    pages.append(f'''<section class="page"><div class="head"><div class="eyebrow">{S["p4_eyebrow"]}</div><h2>{S["p4_headline"]}</h2></div>
      <div class="p4"><table class="vt"><tr><th></th><th>{S["do"]}</th><th>{S["dont"]}</th></tr>{vr}</table>
        <div class="side"><div class="card"><h3>{L["taglines"]}</h3><div class="tl">{tl}</div></div>
          <div class="card"><h3>{L["rules"]}</h3><ol>{rules}</ol></div></div>
      </div>{foot.format(n="04")}</section>''')
    # p5 patterns (brand/build_patterns.py makes the files; swatches are not directional, so both languages share them)
    cards = ""
    for f in C.PATTERNS:
        dont = (f'<b>{S["dont_short"]}:</b> ' if S["dont_short"] else "") + f["dont"][lang]
        cards += (f'<div class="pf card"><img src="patterns/svg/{f["num"]}-{f["key"]}-light-strong.svg" alt="">'
                  f'<div class="pb"><div class="pn"><span class="num">{f["num"]}</span><h3>{f["name"][lang]}</h3></div>'
                  f'<p class="job">{f["job"][lang]}</p><p class="use"><b>{S["use"]}:</b> {f["use"][lang]}</p>'
                  f'<p class="dont">{dont}</p></div></div>')
    prules = "".join(f"<li>{r}</li>" for r in C.PATTERN_RULES[lang])
    pages.append(f'''<section class="page"><div class="head"><div class="eyebrow">{S["p5_eyebrow"]}</div><h2>{S["p5_headline"]}</h2><p class="lead">{S["p5_lead"]}</p></div>
      <div class="p5"><div class="pfs">{cards}</div>
        <div class="prules"><div class="eyebrow">{S["rules_label"]}</div><ol>{prules}</ol></div>
      </div>{foot.format(n="05")}</section>''')
    # p6 Wafy in text (brand/ascii/: drawn from ascii.json with build_ascii's own cell renderer)
    import importlib.util, json
    sys.modules.setdefault("build", sys.modules[__name__])
    spec = importlib.util.spec_from_file_location("build_ascii", os.path.join(HERE, "ascii", "build_ascii.py"))
    X = importlib.util.module_from_spec(spec); spec.loader.exec_module(X)
    AJ = json.load(open(os.path.join(HERE, "ascii", "ascii.json"), encoding="utf-8"))
    PA, AS = X.palette(), AJ["assets"]
    sets = "".join(f'<figure>{X.art_svg(AS["mark-md." + k], PA["light"], 5.5)}<figcaption dir="ltr">{lab}</figcaption></figure>'
                   for k, lab in zip(("ascii", "blocks", "braille"), S["sets"]))
    pres = "".join(f'<figure>{X.art_svg(AJ["presence"][k], PA["light"], 3.2)}<figcaption><b>{S["states"][k]}</b>'
                   f'<code dir="ltr">{k}</code></figcaption></figure>' for k in AJ["presence"])
    trules = "".join(f"<li>{r}</li>" for r in S["text_rules"])
    pages.append(f'''<section class="page"><div class="head"><div class="eyebrow">{S["p6_eyebrow"]}</div><h2>{S["p6_headline"]}</h2><p class="lead">{S["p6_lead"]}</p></div>
      <div class="p6">
        <div class="term" dir="ltr" style="--fg:{PA["dark"]["ink"]}">{X.art_svg(AS["banner.blocks"], PA["dark"], 6.4)}<div class="gap"></div>{X.art_svg(AS["status.blocks"], PA["dark"], 6.4)}
          <div class="tlab">{S["term_label"]}</div></div>
        <div class="card sets"><h3>{S["sets_label"]}</h3><div class="row">{sets}</div><p>{S["sets_note"]}</p></div>
        <div class="card pres"><h3>{S["presence_label"]}</h3><div class="grid">{pres}</div></div>
      </div>
      <div class="prules trules"><div class="eyebrow">{S["text_rules_label"]}</div><ol>{trules}</ol></div>
      {foot.format(n="06")}</section>''')
    out = os.path.join(HERE, f"brand-sheet-{lang}.html")
    html = page_shell(lang, f"Wafy {S['title']}", "".join(pages), {"css": SHEET_CSS, "_where": out})
    open(out, "w", encoding="utf-8").write(html)
    pdf = os.path.join(HERE, f"brand-sheet-{lang}.pdf")
    render([(out, pdf, 1920, 1080, "pdf")])
    # PNG per page
    from playwright.sync_api import sync_playwright
    os.makedirs(PREV, exist_ok=True)
    with sync_playwright() as p:
        br = p.chromium.launch(**({"executable_path": CHROMIUM} if os.path.exists(CHROMIUM) else {}))
        pg = br.new_page(viewport={"width": 1920, "height": 1080})
        pg.goto("file://" + out)
        pg.evaluate("document.fonts.ready")
        pg.wait_for_timeout(200)
        n = pg.locator("section.page").count()
        for i in range(n):
            pg.locator("section.page").nth(i).screenshot(path=os.path.join(PREV, f"brand-sheet-{lang}-{i + 1}.png"))
        br.close()
    import shutil
    shutil.copy(os.path.join(PREV, f"brand-sheet-{lang}-1.png"), os.path.join(HERE, f"brand-sheet-{lang}.png"))
    print(f"sheet {lang}: ok ({n} pages)")


# ------------------------------------------------------------------ pattern: a field of ticks, one ask
def tick_field_svg(cols, rows, cell=56, ask=None, ink=None, dot=None, missing_dot=True):
    """A grid of small ticks (every line proved). At `ask` (col,row) the tick is replaced by the blue ask dot."""
    ink = ink or T["color-border"].upper()
    dot = dot or ASK
    tick, dotd, g = mark_parts(100, 0)
    a, b, c = g["A"], g["B"], g["C"]
    k = cell * 0.36 / 100
    body = []
    for r in range(rows):
        for q in range(cols):
            x, y = q * cell + cell * 0.32, r * cell + cell * 0.32
            if ask and (q, r) == tuple(ask):
                body.append(f'<path fill="{dot}" d="{fa_dot_d(q * cell + cell * 0.5, r * cell + cell * 0.5, cell * 0.2)}"/>')
                continue
            body.append(f'<path fill="{ink}" transform="translate({f2(x)} {f2(y)}) scale({f2(k)})" d="{tick}"/>')
    W, H = cols * cell, rows * cell
    return svg_doc(W, H, "".join(body), "Wafy tick field")


def build_patterns():
    os.makedirs(PATTERNS, exist_ok=True)
    open(os.path.join(PATTERNS, "wafy-tick-field.svg"), "w").write(tick_field_svg(12, 6, ask=(8, 3)))
    open(os.path.join(PATTERNS, "wafy-tick-field-dark.svg"), "w").write(tick_field_svg(12, 6, ask=(8, 3), ink="#333333", dot=ASK_DARK))
    rsvg(os.path.join(PATTERNS, "wafy-tick-field.svg"), os.path.join(PATTERNS, "wafy-tick-field.png"), 1344)
    print("patterns: ok")


# ------------------------------------------------------------------ event assets
ASSET_CSS = """
body{background:var(--color-canvas)}
body.alpha{background:transparent}
.page{display:flex;flex-direction:column}
.lk svg{display:block;width:100%;height:auto}
.mk svg{display:block;width:100%;height:auto}
.ev{font-size:22px;color:var(--color-text-muted);display:flex;gap:14px;align-items:center}
.ev i{width:5px;height:5px;border-radius:50%;background:var(--color-border-control);display:block}
.ph{color:var(--color-text-muted)}
/* og */
.og{padding:72px 80px;justify-content:space-between}
.og .lk{width:300px}
.og h1{font-size:92px;line-height:1;margin-top:6px}
.og .d{font-size:28px;line-height:1.4;color:var(--color-text-secondary);max-width:700px;margin-top:20px}
.og .ev{font-size:20px}
.og .big{position:absolute;right:80px;top:150px;width:290px;height:290px;border-radius:40px;background:var(--color-surface);box-shadow:var(--shadow-soft);display:grid;place-items:center}
.og .big .mk{width:62%}
/* linkedin */
.li{flex-direction:row;align-items:center;justify-content:flex-end;padding:0 96px;gap:64px}
.li .pat{position:absolute;left:0;top:0;width:620px;height:396px;overflow:hidden;opacity:1}
.li .pat svg{width:900px;height:auto}
.li .txt{display:flex;flex-direction:column;align-items:flex-end;gap:18px;text-align:right}
.li .lk{width:340px}
.li h1{font-size:64px;line-height:1}
.li .ev{font-size:19px}
/* video cards */
.vc{padding:120px 140px}
.tc{justify-content:space-between}
.tc .lk{width:760px}
.tc .tag{font-size:72px;font-weight:700;letter-spacing:var(--tracking-tight);margin-top:44px}
.tc .prob{font-size:40px;line-height:1.3;max-width:1100px;margin-top:20px;color:var(--color-text-muted)}
.tc .pat{position:absolute;right:-40px;top:0;width:740px;height:1080px;overflow:hidden}
.tc .pat svg{width:100%;height:auto}
.tc .fade{position:absolute;right:0;top:0;width:740px;height:1080px;background:linear-gradient(90deg,var(--color-canvas) 0%,rgb(247 247 247 / 0) 45%)}
.sc{justify-content:space-between}
.sc .top{display:flex;justify-content:space-between;align-items:center}
.sc .top .mk{width:64px}
.sc .num{font-size:30px;font-weight:600;color:var(--color-text-muted);font-variant-numeric:tabular-nums}
.sc h1{font-size:150px;line-height:1;margin-top:18px}
.sc .sub{font-size:44px;line-height:1.3;margin-top:36px;color:var(--color-text-secondary);max-width:1400px}
.sc .bar{height:6px;border-radius:3px;background:var(--color-border);overflow:hidden}
.sc .bar div{height:100%;background:var(--color-text)}
.ec{background:var(--color-text);color:var(--color-on-action);justify-content:space-between}
.ec .lk{width:700px}
.ec .tag{font-size:96px;font-weight:700;letter-spacing:var(--tracking-tight);line-height:1}
.ec .d{font-size:34px;line-height:1.4;color:#b8b8b8;max-width:1150px;margin-top:28px}
.ec .meta{display:flex;justify-content:space-between;align-items:flex-end;font-size:26px;color:#9a9a9a;line-height:1.6}
.ec .meta b{color:var(--color-on-action);font-weight:600}
.ec .cta{font-size:30px;color:var(--color-ask-on-dark);font-weight:600}
/* lower third */
.l3{justify-content:flex-end;padding:0 0 96px 96px}
.l3 .box{display:flex;align-items:center;gap:28px;background:var(--color-surface);border-radius:28px;padding:26px 40px 26px 30px;box-shadow:0 12px 40px rgb(0 0 0 / 18%);width:max-content;max-width:1200px}
.l3 .mk{width:64px;flex:none}
.l3 .rule{width:2px;align-self:stretch;background:var(--color-border)}
.l3 .nm{font-size:46px;font-weight:700;letter-spacing:var(--tracking-tight);line-height:1.05;display:flex;align-items:center;gap:16px}
.l3 .nm span{font-size:18px;font-weight:600;padding:5px 14px;border-radius:var(--radius-pill);border:1.5px solid var(--color-text);letter-spacing:0}
.l3 .rl{font-size:26px;color:var(--color-text-secondary);margin-top:8px}
.l3 .org{font-size:19px;color:var(--color-text-muted);margin-top:6px}
/* team */
.tm{justify-content:space-between}
.tm .top{display:flex;justify-content:space-between;align-items:flex-start}
.tm .lk{width:300px}
.tm h1{font-size:96px;line-height:1;margin-top:14px}
.tm .eyebrow{font-size:22px}
.tm .grid{display:grid;grid-template-columns:repeat(3,1fr);gap:36px}
.tm .p{background:var(--color-surface);border-radius:var(--radius-card);box-shadow:var(--shadow-soft);padding:44px 44px 48px;display:flex;flex-direction:column;gap:16px;min-height:400px}
.tm .p .nm{font-size:56px;font-weight:700;letter-spacing:var(--tracking-tight);display:flex;align-items:center;gap:16px}
.tm .p .nm span{font-size:18px;font-weight:600;padding:5px 14px;border-radius:var(--radius-pill);border:1.5px solid var(--color-text);letter-spacing:0}
.tm .p .rl{font-size:27px;line-height:1.35;font-weight:600}
.tm .p .bio{font-size:22px;line-height:1.5;color:var(--color-text-secondary)}
"""


def ev_line(lang="en", parts=("name", "place", "date")):
    E = C.EVENT[lang]
    return "<i></i>".join(f"<span>{E[p]}</span>" for p in parts)


def build_assets():
    os.makedirs(ASSETS, exist_ok=True)
    build_patterns()
    lk, lkw = logo_inline("wafy-lockup.svg"), logo_inline("wafy-lockup-white.svg")
    mkc = logo_inline("wafy-mark-color.svg")
    field = open(os.path.join(PATTERNS, "wafy-tick-field.svg")).read()
    field_big = tick_field_svg(7, 10, cell=110, ask=(3, 5))
    jobs = []

    def page(name, w, h, body, cls="", alpha=False):
        out = os.path.join(ASSETS, name + ".html")
        html = page_shell("en", f"Wafy {name}", f'<div class="page {cls}">{body}</div>',
                          {"css": ASSET_CSS, "_where": out}, w, h)
        if alpha:
            html = html.replace("<body>", '<body class="alpha">')
        open(out, "w", encoding="utf-8").write(html)
        jobs.append((out, os.path.join(ASSETS, name + ".png"), w, h, "png-alpha" if alpha else "png"))

    tg = tagline("en")
    page("og-card", 1200, 630, f'''
      <div class="lk">{lk}</div>
      <div><h1>{tg}</h1><p class="d">{C.DESCRIPTION["en"]}</p></div>
      <div class="ev">{ev_line()}<i></i><span>{C.EVENT["en"]["team"]}</span></div>
      <div class="big"><div class="mk">{mkc}</div></div>''', "og")
    page("linkedin-banner", 1584, 396, f'''
      <div class="pat">{tick_field_svg(12, 6, cell=66, ask=(7, 2))}</div>
      <div class="txt"><div class="lk">{lk}</div><h1>{tg}</h1>
      <div class="ev">{ev_line()}<i></i><span>{C.EVENT["en"]["team"]}</span></div></div>''', "li")
    page("video-title-card", 1920, 1080, f'''
      <div class="pat">{field_big}</div><div class="fade"></div>
      <div class="ev" style="position:relative">{ev_line()}<i></i><span>{C.EVENT["en"]["track"]}</span></div>
      <div style="position:relative"><div class="lk">{lk}</div><div class="tag">{tg}</div>
      <p class="prob">{C.VIDEO["title_problem"]}</p></div>
      <div class="ev" style="position:relative">{C.EVENT["en"]["team"]}<i></i>{" · ".join(m["name"] for m in C.TEAM)}</div>''', "vc tc")
    n = len(C.VIDEO["sections"])
    for i, s_ in enumerate(C.VIDEO["sections"]):
        page(f"video-section-{s_['num']}", 1920, 1080, f'''
          <div class="top"><div class="mk">{mkc}</div><div class="num">{s_["num"]} / {n:02d}</div></div>
          <div><h1>{s_["title"]}</h1><p class="sub">{s_["sub"]}</p></div>
          <div class="bar"><div style="width:{(i + 1) / n * 100:.1f}%"></div></div>''', "vc sc")
    page("video-end-card", 1920, 1080, f'''
      <div class="lk">{lkw}</div>
      <div><div class="tag">{C.VIDEO["end_line"]}</div><p class="d">{C.DESCRIPTION["en"]}</p></div>
      <div class="meta"><div><b>{C.EVENT["en"]["team"]}</b> · {" · ".join(m["name"] for m in C.TEAM)}<br>{C.EVENT["en"]["name"]} · {C.EVENT["en"]["place"]} · {C.EVENT["en"]["date"]}<br>Built with {C.EVENT["en"]["built_with"]}</div>
      <div class="cta">{C.VIDEO["end_cta"]}</div></div>''', "vc ec")
    for m in C.TEAM:
        lead = '<span>Lead</span>' if m["lead"] else ""
        page(f"lower-third-{m['name'].lower()}", 1920, 1080, f'''
          <div class="box"><div class="mk">{mkc}</div><div class="rule"></div>
          <div><div class="nm">{m["name"]}{lead}</div><div class="rl">{m["role"]}</div>
          <div class="org">{C.NAME_EN} · {C.EVENT["en"]["team"]}</div></div></div>''', "l3", alpha=True)
    cards = "".join(f'''<div class="p"><div class="nm">{m["name"]}{'<span>Lead</span>' if m["lead"] else ""}</div>
        <div class="rl">{m["role"]}</div><div class="bio">{m["bio"]}</div></div>''' for m in C.TEAM)
    page("team-intro", 1920, 1080, f'''
      <div class="top"><div><div class="eyebrow">{C.EVENT["en"]["team"]}</div><h1>The people behind {C.NAME_EN}.</h1></div><div class="lk">{lk}</div></div>
      <div class="grid">{cards}</div>
      <div class="ev">{ev_line()}</div>''', "vc tm")
    render(jobs)
    print(f"assets: ok ({len(jobs)} files)")


if __name__ == "__main__":
    what = sys.argv[1] if len(sys.argv) > 1 else "all"
    if what in ("logo", "all"):
        build_logo()
        build_marks_sheet()
    if what in ("sheet", "all"):
        build_sheet("en")
        build_sheet("ar")
    if what in ("assets", "all"):
        build_assets()
    if what in ("patterns", "all"):                              # the pattern library: brand/patterns/svg|png (build_patterns.py)
        sys.modules.setdefault("build", sys.modules[__name__])
        import build_patterns as patterns_lib     # not "build_patterns": that name is the tick-field function above
        patterns_lib.build()
    if what in ("ascii", "all"):                                 # Wafy in text: brand/ascii/ (build_ascii.py)
        import importlib.util
        sys.modules.setdefault("build", sys.modules[__name__])
        spec = importlib.util.spec_from_file_location("build_ascii", os.path.join(HERE, "ascii", "build_ascii.py"))
        X = importlib.util.module_from_spec(spec); spec.loader.exec_module(X)
        X.build()
    if what in ("agent", "agent-loops", "agent-stage"):         # the agent identity: brand/agent/ (loops take a few minutes)
        import importlib.util
        spec = importlib.util.spec_from_file_location("build_agent", os.path.join(HERE, "agent", "build_agent.py"))
        A = importlib.util.module_from_spec(spec); spec.loader.exec_module(A)
        if what == "agent":
            A.build_page(); A.build_states_sheet()
        elif what == "agent-stage":
            A.build_stage()                         # stage-demo.html, previews/stage.png, loops/stage-demo.mp4
        else:
            A.build_loops()


def contrast_table():
    """Markdown table of the contrast pairs that matter, computed from tokens.css."""
    c = lambda k: T["color-" + k].upper()
    pairs = [("Ink text on canvas", "text", "canvas"), ("Ink text on surface", "text", "surface"),
             ("Secondary text on surface", "text-secondary", "surface"), ("Muted text on surface", "text-muted", "surface"),
             ("Muted text on canvas", "text-muted", "canvas"), ("White on ink (primary button)", "on-action", "action"),
             ("Ask blue text on surface", "ask", "surface"), ("Ask blue on ask-soft (badge)", "ask", "ask-soft"),
             ("White on ask blue (ask button)", "on-action", "ask"), ("Ask-on-dark on ink (white lockup dot)", "ask-on-dark", "text"),
             ("Proved on proved-soft (badge)", "proved", "proved-soft"), ("Proposed on proposed-soft (badge)", "proposed", "proposed-soft"),
             ("Open on open-soft (badge)", "open", "open-soft"), ("Error on error-soft (badge)", "error", "error-soft"),
             ("Control border on surface (non-text)", "border-control", "surface")]
    rows = ["| Pair | Foreground | Background | Ratio | WCAG |", "|---|---|---|---|---|"]
    for name, fg, bg in pairs:
        r = contrast(c(fg), c(bg))
        grade = "AAA" if r >= 7 else "AA" if r >= 4.5 else "AA large / non-text" if r >= 3 else "decorative only"
        rows.append(f"| {name} | `{c(fg)}` | `{c(bg)}` | {r:.2f}:1 | {grade} |")
    return "\n".join(rows)


def update_brand_md():
    p = os.path.join(HERE, "BRAND.md")
    if not os.path.exists(p):
        return
    s = open(p, encoding="utf-8").read()
    s = re.sub(r"<!-- contrast:start -->.*?<!-- contrast:end -->",
               "<!-- contrast:start -->\n" + contrast_table() + "\n<!-- contrast:end -->", s, flags=re.S)
    open(p, "w", encoding="utf-8").write(s)
    print("BRAND.md contrast table: ok")


if __name__ == "__main__" and (len(sys.argv) < 2 or sys.argv[1] in ("all", "md")):
    update_brand_md()
