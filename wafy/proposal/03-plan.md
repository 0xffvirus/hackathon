# 3. The plan

All times are London time, Saturday 5 December 2026.

## Built so far

- The chase engine (`chase.py`) and file readers, with 22 passing tests.
- The six steps in `agents.py`, running on Claude Sonnet with a code checker.
- The chase screen with the flow animation, decision cards and message draft, working on desktop and phone.
- The test-send workflow in n8n to our own Telegram chat.

## Left to do

| By | Task | Owner (proposed) |
|---|---|---|
| 13:15 | Team agrees or changes this proposal | All |
| 13:30 | Someone who knows UK tax checks the wording of the rule notes | Ammar |
| 13:45 | Run on a fresh `this-week/` folder to prove no code change is needed | Bahaa |
| 14:00 | **Feature freeze** | All |
| 14:00 | Root README for the submission: route, level, client, what was built today, what is reused, what is mocked, starting file and expected result, team contributions, Devin use, setup with placeholder keys | Bahaa, Musa |
| 14:30 | Record the video, 2 minutes at most, a person narrates | Musa |
| 14:45 | Submit on BuilderBase (hard deadline 15:00) | Musa |

## Before the repo goes public

1. Rotate `N8N_SECRET` in n8n and ElevenLabs.
2. Stop tracking `demo/.env`. The old value stays in the history, which is why it must be rotated first.
3. Confirm no key is in any tracked file.

## After the event

- Revoke the Telegram bot token and the Anthropic key used today.

## Suggested video outline

1. The problem: 17 questions to a café owner (10 s).
2. The flow plays for Larkhall: 96 payments read, 17 to chase, 5 questions (30 s).
3. A receipt photo closes an item to the penny; open the source row (25 s).
4. Jordan Lee: two different answers, Wafy does not pick one (25 s).
5. The message draft and the test send (20 s).
6. What is not built yet, and the step towards 2048 (10 s).
