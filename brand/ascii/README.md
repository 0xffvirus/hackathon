# Wafy in text

The Wafy identity for places that only show characters: terminals, READMEs, logs, commit and PR footers, and the browser's devtools console. Everything here is generated: edit `build_ascii.py` (or the copy in `content.py`), then run `.render/bin/python brand/build.py ascii`. The sheet is `brand/previews/ascii.png`.

## Open items
- **IBM Plex Mono is a Proposed addition.** It is the monospace companion to Plex Sans (OFL, from google/fonts, in `fonts/IBMPlexMono-*.woff2`, `fonts/ttf/`, licence `fonts/OFL-IBMPlexMono.txt`), now `--font-mono` in `tokens.css`. Plex Mono has no Braille and no ● ○ ◇ ✕: terminals take those from their fallback font, and the preview sheets draw them as shapes so no other font reaches a PDF.
- **Dark-terminal colours that are not tokens.** On a dark terminal the dot uses the `--color-ask-on-dark` token. The status glyphs use three values that are not tokens yet: proved `#6CC28A`, error `#F2877C` (already used by the agent's error ring on ink, see AGENT.md), and open `#9A9A9A`. Name them as tokens, or replace them.
- **Tone is a guess.** A terminal can't be asked for its background. The order is `WAFY_TONE=light|dark`, then `COLORFGBG`, then dark. On a light terminal without `COLORFGBG`, set `WAFY_TONE=light`.
- **Wide glyphs in CJK terminals.** ✓ • ● ○ ◇ and the block elements are "ambiguous width" in Unicode. In a terminal set to draw those two cells wide, the art misaligns. Use the 7-bit `.ascii` files there.
- **No Arabic in the art.** Terminals shape and order Arabic badly. Where the Arabic name must appear, print the plain string وفي on its own line, never inside a drawing. `ascii.json` keeps it under `name.ar`.
- `mark-xs.ascii` (`v'`) is a compromise. Seven bits have no tick, so it is a `v` with a raised dot.

## Files
Each asset comes in up to three character sets:
- `.ascii`: 7-bit only. Safe in any log, email or terminal.
- `.blocks`: Unicode block elements (`▀ ▄ █`), and ✓ • for the smallest sizes.
- `.braille`: Braille patterns (2 × 4 dots a cell). This is the finest set. Its blank cells are U+2800, not spaces, so the art keeps its alignment when pasted into Slack, GitHub comments or anywhere else that trims spaces.

| File | What it is | Use it for |
|---|---|---|
| `mark-xs.*` | One line: `v'`, `✓•`, `⢄⠔⠈` | Log prefixes, prompts, status bars |
| `mark-sm.*`, `mark-md.*`, `mark-lg.*` | The mark at 14 (12 in 7-bit), 24 and 40 columns, traced from `build.mark_parts` | CLI start screens, READMEs, slides made of text |
| `wordmark.*` | "Wafy" on its own: traced from the outlined Plex Sans Bold wordmark (blocks, Braille), drawn by hand in 7-bit | Next to the mark when the lockup is too wide |
| `lockup.*` | The md mark and the word, placed as `wafy-lockup-en.svg` places them: cap height centred on the mark | README headers, `--version` output |
| `banner-sm.*` | The sm mark, the name in bold, and "Prove it or ask." in the terminal's own font | `scripts/preflight.sh` (through `wafy_banner`), any CLI header |
| `banner.*` | The lockup with the tagline under it | Start screens, the top of long logs |
| `status.*` | The five badges as glyph + label + meaning | Matcher output, the tally in a terminal |
| `presence/<state>.txt` | One Braille still per agent state, 24 columns, all the same size, so frames swap in place | A text UI that shows what Wafy is doing |
| `presence/thinking-trace.txt` | 12 frames: the pen draws the short arm, a beat at the corner, then the long arm | A CLI waiting on a tool call (`wafy_ascii.py state thinking --play`) |
| `tick-field-{40,72,80}.*` | Three rows of ticks; one is the ask dot | Section breaks in long text, title cards in a terminal |
| `tick-rule-{40,72,80}.*` | One row of the tick field | README and PR dividers |
| `ledger-{40,72,80}.*` | Ruled lines, each closed with a tick; one runs dashed into the ask dot | The text version of the stage's "no match" ledger |
| `ledger-rule-{40,72,80}.*` | The asked ledger line on its own | A footer under a question |
| `ascii.json` | Every asset with a colour role per cell, the palette (hex and xterm-256 for both tones), the status table and the presence frames | Anything that prints these in colour |
| `wafy_ascii.py` | Prints any of it in colour, as well as this terminal can show it. Standard library only | Shell scripts, Python CLIs |
| `ansi/*.{dark,light}.ans` | 24-bit ANSI files of the most used assets, ready to `cat` | Quick demos, screenshots |
| `console-banner.js` | Logs the sm mark and "Wafy · Prove it or ask." to the devtools console, with the dot in the ask colour | A page that wants a signature (opt in, see below) |

## Rules
- **One dot.** Every drawing has exactly one ask dot: one per mark, one per tick field, one per ledger. The build fails if a pattern has more.
- **Blue is only the dot.** The tick, the words and the rules stay in the terminal's own foreground. Ticks in patterns and ghost strokes are grey. The presence states use the dot's own soft tint for their rings and halo, as the component does. Status glyphs use their status colours.
- **The dot never touches the tick.** At every size there is at least one empty dot or cell between them. For every traced form, the build checks this and fails otherwise. The hand-set forms (xs, 7-bit sm) keep at least one clear column.
- **No spinner.** Never animate the dot, never rotate anything. The only motion is the pen re-tracing the tick (`thinking`), and the dot holds still while it does.
- **States read without colour.** Faded parts (the ghost tick, a faded or muted dot) are half-toned dots, so `ended`, `connecting` and `thinking` look different even in plain text. Always print the state's name next to the frame.
- **Respect the terminal.** No colour when `NO_COLOR` is set, when `TERM=dumb`, or when the output is not a terminal. In those cases scripts print the 7-bit version. 24-bit colour when `COLORTERM` is `truecolor` or `24bit`, then 256 colours, then the basic 16.
- **Never where output is parsed.** The banner is for people. Don't print it from a script whose output another program reads. `WAFY_BANNER=0` turns it off.
- **Don't redraw.** The Braille and block forms are traced from the logo's geometry. Change the geometry in `build.py`, not the text.

## Snippets
**README header** (any Markdown that keeps code blocks):
````markdown
```text
           ███
           ▀▀▀
        ██▄
 ▄▄   ▄██▀
 ███▄███         Wafy
  ▀███▀          Prove it or ask.
```
````

**PR or commit footer:**
```text
   ✓   ✓   ✓   ✓   ✓   ✓   ✓   •   ✓   ✓
Every line proved to the penny, or a person asked.
```

**Shell** (in `scripts/`, after `source "$(dirname "$0")/lib.sh"`):
```bash
wafy_banner                                                   # colour on a terminal, 7-bit when piped
python3 brand/ascii/wafy_ascii.py status ask "Line 14: no match in the books"
python3 brand/ascii/wafy_ascii.py status proved --ascii "Line 9"   # [x] proved  Line 9
python3 brand/ascii/wafy_ascii.py state listening             # a presence still and its name
python3 brand/ascii/wafy_ascii.py --list                      # every asset
```

**Devtools console** (one line in the page's `<head>`; not added to the demo pages):
```html
<script src="/brand/ascii/console-banner.js" defer></script>
```
It reads `--color-ask` (or `--color-ask-on-dark` in a dark scheme) from the page, and falls back to the token values. All non-ASCII characters are escaped, so it works whatever encoding the page declares.

## How it is made
- The mark comes from `build.mark_parts`, the word from `build.outline` (HarfBuzz and fontTools). Both are rasterised with `rsvg-convert`, and each terminal cell, about twice as tall as it is wide, is read as 2 × 4 Braille dots or 1 × 2 half blocks. Sixteen sub-cell offsets are tried, and the build keeps the one closest to the true coverage, with the dot detached and symmetric.
- The 7-bit md and lg marks are traced: a cell on the short arm becomes `\`, a cell on the long arm `/`, and where the arms meet, the side of the corner decides. The dot is a `d8b / Y8P` block the size of its trace. The 7-bit sm mark and the 7-bit wordmark are drawn by hand on the same grid. The W is two hatched Vs, the tick's own construction.
- The presence stills come from the component's own rules (AGENT.md): listening has two hairline rings, speaking a halo, recorded one ripple, error a thin ring in the error colour, and ended a muted, half-toned mark. Rings stop short of the tick, never crossing it.
