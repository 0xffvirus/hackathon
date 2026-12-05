---
title: Wafy: finalist pitch
brand: Wafy
brand_ar: وفي
score_json: ../demo/data/run/score.json
logo_light_bg: ../brand/logo/wafy-lockup.svg
logo_dark_bg: ../brand/logo/wafy-lockup-white.svg
---
<!--
  The words of the deck. Edit here, then run:  python pitch/build.py
  Layout lives in build.py. Do not put copy there.

  Format
  - One "## <type>" block = one slide. Types: cover, problem, flow, divider, score, rules, tools, team, close, qa.
  - "key: value" fields. "- A | B | C" items. "say:" lines are speaker notes (press N in deck.html).
  - Anything in [square brackets] is a placeholder.
  - " // " inside a headline forces a line break. It shows on the slide until you fill it.
  - The score slide reads score.json at build time. {caught}, {missed} and the like are filled from it,
    or shown as [caught], [missed] when there is no score.json. Never type the numbers by hand.
  - "backup: yes" puts a slide after the close, for questions. Press B in deck.html to jump there.
-->

## cover
tagline: Prove it or ask.
body: Each line is proved to the penny, or a person is asked.
footer: Musa, Bahaa and Ammar · KFUPM
meta: Alfrd x Cognition: Agents in the Middle · ElevenLabs and n8n challenges · London, 5 December 2026
say: 0:00 to 0:10. "We are Wafy. Wafy means loyal in Arabic. It is a finance agent that records no figure it cannot prove."
say: Press the right arrow as you finish the sentence.

## problem
eyebrow: The problem
headline: In finance, being wrong is worse than being late.
sub: Alfrd's own rule, and the one we built to.
- Today's task | [The brief's task in one sentence, from the 10:00 reveal.] | [Who does it today, and how often.]
- Agents guess | 86% of 100 finance chiefs say their team has met inaccurate or made-up data when using AI for finance work. | Maximor's report, via the Journal of Accountancy, 2026
- The answer sits elsewhere | 56% of 100 finance professionals say depending on other departments keeps them from closing the month faster. | Ledge, month-end close benchmarks, 2025
say: 0:10 to 0:20. "Today's task is [the task]. The hard part is not the sums. It is the lines nobody can prove, and the answer usually sits with someone outside finance."
say: Do not read the figures aloud unless asked. The sources are on the slide.

## flow
eyebrow: How Wafy works
headline: Each line is proved to the penny, or a person is asked.
stage1: 1 Prove
stage2: 2 Ask
stage3: 3 Score
n_data: [The brief's data] | With planted errors
n_match: Match by code | Exact, in whole pence
n_agent: Claude proposes | Its tools do every sum
n_test: Proved to the penny?
n_approve: Second check | A person approves
n_ask: Ask the person who knows | By voice, one question
n_hold: n8n holds the answer | Until a person approves
n_rule: Saved as a rule | Used on the next run
n_score: The score | Caught, missed, false alarms
yes: yes
no: no
say: 0:20 to 0:30. "Code matches what it can. Claude proposes the rest, but its tools do every sum. When nothing proves a line, Wafy does not guess. It asks the person who knows, by voice. n8n holds that answer until one of us approves it."

## divider
eyebrow: Live demo
headline: Watch it refuse to guess.
- The result
- A line it cannot prove
- The call
- The approval
- The score
say: 0:30 to 1:30. Switch to the browser now (Alt+Tab). Follow pitch/live-demo-script.md, steps 1 to 5.
say: If the call fails, play the recorded call and say "this is the same call, recorded at [time] today."

## score
eyebrow: The score
headline: {caught} of {errors_planted} planted errors caught.
data_label: [Data set: the organisers' data with errors planted in a copy, or our practice set]
- Caught | {caught} | of {errors_planted} planted
- Missed | {missed} | planted errors that cleared
- False alarms | {false_alarms} | of {clean_lines} clean lines
- Sent to the right place | {routed_correctly} | of {errors_planted} planted
foot: Ammar wrote the answer key first, then planted the errors. Only the scorer reads the key.
say: 1:30 to 1:42. "We planted {errors_planted} errors before the build saw the data. Wafy caught {caught}, missed {missed}, and raised {false_alarms} false alarms on clean lines."
say: Read the numbers off the slide. They come from score.json at build time. If the slide shows placeholders, run recon score, then rebuild.

## rules
eyebrow: Why it is safe
headline: Wafy never records a figure it cannot prove.
- Code decides, not the model | A line clears only on a zero difference computed by code in whole pence, or one an approved rule explains. A second check recomputes every result.
- A person approves first | Proposed matches wait for approval. Voice answers wait in n8n. Nothing is recorded before a person says yes.
- Unsure means ask | Any line left open becomes a question, even if the model fails. A question never quotes a figure the tools did not show.
say: 1:42 to 1:50. "Three rules, enforced in code: code decides, a person approves, and unsure means ask."

## tools
eyebrow: Built with
headline: Four tools, each with one job.
highlight: 2
- Claude | Proposes explanations for what code could not match. It never does the arithmetic.
- ElevenLabs | The voice agent. It asks the person who knows one question, then reads the answer back.
- n8n | Holds each voice answer as pending until a person approves or rejects it.
- Devin | [What Devin built for us today, in one line.]
say: 1:50 to 1:54. Skip in the live final if time is short. Say only "Claude, ElevenLabs, n8n and Devin."

## team
eyebrow: The team
headline: Three of us from KFUPM, one part each.
- Musa (lead) | Voice agent, n8n, video and pitch | Teaches generative AI at SDAIA Academy. VentureX finalist (top 20 of 1,600+) with an AI agent that settles receivables between companies.
- Bahaa | Matcher, agent harness and Devin | CTO of Raha Pay, a school-payments product.
- Ammar | Data, planted errors, the score and the evidence screen | KAUST AI finalist (top 100 of about 20,000).
say: 1:54 to 1:57. Skip in the live final if time is short.

## close
tagline: Prove it or ask.
accent: ask.
body: Wafy means loyal. It is loyal to the numbers, and it asks the people who know them.
footer: Musa, Bahaa and Ammar · KFUPM · [Repository link] · [Video link]
say: 1:57 to 2:00. "Wafy: prove it or ask. Thank you." Then stop and wait for the first question. Press B for the backup slides.

## qa
backup: yes
eyebrow: What if nobody picks up?
headline: The line stays open, in plain sight. // Nothing is recorded.
- It stays a question | The line keeps its ask status on the evidence screen. No guess fills the gap.
- The close cannot pass | The final check fails while any line is still open.
- A late answer still waits | It goes to n8n as pending and waits up to a day for a person to approve it.
foot: Not built today: [retrying the call, or asking a second person].
say: "Then the line stays a question. Nothing is recorded, and the final check fails while any line is open, so nobody can close the month by accident."

## qa
backup: yes
eyebrow: Who planted the errors?
headline: One of us planted them. // The builder never saw the key.
- Key first | The answer key is written before any error is planted. Only the scorer reads it.
- Planted blind | Ammar planted the errors without telling Bahaa, who built the matcher.
- Types in this run | {types_planted}
say: "Ammar did, after writing the answer key. Bahaa built the matcher without seeing it, and only the scorer reads the key."

## qa
backup: yes
eyebrow: How does it fit Alfrd?
headline: Wafy takes Alfrd's ask to the people outside finance.
- Alfrd today | It writes the entry, attaches the evidence and asks its user when the evidence falls short. A person approves each entry before it posts.
- What Wafy adds | The question goes by voice to the person who knows. The answer is attached and held for approval.
- And it is measured | Planted errors and a score: caught, missed and false alarms.
foot: "Chase missing receipts" is one of the ideas on Alfrd's Founding 100 page. Sources: alfrdhq.com and alfrdhq.com/100, checked 2 December 2026.
say: "Alfrd already asks its own user when evidence is short. Wafy asks the person outside finance who actually knows, and we measure how often that is right. It is an add-on, not a rival."
