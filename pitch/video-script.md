# Wafy: the 2-minute video

The judges pick the three finalists from this video alone. It follows the strategy: the result on screen in the first 20 seconds, the agent declining to guess and asking by voice, the approval in n8n, and the score at the end.

Fill every `[placeholder]` after the 10:00 reveal. Do not say a number that is not on screen. Musa records and speaks. Ammar plays the person who knows on the call. Bahaa drives the terminal if Musa needs both hands.

## Before you press record

Have these open, in this order, as browser tabs or windows:

1. **Evidence screen** at `http://localhost:8001/evidence.html` (serve it with `cd demo && python3 -m http.server -d data/run 8001`). Scroll to the top, so the tally shows.
2. **Voice page** at `https://<machine>.<tailnet>.ts.net:9443`, made by `uv run recon ask`. The line `[LINE_ID]` is selected.
3. **n8n** at `[n8n URL]`, on the workflow's **Executions** tab.
4. **Terminal** in `demo/`, font size 18 or more, with the history cleared (`clear`).
5. **Deck** at `pitch/deck.html#1` (title) and `#5` (score), only for the first and last shots.

## Shot list

Times are cumulative. Voiceover is written to be read at a calm pace: about 2.5 words a second.

| Time | On screen | Voiceover | What to click |
|---|---|---|---|
| 0:00–0:08 | Evidence screen, top: the tally. Zoom so "caught", "missed" and "false alarms" fill the frame. | "This is Wafy. It checked [N] lines of [the brief's data] and caught [x] of [y] errors we planted, with [z] false alarms." | Nothing. Start on this frame. |
| 0:08–0:18 | Deck slide 1, then slide 2 (the problem). | "Today's task is [the task, in one sentence]. In finance, being wrong is worse than being late. So Wafy records no figure it cannot prove." | Right arrow once, at "today's task". |
| 0:18–0:32 | Evidence screen: a cleared line, with the book entry that proves it beside it. | "Code matches what it can, to the penny. Every cleared line shows the rows that prove it." | Scroll to `[CLEARED_LINE_ID]`. Point at its book entry. |
| 0:32–0:45 | Evidence screen: line `[LINE_ID]`, status **ask**. Hold on the agent's reason. | "Here, nothing in the data explains [the gap, e.g. a payment of £__ to __]. Claude could guess. It does not. It asks the person who knows." | Scroll to `[LINE_ID]`. Point at its status and the question. |
| 0:45–1:12 | Voice page. The call: the agent asks one question, Ammar answers, the agent reads the answer back and says it has passed it on for approval. | Let the call play. No voiceover. | Click **Start call**. Allow the microphone if asked. |
| 1:12–1:24 | n8n, Executions tab: the new execution shows **Waiting**. | "The answer is not recorded yet. n8n holds it until a person approves." | Refresh the Executions list. Click the waiting execution. |
| 1:24–1:36 | Terminal: `uv run recon approve --answers-only`. Type `y` for `[LINE_ID]`. Then n8n again: the execution has finished. | "One of us approves it. Now it becomes evidence, and a rule for next time." | Run the command. Press `y`. Switch back to n8n and refresh. |
| 1:36–1:48 | Terminal: `uv run recon run`. Then the evidence screen: `[LINE_ID]` is now **proposed** with the rule. | "On the next run, the rule explains that line, and it waits for approval like any other." | Run the command. Reload the evidence screen. |
| 1:48–2:00 | Deck slide 5 (the score), then slide 9 (close). | "[x] of [y] planted errors caught, [z] false alarms. Wafy: prove it or ask." | In the deck, type `5` then Enter. Then `9` then Enter. |

If `recon run` with Claude is slow, cut 1:36–1:48 and hold the score slide longer. The strategy's cut order is: Devin-written rules first, then n8n extras, then the call becomes a typed question. The score is cut last.

### Lines to keep exactly

- "Claude could guess. It does not. It asks the person who knows."
- "The answer is not recorded yet."
- "Wafy: prove it or ask."

### Things not to say

- Any number that is not on screen at that moment.
- "Phone call", unless it really was a phone call. On the voice page it is a voice call in the browser.
- That the score is on the organisers' data, unless the errors were planted in a copy of it. Otherwise say "on our practice set".

## Recording checklist

**Screen**
- [ ] Display set to 1920×1080. Record the full screen or a 1920×1080 window, not a scaled one.
- [ ] Browser zoom at 125% for the evidence screen and n8n, so the text reads on a phone. Check once with a test clip.
- [ ] Bookmarks bar hidden (Ctrl+Shift+B). Only the tabs above are open. No personal tabs or email.
- [ ] Do not disturb on. Slack, WhatsApp, Discord and mail closed. Phone on silent, away from the laptop.
- [ ] No secrets on screen: `.env` closed, no API keys in the terminal history, n8n credentials page closed.
- [ ] Cursor large enough to follow. Move it slowly and only to what you are talking about.

**Sound**
- [ ] Mic check: record 10 seconds, play it back on headphones. Room noise low, no echo, levels not clipping.
- [ ] Record the voice call in the quietest spot you can find. If the hall is loud, record the call earlier and cut it in.
- [ ] Speakers loud enough that the agent's voice is captured, or capture system audio in Loom.

**Takes**
- [ ] Start building the take at 14:00 (feature freeze).
- [ ] Two full takes. Keep the better one. Do not edit beyond trimming the start and end.
- [ ] Watch the chosen take end to end once. Check: length 2:00 or less, the result in the first 20 seconds, every number readable.

**Upload and submit**
- [ ] Upload to Loom, or to YouTube as **Unlisted**. Loom's free plan allows up to 5 minutes a video.
- [ ] Open the link in a private window to check that it plays without a login.
- [ ] Paste the link into `pitch/submission.md` and into BuilderBase.
- [ ] Submit on BuilderBase by **14:45**. The hard deadline is 15:00.
- [ ] Keep the other take as a backup upload.
