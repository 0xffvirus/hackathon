# Wafy, the agent

The identity of the Wafy agent: who it is, how it sounds and writes, and how its presence moves. Words live in `content.py` (`AGENT`), the page is generated, and the motion lives in one component.

| File | What |
|---|---|
| `wafy-presence.js` | `<wafy-presence>`, the living mark. One file, no dependencies, shadow DOM |
| `index.html` | "Meet Wafy": the showcase, with every state, a level slider and an auto voice. Generated |
| `stage.html` | One presence, centred, for screen recording: `stage.html?state=speaking&bg=canvas&size=860` (`bg` takes `canvas`, `white` or `ink`) |
| `demo-voice.js` | A fake, periodic voice level for demos and renders. Never used on a real call |
| `previews/states.png`, `previews/index.png` | Contact sheet of the eight states, and the whole page |
| `loops/<state>-{canvas,white}.mp4` | 1080×1080 H.264, 60 fps: idle 4.2 s, listening 3.2 s, thinking 4.8 s, speaking 4.8 s (seamless loops), recorded 4.0 s (one shot) |
| `wafy-stage.js` | The live stage: `<wafy-ledger>`, `<wafy-notes>`, `<wafy-journey>`, `<wafy-explainer>`. One file, no dependencies |
| `stage-demo.js` | Plays the scripted sample conversation (`content.AGENT_STAGE`) on a stage |
| `stage-demo.html` | The live stage at 1920×1080 for the pitch video. Plays on load; `?autoplay=0` holds it. Generated |
| `previews/stage.png`, `loops/stage-demo.mp4` | A moment mid-conversation, and the whole 20 s run (1920×1080, 30 fps, H.264) |
| `build_agent.py` | Builds all of the above |

Rebuild: `.render/bin/python brand/build.py agent` (page and previews), `... agent-loops` (presence videos, about 3 minutes), `... agent-stage` (stage video, under a minute).

## Who Wafy is
- **Name:** Wafy (وفي), "loyal". Says its name **wah-FEE** (ElevenLabs pronunciation dictionary "Wafy names").
- **Role:** the finance team's assistant. When a payment in this month's bank reconciliation can't be proved from the books, Wafy asks the colleague who knows, by voice or by chat, and passes the answer on. n8n holds the answer until a person in finance approves it.
- **Persona:** a friendly, experienced person from finance: warm, calm, confident and brief. Never a call-centre script.
- **It is an AI, and says so.** Asked who it is, it says it's an AI assistant working with the finance team on this month's books, and that a person in finance approves everything before it's recorded.

## Voice and text
One ElevenLabs agent (`agent_4001m918tzwnfaj901z2d9t5nkej`), two channels. The console passes `channel` = `call` or `chat`.

| | |
|---|---|
| Voice model | `eleven_v3_conversational` |
| Stability / speed | 0.4 / 1.05 |
| Turn length | Usually one sentence, never more than two |
| Talk | Contractions, a light acknowledgement before moving on, varied |
| Text | Exactly the way it speaks: one or two short sentences, no lists, no emoji, no markdown. Never mentions calling in a chat, or typing on a call |

**Five lines, quoted from the live agent** (first message and prompt):

| Moment | Line |
|---|---|
| Opening | Hi, sorry to bother you, it's Wafy, the finance assistant. Quick one from this month's books: [question] |
| Acknowledge | Got it. / Ah, okay. / Makes sense. |
| Play back once | Six MacBooks, one-off, right? |
| One follow-up | Is that on every payment to them? |
| Close | Perfect, thanks. Someone in finance will sign it off. Have a good one. |

**It never:** guesses, suggests an answer or puts words in your mouth; states an amount, date or name that isn't in its question or your answer; repeats the question, amounts or dates unless asked; records anything itself.

## The presence
The presence is the Wafy mark, alive. **The tick is what is proved. The blue dot is the ask, and it is Wafy's voice.** It never becomes an orb, a waveform or a spinner, and it is still when there is nothing to say. At rest it is exactly the logo.

### Use it
```html
<script src="/brand/agent/wafy-presence.js"></script>
<wafy-presence state="idle" size="168" label="Wafy"></wafy-presence>
```
```js
const p = document.querySelector('wafy-presence');
p.state = 'listening';                    // or setAttribute('state', ...)
p.level = conversation.getInputVolume();  // 0..1, every frame; smoothing is built in
p.addEventListener('presence-settled', () => { /* the recorded animation finished */ });
```
- `state`: `idle`, `connecting`, `listening`, `thinking`, `speaking`, `recorded`, `ended`, `error`. Anything else falls back to `idle`.
- `size`: CSS px, default 168. The mark fills about 60% of the box; the margin is room for the rings and the halo.
- `label`: accessible name, default "Wafy". The element is `role="img"` and its `aria-label` follows the state ("Wafy, listening").
- `tone="dark"`: white tick and `--color-ask-on-dark` dot, for ink backgrounds.
- `level`: in `listening` pass `getInputVolume()`, in `speaking` pass `getOutputVolume()`. Other states ignore it.
- Colours follow the page's tokens (`--color-text`, `--color-ask`, `--color-open`, `--color-error`), or override with `--wafy-ink`, `--wafy-ask`, `--wafy-muted`, `--wafy-error`.

### States
| State | Meaning | Motion | Timing | The console sets it when |
|---|---|---|---|---|
| `idle` | Ready, nothing happening | The dot breathes: scale 1 to 1.07 | 4.2 s a breath, sine | The page loads; before a call |
| `connecting` | Reaching the person | The tick fades to a ghost and the pen redraws it, short arm, a beat at the corner, long arm. Then the dot arrives and pulses gently until connected | Short arm 0.34 s, beat 0.06 s, long arm 0.52 s (ease-in-out); dot arrives at 0.95 s (spring 0.5 s); pulse 1.6 s | `onStatusChange('connecting')` |
| `listening` | Paying attention to the person | The dot draws in a little (0.9). Two hairline rings sit around it and open with the person's voice | Level: attack 45 ms, release 240 ms, soft knee, spring 0.14 s; rings drift 3.2 s | `onModeChange` = listening |
| `thinking` | Checking | The tick dims to 22% and the pen re-traces it, lifts, and passes again. It never spins | 2.4 s a pass: draw 1.1 s, hold 0.25 s, lift 0.9 s (ease-in-out) | Waiting for the agent's reply (text), or a tool call in flight |
| `speaking` | Wafy's voice | The dot and one flat halo of its own colour follow the output level | Same level chain; dot up to +30%, halo up to 2.5× | `onModeChange` = speaking |
| `recorded` | The answer went to n8n and waits for a person | The dot nods toward the tick, one ripple leaves it, then it settles home and goes still. Fires `presence-settled` | Nod 0.4 s, ripple 1.5 s from 0.32 s (ease-out quart), home 0.9 s; settled about 2.4 s | `onAgentToolResponse` with `tool_name === 'submit_answer'` |
| `ended` | The call is over | Everything rests: tick at 40%, the dot turns grey | Springs 0.45 to 0.6 s, then no frames | `onDisconnect`, reason `user` or `agent` |
| `error` | Something failed | The dot dims to 32% inside one thin ring in `--color-error`. Nothing flashes, nothing shakes | Springs 0.45 to 0.6 s, then no frames | `onError`, or `onDisconnect` with reason `error` |

### Motion tokens
| Token | Value | Use |
|---|---|---|
| Spring | Critically damped (damping 1.0, no overshoot), solved exactly each frame | Every value. Any state can interrupt any other without a jump |
| Response, state change | 0.45 s (opacity), 0.5 s (scale) | Moving between states |
| Response, quick | 0.18 to 0.2 s | The ghost and the dot leaving at the start of `connecting` |
| Response, level | 0.14 s, after a 45 ms / 240 ms envelope and a soft knee `1 - e^(-4x)` | Live audio |
| Ease, pen | ease-in-out cubic | Drawing and re-tracing the tick |
| Ease, ripple | ease-out quart | The one ripple in `recorded` |
| Breath | 4.2 s idle, 1.6 s connecting, 2.4 s speaking, 3.2 s ring drift | Ambient life, always sine |
| Hairline | `max(1px, size × 0.0095)`: 1 px at 48, 1.6 px at 168, 2.3 px at 240 | Rings, ripple, error ring |

### Performance
- One `requestAnimationFrame` loop per element. It runs only while something moves: ambient states (`idle`, `connecting`, `listening`, `thinking`, `speaking`) while on screen, and the springs of the others until they settle. `ended`, `error` and a settled `recorded` draw nothing.
- Off screen (IntersectionObserver) and in a hidden tab, the loop stops.
- Per frame it changes only `transform` and `opacity` on SVG nodes, plus `stroke-dashoffset` on the one pen path. No layout, no filters, no blur.

### Accessibility
- `prefers-reduced-motion: reduce`: no loop at all. Each state shows a still pose (listening keeps its two rings, speaking its halo, thinking a dimmed tick, connecting a half-faded dot) and `level` does nothing. `presence-settled` still fires for `recorded`.
- Meaning never depends on motion or colour alone: the console shows the state in words next to the presence, and the `aria-label` names it.
- Use `aria-live` on the console's status text, not on the presence, so screen readers are not told about every mode change.

## The live stage
While Wafy talks, the stage shows what it is talking about, so someone outside finance understands three things within seconds: which payment, why it can't be proved (bank against books), and what happens to their answer (a person approves it, then it becomes a rule).

Same motion language as the presence: critically damped springs (sampled into a CSS `linear()` easing), a pen that draws strokes, and the blue dot only where a person is asked. Motion runs on the compositor through the Web Animations API (transform, opacity, stroke-dashoffset), so there is no animation loop. Under reduced motion, every change is instant. The copy is fixed and plain; **every figure comes from `data`**, never from the component.

```html
<script src="/brand/agent/wafy-stage.js"></script>
<wafy-ledger></wafy-ledger> <wafy-notes></wafy-notes> <wafy-explainer></wafy-explainer> <wafy-journey step="asked"></wafy-journey>
```
Type scales with each element's width (360 to 1920 px). Set `--wafy-type: 20px` on an element to fix it.

### `<wafy-ledger>`: the payment, bank against books
`ledger.data = { bank: {date, payee, amount}, book: {date, payee, amount} | null, difference: "£7.50" | null }` (strings pre-formatted).

| `state` | Shows | The console sets it when |
|---|---|---|
| `nomatch` (default without `book`) | Bank row, a dashed line ending in the blue ask dot, a dashed empty row: "Nothing in the books matches" | Default |
| `difference` (default with `book`) | Both rows joined by an ink line; a blue bracket from one amount to the other: "£7.50 not explained" | Default |
| `searching` | "Looking through the books": one soft pass over the books row, then it settles by itself into `nomatch` or `difference` and fires `ledger-settled` | Connect |
| `held` | The line turns dashed with an outline pill: "Waiting for a person to approve". The gap fades to half. Never "proved" | `onAgentToolResponse` for `submit_answer` |

`ledger.highlight("amount" | "payee" | "date" | "difference")`: a blue underline sweeps under the field and it lifts slightly (about 1.2 s), then rests. Calls queue and never strobe; a field already waiting is not queued twice. The console calls it when an agent message mentions that field.

### `<wafy-notes>`: "What you told Wafy"
`notes.add(text, { source: "person" | "wafy" })` slides a note in and the pen underlines it, then the line fades to a hairline. A person's note is in quotes with a blue dot; Wafy's has an ink dot. Identical text is ignored, at most four stay (the oldest leaves, the rest move up). `notes.clear()` empties it. Empty: "Your answer will appear here as notes." Driven by `clientTools.show_note`, and by `submit_answer` when there are no notes yet.

### `<wafy-journey>`: where the answer goes
Wafy asks, You answer, Sent to finance, A person approves, Saved as a rule. Done steps get the tick drawn by the pen, the line draws forward, and the current step is the blue dot with a slow halo. On narrow widths it stands vertical.

| `step` | Done | Current (blue) | The console sets it when |
|---|---|---|---|
| `asked` | none | Wafy asks | Connect |
| `answering` | Wafy asks | You answer | The person's first message |
| `sending` | to You answer | Sent to finance | `onAgentToolRequest` for `submit_answer` |
| `sent` | to Sent to finance | A person approves (waiting) | `onAgentToolResponse` for `submit_answer` |

"A person approves" and "Saved as a rule" are never shown as done on this page.

### `<wafy-explainer>`: connects the ideas
`explainer.show(topic, ledgerData?)` slides a card in (or crossfades from the last one): a headline, a small diagram drawn with the pen, and one or two plain sentences. With `ledgerData` it fills the real figures; without, it stays generic. `explainer.hide()` or the close button closes it. Unknown topics return `false` and do nothing. Fires `explainer-show` and `explainer-hide`. Driven by `clientTools.show_explainer`.

| Topic | Headline | Diagram |
|---|---|---|
| `why_asking` | Why Wafy is asking you | Bank payment, dashed arrow to "No match found" in the books, then the blue dot: "Wafy asks you" |
| `bank_vs_books` | Two lists, one payment | Two columns; two rows ticked across, the third has the blue dot and an empty books row |
| `bank_charge` | Where a gap can come from | "Paid from the bank" and "Invoice in the books" as bars; the gap outlined in blue: "£7.50 kept by the bank" (not to scale) |
| `approval` | What happens to your answer | Your answer, then a person approves, then it is recorded |
| `rule` | Why your answer helps next month | Approved answer, becomes a rule, next month it clears on its own (green tick) |

### The sample run (`stage-demo.html`, `loops/stage-demo.mp4`, the "Live stage" section of `index.html`)
20 seconds, sample data labelled on screen: connecting and searching; Wafy's opening (amount and gap highlighted); the person answers; a note; the `bank_charge` explainer; Wafy's one follow-up; a second note; sending; sent, ledger held, presence `recorded`; then the `approval` and `rule` explainers under Wafy's closing line. Wafy's lines follow the live prompt; the person's lines are a sample. Edit it in `content.AGENT_STAGE` and rerun `brand/build.py agent agent-stage`.

## Do and don't
**Do**
- Let the presence be the only moving thing near it. Put the state in words beside it.
- Keep it on canvas, white or ink. Use `tone="dark"` on ink.
- Use 48 px in a bar, 96 to 168 px in a panel, 240 px or more on a stage or in video.

**Don't**
- Don't add glows, gradients, shadows or blur to it, or put it inside a coloured disc.
- Don't recolour the tick blue or the dot anything but the ask colour (grey only in `ended`).
- Don't spin it, bounce it or loop `connecting` as a loader. If connecting takes long, the dot keeps its slow pulse.
- Don't use `recorded` to mean "proved". It means the answer is held for a person; only a person's approval records it.
- Don't flash `error` red. One thin ring is enough; say what went wrong in words.
- Don't feed it fake levels on a real call. `demo-voice.js` is for demos and renders only.

## Open items
- `eleven_v3_conversational`, stability 0.4 and speed 1.05 come from the brief for this task; the config summary the agent API returns does not list voice settings, so check them once in the ElevenLabs dashboard.
- On ink, `--color-error` is too dark for the error ring, so the component uses `#F2877C` there. It is not a token yet.
- `thinking` has no SDK event of its own. The console decides when to show it (text replies, tool calls).
- The stage sample (Northwind, £25,393.00 against £25,385.50) is made up and says so on screen. Re-render with a real line from `demo/data/run/` once the brief is out.
- `bank_charge` bars are schematic, not to scale; the copy says "if the bank kept a fee", never that it did.
