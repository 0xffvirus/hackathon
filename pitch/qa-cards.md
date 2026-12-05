# Wafy: question cards for the final

One minute of questions after the demo. Answer in two sentences, then stop. Every answer below is something the demo really does (see `demo/SPEC.md`, "Rules that shape the design"). Where we have not built or measured something, the honest answer says so.

The judges come from McKinsey, Wise, Kickstart, Solana and Meta. The tag shows who is most likely to ask, not who will.

Backup slides: press **B** in the deck. Slide 10 is card 1, slide 11 is card 2, slide 12 is card 3.

---

### 1. What if nobody picks up? *(any judge; backup slide 10)*
The line stays a question with the status "ask", and nothing is recorded. The final check fails while any line is still open, so nobody can close the month with a gap in it by accident.

### 2. Who planted the errors? Isn't the test rigged? *(McKinsey, Meta; backup slide 11)*
Ammar wrote the answer key first and then planted the errors, without telling Bahaa, who built the matcher. Only the scoring step reads the key, and the score counts false alarms on clean lines as well as misses.

### 3. How do you stop the model making numbers up? *(Meta, Wise)*
The model never clears a line: a line clears only when code computes a zero difference in whole pence, or one an approved rule explains, and a second check recomputes every result. A question spoken to a person cannot contain a pound figure the tools did not show for that line.

### 4. What stops a wrong answer on the call from going into the books? *(Wise, McKinsey)*
n8n stores every voice answer as pending and holds it until a person approves or rejects it. An approval covers that exact proposal, and a rejected one is refused on every later run.

### 5. How does this fit Alfrd? *(Alfrd, Kickstart; backup slide 12)*
Alfrd already asks its own user when the evidence falls short, and a person approves each entry before it posts. Wafy takes that question to the person outside finance who actually knows, by voice, and measures how often the result is right.

### 6. Why voice, and not email or Slack? *(Meta, McKinsey)*
Waiting on other departments is the most-cited cause of a slow month-end close: 56% of 100 finance professionals named it (Ledge, 2025). A call gets one specific answer now, and the agent reads it back before anything is stored.

### 7. Does it scale? *(McKinsey, Kickstart)*
Matching is plain code, so the model only sees the lines code could not clear, and by default it works on 4 lines at a time. Today we ran it on [N] lines; we have not tested it at a company's full volume, and we would not claim a number we have not measured.

### 8. What about fees and currency? *(Wise)*
A fee confirmed on a call can be saved as a rule, and the next run uses it to explain that exact difference; it still waits for approval. We did not build currency conversion today: [say what the brief's data needed, if anything].

### 9. What did Devin do? *(Cognition, Kickstart)*
[What Devin built today, in one sentence, e.g. the data loader or the tests.] [How we checked its work before we used it.]

### 10. What is the score not telling us? *(McKinsey, Meta)*
It only covers the error types we chose to plant: [list from score.json, or "duplicates, fees, wrong names, date shifts, bundled payments, lines with no record and missing lines"]. Real data will have errors we did not think of, which is exactly why anything the code cannot prove goes to a person.

---

**If you do not know:** "We have not tested that. What we can show is [the nearest thing the demo does]."

**Fill before 16:30:** every `[placeholder]` above, from today's run. Check card 2 is still true for today's data, and change it if it is not.
