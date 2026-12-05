# -*- coding: utf-8 -*-
"""
Wafy pattern library: five families built from the mark's own geometry, each in one variant matrix.

    .render/bin/python brand/build.py patterns

Geometry comes from build.py (mark_parts, capsule, fa_dot_d), colours from tokens.css, words from
content.PATTERNS. Every variant knows its text zones. The generator keeps them clear and audits each build:
no element inside a zone, no painted pixel inside a zone, exactly one ask dot. Fades are baked (opacity per
element, quantised to LEVELS and merged per level); no <mask>, no filters, no gradients.
"""
import math, os, random, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import build as B  # noqa: E402
import content as C  # noqa: E402

SVG_DIR = os.path.join(B.PATTERNS, "svg")
PNG_DIR = os.path.join(B.PATTERNS, "png")
LEVELS = 12
f2 = B.f2


def tok(k):
    return B.T["color-" + k].upper()


DARK_LINE = "#333333"   # the dark tick-field grey build.py already uses on ink
# line: filled ticks and bars. hair: stroked hairlines, a step darker so a 1-2 px line reads like a filled tick.
THEMES = {
    ("light", "subtle"): {"bg": tok("canvas"), "line": tok("border"), "op": 1.0, "hair": (tok("border-control"), 0.3), "dot": B.ASK},
    ("light", "strong"): {"bg": tok("canvas"), "line": tok("border-control"), "op": 0.5, "hair": (tok("border-control"), 0.55), "dot": B.ASK},
    ("dark", "subtle"): {"bg": tok("text"), "line": DARK_LINE, "op": 1.0, "hair": (tok("border-control"), 0.3), "dot": B.ASK_DARK},
    ("dark", "strong"): {"bg": tok("text"), "line": tok("border-control"), "op": 0.45, "hair": (tok("border-control"), 0.5), "dot": B.ASK_DARK},
}

# zones: rectangles kept clear for text, as fractions of (w, h). D: px over which art fades in from a zone.
# focus: where the ask dot lives. anchor: the far column of the ledger and match families. sc: scale.
_SW = {"w": 1200, "h": 800, "zones": [], "D": 0, "focus": (0.72, 0.6), "anchor": 0.95, "mirror": False, "sc": 1.0, "falloff": 0.62}
_HERO = {"w": 1920, "h": 1080, "zones": [(0, 0, 0.6, 1)], "D": 300, "focus": (0.84, 0.56), "anchor": 0.955,
         "mirror": False, "sc": 1.35, "falloff": 0.3}
VARIANTS = {
    "light-subtle": dict(_SW, theme=("light", "subtle")),
    "light-strong": dict(_SW, theme=("light", "strong")),
    "dark-subtle": dict(_SW, theme=("dark", "subtle")),
    "dark-strong": dict(_SW, theme=("dark", "strong")),
    "hero": dict(_HERO, theme=("light", "subtle")),
    "hero-dark": dict(_HERO, theme=("dark", "subtle")),
    "hero-rtl": dict(_HERO, theme=("light", "subtle"), zones=[(0.4, 0, 1, 1)], focus=(0.16, 0.56), anchor=0.045, mirror=True),
    "banner": {"w": 1584, "h": 396, "theme": ("light", "subtle"), "zones": [(0, 0, 0.3, 1), (0.66, 0, 1, 1)], "D": 120,
               "focus": (0.5, 0.5), "anchor": 0.585, "mirror": False, "sc": 0.85, "falloff": 0.2},
    "square": {"w": 1080, "h": 1080, "theme": ("light", "subtle"), "zones": [(0, 0, 0.64, 0.58)], "D": 280,
               "focus": (0.82, 0.8), "anchor": 0.95, "mirror": False, "sc": 1.2, "falloff": 0.3},
}
STRONG = lambda v: v["theme"][1] == "strong"


def smooth(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


# ------------------------------------------------------------------ the tick, from the mark
_GEO = None


def geo():
    global _GEO
    if _GEO is None:
        _, _, g = B.mark_parts(100, 0)
        r = g["stroke"] / 2
        pts = (g["A"], g["B"], g["C"])
        box = (min(p[0] for p in pts) - r, min(p[1] for p in pts) - r, max(p[0] for p in pts) + r, max(p[1] for p in pts) + r)
        _GEO = {"A": g["A"], "B": g["B"], "C": g["C"], "stroke": g["stroke"], "box": box}
    return _GEO


def tick(x, y, size):
    """The mark's tick without its dot: two capsules on the mark's own construction, bbox centred on (x, y), size px wide."""
    G = geo()
    x0, y0, x1, y1 = G["box"]
    k = size / (x1 - x0)
    ox, oy = x - (x0 + x1) / 2 * k, y - (y0 + y1) / 2 * k
    P = lambda p: (ox + p[0] * k, oy + p[1] * k)
    d = B.capsule(P(G["A"]), P(G["B"]), G["stroke"] * k) + B.capsule(P(G["B"]), P(G["C"]), G["stroke"] * k)
    h = (y1 - y0) * k
    return d, (x - size / 2, y - h / 2, x + size / 2, y + h / 2)


# ------------------------------------------------------------------ one pattern instance
class Art:
    def __init__(self, title, v):
        self.title, self.v = title, v
        self.W, self.H = v["w"], v["h"]
        self.th = THEMES[v["theme"]]
        self.zones = [(a * self.W, b * self.H, c * self.W, d * self.H) for a, b, c, d in v["zones"]]
        self.focus = (v["focus"][0] * self.W, v["focus"][1] * self.H)
        self.groups = {}      # (kind, stroke width, dash) -> {level: [path data]}
        self.dots = []        # (path data, bbox)
        self.boxes = []       # every emitted bbox, for the audit

    def fade(self, box):
        """0..1 for an element with this bbox. 0 if it is off the canvas or within 2 px of a text zone; it rises to 1
        over D px from the zones, and falls off gently away from the ask dot (everything leads to the ask)."""
        x0, y0, x1, y1 = box
        if x1 < 0 or y1 < 0 or x0 > self.W or y0 > self.H:
            return 0.0
        f = 1.0
        for zx0, zy0, zx1, zy1 in self.zones:
            d = math.hypot(max(zx0 - x1, x0 - zx1, 0), max(zy0 - y1, y0 - zy1, 0))
            if d < 2:
                return 0.0
            f = min(f, smooth((d - 2) / self.v["D"]))
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        r = math.hypot(cx - self.focus[0], cy - self.focus[1]) / math.hypot(self.W, self.H)
        return f * (1 - self.v["falloff"] * smooth(r / 0.85))

    def _level(self, box, weight):
        return round(self.fade(box) * weight * LEVELS)

    def fill(self, d, box, weight=1.0):
        lv = self._level(box, weight)
        if lv > 0:
            self.groups.setdefault(("fill", 0, None), {}).setdefault(lv, []).append(d)
            self.boxes.append(box)

    def stroke(self, pts, sw, weight=1.0, dash=None, step=10.0):
        """A polyline with a baked fade: cut into pieces of at most `step` px, each at its own level; runs of the
        same level are merged into one subpath."""
        g = self.groups.setdefault(("stroke", sw, dash), {})
        prev, h = None, sw / 2
        for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
            n = max(1, int(math.ceil(math.hypot(x2 - x1, y2 - y1) / step)))
            for i in range(n):
                ax, ay = x1 + (x2 - x1) * i / n, y1 + (y2 - y1) * i / n
                bx, by = x1 + (x2 - x1) * (i + 1) / n, y1 + (y2 - y1) * (i + 1) / n
                box = (min(ax, bx) - h, min(ay, by) - h, max(ax, bx) + h, max(ay, by) + h)
                lv = self._level(box, weight)
                if lv <= 0:
                    prev = None
                    continue
                self.boxes.append(box)
                runs = g.setdefault(lv, [])
                if prev == lv:
                    runs[-1] += f"L{f2(bx)} {f2(by)}"
                else:
                    runs.append(f"M{f2(ax)} {f2(ay)}L{f2(bx)} {f2(by)}")
                prev = lv
            # keep a run going across the corner only if the level holds

    def dot(self, x, y, w):
        d = B.fa_dot_d(x, y, w)
        box = (x - w / 2, y - w / 2, x + w / 2, y + w / 2)
        self.dots.append((d, box))
        self.boxes.append(box)

    def svg(self):
        th = self.th
        body = [f'<rect width="{self.W}" height="{self.H}" fill="{th["bg"]}"/>']
        for (kind, sw, dash), levels in sorted(self.groups.items(), key=lambda kv: (kv[0][0], kv[0][1], kv[0][2] or "")):
            for lv in sorted(levels):
                op = f2(th["op"] * min(lv, LEVELS) / LEVELS)
                d = "".join(levels[lv])
                if kind == "fill":
                    body.append(f'<path fill="{th["line"]}" fill-opacity="{op}" d="{d}"/>')
                else:
                    da = f' stroke-dasharray="{dash}"' if dash else ""
                    col, hop = th["hair"]
                    body.append(f'<path fill="none" stroke="{col}" stroke-opacity="{f2(hop * min(lv, LEVELS) / LEVELS)}" stroke-width="{f2(sw)}"'
                                f' stroke-linejoin="round"{da} d="{d}"/>')   # butt caps: runs at different levels abut, never overlap
        for d, _ in self.dots:
            body.append(f'<path fill="{th["dot"]}" d="{d}"/>')
        return B.svg_doc(self.W, self.H, "".join(body), self.title)

    def audit(self):
        """Breaches: emitted bboxes that touch a text zone. Dots: must be exactly one, on canvas, clear of the zones."""
        hit = lambda b, z: not (b[2] <= z[0] or b[0] >= z[2] or b[3] <= z[1] or b[1] >= z[3])
        breaches = sum(1 for b in self.boxes for z in self.zones if hit(b, z))
        ok_dot = len(self.dots) == 1 and all(0 <= b[0] and b[2] <= self.W and 0 <= b[1] and b[3] <= self.H
                                             and not any(hit(b, z) for z in self.zones) for _, b in self.dots)
        return breaches, len(self.dots), ok_dot


# ------------------------------------------------------------------ 01 tick field: structure
def tick_field(a):
    v, sc = a.v, a.v["sc"]
    cell = round(64 * sc)
    cols, rows = a.W // cell + 1, a.H // cell + 1
    ox, oy = (a.W - cols * cell) / 2, (a.H - rows * cell) / 2
    centres = [(ox + (q + 0.5) * cell, oy + (r + 0.5) * cell) for r in range(rows) for q in range(cols)]
    ask = min(centres, key=lambda c: math.hypot(c[0] - a.focus[0], c[1] - a.focus[1]))
    for cx, cy in centres:
        if (cx, cy) == ask:
            a.dot(cx, cy, cell * 0.2)
        else:
            d, box = tick(cx, cy, cell * 0.36)
            a.fill(d, box)


# ------------------------------------------------------------------ 02 ledger rules: the domain
def ledger_rules(a):
    """Ruled ledger paper: date, particulars, pounds, pence and a tick column at the far edge. Each row is ticked;
    the row nearest the focus ends in the ask dot instead. The bars are texture, never figures."""
    v, sc = a.v, a.v["sc"]
    rng = random.Random(f"ledger-{a.title}")
    far = v["anchor"] * a.W
    X = (lambda off: far + off * sc) if v["mirror"] else (lambda off: far - off * sc)
    p = round(52 * sc)
    hair, bar = max(1.0, 1.25 * sc), 7 * sc
    oy = (a.H % p) / 2
    rules_y = [oy + k * p for k in range(a.H // p + 1)]
    for y in rules_y:                                               # horizontal rules, edge to edge
        a.stroke([(-10, y), (a.W + 10, y)], hair, 0.9)
    for off in (30, 74, 260, 620, 720):                             # column rules
        a.stroke([(X(off), -10), (X(off), a.H + 10)], hair, 0.9 if off != 74 else 0.55)
    mids = [y + p / 2 for y in rules_y[:-1]]
    ask = min(mids, key=lambda y: abs(y - a.focus[1]))
    seg = lambda o1, o2, y: B.capsule((X(o1), y), (X(o2), y), bar)
    box = lambda o1, o2, y: (min(X(o1), X(o2)) - bar / 2, y - bar / 2, max(X(o1), X(o2)) + bar / 2, y + bar / 2)
    for y in mids:
        if rng.random() < 0.12 and y != ask:                        # a blank row now and then: nothing to prove
            continue
        pounds = rng.choice((48, 64, 80, 96, 120, 136))
        parts = rng.choice((110, 150, 190, 230, 270, 300))
        for o1, o2 in ((706, 664), (604, 604 - parts), (90, 90 + pounds), (64, 42)):
            a.fill(seg(o1, o2, y), box(o1, o2, y))
        if y == ask:
            a.dot(X(0), y, 13 * sc)
        else:
            d, b = tick(X(0), y, 24 * sc)
            a.fill(d, b)


# ------------------------------------------------------------------ 03 pen line: movement
SHORT = (math.cos(math.radians(45)), math.sin(math.radians(45)))
LONG = (math.cos(math.radians(-50)), math.sin(math.radians(-50)))


def pen_line(a):
    """The pen ticks one line after another: short arm down at 45 degrees, long arm (twice as long) up at 50,
    so the line climbs at about 22 degrees. The main line ends in the ask dot; parallels run on and off the edge."""
    v, sc = a.v, a.v["sc"]
    s = 30 * sc
    sw = max(1.5, 2.0 * sc)
    lines = 1 if (v["theme"][1] == "subtle" and not v["zones"]) else 3     # subtle swatches: one line; the rest: three
    dot_w, gap = 0.62 * s, 0.46 * s
    fx, fy = a.focus
    end = (fx - LONG[0] * (sw / 2 + gap + dot_w / 2), fy - LONG[1] * (sw / 2 + gap + dot_w / 2))
    off = lambda p: p[0] < -3 * s or p[0] > a.W + 3 * s or p[1] < -3 * s or p[1] > a.H + 3 * s
    back = [end]
    while not off(back[-1]):
        c = back[-1]
        b = (c[0] - LONG[0] * 2 * s, c[1] - LONG[1] * 2 * s)
        back += [b, (b[0] - SHORT[0] * s, b[1] - SHORT[1] * s)]
    back.reverse()
    fwd = [end]
    while not off(fwd[-1]):
        c = fwd[-1]
        b = (c[0] + SHORT[0] * s, c[1] + SHORT[1] * s)
        fwd += [b, (b[0] + LONG[0] * 2 * s, b[1] + LONG[1] * 2 * s)]
    a.stroke(back, sw)
    a.dot(fx, fy, dot_w)
    if lines == 3:
        stepx, stepy = SHORT[0] * s + LONG[0] * 2 * s, SHORT[1] * s + LONG[1] * 2 * s
        L = math.hypot(stepx, stepy)
        nx, ny = -stepy / L, stepx / L                              # perpendicular, pointing down-right
        full = back + fwd[1:]
        for k in (-1, 1):
            d = k * 3.1 * s
            a.stroke([(x + nx * d, y + ny * d) for x, y in full], sw, 0.8)


# ------------------------------------------------------------------ 04 match lines: the method
def match_lines(a):
    """Bank bars on one side, book bars on the other; each payment joined to its entry by a hairline (same length,
    because it matches to the penny), with a small tick. One bank bar has no entry: a dashed line to the ask dot."""
    v = a.v
    sc = v["sc"] * (0.78 if a.zones else 1.0)                       # both columns must fit inside the art band
    rng = random.Random(f"match-{a.title}")
    p = round(46 * v["sc"])
    bar, hair = 7 * sc, max(1.0, 1.25 * sc)
    sgn = -1 if v["mirror"] else 1
    barmax, gapc = 190 * sc, (170 if a.zones else 240) * sc
    far = (v["anchor"] + (sgn * 0.02 if a.zones else 0)) * a.W
    kx = far - sgn * (barmax + 40 * sc)        # books column edge (bars grow away from the bank)
    bx = kx - sgn * gapc                       # bank column edge (bars grow away from the books)
    oy = (a.H % p) / 2 + p / 2
    ys = [oy + k * p for k in range(a.H // p)]
    ask = min(range(len(ys)), key=lambda i: abs(ys[i] - a.focus[1]))
    others = [i for i in range(len(ys)) if i != ask]
    perm = others[:]
    for w0 in range(0, len(perm), 3):                               # local reorders only: books are close to bank order
        win = perm[w0:w0 + 3]
        rng.shuffle(win)
        perm[w0:w0 + 3] = win
    pad = 14 * sc
    for i, j in zip(others, perm):
        ln = rng.choice((60, 90, 110, 130, 150, 170, 190)) * sc
        yi, yj = ys[i], ys[j]
        a.fill(B.capsule((bx, yi), (bx - sgn * ln, yi), bar), (min(bx, bx - sgn * ln) - bar, yi - bar, max(bx, bx - sgn * ln) + bar, yi + bar))
        a.fill(B.capsule((kx, yj), (kx + sgn * ln, yj), bar), (min(kx, kx + sgn * ln) - bar, yj - bar, max(kx, kx + sgn * ln) + bar, yj + bar))
        a.stroke([(bx + sgn * pad, yi), (kx - sgn * pad, yj)], hair, 0.9, step=12)
        d, b = tick(kx + sgn * (ln + 26 * sc), yj, 18 * sc)
        a.fill(d, b, 0.9)
    ya, ln = ys[ask], rng.choice((90, 130, 170)) * sc
    a.fill(B.capsule((bx, ya), (bx - sgn * ln, ya), bar), (min(bx, bx - sgn * ln) - bar, ya - bar, max(bx, bx - sgn * ln) + bar, ya + bar))
    dw = 15 * sc
    a.stroke([(bx + sgn * pad, ya), (kx + sgn * (dw / 2) - sgn * (dw + 8 * sc), ya)], hair, 1.0,
             dash=f"{f2(6 * sc)} {f2(7 * sc)}", step=1e6)
    a.dot(kx + sgn * dw / 2, ya, dw)


# ------------------------------------------------------------------ 05 ask ripple: the accent
def ask_ripple(a):
    """One dot and its rings, as in the listening and recorded states, fading outward. Grey rings, one blue dot."""
    v, sc = a.v, a.v["sc"]
    dw = 22 * sc
    gap = 30 * sc
    n = 22 if STRONG(v) else 16
    sw = max(1.0, 1.25 * sc)
    fx, fy = a.focus
    for i in range(1, n + 1):
        r = dw * 0.95 + i * gap
        k = max(24, int(2 * math.pi * r / 6))
        pts = [(fx + r * math.cos(2 * math.pi * t / k), fy + r * math.sin(2 * math.pi * t / k)) for t in range(k + 1)]
        a.stroke(pts, sw, (1 - (i - 1) / n) ** 1.1)
    a.dot(fx, fy, dw)


FAMILIES = [("01", "tick-field", tick_field), ("02", "ledger-rules", ledger_rules), ("03", "pen-line", pen_line),
            ("04", "match-lines", match_lines), ("05", "ask-ripple", ask_ripple)]


# ------------------------------------------------------------------ build, audit, previews
def pixel_breaches(png, art):
    """Count pixels inside the text zones (inset 1 px for antialiasing) that differ from the background."""
    from PIL import Image
    im = Image.open(png).convert("RGB")
    bg = tuple(int(art.th["bg"][i:i + 2], 16) for i in (1, 3, 5))
    n = 0
    for zx0, zy0, zx1, zy1 in art.zones:
        box = (max(0, int(zx0) + 1), max(0, int(zy0) + 1), min(art.W, int(zx1) - 1), min(art.H, int(zy1) - 1))
        if box[2] <= box[0] or box[3] <= box[1]:
            continue
        for px in im.crop(box).getdata():
            if max(abs(px[c] - bg[c]) for c in range(3)) > 2:
                n += 1
    return n


def build_library():
    os.makedirs(SVG_DIR, exist_ok=True)
    os.makedirs(PNG_DIR, exist_ok=True)
    report, total = [], 0
    for num, fam, fn in FAMILIES:
        for vname, v in VARIANTS.items():
            name = f"{num}-{fam}-{vname}"
            a = Art(f"Wafy pattern {num} {fam} {vname}", v)
            fn(a)
            svg_p, png_p = os.path.join(SVG_DIR, name + ".svg"), os.path.join(PNG_DIR, name + ".png")
            open(svg_p, "w", encoding="utf-8").write(a.svg())
            B.rsvg(svg_p, png_p, v["w"])
            br, nd, ok = a.audit()
            px = pixel_breaches(png_p, a)
            total += br + px + (0 if ok else 1)
            report.append((name, br, px, nd, ok, os.path.getsize(svg_p)))
    bad = [r for r in report if r[1] or r[2] or not r[4]]
    for r in bad:
        print(f"  AUDIT {r[0]}: {r[1]} element breaches, {r[2]} pixel breaches, {r[3]} dots")
    big = max(report, key=lambda r: r[5])
    print(f"patterns: {len(report)} variants, {sum(r[1] for r in report)} element breaches, "
          f"{sum(r[2] for r in report)} pixel breaches, {sum(1 for r in report if r[4])}/{len(report)} with one clear dot; "
          f"largest SVG {big[0]} {big[5] // 1024} KB")
    if total:
        raise SystemExit("patterns: audit failed")
    return report


SHEET_CSS = """
body{background:var(--color-canvas)}
.sheet{padding:64px 72px 72px;width:2060px}
.top{display:flex;justify-content:space-between;align-items:flex-end;margin-bottom:40px}
.top h1{font-size:52px;line-height:1.1}
.top p{font-size:20px;color:var(--color-text-secondary);max-width:760px;line-height:1.5;margin-top:12px}
.fam{margin-top:44px}
.fh{display:flex;align-items:baseline;gap:16px;margin-bottom:16px}
.fh b{font-size:26px;font-weight:700;letter-spacing:var(--tracking-tight)}
.fh span{font-size:18px;color:var(--color-text-muted)}
.row{display:flex;gap:20px;margin-bottom:18px;align-items:flex-start}
figure.t{margin:0}
.t img{display:block;height:200px;width:auto;border-radius:10px;outline:1px solid var(--color-border);outline-offset:-1px}
.t figcaption{font-size:14px;color:var(--color-text-muted);margin-top:8px;font-variant-numeric:tabular-nums}
"""


def build_contact_sheet():
    rows1 = ("light-subtle", "light-strong", "dark-subtle", "dark-strong", "square")
    rows2 = ("hero", "hero-dark", "hero-rtl", "banner")
    fams = ""
    for (num, fam, _), P in zip(FAMILIES, C.PATTERNS):
        cell = lambda vn: (f'<figure class="t"><img src="file://{os.path.join(PNG_DIR, f"{num}-{fam}-{vn}.png")}">'
                           f'<figcaption>{vn}</figcaption></figure>')
        fams += (f'<section class="fam"><div class="fh"><b>{num} {P["name"]["en"]}</b><span>{P["job"]["en"]}</span></div>'
                 f'<div class="row">{"".join(cell(v) for v in rows1)}</div><div class="row">{"".join(cell(v) for v in rows2)}</div></section>')
    body = (f'<div class="sheet"><div class="top"><div><div class="eyebrow">Wafy · Patterns</div>'
            f'<h1>Five patterns, one blue dot each.</h1>'
            f'<p>Every family is built from the mark: the tick, its angles, and the ف dot. Grey is what is proved; the one blue dot is the line that was asked.</p></div>'
            f'<div style="width:260px">{B.logo_inline("wafy-lockup.svg")}</div></div>{fams}</div>')
    tmp = tempfile.mkdtemp(prefix="wafy-patterns-")
    html = os.path.join(tmp, "patterns.html")
    open(html, "w", encoding="utf-8").write(B.page_shell("en", "Wafy patterns", body, {"css": SHEET_CSS, "_where": html}, 2204, 1000))
    out = os.path.join(B.PREV, "patterns.png")
    B.render([(html, out, 2204, 1000, "png-full")])
    print("patterns: previews/patterns.png ok")


APPLIED_CSS = """
body{background:var(--color-surface)}
.sheet{padding:64px 72px 72px;width:2204px}
.top h1{font-size:52px;line-height:1.1;margin:10px 0 40px}
.grid{display:grid;grid-template-columns:960px 960px;gap:44px 40px}
.frame{border-radius:14px;overflow:hidden;outline:1px solid var(--color-border);outline-offset:-1px;width:max-content}
.cap{font-size:16px;color:var(--color-text-muted);margin-top:10px}
.slide{position:relative;overflow:hidden;font-family:var(--font-sans);color:var(--color-text)}
.slide>img.pat{position:absolute;inset:0;width:100%;height:100%}
.slide .in{position:relative;height:100%;display:flex;flex-direction:column;justify-content:space-between;box-sizing:border-box}
.hero{width:1920px;height:1080px}
.hero .in{padding:120px 140px}
.hero .lk{width:640px}
.hero .lk svg{width:100%;height:auto;display:block}
.hero h2{font-size:96px;line-height:1.02;letter-spacing:var(--tracking-tight);margin-top:40px;max-width:1000px}
.hero h2.long{font-size:76px;line-height:1.08}
.hero p{font-size:34px;line-height:1.45;color:var(--color-text-secondary);max-width:960px;margin-top:28px}
.hero .ev{font-size:24px;color:var(--color-text-muted);display:flex;gap:14px;align-items:center}
.hero .ev i{width:5px;height:5px;border-radius:50%;background:var(--color-border-control);display:block}
.dark{background:var(--color-text);color:var(--color-on-action)}
.dark p{color:#b8b8b8}
[dir=rtl] .in{font-family:var(--font-arabic)}
[dir=rtl] h2{letter-spacing:0;line-height:1.4}
[dir=rtl] p{line-height:1.8}
.z05{zoom:0.5}
.banner{width:1584px;height:396px}
.banner .in{flex-direction:row;align-items:center;justify-content:flex-end;padding:0 88px}
.banner .txt{display:flex;flex-direction:column;align-items:flex-end;gap:16px;text-align:right}
.banner .lk{width:300px}.banner .lk svg{width:100%;height:auto;display:block}
.banner h2{font-size:56px;line-height:1;letter-spacing:var(--tracking-tight)}
.banner .ev{font-size:18px;color:var(--color-text-muted)}
.square{width:1080px;height:1080px}
.square .in{padding:96px}
.square .lk{width:300px}.square .lk svg{width:100%;height:auto;display:block}
.square h2{font-size:84px;line-height:1.04;letter-spacing:var(--tracking-tight);max-width:620px;margin-top:40px}
"""


def build_applied():
    png = lambda n: "file://" + os.path.join(SVG_DIR, n + ".svg")
    lk, lkw = B.logo_inline("wafy-lockup.svg"), B.logo_inline("wafy-lockup-white.svg")
    tg = {k: [t[k] for t in C.TAGLINES] for k in ("en", "ar")}
    ev = '<i></i>'.join(f"<span>{C.EVENT['en'][k]}</span>" for k in ("name", "place", "date"))
    ev_ar = '<i></i>'.join(f"<span>{C.EVENT['ar'][k]}</span>" for k in ("name", "place", "date"))

    def hero(pat, inner, cls="", d="ltr", lang="en"):
        return (f'<div class="z05"><div class="slide hero {cls}" dir="{d}" lang="{lang}"><img class="pat" src="{png(pat)}">'
                f'<div class="in">{inner}</div></div></div>')
    tiles = [
        (hero("01-tick-field-hero", f'<div class="ev">{ev}</div><div><div class="lk">{lk}</div><h2>{tg["en"][0]}</h2></div><div></div>'),
         "01 Tick field · hero · title card"),
        (hero("02-ledger-rules-hero-rtl", f'<div class="ev">{ev_ar}</div><div><div class="lk">{lk}</div><h2>{tg["ar"][0]}</h2>'
              f'<p>{C.DESCRIPTION["ar"]}</p></div><div></div>', d="rtl", lang="ar"),
         "02 Ledger rules · hero-rtl · Arabic title card"),
        (hero("03-pen-line-hero", f'<div class="ev">{ev}</div><div><h2 class="long">{tg["en"][1]}</h2>'
              f'<p>{C.DESCRIPTION["en"]}</p></div><div class="lk" style="width:300px">{lk}</div>'),
         "03 Pen line · hero · section card"),
        (hero("04-match-lines-hero", f'<div class="ev"><span>How {C.NAME_EN} works</span></div><div><h2 class="long">{tg["en"][2]}</h2>'
              f'<p>{C.DESCRIPTION["en"]}</p></div><div class="lk" style="width:300px">{lk}</div>'),
         "04 Match lines · hero · how-it-works card"),
        (hero("05-ask-ripple-hero-dark", f'<div class="lk">{lkw}</div><div><h2>{tg["en"][0]}</h2><p>{C.DESCRIPTION["en"]}</p></div>'
              f'<div class="ev" style="color:#9a9a9a">{ev}</div>', cls="dark"),
         "05 Ask ripple · hero-dark · end card"),
        (f'<div class="z05"><div class="slide square"><img class="pat" src="{png("03-pen-line-square")}">'
         f'<div class="in"><div><div class="lk">{lk}</div><h2>{tg["en"][0]}</h2></div><div></div></div></div></div>',
         "03 Pen line · square · social post"),
    ]
    grid = "".join(f'<div><div class="frame">{t}</div><div class="cap">{c}</div></div>' for t, c in tiles)
    banner = (f'<div style="margin-top:44px"><div class="frame"><div class="slide banner"><img class="pat" src="{png("01-tick-field-banner")}">'
              f'<div class="in"><div class="txt"><div class="lk">{lk}</div><h2>{tg["en"][0]}</h2><div class="ev">{C.EVENT["en"]["name"]} · '
              f'{C.EVENT["en"]["place"]} · {C.EVENT["en"]["date"]}</div></div></div></div></div>'
              f'<div class="cap">01 Tick field · banner · LinkedIn (left 30% kept for the avatar)</div></div>')
    body = (f'<div class="sheet"><div class="top"><div class="eyebrow">Wafy · Patterns in use</div>'
            f'<h1>The art keeps to its side. The words keep theirs.</h1></div><div class="grid">{grid}</div>{banner}</div>')
    tmp = tempfile.mkdtemp(prefix="wafy-applied-")
    html = os.path.join(tmp, "applied.html")
    open(html, "w", encoding="utf-8").write(B.page_shell("en", "Wafy patterns in use", body, {"css": APPLIED_CSS, "_where": html}, 2204, 1000))
    out = os.path.join(B.PREV, "patterns-applied.png")
    B.render([(html, out, 2204, 1000, "png-full")])
    print("patterns: previews/patterns-applied.png ok")


def build():
    B.build_patterns()          # the original tick-field files (patterns/wafy-tick-field*.svg, .png), unchanged
    build_library()
    build_contact_sheet()
    build_applied()


if __name__ == "__main__":
    build()
