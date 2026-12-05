# Wafy: BuilderBase submission

Copy each field into BuilderBase. Fill every `[placeholder]` from today's run before you paste. Submit by **14:45** (deadline 15:00).

Rules for the text: no number that is not in `demo/data/run/score.json` or on the evidence screen, and if the score is from the practice set, say so.

---

**Project name**
Wafy (وفي)

**Track**
Alfrd x Cognition: Agents in the Middle. Also entered: the ElevenLabs voice challenge and the n8n challenge.

**One-liner** (up to about 15 words)
A finance agent that records no figure it cannot prove, and asks a person when it can't.

**Video**
[Loom or unlisted YouTube link]

**Repository**
[GitHub link]

**Description**
[The brief's task, in one sentence.] In finance, being wrong is worse than being late, so Wafy proves each line to the penny or asks the person who knows. Code does the matching and every sum. Claude proposes explanations for what is left, using tools that do the arithmetic. When nothing proves a line, an ElevenLabs voice agent asks one specific question, and n8n holds the answer until a person approves it. We planted errors in [the data set] before the build saw it: Wafy caught [caught] of [errors_planted], missed [missed], with [false_alarms] false alarms on [clean_lines] clean lines.

Wafy means loyal in Arabic: loyal to the numbers, and to the people who know them.

**How it works**
1. **Prove.** Code matches [source A] against [source B] in whole pence. A line clears only on a zero difference computed by code, or one an approved rule explains. A second check recomputes every result.
2. **Propose.** A Claude agent works through the lines code could not clear. Its tools do every sum and only see the line they were given. It proposes a match with a reason, and a person approves it.
3. **Ask.** When nothing proves a line, it becomes a question. An ElevenLabs voice agent asks the person who knows, reads the answer back and sends it to n8n.
4. **Hold.** n8n stores the answer as pending and waits for a person to approve or reject it. An approved answer can become a rule for the next run.
5. **Score.** [Who] planted errors in a copy of the data and wrote the answer key first. Only the scorer reads it. The evidence screen shows each line, its source rows, and the tally: caught, missed and false alarms.

**Why it is safe**
- Code decides, not the model.
- A person approves before anything is recorded.
- Unsure means ask: any line left open becomes a question, even if the model fails, and a question never quotes a figure the tools did not show.

**Built with**
- Claude (Opus 5.5, through the Claude API): proposes explanations; never does the arithmetic.
- ElevenLabs Agents: the voice agent that asks and reads the answer back.
- n8n: the approval step; answers wait as pending until a person decides.
- Devin (Cognition): [what Devin built today].
- Python: matching, the checks, the score and the evidence screen.

**What we would build next**
[One or two lines, only if the team agrees.]

**Team** (KFUPM)
- **Musa** (lead): voice agent, n8n, video and pitch. Teaches generative AI at SDAIA Academy. VentureX finalist (top 20 of 1,600+) with an AI agent that settles receivables between companies.
- **Bahaa**: matcher, agent harness and Devin. CTO of Raha Pay, a school-payments product.
- **Ammar**: data, planted errors, the score and the evidence screen. KAUST AI finalist (top 100 of about 20,000).

**Links**
- Video: [link]
- Repository: [link]
- Pitch deck (PDF): [link, if uploaded]

---

## Before you press submit
- [ ] Every `[placeholder]` above is filled or the line is deleted.
- [ ] The numbers match `score.json` and the video.
- [ ] The video link plays in a private window without a login.
- [ ] The repository is public (or shared with the judges), and `.env` is not in it.
- [ ] Submitted by 14:45. Screenshot the confirmation.
