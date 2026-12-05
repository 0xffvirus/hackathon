# UI prompts for Bahaa's agent (from Ammar). One prompt per screenshot, then general rules.

Screens are on `main` (`wafy/team.py` = sign in, `wafy/ui.py` = chase screen, `wafy/app.py` = `/detail` audit view). Work on your own branch, never push to `main` without a check. Keep all behaviour (decide, send test, proof links). Change only what is described. After each prompt: screenshot at 1300 px and 390 px wide for Jordan Lee and Larkhall, and look at it yourself.

## 0. House rules (read first, apply to every prompt)
The current UI reads like generated "AI slop": it explains itself in captions, repeats the same pill/tile pattern everywhere, and shows the same fact three times. Fix by deleting, not by restyling.
1. **A label names a thing. It never narrates it.** Delete every sentence that tells the user what the screen is doing or why it is safe ("Wafy never accepts...", "Every amount checked by code", "Worded by AI", "Demo sign-in on synthetic data..."). Provenance (code / AI) is shown in ONE place: the audit view.
2. **No rows of 3 identical pills or stat tiles.** A card gets at most one state marker (a dot and one word, no pill background). No tile that repeats a number shown elsewhere on the page.
3. **One fact, one place.** The amount appears once per card. The state appears once. The sender appears once per quote.
4. **Titles are human and never cut with "...".** Do not truncate with CSS ellipsis. Build a short title in code from the item (payee/amount/date), e.g. "£3,000 from J LEE, 6 Nov, no reference", and keep Fiona's full question as the second line only if it differs.
5. **Type:** 3 sizes (page title, item title, body/meta), 2 weights. Meta text is one grey, smaller, never italic. Numbers use tabular figures.
6. **Colour:** black/grey UI. Colour only for state: red = conflict, amber = needs checking, green = done. No blue text for labels.
7. **Motion:** one easing, 160-200 ms, no staggered entrance on cards (cards must never appear half-faded in a screenshot or recording). Respect prefers-reduced-motion.
8. **Never invent text.** Do not add helper copy to fill space. Empty space is fine.

## 1. Sign in (`wafy/team.py` ~ lines 415-430)  [screenshot: Sign in page]
Delete: "Keane & Keith. Choose who you are.", both role descriptions ("Signs off what Wafy cannot prove.", "Answers Wafy's questions. Cannot sign anything off."), the footer "Demo sign-in on synthetic data. Each role sees its own calls and can do only what the role allows.", and the grey paragraph on the left under the headline. Keep the headline "Prove it, or ask." and the logo.
Make it smooth and quick: passcode input autofocus; placeholder "Passcode" instead of a label above; the two roles are two simple rows (avatar initial, name, role as a small grey word at the right), one click signs in if the passcode is filled, otherwise focus the passcode field; Enter submits; wrong passcode = inline red text under the field and a 120 ms horizontal shake, no page reload; remember the last role in localStorage and pre-highlight it; pressed state on rows; after success a 160 ms fade into the app. The faint check pattern on the left should be static or move very slowly (no distracting animation).

## 2. Client header (`wafy/ui.py` ~ line 427)  [screenshot: "Jordan Lee / 3 new messages read this week"]
Delete the line "3 new messages read this week" (and any "Contact: ... read from this-week/..." sentence in the same place). The header is just the client name. If the contact person differs from the client name show their name once, small and grey.

## 3. "0 of 5 done" in the client list and header (`wafy/ui.py` ~ lines 395-431 and the rail)  [screenshots: "0 of 5 done" with a bar; Clients rail card with a "3" badge]
It is unclear what "0 of 5 done" counts, and the two-segment bar and the blue "3" circle say different things. Replace with ONE signal per client row: the number of decisions waiting for Fiona ("3"), nothing when zero (show a green tick). Remove the "x of y done" text and the segmented bar from the rail. Inside the client page keep one plain line of counts only if each count is clickable and filters the list.

## 4. "What Wafy did this week" flow (`wafy/ui.py` ~ lines 289-325)  [screenshots: 7 circles with captions; the grey sentence; the Code/AI/You labels]
Delete: the "Code" / "AI" / "You" tags under every step, the long label under every number, the grey box "3 decisions for you. Wafy never accepts a spoken answer or an unknown sender on its own.", and the line "Wafy found all 4 of Fiona's 4 questions from the raw files, plus 16 more she did not ask about." (move that one line to the audit view header, as plain text).
Reduce 7 steps to at most 4, each with ONE number and ONE word: Read, Found, Asked, For Fiona. Keep the Replay button. No sentence under the strip.

## 5. Decision card (`decision_card` in `wafy/ui.py`)  [screenshots: "£3,000.00 received from J LEE on 6 November with no..." card, and "Three regular card payments in your Foundry Bank account..." card]
The title is light, cut with "...", and the card has three competing things (state pill, title, amount, two quote boxes, a paragraph, a rule). Rebuild:
- Line 1: state as dot + word (e.g. red dot "Conflict") left, amount right, tabular.
- Line 2: the short title from house rule 4 (semibold, 17-18 px), never truncated.
- Then the evidence as plain blockquotes (no tinted boxes): quote text, then the attribution line (prompt 7). Max 2 quotes visible, the rest behind "n more".
- Then ONE sentence of bank evidence with its "Open the bank line" link, only if it adds a fact not in the quotes.
- Then the actions: primary, secondary, Reject, and "Edit note" (already added on branch `ammar-devin`). Buttons: same height, no shadow.
- "See the proof" stays as a single collapsed row.
Remove the state pill background and the blue/grey tinted quote boxes.

## 6. UK rule (`app.py` line ~237 and the card)  [screenshot: "UK rule. An expense is allowable only if..."]
Delete the always-visible rule paragraph. Replace with one small text button "UK rule" (with an info icon) on the actions row. Click opens a small popover (or inline reveal) with the rule text and, in grey, "Not yet checked by a qualified person" until that is true. Only render the button when the item has a rule note.

## 7. Attribution line: name, channel, date (used on every quote)  [screenshot: "Jordan's assistant · email · 01 Dec · not the client"]
It is ugly and repeated everywhere. Make ONE component and use it in cards, audit, message list:
`[initial circle] Jordan's assistant   [mail icon] 1 Dec, 09:14` and, only when the sender is not the client, a small red-outline word "Not the client" at the end. Use icons for channel (mail, microphone for voice note, chat bubble for WhatsApp), never the words "email" / "voice note". Date format "1 Dec" (add the time on hover). Remove the blue colour. Remove "transcribed by ElevenLabs speech-to-text" from the card (keep it in audit).

## 8. Message card and its chips (`wafy/ui.py` ~ lines 440-450)  [screenshots: "Next message to Jordan" card; chips "2 questions / Every amount checked by code / Worded by AI"]
The three chips have no use for the reviewer. Delete all three. Keep: the recipient, the draft text, the numbered questions (each links to its proof: already on branch `ammar-devin`), and one button "Send test" with "Test only" in grey beside it. Make the draft editable (click the text to edit, Save) because Fiona must be able to change the wording before sending. Provenance ("worded by the writer agent, amounts checked by code") goes to the audit view only.

## 9. Audit view `/detail` (`wafy/app.py`)  [screenshots: the full Cranl page; the right column with "Next message", "How Wafy decides", "The agents"]
Rebuild as a working list, not a page of explanation cards:
- Header: client name + one plain line (items, done, for Fiona, open) as four numbers, each filters the list. Put the "found all 4 of Fiona's 4 questions plus 16 more" line here.
- Body: a dense table, one row per item: state dot, short title, amount, origin (Fiona's list / found by Wafy), source link. Click a row to expand: evidence rows (file + row links), replies with the attribution component, the rule button, the decision.
- Delete the side column cards "How Wafy decides" and "The agents" and all small grey caption paragraphs in them. If the explanation is needed for judges, move it to a single "How it works" link in the footer that opens `HOW-IT-WORKS.md` rendered, outside the working screen.
- The draft message becomes a drawer opened from a "Message" button, not a permanent card.

## 10. Too many captions in the audit column  [screenshot: audit right column]
Every grey paragraph under a heading in the audit view goes. Rule: if removing a sentence loses no fact the reviewer needs to act, remove it. Check each remaining string against house rule 1.

## 11. One page, easy navigation  [screenshot: Cranl audit page]
Today, once in the audit view the reviewer cannot get back to the decide screen for the same client. Make it one page: a top bar with the client switcher (always visible) and two tabs, "Decide" and "Audit", for the same client. Switching tabs keeps the client and the scroll position. "Show the list before replies" becomes a small toggle in the audit header, not a separate page. Browser back works. The logo always returns to Decide.

## 12. Verify
Screenshot Larkhall and Jordan at 1300 px and 390 px (phone) for: sign in, decide, audit, expanded row, UK rule popover, message drawer. Check: no truncated titles, no text overlapping, no half-faded card, every number still has a link to its source, nothing says "AI" or "Code" outside the audit view. Then run `python3 -m unittest discover -s wafy/tests`.
