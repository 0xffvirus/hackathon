# Wafy: the live final (2 minutes, then 1 minute of questions)

Presenter: **Musa**. Ammar stands at the laptop's microphone and plays the person who knows. Bahaa holds the backup laptop with the video open.

Finalists demo at about 16:42. Be set up by 16:30.

## Set up at 16:30

**Laptop**
- [ ] On the charger. HDMI tested with the venue screen. Display mirrored at 1920×1080.
- [ ] Do not disturb on. Slack, WhatsApp and mail closed. Phone on silent.
- [ ] Venue Wi-Fi connected. Phone hotspot ready as a fallback (name and password written down).
- [ ] Bookmarks bar hidden. Browser zoom 125% on the evidence screen and n8n.

**Tabs, left to right** (Ctrl+1 to Ctrl+5 jump to them)
1. `pitch/deck.html` on slide 1, full screen (press F). Press N once to check the notes, then N again to hide them.
2. Evidence screen: `http://localhost:8001/evidence.html`, scrolled to the tally.
3. Voice page: `https://<machine>.<tailnet>.ts.net:9443`, line `[LIVE_LINE_ID]` selected. Do not start the call yet.
4. n8n: `[n8n URL]`, on the workflow's **Executions** tab.
5. Backup call recording: `[path or link to the recorded call]`, paused at 0:00.

**Terminal** (one window, in `demo/`, font size 18 or more)
- [ ] `uv run recon approve --answers-only` typed and ready, so you only press Enter.

**Data**
- [ ] Use a line nobody has answered yet: `[LIVE_LINE_ID]` must still have the status **ask**. Do not reuse the line from the video, because its answer is already approved.
- [ ] If you need a fresh voice page for it: `uv run recon ask --line [LIVE_LINE_ID]`.
- [ ] Do not stop or restart n8n (Docker, :5678), the voice page server (:8002), `tailscale serve` (:9443) or `tailscale funnel` (:8443).
- [ ] Rebuild the deck after the final `recon score`, so slide 5 shows today's numbers: `python pitch/build.py` (with the scratchpad venv) and check slide 5.

**One test call** in the hall at 16:30, on a different line, and approve or reject it. If the hall is too loud for the call, decide now to use the recording.

## The script

| Time | Slide or screen | Say | Do |
|---|---|---|---|
| 0:00–0:10 | Deck 1 (title) | "We are Wafy. Wafy means loyal in Arabic. It is a finance agent that records no figure it cannot prove." | Right arrow. |
| 0:10–0:20 | Deck 2 (problem) | "Today's task is [the task, in one sentence]. The sums are easy. The hard part is the lines nobody can prove, and the answer usually sits with someone outside finance." | Right arrow. |
| 0:20–0:30 | Deck 3 (how it works) | "Code matches what it can. Claude proposes the rest, but its tools do every sum. When nothing proves a line, Wafy does not guess. It asks, by voice. n8n holds the answer until one of us approves it." | Right arrow, then Ctrl+2. |
| 0:30–0:40 | Evidence screen, tally | "Here is today's run: [x] of [y] planted errors caught, [z] false alarms. Every cleared line shows the rows that prove it." | Point at the tally, then at one cleared line. |
| 0:40–0:48 | Evidence screen, line `[LIVE_LINE_ID]` | "This one, nothing in the data explains. So it is not cleared. It is a question." | Scroll to the line. Ctrl+3. |
| 0:48–1:10 | Voice page | "Ammar made this payment. Let's ask him." Then stay quiet while the agent asks, Ammar answers, and the agent reads it back. | Click **Start call**. Allow the microphone. End the call when the agent says it has passed the answer on. |
| 1:10–1:18 | n8n, Executions | "The answer is not recorded yet. n8n is holding it." | Ctrl+4. Refresh. Point at **Waiting**. |
| 1:18–1:28 | Terminal | "I approve it. Only now does it count, and it becomes a rule for the next run." | Enter on `uv run recon approve --answers-only`. Type `y` for `[LIVE_LINE_ID]`. |
| 1:28–1:42 | Deck 5 (score) | "We planted [y] errors before the build saw the data. Wafy caught [x], missed [m], with [z] false alarms." | Ctrl+1. Type `5`, Enter. |
| 1:42–1:50 | Deck 6 (safe) | "Three rules, in code: code decides, a person approves, and unsure means ask." | Right arrow. |
| 1:50–2:00 | Deck 9 (close) | "Wafy: prove it or ask. Thank you." | Type `9`, Enter. Stop talking. |

Then take questions. Press **B** to jump to the backup slides: 10 "What if nobody picks up?", 11 "Who planted the errors?", 12 "How does it fit Alfrd?". The answers are in `qa-cards.md`.

If you are running late at 1:28, skip slide 6 and go straight from the score to the close.

## When something fails

| What fails | Do this | Say |
|---|---|---|
| The call does not connect within 5 seconds, or the hall is too loud | Ctrl+5 and play the recorded call from 0:00. | "Here is the same call, recorded at [time] today." |
| The agent mishears | Let Ammar repeat once. If it fails again, end the call and play the recording. | "It reads every answer back, so a mishearing is caught before anything is stored." |
| n8n does not show the waiting execution | Refresh once. If it is still missing, go to the terminal and run the approve command anyway: it lists what n8n holds. | "Nothing is recorded until this approval." |
| The approve command errors | Leave it. Go to the score slide. | "The answer stays pending, so nothing is recorded. That is the safe failure." |
| The laptop or the projector fails | Bahaa plays the submitted video from 0:32 on the backup laptop. | Talk over it with the same script. |
| The Wi-Fi drops | Switch to the phone hotspot. The evidence screen and the deck work offline. | Nothing. Keep going on the slides. |

## Rules for the stage

- Say only numbers that are on the screen at that moment.
- If the score on slide 5 is from the practice set, say "on our practice set".
- Do not show `.env`, API keys or the n8n credentials page.
- Finish on time. Two minutes is a hard stop.
