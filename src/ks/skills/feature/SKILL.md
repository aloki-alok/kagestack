---
name: feature
description: Build a new feature or change what the product does. Use when adding, extending, or changing behavior.
---

# Feature

Read `${CLAUDE_PLUGIN_ROOT}/src/ks/principles.md` before step 1.

1. **Restate.** Write the goal, the smallest change that meets it, and how you will know it works.
   Done when "how you will know" is one outcome a user could observe.
   If you cannot name the goal or how to check it, run `interview` first.
2. **Find what exists.** Search for code that already does this, and for the nearest sibling, then judge it.
   Done when you cite file:line for what exists, or list the searches that found nothing.
   If the change picks a new tool or library, run `scout` first.
3. **Name the data shape.** States, fields, and legal moves between states, before any logic.
   Done when the shape is written down.
4. **Check the consequences.**
   - Every caller of what you change.
   - The one fact the change is safe because of, shown by a run.
   - Where it stops scaling: the limit in real units, and what happens at ten times that.
   Done when all three are written with evidence.
5. **Sign-off on big changes only.** Schema, billing, auth, many modules, or anything one-way: show steps 1 to 4 and wait. Everything else: go on, and show them in the reply.
6. **Plan big work as a sprint.** Big means more than one pull request. Smaller work skips issues, because its pull request is the record.
   - Open a milestone named `Sprint N: <outcome>`, with N one past the repo's last sprint. Sprints run in number order, so if one is open, add to it or queue yours behind it.
   - Open one issue per pull request. Its title is the outcome. Its body says "Done when" with one outcome a user could observe.
   - Label each issue with its priority: `P0` blocks the outcome, `P1` is part of it, `P2` can move to a `Later` milestone. If a label is missing, create it with `gh label create`.
   - Work the issues in priority order. Each pull request body says `Closes #N`.
   - Close the sprint after its last issue closes and step 8 proves the outcome on the deployed app. `ks stuck` shows each open sprint and the next issue to start.
   Done when every issue sits in the sprint with a priority, or the work fits one pull request.
7. **Build in slices.** Per slice: a failing test for the behavior, the minimal code, the repo's checks pass, one commit.
   If the work has an issue, name the branch `<n>-<slug>` and put `#<n>` in each commit body. With no issue, leave the number out.
   Done when every slice is green and committed.
8. **Prove it on the real app.** Drive the feature the way a user does. Prove it with `ks proof --done-when "<step 1's outcome>" --run "<command>"`, or pass a screenshot instead of `--run`. ks runs the command itself, and a fresh judge checks the evidence against the outcome. A merge or a push to a live branch is sent back until its commit has this proof. Merges into staging need none. Put the proof in the final report.
   Done when the proof comes from the final commit.
9. **Fresh review.** An agent with none of your reasoning reviews the plan and the diff. If the diff touches money, auth, permissions, call dispatch, data writes or a migration, run `interrogate` instead. Fix what it shows with a run, then save its report with `ks reviewed <file>`.
10. **Flag what you passed.** List bad code you saw and did not fix: file:line and the right shape, one line each. If one of them is a bug a user could hit, open an issue for it with a priority label, and link the issue in your reply.

## Reply

What you built, the shape and why, the evidence from steps 2 and 4, the proof, and any open decisions.
