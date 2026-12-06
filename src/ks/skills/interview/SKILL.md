---
name: interview
description: Find the decisions nobody wrote down before you write a skill, a plan or a recurring job, by asking the person one question at a time with your own recommended answer. Use before writing any of those, or when a feature's goal is unclear.
---

# Interview

A skill, plan or job is written from what its author remembered to say. The calls they made without thinking (which source to trust, what counts as done, when to stop) are the parts an agent most often guesses wrong.

1. **Read first.** Read the code, docs, config and history the work touches. Write down every fact they already settle, with its file:line.
   Done when you never need to ask the person for a fact the repo holds.
2. **List the five answers you need:**
   1. The goal: the result the work is for, not its steps. "Every card moves within 7 days", not "post the summary".
   2. The sources it reads, and which one wins when two disagree.
   3. How to check the work is right: a command, a number, or a person's yes.
   4. When to stop and ask a person.
   5. Two real examples: one that went right, and one that went wrong.
   Fill each one you can from step 1, and cite the source.
3. **Ask one question at a time** for each answer still open, hardest first. Each question:
   - names the one decision, in the person's words, not yours
   - gives your recommended answer and the fact behind it
   - can be answered in one line, so "yes" is a full answer
   Ask the next question only after the answer comes back. A new answer may close or change the questions after it.
   Done when each of the five has an answer, or the person says stop.
4. **If nobody can answer** (an unattended run, or the person said stop), take your recommended answer for each open item. Mark it as an assumption in the work itself, with the fact it rests on.
5. **Write the work** with the five answers in it, each where a reader needs it: the goal at the top, the sources and their order where the work reads them, the check where it ends, the stop rule where it acts. The wrong example becomes a rule or a test.

## Reply

The five answers, each marked as from the repo, from the person, or assumed. Then the link to the work.
