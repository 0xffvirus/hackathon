# 4. Open questions and known gaps

## Decisions for the team

| Question | My suggestion |
|---|---|
| Do we read Telegram replies live? | No. It adds a moving part before the freeze. Show replies from `this-week/`. |
| Do we show the voice agent from the earlier demo? | Only if Musa wants it for the ElevenLabs prize; it is separate from the chase screen. |
| Is 5 questions per message the right limit? | Keep 5. It is one constant, `ASK_LIMIT`, in `agents.py`. |

## Known gaps

- **No memory across quarters.** A reviewer's decision applies to one item. It does not yet become a rule for next quarter.
- **The Researcher does not read the firm's inbox.** It reads last quarter's books, the working papers, the profile and the chat.
- **Statement gaps are found fully only for Larkhall**, plus one recurring payment for Marram & Moth.
- **Sending is test only**, by design. Real sending needs client consent and a checked contact list.
- **The UK rule notes are not checked** by someone qualified.
- **The first run is slow** (10 to 50 seconds) while the model answers. Later runs use the cache.

## Risks

| Risk | What limits it |
|---|---|
| The model routes an item away from the client wrongly | Checker requires a cited record from the closed quarter or the profile; the reviewer still decides |
| The model invents an amount in a message | Checker drops the message and uses the code template |
| The API is down during the demo | The app falls back to templates and still runs |
| A document in the pack contains instructions | Documents are passed to the model as data inside tags; no model output can clear an item |
