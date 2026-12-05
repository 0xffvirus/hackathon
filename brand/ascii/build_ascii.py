# -*- coding: utf-8 -*-
"""
Wafy in text: the mark, the wordmark, banners, status glyphs, presence frames and text patterns,
for terminals, READMEs, logs, PR footers and the devtools console.

    .render/bin/python brand/build.py ascii

Every Braille and block form is traced from the real geometry (build.mark_parts, build.outline):
the shapes are rasterised with rsvg, then each terminal cell (about twice as tall as wide) is read
as 2x4 Braille dots, 1x2 half blocks or 2x2 quadrants. The 7-bit forms are drawn on the same grid:
the tick is hatched with \\ and / along each arm, the dot is a rounded d8b/Y8P block, and the
wordmark is traced from IBM Plex Sans Bold in the same d8b style. Copy (tagline, status labels,
state names) comes from content.py; colours from tokens.css.

Writes brand/ascii/: the .txt files, ascii.json (every asset with its colour roles, read by
wafy_ascii.py and scripts/lib.sh), ansi/*.ans, console-banner.js; and brand/previews/ascii.png.
"""
import json, math, os, subprocess, sys, tempfile

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
BRAND = os.path.dirname(HERE)
sys.path.insert(0, BRAND)
import build as B      # noqa: E402  mark geometry, outlines, tokens, render()
import content as C    # noqa: E402

CELL = 2.0             # a terminal cell is about twice as tall as it is wide (Menlo 1.93, Plex Mono 2.17)
PREVIEW = os.path.join(BRAND, "previews", "ascii.png")

# ------------------------------------------------------------------ colour roles
# One code per cell in ascii.json. "." is the terminal's own foreground: the tick and the words.
# Blue ("a") appears only on the dot; "r" is the dot's own soft tint (presence rings and halo).
ROLES = {
    ".": "ink", "a": "ask", "r": "ask-soft", "g": "ghost", "m": "muted",
    "e": "error", "p": "proved", "o": "open", "k": "proposed", "b": "strong",
    "R": "ask-soft",   # a faded dot (filled), drawn half-toned so it reads as faded without colour too
}


def _mix(a, b, t):
    """t of colour a over colour b."""
    pa = [int(a.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4)]
    pb = [int(b.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4)]
    return "#" + "".join(f"{round(x * t + y * (1 - t)):02X}" for x, y in zip(pa, pb))


def palette():
    """Light tone = the tokens on canvas. Dark tone = the tokens' on-dark variants on ink."""
    t = lambda k: B.T["color-" + k].upper()
    light_bg, dark_bg = t("canvas"), t("text")
    light = {"bg": light_bg, "ink": t("text"), "ask": t("ask"), "muted": t("open"),
             "proved": t("proved"), "error": t("error"), "open": t("open"), "proposed": t("text")}
    dark = {"bg": dark_bg, "ink": light_bg, "ask": t("ask-on-dark"), "muted": t("text-muted"),
            # Not tokens yet (see README open items): the agent already uses #F2877C for error on ink.
            "proved": "#6CC28A", "error": "#F2877C", "open": "#9A9A9A", "proposed": light_bg}
    for p, soft, ghost in ((light, 0.45, 0.28), (dark, 0.62, 0.4)):   # on ink a tint needs more of the colour to read
        p["ask-soft"] = _mix(p["ask"], p["bg"], soft)
        p["ghost"] = _mix(p["ink"], p["bg"], ghost)
    return {"light": light, "dark": dark}


XTERM_PICK = {"#216E39": 29}   # proved green: the nearest by distance (23) is teal; 29 keeps it green


def xterm256(hexc):
    """Closest xterm-256 index (cube or grey ramp)."""
    if hexc.upper() in XTERM_PICK:
        return XTERM_PICK[hexc.upper()]
    r, g, b = (int(hexc.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4))
    lv = [0, 95, 135, 175, 215, 255]
    best = None
    for i in range(16, 256):
        if i < 232:
            n = i - 16
            c = (lv[n // 36], lv[(n // 6) % 6], lv[n % 6])
        else:
            v = 8 + (i - 232) * 10
            c = (v, v, v)
        rm = (c[0] + r) / 2                    # "redmean": a cheap perceptual weighting, keeps greens green
        d = (2 + rm / 256) * (c[0] - r) ** 2 + 4 * (c[1] - g) ** 2 + (2 + (255 - rm) / 256) * (c[2] - b) ** 2
        if best is None or d < best[0]:
            best = (d, i)
    return best[1]


# ------------------------------------------------------------------ rasterising shapes
def _svg(body, vb, W, H):
    x, y, w, h = vb
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{x} {y} {w} {h}" width="{W}" height="{H}" '
            f'preserveAspectRatio="none">{body}</svg>')


def _rsvg(svg, W, H):
    with tempfile.TemporaryDirectory() as t:
        src, out = os.path.join(t, "a.svg"), os.path.join(t, "a.png")
        open(src, "w").write(svg)
        subprocess.run(["rsvg-convert", "-w", str(W), "-h", str(H), src, "-o", out], check=True)
        return np.asarray(Image.open(out).convert("RGBA"))[:, :, 3] / 255.0


def shape(role, d=None, *, el=None, transform=""):
    """A shape: a filled path, or any SVG element (rings), tagged with a colour role code."""
    tf = f' transform="{transform}"' if transform else ""
    return (role, el if el else f'<path d="{d}"{tf}/>')


def coverage(shapes, vb, cols, rows, sx, sy, ss=8):
    """Per role, the coverage of each sub-cell (rows*sy x cols*sx), shapes stretched into vb."""
    W, H = cols * sx * ss, rows * sy * ss
    out = {}
    for role in dict.fromkeys(r for r, _ in shapes):
        body = "".join(e for r, e in shapes if r == role)
        a = _rsvg(_svg(body, vb, W, H), W, H)
        out[role] = a.reshape(rows * sy, ss, cols * sx, ss).mean(axis=(1, 3))
    return out


def bbox(shapes, guess=(-60, -90, 480, 300), k=4):
    """Tight bounding box of all shapes, measured on a raster of the guess box."""
    x, y, w, h = guess
    a = _rsvg(_svg("".join(e for _, e in shapes), guess, int(w * k), int(h * k)), int(w * k), int(h * k))
    ys, xs = np.nonzero(a > 0.02)
    return (x + xs.min() / k, y + ys.min() / k, (xs.max() - xs.min() + 1) / k, (ys.max() - ys.min() + 1) / k)


def fit(box, cols, rows=None):
    """A viewBox for cols terminal cells: the box's width, height from the cell shape, centred."""
    x, y, w, h = box
    if rows is None:
        rows = max(1, round(cols * h / w / CELL))
    vh = rows * CELL * w / cols
    return (x, y - (vh - h) / 2, w, vh), rows


# ------------------------------------------------------------------ encoders: coverage -> characters + roles
PRIORITY = "aepb.kgmRro"       # when a cell holds two roles, the first in this order colours it

BRAILLE = ((0, 0, 0x01), (1, 0, 0x02), (2, 0, 0x04), (0, 1, 0x08), (1, 1, 0x10), (2, 1, 0x20), (3, 0, 0x40), (3, 1, 0x80))
QUAD = " ▘▝▀▖▌▞▛▗▚▐▜▄▙▟█"     # index = TL 1 | TR 2 | BL 4 | BR 8


def _lit(cov, th):
    return {r: c > th for r, c in cov.items()}


def _cell_role(roles_here):
    for r in PRIORITY:
        if r in roles_here:
            return r
    return "."


def enc_braille(cov, cols, rows, th=0.5):
    lit = _lit(cov, th)
    lines, roles = [], []
    for y in range(rows):
        s, rl = "", ""
        for x in range(cols):
            v, here = 0, set()
            for dy, dx, bit in BRAILLE:
                for r, m in lit.items():
                    if m[y * 4 + dy, x * 2 + dx]:
                        v |= bit
                        here.add(r)
            s += chr(0x2800 + v)
            rl += _cell_role(here) if v else "."
        lines.append(s)
        roles.append(rl)
    return lines, roles


def enc_quads(cov, cols, rows, sy, th=0.5):
    """sy=2: half blocks (▀ ▄ █). With 2x2 sub-cells: quadrant blocks."""
    lit = _lit(cov, th)
    sx = 2 if sy == 2 and next(iter(cov.values())).shape[1] == cols * 2 else 1
    lines, roles = [], []
    for y in range(rows):
        s, rl = "", ""
        for x in range(cols):
            v, here = 0, set()
            for r, m in lit.items():
                if sx == 2:
                    bits = ((0, 0, 1), (0, 1, 2), (1, 0, 4), (1, 1, 8))
                    for dy, dx, bit in bits:
                        if m[y * 2 + dy, x * 2 + dx]:
                            v |= bit
                            here.add(r)
                else:
                    if m[y * 2, x]:
                        v |= 3
                        here.add(r)
                    if m[y * 2 + 1, x]:
                        v |= 12
                        here.add(r)
            s += QUAD[v]
            rl += _cell_role(here) if v else "."
        lines.append(s)
        roles.append(rl)
    return lines, roles


def quant_error(cov, th=0.5):
    """How far the on/off sub-cells are from the true coverage (lower is truer)."""
    return sum(float(np.abs((c > th) - c).sum()) for c in cov.values())


def touching(cov, a, b, th=0.5):
    """True when a lit sub-cell of role a is next to (8-neighbour) or on one of role b."""
    A, Bm = cov[a] > th, cov[b] > th
    grow = Bm.copy()
    grow[1:, :] |= Bm[:-1, :]; grow[:-1, :] |= Bm[1:, :]
    g2 = grow.copy()
    g2[:, 1:] |= grow[:, :-1]; g2[:, :-1] |= grow[:, 1:]
    return bool((A & g2).any())


def asymmetry(cov, th=0.5):
    """The dot is a symmetric squircle: count the cells where its trace is lopsided."""
    if "a" not in cov:
        return 0.0
    m = cov["a"] > th
    ys, xs = np.nonzero(m)
    if not len(ys):
        return 0.0
    c = m[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    return float((c != c[:, ::-1]).sum() + (c != c[::-1, :]).sum()) * 0.5


def best_phase(shapes, vb, cols, rows, sx, sy, apart=("a", "."), steps=4):
    """Try sub-cell offsets of the viewBox; keep the truest one where the dot stays clear of the tick."""
    x, y, w, h = vb
    px, py = w / (cols * sx), h / (rows * sy)
    best = None
    for i in range(steps):
        for j in range(steps):
            v = (x + (i / steps - 0.5) * px, y + (j / steps - 0.5) * py, w, h)
            cov = coverage(shapes, v, cols, rows, sx, sy)
            clear = not (apart and all(k in cov for k in apart) and touching(cov, *apart))
            err = quant_error(cov) + (0 if clear else 1e9) + asymmetry(cov)
            if best is None or err < best[0]:
                best = (err, cov, clear)
    return best[1], best[2]


# ------------------------------------------------------------------ the scenes (all from build.py geometry)
def mark_geometry(size=100.0, pad=0.0):
    tick, dot, g = B.mark_parts(size, pad)
    return tick, dot, g


def scene_mark(split_arms=False, dot_push=0.0, dot_scale=1.0):
    """The mark. dot_push moves the dot further out along the long arm's axis, in units of U
    (only to keep it detached at tiny sizes; the README lists where this is used)."""
    tick, dot, g = mark_geometry()
    ux, uy = math.cos(B.LONG_ANGLE), math.sin(B.LONG_ANGLE)
    D = g["D"]
    k = g["scale"] * B.U * dot_push
    tf = ""
    if dot_push or dot_scale != 1.0:
        tf = (f"translate({B.f2(D[0] + ux * k)} {B.f2(D[1] + uy * k)}) scale({dot_scale}) "
              f"translate({B.f2(-D[0])} {B.f2(-D[1])})")
    if split_arms:
        s = B.capsule(g["A"], g["B"], g["stroke"])
        l_ = B.capsule(g["B"], g["C"], g["stroke"])
        return [shape("s", s), shape("l", l_), shape("a", dot, transform=tf)]
    return [shape(".", tick), shape("a", dot, transform=tf)]


def scene_word(text=C.NAME_EN, size=64.0, x=0.0, baseline=0.0):
    d, b = B.outline(text, B.EN_FONT, size, x, baseline)
    return [shape(".", d)], b


def scene_lockup():
    """Same placement as build.lockup_en_svg: the mark, then "Wafy" with its cap height centred."""
    M, en_size = 100.0, 64.0
    base = M / 2 + 0.698 * en_size / 2
    _, (x0, _, _, _) = B.outline(C.NAME_EN, B.EN_FONT, en_size, 0, base)
    word, _ = scene_word(C.NAME_EN, en_size, M + 0.20 * M - x0, base)
    return scene_mark() + word


# ------------------------------------------------------------------ 7-bit: hatching and the d8b dot
def dot_block(w, h):
    """A rounded square dot in the d8b style, w x h cells."""
    if h == 1:
        return ["o" if w == 1 else "()" if w == 2 else "(" + "8" * (w - 2) + ")"]
    mid = "8" * w
    if w <= 4:
        top, bot = "d" + "8" * (w - 2) + "b", "Y" + "8" * (w - 2) + "P"
    else:
        top, bot = ".d" + "8" * (w - 4) + "b.", "`Y" + "8" * (w - 4) + "P'"
    return [top] + [mid] * (h - 2) + [bot]


def enc_hatch(cols, dot_push=0.0, th=0.42):
    """The mark in 7-bit ASCII: each cell of the short arm is \\, of the long arm /; the dot is a d8b block."""
    sh = scene_mark(split_arms=True, dot_push=dot_push)
    vb, rows = fit(bbox(sh), cols)
    cov = coverage(sh, vb, cols, rows, 1, 1)
    grid = [[" "] * cols for _ in range(rows)]
    role = [["."] * cols for _ in range(rows)]
    corner_x = (fit_corner(sh, vb, cols))
    for y in range(rows):
        for x in range(cols):
            s, l_ = cov["s"][y, x], cov["l"][y, x]
            if s > th and l_ > th:              # where the arms meet, the side of the corner decides
                grid[y][x] = "\\" if x + 0.5 < corner_x else "/"
            elif max(s, l_) > th:
                grid[y][x] = "\\" if s >= l_ else "/"
    # drop lone strokes (no stroke neighbour): they are rounding noise at the caps
    for y in range(rows):
        for x in range(cols):
            if grid[y][x] in "\\/":
                n = sum(grid[yy][xx] in "\\/" for yy in range(max(0, y - 1), min(rows, y + 2))
                        for xx in range(max(0, x - 1), min(cols, x + 2)) if (yy, xx) != (y, x))
                if n == 0:
                    grid[y][x] = " "
    ys, xs = np.nonzero(cov["a"] > 0.3)
    y0, y1, x0, x1 = ys.min(), ys.max(), xs.min(), xs.max()
    blk = dot_block(x1 - x0 + 1, y1 - y0 + 1)
    for j, line in enumerate(blk):
        for i, ch in enumerate(line):
            grid[y0 + j][x0 + i] = ch
            role[y0 + j][x0 + i] = "a"
    # the dot must not touch a stroke (8-neighbour)
    for j in range(y0 - 1, y1 + 2):
        for i in range(x0 - 1, x1 + 2):
            if 0 <= j < rows and 0 <= i < cols and role[j][i] != "a" and grid[j][i] != " ":
                raise ValueError(f"ascii mark {cols}: dot touches the tick at {j},{i}")
    return ["".join(r) for r in grid], ["".join(r) for r in role]


def fit_corner(shapes, vb, cols):
    """The corner of the tick (point B) in cell columns."""
    _, _, g = mark_geometry()
    return (g["B"][0] - vb[0]) / vb[2] * cols


# The colossal-style trace for letters: 2x2 sub-cells per character.
D8B = {0: " ", 15: "8", 14: "d", 13: "b", 11: "Y", 7: "P", 12: "8", 3: "8", 5: "8", 10: "8",
       9: "\\", 6: "/", 8: ".", 4: ".", 1: "'", 2: "'"}


def enc_d8b(cov, cols, rows, th=0.5):
    lit = _lit(cov, th)
    lines, roles = [], []
    for y in range(rows):
        s, rl = "", ""
        for x in range(cols):
            v, here = 0, set()
            for r, m in lit.items():
                for dy, dx, bit in ((0, 0, 1), (0, 1, 2), (1, 0, 4), (1, 1, 8)):
                    if m[y * 2 + dy, x * 2 + dx]:
                        v |= bit
                        here.add(r)
            s += D8B[v]
            rl += _cell_role(here) if v else "."
        lines.append(s)
        roles.append(rl)
    return lines, roles


# ------------------------------------------------------------------ assets
def art(lines, roles, kind, note=""):
    """Normalise an asset: no trailing spaces (Braille keeps its blank cells), roles cut to match."""
    out_l, out_r = [], []
    for l_, r in zip(lines, roles):
        if kind != "braille":
            l_ = l_.rstrip(" ")
        else:
            l_ = l_
        out_l.append(l_)
        out_r.append(r[:len(l_)])
    while out_l and not out_l[-1].strip(" \u2800"):
        out_l.pop(); out_r.pop()
    while out_l and not out_l[0].strip(" \u2800"):
        out_l.pop(0); out_r.pop(0)
    width = max(len(l_) for l_ in out_l)
    return {"kind": kind, "width": width, "lines": out_l, "roles": out_r, "note": note}


def raster_art(shapes, cols, kind, rows=None, apart=("a", ".")):
    sx, sy = {"braille": (2, 4), "blocks": (1, 2), "quads": (2, 2)}[kind]
    vb, rows = fit(bbox(shapes), cols, rows)
    cov, clear = best_phase(shapes, vb, cols, rows, sx, sy, apart=apart)
    if not clear:
        raise ValueError(f"{kind} {cols}: the dot touches the tick at every phase")
    if kind == "braille":
        l_, r = enc_braille(cov, cols, rows)
    else:
        l_, r = enc_quads(cov, cols, rows, sy)
    return art(l_, r, "braille" if kind == "braille" else "blocks")


def hand(lines, roles, kind, note=""):
    """A hand-set asset. roles: same shape as lines, '.' ink and 'a' the dot."""
    assert all(len(l_) == len(r) for l_, r in zip(lines, roles)), lines
    return art(lines, roles, kind, note)


MARK_SIZES = {"sm": 14, "md": 24, "lg": 40}

# 7-bit, small: set by hand on the sm trace (the hatching alone is too coarse at 12 columns).
# The dot is two columns clear of the long arm's end, so it never touches it.
MARK_SM_ASCII = [
    "         d8b",
    "         Y8P",
    "     ///",
    "\\\\\\ ///",
    " \\\\///",
    "  \\/",
]

# "Wafy" in 7-bit, drawn by hand after IBM Plex Sans Bold: a W of two hatched Vs (the tick's own
# construction), a double-storey a, an f with its hook and crossbar, a y with a straight tail.
# Cap height 6 rows, x-height 4, descender 2. The d8b strokes match the 7-bit dot.
WORD_7BIT = {
    "W": ["Y88b    d88b    d88P",
          " Y88b  d8888b  d88P",
          "  Y88bd88PY88bd88P",
          "   Y8888P  Y8888P",
          "    Y88P    Y88P",
          "     YP      YP"],
    "a": ["", "",
          ".d888b.",
          ".d88888",
          "888 888",
          "`Y88888"],
    "f": ["  .d88P",
          "  888",
          "8888888",
          "  888",
          "  888",
          "  888"],
    "y": ["", "",
          "Y88b    d88P",
          " Y88b  d88P",
          "  Y88bd88P",
          "   Y8888P",
          "    d88P",
          "   d88P"],
}


def word_7bit():
    letters, gaps = [WORD_7BIT[c] for c in "Wafy"], [2, 2, 1]
    widths = [max(len(r) for r in l_) for l_ in letters]
    lines = []
    for i in range(max(len(l_) for l_ in letters)):
        s = ""
        for k, (l_, w) in enumerate(zip(letters, widths)):
            s += (l_[i] if i < len(l_) else "").ljust(w) + (" " * gaps[k] if k < len(gaps) else "")
        lines.append(s.rstrip())
    return art(lines, ["." * len(l_) for l_ in lines], "ascii", "Drawn by hand after IBM Plex Sans Bold, cap height 6 rows.")


def build_marks():
    A = {}
    # xs: hand-set from the sm trace. The dot sits above the tick's end, apart.
    A["mark-xs.ascii"] = hand(["v'"], [".a"], "ascii", "One line, 7-bit: the tick v, the raised dot '.")
    A["mark-xs.blocks"] = hand(["✓•"], [".a"], "blocks", "One line: check mark U+2713 and bullet U+2022.")
    # 6 x 4 dots, set by hand: short arm, corner, long arm, and the dot one dot clear of the arm's end
    A["mark-xs.braille"] = hand(["⢄⠔⠈"], ["..a"], "braille", "One line of Braille, 6 x 4 dots, set by hand from the sm trace.")
    for name, cols in MARK_SIZES.items():
        push = {"sm": 0.5, "md": 0.0, "lg": 0.0}[name]
        if name == "sm":
            A["mark-sm.ascii"] = hand(MARK_SM_ASCII, ["." * len(l_) if "d8b" not in l_ and "Y8P" not in l_
                                                      else " " * 9 + "aaa" for l_ in MARK_SM_ASCII], "ascii",
                                      "7-bit, set by hand on the sm trace.")
        else:
            A[f"mark-{name}.ascii"] = art(*enc_hatch(cols, dot_push=push), "ascii",
                                          "7-bit, traced: each cell of the short arm is \\, of the long arm /; the dot a d8b block.")
        A[f"mark-{name}.blocks"] = raster_art(scene_mark(), cols, "blocks")
        A[f"mark-{name}.braille"] = raster_art(scene_mark(), cols, "braille")
    return A


def build_words(marks):
    A = {}
    word, b = scene_word()
    for kind, cols in (("blocks", 40), ("braille", 32)):
        A[f"wordmark.{kind}"] = raster_art(word, cols, kind, apart=None)
        A[f"wordmark.{kind}"]["note"] = "Traced from the outlined wordmark (IBM Plex Sans Bold)."
    A["wordmark.ascii"] = word_7bit()
    # the lockup: the mark and the word as the logo places them
    # the lockups: the md mark and the word, each traced at its best, placed as in the logo
    for kind in ("blocks", "braille"):
        A[f"lockup.{kind}"] = compose_lockup(marks[f"mark-md.{kind}"], A[f"wordmark.{kind}"], gap=5)
    A["lockup.ascii"] = lockup_ascii({**marks, **A})
    return A


def compose_lockup(mk, wd, gap=5):
    """Mark, then the word with its cap height centred on the mark (as build.lockup_en_svg does).
    In the word's box (f's top to y's tail), the cap height's centre sits at about 0.416 of the height."""
    H, h = len(mk["lines"]), len(wd["lines"])
    top = max(0, round(H / 2 - 0.416 * h))
    pad = "\u2800" if mk["kind"] == "braille" else " "
    lines, roles = [], []
    for i in range(max(H, top + h)):
        la = mk["lines"][i] if i < H else ""
        ra = mk["roles"][i] if i < H else ""
        lb = wd["lines"][i - top] if 0 <= i - top < h else ""
        rb = wd["roles"][i - top] if 0 <= i - top < h else ""
        if mk["kind"] == "braille":
            la = la or pad * mk["width"]
            ra = ra or "." * mk["width"]
            lb = lb or pad * wd["width"]
            rb = rb or "." * wd["width"]
        fill = (mk["width"] - len(la) + gap) if lb.strip(" \u2800") or mk["kind"] == "braille" else 0
        lines.append(la + pad * fill + (lb if fill or lb.strip(" \u2800") else ""))
        roles.append(ra + "." * fill + (rb if fill or lb.strip(" \u2800") else ""))
    return art(lines, roles, mk["kind"], "The md mark and the traced word, placed as in the logo.")


def lockup_ascii(A):
    """7-bit lockup: the md mark and the hand-drawn word, cap height centred on the mark as in the logo."""
    mk, wd = A["mark-md.ascii"], A["wordmark.ascii"]
    H = len(mk["lines"])
    cap = 6
    top = round((H - cap) / 2)              # the word's cap height centred on the mark
    lines, roles = [], []
    for i in range(max(H, top + len(wd["lines"]))):
        la = mk["lines"][i] if i < H else ""
        ra = mk["roles"][i] if i < H else ""
        lb = wd["lines"][i - top] if 0 <= i - top < len(wd["lines"]) else ""
        fill = mk["width"] - len(la) + 4 if lb else 0
        lines.append(la + " " * fill + lb)
        roles.append(ra + "." * (fill + len(lb)))
    return art(lines, roles, "ascii", "The md mark and the 7-bit word, placed as in the logo (gap 4 columns).")


def beside(a, b, gap=2, valign="bottom"):
    """Place two assets side by side (a left), padding a to its width."""
    ha, hb = len(a["lines"]), len(b["lines"])
    H = max(ha, hb)
    oa = {"bottom": H - ha, "center": (H - ha) // 2, "top": 0}[valign]
    ob = {"bottom": H - hb, "center": (H - hb + 1) // 2, "top": 0}[valign]
    lines, roles = [], []
    pad = "\u2800" if a["kind"] == "braille" else " "
    for i in range(H):
        la = a["lines"][i - oa] if 0 <= i - oa < ha else ""
        ra = a["roles"][i - oa] if 0 <= i - oa < ha else ""
        lb = b["lines"][i - ob] if 0 <= i - ob < hb else ""
        rb = b["roles"][i - ob] if 0 <= i - ob < hb else ""
        fill = a["width"] - len(la) + gap
        lines.append(la + (pad if a["kind"] == "braille" else " ") * fill + lb)
        roles.append(ra + "." * fill + rb)
    return art(lines, roles, a["kind"])


def with_text(a, rows_text, gap=3, first_row=None):
    """Plain-text lines (name, tagline) to the right of an art block, from first_row down."""
    H = max(len(a["lines"]), len(rows_text))
    start = first_row if first_row is not None else (H - len(rows_text)) // 2
    lines, roles = [], []
    for i in range(H):
        la = a["lines"][i] if i < len(a["lines"]) else ""
        ra = a["roles"][i] if i < len(a["roles"]) else ""
        t = rows_text[i - start] if 0 <= i - start < len(rows_text) else ""
        fill = a["width"] - len(la) + gap if t else 0
        pad = ("\u2800" if a["kind"] == "braille" else " ")
        lines.append(la + pad * fill + t if t else la)
        roles.append(ra + "." * (fill + len(t)) if t else ra)
    return art(lines, roles, a["kind"])


def below(a, rows_text, gap=1, indent=0):
    blank = "\u2800" * a["width"] if a["kind"] == "braille" else ""
    lines = list(a["lines"]) + [blank] * gap + [" " * indent + t for t in rows_text]
    roles = list(a["roles"]) + ["." * len(blank)] * gap + ["." * (indent + len(t)) for t in rows_text]
    return art(lines, roles, a["kind"])


def build_banners(A):
    tag = C.TAGLINES[C.RECOMMENDED]["en"]
    out = {}
    # banner-sm: the small mark beside the name and the tagline in the terminal's own font
    for kind in ("ascii", "blocks", "braille"):
        mk = A[f"mark-sm.{kind}"]
        n = len(mk["lines"])
        b = with_text(mk, [C.NAME_EN, tag], gap=3, first_row=max(0, n - 2))
        i = n - 2                                      # the name in the terminal's bold
        b["roles"][i] = b["roles"][i][:len(b["lines"][i]) - len(C.NAME_EN)] + "b" * len(C.NAME_EN)
        out[f"banner-sm.{kind}"] = b
    # banner: the lockup with the tagline under it
    for kind in ("ascii", "blocks", "braille"):
        lk = A[f"lockup.{kind}"]
        out[f"banner.{kind}"] = below(lk, [tag], gap=1)
    return out


# ------------------------------------------------------------------ status glyphs (the five badges)
STATUS_GLYPHS = {
    # key: (unicode glyph, 7-bit glyph, role code, data key the demo uses)
    "proved":   ("✓", "[x]", "p", "cleared"),
    "proposed": ("◇", "[~]", "k", "proposed"),
    "ask":      ("●", "[?]", "a", "ask"),
    "open":     ("○", "[ ]", "o", "open"),
    "error":    ("✕", "[!]", "e", "error"),
}


def build_status():
    s = {}
    for st in C.STATUSES:
        g, g7, role, data_key = STATUS_GLYPHS[st["key"]]
        s[st["key"]] = {"glyph": g, "ascii": g7, "label": st["en"].lower(), "label_ar": st["ar"],
                        "meaning": st["meaning_en"], "role": ROLES[role], "code": role,
                        "token": "--color-" + st["var"], "data_key": data_key}
    w = max(len(v["label"]) for v in s.values())
    lines, roles, lines7, roles7 = [], [], [], []
    for k, v in s.items():
        a = f'{v["glyph"]} {v["label"].ljust(w)}  {v["meaning"]}'
        b = f'{v["ascii"]} {v["label"].ljust(w)}  {v["meaning"]}'
        lines.append(a.rstrip()); roles.append(v["code"] + "." * (len(a.rstrip()) - 1))
        lines7.append(b.rstrip()); roles7.append(v["code"] * 3 + "." * (len(b.rstrip()) - 3))
    return s, {"status.blocks": art(lines, roles, "blocks"), "status.ascii": art(lines7, roles7, "ascii")}


# ------------------------------------------------------------------ presence: one still per state
def presence_scene(state, t=1.0):
    """Shapes for one presence state, in the mark's 100-unit box; t is the pen's progress (thinking)."""
    tick, dot, g = mark_geometry()
    A, Bp, Cc, D = g["A"], g["B"], g["C"], g["D"]
    st, dw = g["stroke"], g["dot"]
    sh, lo = B.capsule(A, Bp, st), B.capsule(Bp, Cc, st)
    hair = 2.6                                        # about one Braille dot at the frame size
    ring = lambda r, role: shape(role, el=f'<circle cx="{B.f2(D[0])}" cy="{B.f2(D[1])}" r="{B.f2(r)}" '
                                          f'fill="none" stroke="#000" stroke-width="{hair}"/>')
    def dot_at(scale=1.0, role="a"):
        tf = (f"translate({B.f2(D[0])} {B.f2(D[1])}) scale({scale}) translate({B.f2(-D[0])} {B.f2(-D[1])})"
              if scale != 1 else "")
        return shape(role, dot, transform=tf)

    def pen(frac):
        """The tick drawn by the pen up to frac of its length (short arm, then long arm)."""
        l1, l2 = math.dist(A, Bp), math.dist(Bp, Cc)
        L = (l1 + l2) * frac
        if L <= 0:
            return []
        if L <= l1:
            e = (A[0] + (Bp[0] - A[0]) * L / l1, A[1] + (Bp[1] - A[1]) * L / l1)
            return [shape(".", B.capsule(A, e, st))]
        f = (L - l1) / l2
        e = (Bp[0] + (Cc[0] - Bp[0]) * f, Bp[1] + (Cc[1] - Bp[1]) * f)
        return [shape(".", sh), shape(".", B.capsule(Bp, e, st))]

    if state == "idle":
        return [shape(".", tick), dot_at()]
    if state == "connecting":       # the pen has drawn the short arm; the long arm is a ghost; the dot half-faded
        return [shape("g", lo)] + pen(0.36) + [dot_at(0.8, "R")]
    if state == "listening":        # the dot draws in a little; two hairline rings
        return [shape(".", tick), dot_at(0.9), ring(dw * 0.95, "r"), ring(dw * 1.45, "r")]
    if state == "thinking":         # the tick dimmed, the pen re-tracing it
        return [shape("g", tick)] + pen(t) + [dot_at()]
    if state == "speaking":         # the dot up, one flat halo of its own colour (a band, apart from the dot)
        return [shape(".", tick), dot_at(1.15),
                shape("r", el=f'<circle cx="{B.f2(D[0])}" cy="{B.f2(D[1])}" r="{B.f2(dw * 1.02)}" fill="none" '
                              f'stroke="#000" stroke-width="{B.f2(dw * 0.3)}"/>')]
    if state == "recorded":         # one ripple left, the dot home and still
        return [shape(".", tick), dot_at(), ring(dw * 1.2, "r")]
    if state == "ended":            # everything rests, muted
        return [shape("g", tick), dot_at(1.0, "m")]
    if state == "error":            # the dot dimmed inside one thin ring in the error colour
        return [shape(".", tick), dot_at(1.0, "R"), ring(dw * 0.95, "e")]
    raise KeyError(state)


PRESENCE_COLS = 24


def presence_box():
    """One box for every state, so frames swap in place: the mark plus the widest ring."""
    boxes = [bbox(presence_scene(s)) for s in ("idle", "listening", "speaking", "recorded")]
    x0 = min(b[0] for b in boxes); y0 = min(b[1] for b in boxes)
    x1 = max(b[0] + b[2] for b in boxes); y1 = max(b[1] + b[3] for b in boxes)
    return (x0 - 1, y0 - 1, x1 - x0 + 2, y1 - y0 + 2)


def presence_frame(shapes, vb, rows):
    cov = coverage(shapes, vb, PRESENCE_COLS, rows, 2, 4)
    # faded parts (ghost tick, muted or faded dot) are half-toned, so a state reads without colour too
    yy, xx = np.indices(next(iter(cov.values())).shape)
    for r in ("g", "m", "R"):
        if r in cov:
            cov[r] = np.where((xx + yy) % 2 == 0, cov[r], 0.0)
    # a ring never runs through the tick: it stops one dot short of it
    solid = sum(cov[r] > 0.5 for r in (".", "g") if r in cov) > 0
    halo = solid.copy()
    halo[1:, :] |= solid[:-1, :]; halo[:-1, :] |= solid[1:, :]
    h2 = halo.copy(); h2[:, 1:] |= halo[:, :-1]; h2[:, :-1] |= halo[:, 1:]
    for r in ("r", "e"):
        if r in cov:
            cov[r] = np.where(h2, 0.0, cov[r])
    l_, r = enc_braille(cov, PRESENCE_COLS, rows)
    return {"kind": "braille", "width": PRESENCE_COLS, "lines": l_, "roles": r}


def build_presence():
    vb, rows = fit(presence_box(), PRESENCE_COLS)
    words = {k: (label, line) for k, label, line in C.AGENT["states"]}
    out = {}
    for state in words:
        f = presence_frame(presence_scene(state, t=0.55), vb, rows)   # thinking: the pen halfway
        f["label"], f["meaning"] = words[state]
        f["note"] = f"{words[state][0]}: {words[state][1]}"
        out[state] = f
    # the pen re-tracing the tick, for a CLI that waits (thinking). Never a spinner: the dot holds still.
    seq = [0.0, 0.12, 0.24, 0.34, 0.36, 0.5, 0.64, 0.78, 0.9, 1.0, 1.0, 1.0]
    trace = [presence_frame(presence_scene("thinking", t), vb, rows) for t in seq]
    return out, {"fps": 6, "frames": [{"lines": f["lines"], "roles": f["roles"]} for f in trace],
                 "note": "The pen draws the short arm, a beat at the corner, then the long arm; it holds, then repeats. "
                         "About 2 s a pass at 6 fps, as in AGENT.md's thinking (2.4 s)."}


# ------------------------------------------------------------------ text patterns
FIELD_STEP, FIELD_OFFSET = 4, 3       # ticks every 4 columns from column 3: ends exactly at 40, 72 and 80


def tick_field(width, rows=3, seven_bit=False):
    """Rows of ticks, every line proved; one tick (two thirds across, middle row) is the ask dot."""
    tk, dt = ("v", "o") if seven_bit else ("✓", "•")
    n = (width - 1 - FIELD_OFFSET) // FIELD_STEP + 1
    ask = (rows // 2, round(n * 2 / 3))
    lines, roles = [], []
    for r in range(rows):
        s, rl = " " * FIELD_OFFSET, "." * FIELD_OFFSET
        for i in range(n):
            ch, role = (dt, "a") if (r, i) == ask else (tk, "g")
            s += ch + ("" if i == n - 1 else " " * (FIELD_STEP - 1))
            rl += role + ("" if i == n - 1 else "." * (FIELD_STEP - 1))
        lines.append(s); roles.append(rl)
    assert all(len(l_) == width for l_ in lines)
    return art(lines, roles, "ascii" if seven_bit else "blocks",
               "Every tick is a proved line; the one dot is the line that was asked.")


def tick_rule(width, seven_bit=False):
    """One line: a tick field divider for READMEs and PR footers."""
    return {**tick_field(width, rows=1, seven_bit=seven_bit), "note": "Divider: one row of the tick field."}


def ledger(width, rows=4, seven_bit=False):
    """Ruled ledger lines, each closed with a tick; one runs dashed into the ask dot (no match in the books)."""
    solid, dash, tk, dt = ("-", ". ", "v", "o") if seven_bit else ("─", "┄", "✓", "•")
    ask_row = rows - 2
    lines, roles = [], []
    for r in range(rows):
        if r == ask_row:
            body = width - 2
            cut = round(body * 0.62)
            if seven_bit:
                tail = (dash * body)[: body - cut]
            else:
                tail = dash * (body - cut)
            s = solid * cut + tail + " " + dt
            rl = "g" * cut + "g" * len(tail) + ".a"
        else:
            s = solid * (width - 2) + " " + tk
            rl = "g" * (width - 2) + ".g"
        lines.append(s); roles.append(rl)
    assert all(len(l_) == width for l_ in lines), [len(l_) for l_ in lines]
    return art(lines, roles, "ascii" if seven_bit else "blocks",
               "A ledger: each line closed with a tick; one runs dashed into the ask dot.")


def ledger_rule(width, seven_bit=False):
    """One line: solid, then dashed into the dot. The divider version of the ledger."""
    one = ledger(width, rows=2, seven_bit=seven_bit)
    return {**art(one["lines"][:1], one["roles"][:1], one["kind"]), "note": "Divider: the asked ledger line."}


def build_patterns():
    out = {}
    for w in (40, 72, 80):
        out[f"tick-field-{w}.blocks"] = tick_field(w)
        out[f"tick-field-{w}.ascii"] = tick_field(w, seven_bit=True)
        out[f"tick-rule-{w}.blocks"] = tick_rule(w)
        out[f"tick-rule-{w}.ascii"] = tick_rule(w, seven_bit=True)
        out[f"ledger-{w}.blocks"] = ledger(w)
        out[f"ledger-{w}.ascii"] = ledger(w, seven_bit=True)
        out[f"ledger-rule-{w}.blocks"] = ledger_rule(w)
        out[f"ledger-rule-{w}.ascii"] = ledger_rule(w, seven_bit=True)
    # exactly one ask dot per field and per line, and blue only on it
    for k, a in out.items():
        assert sum(r.count("a") for r in a["roles"]) == 1, k
    return out


# ------------------------------------------------------------------ ANSI
def sgr(hexc, depth):
    if depth == "truecolor":
        r, g, b = (int(hexc.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4))
        return f"\x1b[38;2;{r};{g};{b}m"
    return f"\x1b[38;5;{xterm256(hexc)}m"


def ansi(a, tone="dark", depth="truecolor"):
    """An asset with its roles coloured. '.' stays the terminal's own foreground."""
    P = palette()[tone]
    out = []
    for l_, r in zip(a["lines"], a["roles"]):
        s, cur = "", "."
        for ch, code in zip(l_, r.ljust(len(l_), ".")):
            code = "." if ch in " \u2800" else code
            if code != cur:
                s += "\x1b[0m" + ("" if code in ".k" else "\x1b[1m" if ROLES[code] == "strong" else sgr(P[ROLES[code]], depth))
                cur = code
            s += ch
        out.append(s + ("\x1b[0m" if cur != "." else ""))
    return "\n".join(out) + "\n"


# ------------------------------------------------------------------ console banner (devtools)
def console_js(a, tag):
    """The mark and the tagline for the devtools console. Non-ASCII is escaped, so the file works
    whatever encoding the page declares."""
    P = palette()
    fmt, styles = "", []
    for l_, r in zip(a["lines"], a["roles"]):
        cur, buf = None, ""
        for ch, code in zip(l_, r.ljust(len(l_), ".")):
            code = "a" if code == "a" and ch not in " \u2800" else "."
            if code != cur and buf:
                fmt += "%c" + buf; styles.append(cur); buf = ""
            cur, buf = code, buf + ch
        if buf:
            fmt += "%c" + buf; styles.append(cur)
        fmt += "\n"
    fmt += "%c" + tag
    styles.append("b")
    return f"""/* Wafy in the devtools console. Generated by brand/ascii/build_ascii.py; edit there.
   Include once: <script src="/brand/ascii/console-banner.js" defer></script>
   The dot takes --color-ask (or --color-ask-on-dark in a dark scheme) from the page, else the token value. */
(function () {{
  try {{
    var css = getComputedStyle(document.documentElement);
    var dark = window.matchMedia && matchMedia("(prefers-color-scheme: dark)").matches;
    var ask = (css.getPropertyValue(dark ? "--color-ask-on-dark" : "--color-ask") || "").trim()
      || (dark ? "{P['dark']['ask']}" : "{P['light']['ask']}");
    var mono = "font-family: 'IBM Plex Mono', ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; font-size: 12px; line-height: 1.15;";
    var s = {{ ".": mono + " color: inherit;", "a": mono + " color: " + ask + ";", "b": mono + " font-weight: 600; color: inherit;" }};
    var parts = {json.dumps(styles)}.map(function (k) {{ return s[k]; }});
    console.log.apply(console, [{json.dumps(fmt)}].concat(parts));
  }} catch (e) {{ /* never break the page for a banner */ }}
}})();
"""


# ------------------------------------------------------------------ preview sheet
def _cell_svg(a, P, cw, ch, x0=0, y0=0):
    """An asset as SVG, like a terminal: Braille and blocks drawn as geometry, everything else as text."""
    out = []
    col = lambda code: "var(--fg)" if code in ".bk" else P[ROLES[code]]
    for j, (l_, r) in enumerate(zip(a["lines"], a["roles"])):
        for i, (c, code) in enumerate(zip(l_, r.ljust(len(l_), "."))):
            x, y = x0 + i * cw, y0 + j * ch
            o = ord(c)
            if c in " \u2800":
                continue
            fill = col(code)
            if 0x2800 < o <= 0x28FF:
                v = o - 0x2800
                rr = cw * 0.17
                for dy, dx, bit in BRAILLE:
                    if v & bit:
                        out.append(f'<circle cx="{x + cw * (0.27 + 0.46 * dx):.2f}" cy="{y + ch * (0.14 + 0.24 * dy):.2f}" r="{rr:.2f}" fill="{fill}"/>')
            elif c in QUAD and c != " ":
                v = QUAD.index(c)
                for dy, dx, bit in ((0, 0, 1), (0, 1, 2), (1, 0, 4), (1, 1, 8)):
                    if v & bit:
                        out.append(f'<rect x="{x + dx * cw / 2:.2f}" y="{y + dy * ch / 2:.2f}" width="{cw / 2 + 0.6:.2f}" height="{ch / 2 + 0.6:.2f}" fill="{fill}"/>')
            elif c in "●○◇✕":   # not in Plex Mono: drawn as geometry, so no fallback font reaches a PDF
                cx, cy, r, sw = x + cw / 2, y + ch * 0.5, cw * 0.3, cw * 0.11
                line = f'fill="none" stroke="{fill}" stroke-width="{sw:.2f}"'
                out.append({"●": f'<circle cx="{cx:.2f}" cy="{cy:.2f}" r="{r:.2f}" fill="{fill}"/>',
                            "○": f'<circle cx="{cx:.2f}" cy="{cy:.2f}" r="{r - sw / 2:.2f}" {line}/>',
                            "◇": f'<path d="M{cx:.2f} {cy - r * 1.15:.2f}L{cx + r:.2f} {cy:.2f}L{cx:.2f} {cy + r * 1.15:.2f}L{cx - r:.2f} {cy:.2f}Z" {line}/>',
                            "✕": f'<path d="M{cx - r * .8:.2f} {cy - r * .8:.2f}L{cx + r * .8:.2f} {cy + r * .8:.2f}M{cx + r * .8:.2f} {cy - r * .8:.2f}L{cx - r * .8:.2f} {cy + r * .8:.2f}" {line} stroke-linecap="round"/>'}[c])
            else:
                esc = {"<": "&lt;", ">": "&gt;", "&": "&amp;"}.get(c, c)
                out.append(f'<text x="{x + cw / 2:.2f}" y="{y + ch * 0.72:.2f}" fill="{fill}">{esc}</text>')
    return "".join(out)


def art_svg(a, P, cw=10.0):
    ch = cw * CELL
    W, H = a["width"] * cw, len(a["lines"]) * ch
    return (f'<svg class="art" viewBox="0 0 {W:.1f} {H:.1f}" width="{W:.1f}" height="{H:.1f}" '
            f'style="font-size:{cw / 0.6:.2f}px">{_cell_svg(a, P, cw, ch)}</svg>')


def build_preview(A, presence, trace):
    P = palette()
    fonts = os.path.relpath(os.path.join(BRAND, "fonts"), HERE)
    tok = os.path.relpath(os.path.join(BRAND, "tokens.css"), HERE)

    def tile(a, cw, label, tone):
        return (f'<figure><div class="box">{art_svg(a, P[tone], cw)}</div>'
                f'<figcaption><code>{label}</code></figcaption></figure>')

    def panel(tone):
        P_ = P[tone]
        t = lambda k, cw: tile(A[k], cw, k, tone)
        marks = "".join(t(f"mark-{s}.{k}", 6) for k in ("ascii", "blocks", "braille") for s in ("xs", "sm", "md", "lg"))
        banners = "".join(t(k, 6) for k in ("banner-sm.blocks", "banner-sm.ascii", "banner-sm.braille"))
        big = "".join(t(k, 5) for k in ("banner.blocks", "banner.braille", "banner.ascii"))
        pres = "".join(tile(presence[s], 4, f'{s} · {presence[s]["label"]}', tone) for s in presence)
        tr = "".join(tile({**f, "width": 24, "kind": "braille"}, 2.5, f"{i:02d}", tone)
                     for i, f in enumerate(trace["frames"][:10]))
        pats = "".join(t(k, 5.5) for k in ("tick-field-72.blocks", "ledger-72.blocks", "tick-rule-72.blocks",
                                            "ledger-rule-72.blocks", "tick-field-72.ascii", "ledger-72.ascii"))
        stat = "".join(t(k, 6) for k in ("status.blocks", "status.ascii"))
        return f'''<section class="panel {tone}" style="--fg:{P_["ink"]};--bg:{P_["bg"]}">
  <div class="ph"><b>{"On a light terminal" if tone == "light" else "On a dark terminal"}</b><span>ask {P_["ask"]}</span></div>
  <h3>The mark · 7-bit, blocks, Braille · xs sm md lg</h3><div class="row marks">{marks}</div>
  <h3>Banners</h3><div class="row">{banners}</div><div class="row">{big}</div>
  <h3>Presence · one still per state</h3><div class="row pres">{pres}</div>
  <h3>Thinking · the pen re-traces the tick</h3><div class="row pres">{tr}</div>
  <h3>Status glyphs</h3><div class="row col">{stat}</div>
  <h3>Text patterns · 72 columns</h3><div class="row col">{pats}</div>
</section>'''

    html = f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><title>Wafy in text</title>
<link rel="stylesheet" href="{tok}">
<style>
@font-face{{font-family:"Plex Mono";src:url("{fonts}/IBMPlexMono-Regular.woff2") format("woff2");font-weight:400}}
@font-face{{font-family:"Plex Mono";src:url("{fonts}/IBMPlexMono-Bold.woff2") format("woff2");font-weight:700}}
*{{box-sizing:border-box}} html,body{{margin:0}}
body{{font-family:var(--font-sans);background:var(--color-canvas);color:var(--color-text);padding:72px 80px;width:1920px;-webkit-font-smoothing:antialiased}}
.eyebrow{{font-size:15px;font-weight:600;letter-spacing:var(--tracking-label);text-transform:uppercase;color:var(--color-text-muted)}}
h1{{font-size:64px;margin:10px 0 12px;letter-spacing:var(--tracking-tight);line-height:1.05}}
.lead{{font-size:22px;color:var(--color-text-secondary);max-width:1120px;margin:0 0 40px;line-height:1.5}}
.grid{{display:grid;grid-template-columns:1fr 1fr;gap:32px;align-items:start}}
.panel{{background:var(--bg);color:var(--fg);border-radius:24px;padding:36px 40px 28px}}
.panel.light{{background:var(--color-surface);box-shadow:var(--shadow-soft)}}
.ph{{display:flex;justify-content:space-between;align-items:baseline;margin-bottom:4px}}
.ph b{{font-size:28px;letter-spacing:var(--tracking-tight)}} .ph span{{font-family:"Plex Mono",monospace;font-size:14px;opacity:.7}}
h3{{font-size:13px;font-weight:600;letter-spacing:var(--tracking-label);text-transform:uppercase;opacity:.6;margin:30px 0 12px}}
.row{{display:flex;flex-wrap:wrap;gap:18px 32px;align-items:flex-end;margin-bottom:14px}}
.row.col{{flex-direction:column;align-items:flex-start;gap:12px}}
.row.marks{{display:grid;grid-template-columns:repeat(4,auto);justify-content:start;align-items:end;gap:20px 40px}}
.row.pres{{gap:14px 22px}}
figure{{margin:0}} figcaption{{margin-top:6px}}
figcaption code{{font-family:"Plex Mono",monospace;font-size:12px;opacity:.6}}
svg.art{{display:block;font-family:"Plex Mono","JetBrainsMono NF","Adwaita Mono",monospace;font-weight:700;text-anchor:middle;overflow:visible}}
svg.art rect{{shape-rendering:crispEdges}}
</style></head><body>
<div class="eyebrow">Wafy in text</div>
<h1>The mark, traced into the terminal.</h1>
<p class="lead">Every Braille and block form is traced from the logo's own geometry; the 7-bit forms are drawn on the same grid.
Blue is only ever the dot. Drawn the way a terminal draws: each cell twice as tall as wide, at one type size per row.</p>
<div class="grid">{panel("light")}{panel("dark")}</div>
</body></html>"""
    path = os.path.join(HERE, "preview.html")
    open(path, "w", encoding="utf-8").write(html)
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        br = p.chromium.launch(**({"executable_path": B.CHROMIUM} if os.path.exists(B.CHROMIUM) else {}))
        pg = br.new_page(viewport={"width": 1920, "height": 1200}, device_scale_factor=1)
        pg.goto("file://" + path)
        pg.evaluate("document.fonts.ready")
        pg.wait_for_timeout(200)
        pg.screenshot(path=PREVIEW, full_page=True)
        br.close()
    os.remove(path)


# ------------------------------------------------------------------ write everything
def build():
    A = {}
    A.update(build_marks())
    A.update(build_words(A))
    A.update(build_banners(A))
    status, stat_art = build_status()
    A.update(stat_art)
    A.update(build_patterns())
    presence, trace = build_presence()

    # every block: no trailing spaces, no line wider than its width
    for k, a in list(A.items()) + [(f"presence/{s}", f) for s, f in presence.items()]:
        for l_ in a["lines"]:
            assert l_ == l_.rstrip(" "), (k, repr(l_))
            assert len(l_) <= a["width"], k

    def write(rel, text):
        p = os.path.join(HERE, rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        open(p, "w", encoding="utf-8").write(text)

    for k, a in A.items():
        write(f"{k}.txt", "\n".join(a["lines"]) + "\n")
    for s, f in presence.items():
        write(f"presence/{s}.txt", "\n".join(f["lines"]) + "\n")
    write("presence/thinking-trace.txt",
          "\n\n".join("\n".join(f["lines"]) for f in trace["frames"]) + "\n")

    P = palette()
    data = {
        "_": "Generated by brand/ascii/build_ascii.py from the mark's geometry, content.py and tokens.css. Do not edit.",
        "cell": CELL,
        "roles": ROLES,
        "palette": {tone: {k: {"hex": v, "xterm256": xterm256(v)} for k, v in p.items()} for tone, p in P.items()},
        "basic16": {"ask": 34, "ask-soft": 34, "proved": 32, "error": 31, "open": 90, "muted": 90, "ghost": 90, "proposed": 39},
        "assets": A,
        "status": status,
        "presence": presence,
        "thinking_trace": trace,
        "tagline": C.TAGLINES[C.RECOMMENDED]["en"],
        "name": {"en": C.NAME_EN, "ar": C.NAME_AR},
    }
    write("ascii.json", json.dumps(data, ensure_ascii=False, indent=1) + "\n")

    # ANSI files for cat: the most used assets, truecolor, both tones
    for k in ("banner-sm.blocks", "banner.blocks", "mark-md.blocks", "mark-md.braille", "status.blocks"):
        for tone in ("dark", "light"):
            write(f"ansi/{k}.{tone}.ans", ansi(A[k], tone))
    write("console-banner.js", console_js(A["mark-sm.blocks"], "  " + C.NAME_EN + " · " + C.TAGLINES[C.RECOMMENDED]["en"]))
    build_preview(A, presence, trace)
    n = len(A) + len(presence) + 1
    print(f"ascii: ok ({n} text assets, ascii.json, ansi/, console-banner.js, previews/ascii.png)")


if __name__ == "__main__":
    build()
