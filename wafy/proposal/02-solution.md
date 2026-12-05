# 2. The solution

**Prove it or ask, and ask the client less.**

## The three rules

1. **Only a document clears an item.** An item is closed when a document total equals the statement line to the penny. Code does the comparison.
2. **Words never clear an item.** A spoken or typed answer is attached to the item and goes to the reviewer.
3. **The model cannot produce a figure or close anything.** It only decides who to ask and how to word it, and code checks both.

## The six steps

| Step | Done by | What it does |
|---|---|---|
| Finder | code | Reads statements and the query list. Finds payments with no paperwork, including ones not on the firm's list. |
| Reader | code | Reads this week's replies: chats, photos (OCR), voice notes, emails. Matches each to an item. |
| Researcher | code | Before asking anyone, looks in last quarter's books, the working papers and the client profile. |
| Triage | Sonnet | For each open item, decides: ask the client, or send to the reviewer because the firm's records already explain it. |
| Writer | Sonnet | Writes one short message to the client: at most 5 questions, the rest held back. |
| Checker | code | Rejects a reviewer route that cites no real record. Drops a message that contains an amount not in the items. |

## How each problem is answered

| Problem | Answer | Result on the pack |
|---|---|---|
| Asks too much | Limit of 5 questions per message; small items are held back | Larkhall: 5 questions, 8 held back |
| Asks what it knows | Researcher and Triage route explained items to the reviewer | The 13 Brixton Market Pitch payments go to Fiona, not Maya |
| Replies in any form | Readers picked by file content, not by name or folder | A new `this-week/` folder needs no code change |
| A reply is not proof | Penny match in code, or it stays open | A receipt for another amount does not close the item |
| Wrong or unknown sender | Non-client senders are marked "unverified"; two answers are a "conflict" | Jordan Lee's £3,000 shows both answers side by side |
| Stale list | Finder reads the statements itself | Larkhall and Marram & Moth get items the firm's list missed |
| Similar names | Triage must cite evidence that exists | "Stockwell Stove Coffee" was not accepted for "Stockwell Coffee Tools" |

## What the reviewer sees

- A list of clients with how much is done and how many decisions need her.
- An animated flow of what Wafy did this week, each step labelled CODE, AI or YOU, with counts from the real run.
- Decision cards: the amount, what was said, the proof rows with a link to the source line, and the UK rule note.
- The draft message to the client, tagged "Every amount checked by code" and "Worded by AI".
- A full audit view with every item and every source.

![The chase screen](screens/chase-desktop.png)

## What is real, and what is not

| Part | State |
|---|---|
| Finding, reading, matching, clearing | Real, in code, built today |
| Triage and Writer | Real calls to Claude Sonnet; replies cached |
| Sending | **Test only.** It goes to the team's own Telegram chat through n8n, never to a client |
| Sign-in and roles | Real but simple: pick a member, optional team passcode. Only the reviewer can sign off; the server checks it |
| Calls from Wafy | Real. Wafy rings the signed-in person in the platform; answering starts the ElevenLabs voice agent (built for the voice challenge, reused). What is said is saved on the item as words, never as proof |
| Books page | Real. VAT figures and checks exist for Larkhall only; other clients show their chase items |
| Reading Telegram replies | **Not built.** Replies come from the pack's `this-week/` folder |
| Carrying a reviewer's decision into next quarter as a rule | **Not built** |
