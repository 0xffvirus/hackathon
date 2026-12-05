# Prompt for Bahaa's agent: a "Demo" button that walks through the site in 2 minutes

Context: Wafy chase screen (`wafy/ui.py`, `wafy/app.py`, `wafy/team.py`). We need a guided tour for the video and for judges who open the live site. Build it on your own branch, not on `main`.

## What to build
A **Demo** button in the top bar (right side, next to the audit link). Click it and the page plays a 120 second tour, one part of the screen at a time:
- the chosen part stays sharp, the rest of the page dims (a spotlight cut-out around the element);
- a small caption bar sits near the highlighted part (never covering it): one short line, max 8 words, plus a thin progress bar for the whole tour;
- each step scrolls its element into view smoothly, then holds for its time, then moves on by itself;
- keys: Space = pause / play, Right arrow = next, Left arrow = back, Esc = stop. A visible Stop button too. Clicking anywhere outside the caption bar does nothing.
- when the tour ends or is stopped, the page is exactly as it was (scroll position, open/closed details, selected client).

## The 9 steps (total 120 s). Use these captions word for word
| # | Start | Hold | Highlight | Caption | What happens on screen |
|---|---|---|---|---|---|
| 1 | 0:00 | 12 s | the client list | "Every client. Decisions waiting." | pulse the count of decisions on each row, no text change |
| 2 | 0:12 | 13 s | the "What Wafy did this week" strip | "Read. Found. Asked. For Fiona." | the strip plays once (the existing Replay animation) |
| 3 | 0:25 | 20 s | the first decision card (Jordan's £3,000 conflict) | "Two answers. Wafy does not pick." | highlight both quotes one after the other |
| 4 | 0:45 | 15 s | the attribution line of the assistant's quote | "The assistant is not the client." | highlight the "Not the client" marker |
| 5 | 1:00 | 15 s | "See the proof" on that card | "Every figure opens its source row." | open the proof drawer, then highlight the first source link (do not navigate) |
| 6 | 1:15 | 10 s | the "UK rule" button | "The rule, on request." | open the popover, close it at the end of the step |
| 7 | 1:25 | 15 s | the decision buttons | "Fiona decides. Nothing posts without her." | pulse the primary button, do NOT click it |
| 8 | 1:40 | 12 s | the draft message and its numbered questions | "One message. Each question opens its proof." | highlight question 1, then its proof target |
| 9 | 1:52 | 8 s | the Audit tab | "Every item. Every source." | highlight the tab, do not switch |

If an element does not exist for the current client (no UK rule, no conflict), skip that step and shift the time to the next one; the total stays 120 s. Start the tour on Jordan Lee if present, otherwise on the first client with a conflict, otherwise the first client.

## Hard rules
1. **Demo mode is read-only.** It must never send `POST /decide` or `POST /send`, never write `out/decisions.json`, never trigger a real send. Buttons stay visible but are not clicked by the tour; if the user clicks one during the tour, ignore it and show nothing.
2. **Real data only.** Every number and quote the tour highlights is whatever the page already shows. Do not hard-code figures or add demo-only text to the page. Captions above are the only new text.
3. **Do not break the real page.** Use `data-demo="clients|flow|card|attribution|proof|rule|actions|message|audit"` attributes on the existing elements, and find them with those attributes, not with fragile class selectors. If you need to restructure markup, keep ids and links as they are.
4. **Motion:** one easing, 180 ms for spotlight moves; if `prefers-reduced-motion` is on, jump without animation and keep the holds.
5. **No slop:** one caption at a time, no step numbers on screen ("3 of 9" is not needed; the progress bar is enough), no emoji, no sound, no confetti, no "Welcome" screen, no outro card. The caption bar is black text on white with a thin border, same type as the rest of the UI.
6. **Works in a screen recording:** no element may appear half-faded when a step starts; wait for the previous step's transition to finish before starting the next hold. 1300 px wide desktop is the main target; at 390 px the caption bar sits at the bottom edge.
7. Also expose the tour from the URL: `/?client=jordan-lee&demo=1` starts it automatically after 1 s, so Musa can open the page already running while recording.

## Narration (for Musa to read while it plays, about 2 minutes, one sentence per step)
1. "A small accounting firm, five clients, and a list of what each owes us."
2. "Overnight Wafy read the replies, found what is missing, and asked only what it had to."
3. "Here the bank says one thing and the client's own assistant says another. Wafy shows both and does not choose."
4. "It knows the assistant is not the client, so it cannot settle this alone."
5. "Every figure opens the exact row it came from."
6. "The UK rule is there when Fiona wants it, not before."
7. "Fiona decides. Nothing is recorded until she does."
8. "The message to the client is short, and every question opens its proof."
9. "And the audit view lists every item with its source."
(If the live data shows something different at a step, change the sentence to match what is on screen. Do not read a number that is not on screen.)

## Done when
- Click Demo: all 9 steps play in 120 s (+/- 3 s) with no manual input; Esc stops it and the page looks untouched.
- `out/decisions.json` is unchanged after a full run.
- Screenshots at steps 3, 5, 8 on Jordan Lee at 1300 px: the highlighted part is sharp and fully visible, the caption does not cover it.
- `python3 -m unittest discover -s wafy/tests` still gives the same result as before.
