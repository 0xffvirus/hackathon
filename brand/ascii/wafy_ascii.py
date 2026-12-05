#!/usr/bin/env python3
"""
Print Wafy's text assets in colour, the way this terminal can show them. Standard library only.

    python3 brand/ascii/wafy_ascii.py banner-sm.blocks        # any asset in ascii.json (list: --list)
    python3 brand/ascii/wafy_ascii.py status ask "Line 14: who is Northwind?"
    python3 brand/ascii/wafy_ascii.py state listening         # a presence still and its name
    python3 brand/ascii/wafy_ascii.py state thinking --play   # the pen re-traces the tick until Ctrl-C

Colour: off when NO_COLOR is set, TERM is dumb or the output is not a terminal (unless --color forces it).
Depth: 24-bit when COLORTERM is truecolor or 24bit, else 256 colours, else the 16 basic ones.
Tone: --tone, else WAFY_TONE (light or dark), else COLORFGBG, else dark. Blue is only ever the dot.
"""
import argparse, json, os, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = json.load(open(os.path.join(HERE, "ascii.json"), encoding="utf-8"))
BLANKS = " \u2800"


def tone(arg=None):
    t = arg or os.environ.get("WAFY_TONE", "").lower()
    if t in ("light", "dark"):
        return t
    fgbg = os.environ.get("COLORFGBG", "")
    if fgbg:
        try:
            bg = int(fgbg.split(";")[-1])
            return "light" if bg in (7, 15) else "dark"
        except ValueError:
            pass
    return "dark"


def depth(arg="auto", stream=sys.stdout):
    if arg in ("never", "none"):
        return None
    if arg in ("truecolor", "256", "16"):
        return arg
    if os.environ.get("NO_COLOR") or os.environ.get("TERM") == "dumb" or not stream.isatty():
        return None
    if os.environ.get("COLORTERM", "").lower() in ("truecolor", "24bit"):
        return "truecolor"
    return "256" if "256" in os.environ.get("TERM", "") else "16"


def sgr(role, t, d):
    if role == "strong":
        return "\x1b[1m"
    if role in ("ink", "proposed"):          # proposed is an ink outline: the terminal's own foreground
        return ""
    if d == "16":
        n = DATA["basic16"].get(role)
        return f"\x1b[{n}m" if n else ""
    c = DATA["palette"][t].get(role)
    if not c:
        return ""
    if d == "truecolor":
        h = c["hex"].lstrip("#")
        return "\x1b[38;2;{};{};{}m".format(*(int(h[i:i + 2], 16) for i in (0, 2, 4)))
    return f"\x1b[38;5;{c['xterm256']}m"


def paint(lines, roles, t, d):
    if not d:
        return "\n".join(lines)
    out = []
    for line, rl in zip(lines, roles):
        s, cur = "", "."
        for ch, code in zip(line, rl.ljust(len(line), ".")):
            code = "." if ch in BLANKS else code
            if code != cur:
                s += "\x1b[0m" + ("" if code == "." else sgr(DATA["roles"][code], t, d))
                cur = code
            s += ch
        out.append(s + ("\x1b[0m" if cur != "." else ""))
    return "\n".join(out)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Wafy in text.")
    ap.add_argument("what", nargs="*", help="an asset name, or: status <key> [text], state <name>")
    ap.add_argument("--tone", choices=("light", "dark"))
    ap.add_argument("--color", default="auto", choices=("auto", "always", "truecolor", "256", "16", "never"))
    ap.add_argument("--ascii", action="store_true", help="7-bit glyphs for status lines")
    ap.add_argument("--play", action="store_true", help="state thinking: play the pen trace until Ctrl-C")
    ap.add_argument("--list", action="store_true")
    a = ap.parse_args(argv)
    t = tone(a.tone)
    d = depth("truecolor" if a.color == "always" else a.color)

    if a.list or not a.what:
        print("\n".join(sorted(DATA["assets"])))
        print("status " + "|".join(DATA["status"]) + " [text]")
        print("state " + "|".join(DATA["presence"]))
        return 0
    if a.what[0] == "status":
        s = DATA["status"][a.what[1]]
        glyph = s["ascii"] if a.ascii else s["glyph"]
        text = " ".join(a.what[2:])
        print(paint([f"{glyph} {s['label']}" + (f"  {text}" if text else "")],
                    [s["code"] * len(glyph)], t, d))
        return 0
    if a.what[0] == "state":
        f = DATA["presence"][a.what[1]]
        if a.play and a.what[1] == "thinking" and d and sys.stdout.isatty():
            tr = DATA["thinking_trace"]
            n = len(tr["frames"][0]["lines"])
            sys.stdout.write("\x1b[?25l")
            try:
                i = 0
                while True:
                    fr = tr["frames"][i % len(tr["frames"])]
                    sys.stdout.write(paint(fr["lines"], fr["roles"], t, d) + f"\n{f['label']}\n")
                    sys.stdout.flush()
                    time.sleep(1 / tr["fps"])
                    sys.stdout.write(f"\x1b[{n + 1}A")
                    i += 1
            except KeyboardInterrupt:
                sys.stdout.write(f"\x1b[{n + 1}B")
            finally:
                sys.stdout.write("\x1b[?25h\n")
            return 0
        print(paint(f["lines"], f["roles"], t, d))
        print(f["label"])
        return 0
    name = a.what[0]
    if name not in DATA["assets"]:
        print(f"unknown asset {name!r}; try --list", file=sys.stderr)
        return 2
    x = DATA["assets"][name]
    print(paint(x["lines"], x["roles"], t, d))
    return 0


if __name__ == "__main__":
    sys.exit(main())
