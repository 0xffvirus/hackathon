# Wafy (وفي) brand

Open items first, then the system. Copy lives in `content.py`, layout in `build.py`, colours in `tokens.css`.

## Open items
- **Arabic copy needs a native read**: taglines, story, voice pairs and the status labels (مُثبَت، مقترح، سُئل، مفتوح، خطأ). The Arabic track name "وكلاء في المنتصف" is our translation of "Agents in the Middle".
- **Video placeholders** are filled after the brief is out at 10:00: `VIDEO` in `content.py` (problem line, section subtitles, end-card link). Score numbers come only from `demo/data/run/score.json`.
- **"Built with Claude · ElevenLabs · n8n · Devin"** on the end card is text, not partner logos. Check that partners are happy with plain names, or remove the line in `content.py`.
- The 16 px favicon is rendered by rsvg, not hand-hinted. It reads (checked zoomed), but a pixel-drawn 16 px cut would be sharper.
- No surnames are used anywhere; the brief gives first names only.

## Name and meaning
**وفي, written in English as Wafy.** Arabic for loyal, or faithful (وَفِيّ). The name is fixed: never translate or respell it.

## Brand story
- **Loyal to the numbers.** Wafy records no figure it can't prove. Code does every sum, and each line is matched to the penny.
- **Loyal to the people.** When the proof is missing, Wafy asks the person who knows instead of guessing. A person approves every answer.
- **True blue.** In English, "true blue" means loyal. So the one colour in the brand is blue, and it always means: a person is asked.

## Taglines
| | English | Arabic | Use |
|---|---|---|---|
| **Recommended** | **Prove it or ask.** | أثبِت أو اسأل. | Everywhere: video, OG card, banner. It is the product rule, so it is true on every screen |
| 2 | Loyal to the numbers. Loyal to the people. | وفيٌّ للأرقام، وفيٌّ للناس. | Under the name on long-form pages that explain the name |
| 3 | Every line proved to the penny, or a person asked. | كل بند يُثبَت حتى آخر بنس، أو يُسأل عنه صاحبه. | README, pitch, anywhere there is room to explain |

## The mark: a tick, then the ask
Accountants tick a figure once they have checked it. Wafy's mark is that tick, followed by one blue dot: the line it could not prove, handed to a person. The dot is the actual dot of the ف in وفي, taken from IBM Plex Sans Arabic Bold, so the mark and the Arabic wordmark share one shape.

**Why this one** (see `previews/marks.png`): three directions were tried.
- **A, Tick and ask (chosen).** It says "prove it or ask" in one glance. It holds its shape at 16 px, it works in one colour (a tick and a dot), and blue stays a single small dot.
- B, Ledger line (three rows, the last ending in the ask). It reads as a menu icon when small.
- C, وفي monogram with a blue ف dot. It is handsome large, but it is a blot at 16 px and speaks only to Arabic readers.

**Construction** (all in `build.py`, one unit U = the tick's stroke width): the short arm is 1.5U at 45°, the long arm 3U rising at 50°, with round caps and a round join. The dot is 1.45U wide (optically equal to the stroke) and sits on the long arm's axis, 0.72U clear of its cap.

## Logo files (`logo/`)
| File | Use |
|---|---|
| `wafy-mark.svg` | Square mark in `currentColor`, tick and dot together, for one-colour use and UI recolouring |
| `wafy-mark-color.svg` / `.png` | Ink tick and blue dot, on light backgrounds |
| `wafy-mark-white.svg` | White tick and light-blue dot (`--color-ask-on-dark`), on ink |
| `wafy-lockup.svg` / `.png` | Horizontal lockup: mark, "Wafy", a grey divider, "وفي". Ink on light. The default |
| `wafy-lockup-white.svg` / `.png` | The same for dark backgrounds |
| `wafy-lockup-stacked.svg` / `.png`, `-stacked-white.svg` | Mark above the two names, for square spaces |
| `wafy-lockup-mono.svg` | The lockup in `currentColor` only |
| `wafy-lockup-en.svg`, `wafy-lockup-en-white.svg` | Mark and "Wafy" only, no Arabic. For Latin-only places such as the demo's top bar |
| `favicon.svg`, `favicon.ico` (16/32/48), `favicon-16/32/48.png` | White rounded tile with a hairline, so it holds on light and dark tabs |
| `apple-touch-icon.png` (180), `icon-512.png` (square), `icon-512-rounded.png` | App icons; the OS rounds the square ones |

All wordmarks are outlined paths (shaped with HarfBuzz, drawn with fontTools), so no SVG needs a font. Arabic joins are correct.

## Logo rules
- **Clear space:** X = the tick's stroke width (about one sixth of the mark's height; about 14% of the horizontal lockup's height). Keep **2X** clear on every side.
- **Minimum size:** mark 16 px on screen (use `favicon.svg` below 24 px), 5 mm in print. Horizontal lockup 24 px tall on screen, 8 mm in print. Stacked lockup 48 px tall.
- **Colour versions:** colour (ink + blue dot), white (white + light-blue dot), one colour (`currentColor`). Blue appears only on the dot.
- **Backgrounds:** canvas `#F7F7F7`, white, ink `#1A1A1A`. Photos only under a solid card.
- **Don't:**
  - stretch, squash or rotate the mark (the tick angle is the mark)
  - colour the tick blue, or the dot anything but blue or the one-colour ink
  - add a second dot, or animate the dot into a loading spinner
  - add shadows, glows or outlines
  - set "Wafy" or "وفي" in another font, or redraw the wordmark
  - put the lockup on the tick-field pattern
  - use the mark as a generic "done" icon in the UI (use a status badge)

## Colour
Soft Mono neutrals plus one accent. Hex values are the `tokens.css` values; components use the variables, never hex.

| Role | Token | Hex | Use |
|---|---|---|---|
| Ink | `--color-text`, `--color-action` | `#1A1A1A` | Text, primary buttons, the tick |
| Canvas | `--color-canvas` | `#F7F7F7` | Page and slide background |
| Surface | `--color-surface` | `#FFFFFF` | Cards, panels |
| Graphite | `--color-text-secondary` | `#545454` | Secondary text |
| Muted | `--color-text-muted` | `#6B6B6B` | Labels, placeholders, meta |
| Hairline | `--color-border` | `#E3E3E3` | Borders, dividers, the tick-field pattern |
| **Ask blue** | `--color-ask` | `#2F4BD8` | **Only** where a person is asked: the dot, the Asked badge, the "Ask [name]" button |
| Ask on dark | `--color-ask-on-dark` | `#8FA0FF` | The ask on ink backgrounds (new token, see changes) |
| Proved green | `--color-proved` | `#216E39` | Cleared to the penny |
| Error red | `--color-error` | `#B42318` | Missed error, false alarm, failed check |

**Usage ratios on a typical screen:** canvas 55%, surface 25%, ink 14%, status colours 4%, ask blue 2% at most. If blue is more than a dot, a badge or one button, something is wrong.

**Contrast** (computed by `build.py` from `tokens.css`; WCAG 2.x):

<!-- contrast:start -->
| Pair | Foreground | Background | Ratio | WCAG |
|---|---|---|---|---|
| Ink text on canvas | `#1A1A1A` | `#F7F7F7` | 16.25:1 | AAA |
| Ink text on surface | `#1A1A1A` | `#FFFFFF` | 17.40:1 | AAA |
| Secondary text on surface | `#545454` | `#FFFFFF` | 7.57:1 | AAA |
| Muted text on surface | `#6B6B6B` | `#FFFFFF` | 5.33:1 | AA |
| Muted text on canvas | `#6B6B6B` | `#F7F7F7` | 4.97:1 | AA |
| White on ink (primary button) | `#FFFFFF` | `#1A1A1A` | 17.40:1 | AAA |
| Ask blue text on surface | `#2F4BD8` | `#FFFFFF` | 6.73:1 | AA |
| Ask blue on ask-soft (badge) | `#2F4BD8` | `#EEF1FD` | 5.98:1 | AA |
| White on ask blue (ask button) | `#FFFFFF` | `#2F4BD8` | 6.73:1 | AA |
| Ask-on-dark on ink (white lockup dot) | `#8FA0FF` | `#1A1A1A` | 7.16:1 | AAA |
| Proved on proved-soft (badge) | `#216E39` | `#E8F3EC` | 5.50:1 | AA |
| Proposed on proposed-soft (badge) | `#1A1A1A` | `#FFFFFF` | 17.40:1 | AAA |
| Open on open-soft (badge) | `#6B6B6B` | `#F0F0F0` | 4.68:1 | AA |
| Error on error-soft (badge) | `#B42318` | `#FCECEA` | 5.74:1 | AA |
| Control border on surface (non-text) | `#858585` | `#FFFFFF` | 3.69:1 | AA large / non-text |
<!-- contrast:end -->

## Status system
| Badge | Token pair | Meaning |
|---|---|---|
| Cleared | `--color-proved` / `-soft` | Proved to the penny by code |
| Proposed | `--color-proposed` / `-soft` (ink outline, no fill) | Waiting for a person to approve |
| Asked | `--color-ask` / `-soft` | A person is asked, by voice |
| Open | `--color-open` / `-soft` | Not looked at yet |
| Error | `--color-error` / `-soft` | Missed error, false alarm, failed check |

Every badge carries a text label, so meaning never depends on colour alone.

## Type
IBM Plex Sans (400/500/600/700) and IBM Plex Sans Arabic (400/700), OFL, in `fonts/`. TTFs for outlining in `fonts/ttf/`.

| Style | Size / weight | Token |
|---|---|---|
| Hero | 112 px / 700, tracking -0.02em | `--fs-hero` |
| Statement | 64 px / 700 | `--fs-statement` |
| Section | 52 px / 700 | `--fs-section` |
| Subsection | 32 px / 700 | `--fs-subsection` |
| Lead | 22 px / 400 | `--fs-lead` |
| Body | 18 px / 400 | `--fs-body` |
| Meta | 14 px | `--fs-meta` |
| Label | 12 px / 600, uppercase, tracking 0.06em (English only) | `--fs-label` |

Figures are always tabular (`font-variant-numeric: tabular-nums`). Arabic: no letter-spacing, no uppercase, body line-height 1.8, headings 1.35 to 1.45. Amounts inside Arabic text sit in `<bdi dir="ltr">`.

## Voice and tone
Wafy is a finance agent that never guesses. It says what is proved, and asks about the rest.

| Principle | Say this | Not this |
|---|---|---|
| Exact, not approximate | Matched to the penny: £[amount] on [date]. | Looks about right. |
| Sure, not loud | Proved. The source records are attached. | Great news! Everything checks out! |
| Honest about gaps | I can't prove this line. I'll ask [name]. | This is probably a timing difference. |
| Brief, not curt | One question: was [payee] paid twice in [month]? | Please explain the attached discrepancies. |
| Respectful of people | Thanks. Your answer is saved for approval. | Answer received. Entry posted. |

Writing rules: short active sentences; amounts with currency and two decimals; name the source of every number, or say there is none; never blame the person asked, and ask one specific question; the same voice in English and Arabic; no hype, no exclamation marks, no em dashes; British spelling in copy.

## Agent identity
The Wafy agent (one ElevenLabs agent, by voice and by chat) has its own spec: [`agent/AGENT.md`](agent/AGENT.md), and a showcase page, [`agent/index.html`](agent/index.html).
- **Presence:** `agent/wafy-presence.js`, a `<wafy-presence state="…">` element. It is the mark, alive: the tick is what is proved, the blue dot is the ask and Wafy's voice. Eight states (idle, connecting, listening, thinking, speaking, recorded, ended, error), critically damped springs, reduced-motion stills. At rest it is exactly the logo.
- **Voice:** warm, calm, confident and brief, like an experienced colleague from finance. One or two short sentences; in a chat, no lists, emoji or markdown. It says it is an AI when asked, and that a person in finance approves everything.
- **Files:** `agent/previews/states.png` (all states), `agent/loops/*.mp4` (1080×1080 loops for the video), `agent/stage.html` (one presence for screen recording).
- **Rebuild:** `brand/build.py agent` and `brand/build.py agent-loops`.

## Pattern: the tick field
`patterns/wafy-tick-field.svg` (and `-dark`): a grid of small ticks in hairline grey, every line proved, with one tick replaced by the blue ف dot, the line that was asked. Use it at the edge of title cards and banners, faded toward the text, never behind text or the logo. Only one blue dot per field.

## Files
| Path | What |
|---|---|
| `brand-sheet-en.pdf` / `-ar.pdf` (+ `.html`, `.png` = page 1) | 4-page brand sheet, 16:9: logo and story, colour and type, status and components, voice |
| `previews/brand-sheet-{en,ar}-{1..4}.png` | Every sheet page |
| `previews/marks.png` | The three mark directions |
| `assets/og-card.png` | 1200×630 |
| `assets/linkedin-banner.png` | 1584×396, left side kept for the avatar |
| `assets/video-title-card.png` | 1920×1080, with the `[problem]` slot and the tick field |
| `assets/video-section-01..04.png` | 1920×1080 section cards with progress bar and `[placeholder]` subtitles |
| `assets/video-end-card.png` | 1920×1080 on ink |
| `assets/lower-third-{musa,bahaa,ammar}.png` | 1920×1080 transparent overlays, name + role from the strategy brief |
| `assets/team-intro.png` | 1920×1080, names, roles and bios from the strategy brief |

## Rebuild
```
/tmp/claude-1000/-home-bahaa-Documents-hack/03fcec9c-d912-480d-929f-c12e413d8bfd/scratchpad/venv/bin/python brand/build.py          # everything
... brand/build.py logo | sheet | assets                                                                                            # one part
```
Edit words in `content.py`, colours in `tokens.css`, then rerun. Needs uharfbuzz, fontTools, pillow, playwright with `/usr/bin/chromium`, and `rsvg-convert`.

## Changes to tokens.css
| Change | Why |
|---|---|
| Added `--color-ask-on-dark: #8fa0ff` | `#2F4BD8` on ink is 2.6:1, too weak for the dot on dark slides and the white lockup. `#8FA0FF` is 7.2:1 on `#1A1A1A`. No existing variable changed |
