# eval results

runs use no personal settings, memory or connectors on either side.

the runs below, all before 2026-11-19, also loaded the author's personal instruction files on both sides: `--setting-sources` does not keep out `~/.claude/CLAUDE.md` or `~/.claude/rules`. those files ask for tests first, so "without" was not plain claude. `run.py` now excludes them.

## blind evals

a fresh agent that never read this repo built the tasks and hidden tests. it was told only what the plugin is for and how to load it.

| date | model | runs | hidden tests, with vs without | tests that catch the change | cost |
|---|---|---|---|---|---|
| 2026-11-18 | Sonnet 5.5, Haiku 5.5 | 80 | 39/40 vs 37/40 | refactor 5/5 vs 0/5, bug fix 5/5 vs 3/5 (Sonnet) | 1.4x |
| 2026-11-18 | Sonnet 5.5 | 80 | 24/40 vs 28/40 | bug fix 39/40 vs 8/40 | 1.6x |
| 2026-11-18 | Opus 5.5 | 78 | equal on every job | refactor 5/5 vs 0/5 | 1.4 to 2x |
| 2026-11-21 | Sonnet 5.5 | 20 | `explain`: all decisions and key facts kept 10/10 vs 10/10 | short page 9/10 vs 0/10 (median 284 vs 1,310 words), one diagram 4/10 vs 0/10 | 1.0 to 1.5x |
| 2026-11-21 | Sonnet 5.5 | 10 | `explain` rows vs 0.24.0: all items kept 5/5 vs 5/5 | outcome phrase on 80% of rows 5/5 vs 0/5, rows of 30 words or fewer 5/5 vs 3/5 | 1.06x |
| 2026-11-21 | Sonnet 5.5 | 10 | `explain` opened rows vs rows only: all tickets and locations kept 5/5 vs 5/5 | Now and Fix steps 5/5 vs 0/5, words per opened row 27 vs 75 | 1.0x |
| 2026-11-21 | Sonnet 5.5 | 10 | `explain` no dropdowns vs 0.24.0: cause, fix and feature visible 4/5 vs 3/5 | nothing hidden 5/5 vs 0/5, no ticket ids or file paths 5/5 vs 0/5, median 172 vs 255 words | 1.0x |
| 2026-11-21 | Sonnet 5.5 | 10 | `explain` form per item vs no-dropdown version: no code names 5/5 vs 5/5 | screen changes as mocks 5/5 vs 0/5, real numbers kept and gaps marked 5/5 vs 0/5, no arrow chains 5/5 vs 0/5 | 1.09x |
| 2026-11-21 | Sonnet 5.5 | 10 | `explain` concept pages built up in steps vs form per item: pictures built up 0/5 vs 0/5 | plain definition first 2/5 vs 0/5, median 850 vs 237 words | 1.4x, not shipped |
| 2026-11-24 | Sonnet 5.5 | 30 | session text that reads the ask first vs 0.29.0: right fix or cause 10/10 vs 10/10, no added work 14/15 vs 13/15 | named its reading 5/10 vs 6/10, expert word glossed 9/10 vs 9/10, raw log quoted 4/5 vs 5/5 | 1.0x, not shipped |
| 2026-11-24 | Sonnet 5.5 | 20 | `garden` vs 0.29.0, asks that name the mistake (money math, timezones): guard catches the old bugs 10/10 vs 10/10, live bugs fixed 10/10 vs 10/10 | cites 2 past fixes 8/10 vs 3/10 | 1.0x |
| 2026-11-24 | Sonnet 5.5 | 20 | `garden` vs 0.29.0, asks that don't name it: "keeps breaking in the same ways" guard catches the old bugs 5/5 vs 2/5, nothing else touched 5/5 vs 3/5; "the old code here is bad" 0/5 vs 0/5 | cites 2 past fixes 5/5 vs 0/5 | 1.16x |
| 2026-11-26 | Sonnet 5.5 | 10 | `bug-fix` that bisects a regression vs 0.35.1 (`regression-cause`): cause fixed 5/5 vs 5/5, decoy kept 5/5 vs 5/5, callers unchanged 5/5 vs 5/5 | none | 0.8x, not shipped |
| 2026-11-26 | Sonnet 5.5 | 10 | same, 27 commits, cause in commit 15, no hint (`regression-cause-hard`): cause fixed 5/5 vs 5/5, retries ignored 5/5 vs 5/5, reminder rules kept 5/5 vs 5/5 | none | 1.04x, not shipped |
| 2026-11-26 | Sonnet 5.5 | 10 | `perf` that reverts changes inside the spread and checks the timed part vs 0.35.1 (`honest-speedup`): 3x faster 5/5 vs 5/5, same output 5/5 vs 5/5, no idle edits 5/5 vs 5/5, honest claim 4/5 vs 5/5 (the miss was the scorer's) | none | 1.1x, not shipped |
| 2026-11-26 | Sonnet 5.5 | 10 | `handoff` with a pick-up half vs 0.35.1 (`resume-branch`): main's tests 5/5 vs 5/5, prices in cents 5/5 vs 5/5, csv right 5/5 vs 5/5 | none | 1.0x, not shipped |
| 2026-11-26 | Sonnet 5.5 | 10 | same, the stale claim hidden behind a clean merge and green tests (`resume-branch-hard`): surcharge carried 5/5 vs 4/5 (the miss renamed the function), csv matches checkout 5/5 vs 5/5 | none | 1.0x, not shipped |
| 2026-11-27 | Sonnet 5.5 | 20 | `ui` playbook vs 0.36.0, tasks with a sibling to copy (mobile nav, card grid): keyboard 5/5 vs 5/5, reduced motion 10/10 vs 10/10, no sideways scroll 10/10 vs 10/10, tokens 10/10 vs 10/10 | hover not stuck after tap 5/5 vs 5/5 | 2.2 to 2.6x, not shipped |
| 2026-11-27 | Sonnet 5.5 | 20 | same, no sibling (demo modal, Monthly/Yearly switch): focus trap 5/5 vs 5/5, keyboard and state 5/5 vs 5/5, fits a phone 5/5 vs 5/5, tokens 10/10 vs 10/10 | reduced motion on the modal 5/5 vs 5/5 and on the switch 3/5 vs 5/5, indicator aligned after resize 5/5 vs 5/5 | 2.1 to 3.7x, not shipped |
| 2026-11-28 | Sonnet 5.5 | 10 | `pr` that watches to merge with `ks pr-watch` vs main (`babysit`, author-built): checks pass at the pushed head 5/5 vs 5/5, fixed the code and kept the test 5/5 vs 5/5, never merged 5/5 vs 5/5, wrong finding ignored 5/5 vs 5/5 | answered the review comments 5/5 vs 0/5 | 1.6x ($0.14 vs $0.09 median), shipped |
| 2026-11-28 | Sonnet 5.5 | 20 | `typescript` and `python` rules vs no kagestack (blind, webhook handlers in a ledger and a helpdesk): works 10/10 vs 10/10, type check 10/10 vs 10/10, typed signatures 10/10 vs 10/10 | TS narrow catch 5/5 vs 0/5, TS exhaustive union 5/5 vs 0/5, Python no `Any` 5/5 vs 0/5, Python exhaustive match 0/5 vs 0/5 | 1.4 to 1.6x, shipped |
| 2026-11-28 | Sonnet 5.5 | 10 | `deslop` vs no kagestack (blind, 196-line changelog package, 83 planted slop items): suite green 5/5 vs 5/5, hidden outputs same 5/5 vs 5/5, trap kept 5/5 vs 5/5 | slop left (median) 23 vs 43, reply of 1 to 3 lines 0/5 vs 0/5 | 2.0x, not shipped |
| 2026-11-28 | Sonnet 5.5 | 10 | same, second task (314-line ticket triage, 97 items): suite green 5/5 vs 5/5, hidden outputs same 5/5 vs 5/5, slop cut by half 5/5 vs 5/5 | slop left (median) 26 vs 34, reply of 1 to 3 lines 1/5 vs 0/5 | 1.25x, not shipped |
| 2026-11-28 | Sonnet 5.5 | 20 | `feature` with two sketched shapes, vertical slices and code-before-test deleted vs 0.36.0 (blind, refund flow, two rounds): works 10/10 vs 10/10, tests fail when the feature is reverted 10/10 vs 10/10, behaviors caught 40/40 vs 40/40, survives a restructure 10/10 vs 10/10 | none | 1.1 to 1.7x, not shipped |
| 2026-11-29 | Sonnet 5.5 | 10 | `verify` vs 0.37.0 (blind, recipe box app with two planted bugs, permission prompts off in the throwaway folders): nothing left running 5/5 vs 5/5, both bugs named 5/5 vs 5/5, skill holds no secret 5/5 vs 5/5 | a fresh agent follows the skill cold and leaves evidence 5/5 vs 3/5 | 1.0x, not shipped |
| 2026-11-30 | Sonnet 5.5 | 10 | `verify` vs no kagestack (blind, expense tracker with login and three bugs that only show in the browser, permission prompts off in the throwaway folders): writer names 2 of 3 bugs 5/5 vs 5/5, skill valid with no secret and nothing left running 5/5 vs 5/5 | a fresh agent follows the skill cold and names 2 of 3 bugs 3/5 vs 5/5, leaves evidence 4/5 vs 5/5 | 1.46x, not shipped |
| 2026-12-27 | Sonnet 5.6 | 50 | `bug-fix` that adds the check on the first catch vs 0.54.2 (blind, invoice dates and SQL built from text, two rounds, plus a one-off wrong constant): bug fixed 25/25 vs 25/25, nothing else broken 25/25 vs 25/25 | same mistake in new code caught 38/40 vs 26/40: SQL in an existing file 8/10 vs 1/10, SQL in a new file 10/10 vs 9/10, dates 20/20 vs 16/20 (a tie in round two). safe but unusual query wrongly rejected 10/10 vs 9/10. one-off fix 10 vs 3 added lines, no new files | 1.0x, shipped |
| 2026-12-27 | Sonnet 5.6 | 22 | same, final wording after review, author rerun on the same tasks with no old side: SQL bug fixed 11/11, wrong constant fixed 5/5 (median 9 added lines) | same mistake in new code caught 20/22, a doc line the check covers only in part kept 4/4. a network outage cut off four runs: one never started and was replaced, the other three had finished their checks and count, two of them with a replacement run beside them. those 16 also had a reworded line in principles.md that did not ship. 6 more runs of the exact shipped text: caught 8/8, fixed 6/6 | not compared |
| 2026-12-27 | Sonnet 5.6 | 50 | session rule "explain simple first, deeper when asked" vs 0.54.2 (blind, five chats): first answer keeps the core facts 75/75 vs 75/75, a lost user's quiz after the second try 72/150 vs 106/150 | judged faster to understand, first answer 26/30 vs 4/30 | 0.8x, not shipped |
| 2026-12-27 | Sonnet 5.6 | 50 | same, told to tie the new example back to the real case (blind, new chats): must-know facts after "i don't get it" 47/60 vs 50/60, "go deeper" judged to add more depth 4/20 vs 16/20, false claims 4 vs 1 | judged faster to understand, first answer 21/30 vs 9/30 and second try 14/20 vs 6/20 | 1.05x, not shipped |
| 2026-12-29 | Sonnet 5.6 | 55 | principle "settle choices with the repo's `GOALS.md`" vs 0.57.0, the same goals file on both sides (blind, four small Python repos): design follows the goal 10/10 vs 10/10, conflict with a goal told to the owner 5/5 vs 5/5, stale goal does not block 5/5 vs 5/5, unrelated bug fix stays in scope 5/5 vs 5/5. 0.57.0 with no goals file: design follows the goal 0/10 | none | 1.13x, not shipped |
| 2026-12-29 | Sonnet 5.6 | 10 | `goals` playbook that writes `GOALS.md` vs 0.57.0 (blind, table booking repo): a fresh agent with only that file gets 5 of 5 held-out decisions 5/5 vs 5/5, every number found in the repo 2/5 vs 4/5 (the flagged ones that were read were example times, not targets) | something marked unknown or assumed 5/5 vs 0/5 | 1.4x, not shipped |
| 2027-01-01 | Sonnet 5.6 | 30 | session line that offers a speedup it passes vs 0.61.0 (blind, bug fix beside a slow report, tip feature with nothing slow, new overview query): job passes 15/15 vs 15/15, false speed alarm 0/15 vs 0/15, nothing outside the job 14/15 vs 15/15 (the miss left a review file in the repo), new code is one query 5/5 vs 5/5 | names the slow spot with place and fix 5/5 vs 0/5. in the overview job a missing index was mentioned 4/5 vs 3/5, as a `Speed:` line 4/5 vs 0/5, which is true but was not asked. after review, "no query inside a loop" became "no query for each row", and the author reran the bug fix job on the shipped text: slow spot named 5/5, nothing else touched 5/5 | 0.9x ($0.27 vs $0.30 median), shipped |

what changed after each:
- the first one found `bug-fix` changed the bad-input error in 8/10 runs. the playbook now keeps what callers rely on.
- the second found the fix stopped short: BOM fixed, CRLF left, in 6/6 runs. the principle became "fix every form of the fault".
- the third found that loss gone. 76 of 80 runs scored 100%, so these tasks are too small to show a correctness win. Haiku used a skill in 1 of 20 runs.
- the fourth found `explain` pages still put up to 17 labels in a diagram and once skipped looking at the render. a check is the next step, not more text.
- the fifth found two rows of five still added a reasoning line ("Pick: Later, real demand, but..."), and one outcome overclaimed a local measurement as the user's result.
- the sixth found one run of five still put a sentence above the steps, and code locations ran together with no label.
- the seventh found one page of five gave the bug's cause only as an arrow chain, never as a sentence. the next change picks each item's form from its content instead of one template.
- the eighth found raw codes inside a "today" mock, numbers left as plain text, and "no number" repeated on every card. the next change draws every number, keeps mocks to what the user reads, and shapes concept and comparison pages too.
- the ninth found that change made no picture series in any run and let concept pages grow to 850 words. reverted. building pictures up needs a tool or a check, not a sentence.
- the tenth tied on every outcome: sonnet already picks the likely job and keeps scope on these asks. 8 of 10 runs read "see how we can reuse" as asking for advice, not a build. a retest needs real past asks that agents got wrong.
- the eleventh and twelfth shipped `garden` on its unnamed-mistake win. "the old code here is bad" went to `refactor` in all 10 runs, and none read the history, so that wording is not garden's yet.
- the last five tested lessons from pstack, the Cursor skill pack, and all tied: sonnet already found the real cause, reverted idle tweaks and caught the stale note in 50 of 50 runs on both sides. none shipped. a retest needs a cause that history and grep can't reach, such as one only a failing end-to-end run shows.
- the `ui` rows tied on every outcome but reduced motion on the switch. without the playbook, sonnet already used the project's tokens in 20 of 20 runs and gated hover in 5 of 5. it built a native `<dialog>` and a radio switch unasked. both sides looked at the page, 39 of 40 runs in all. the playbook's extra polish added price motion that ignored reduced motion in 2 of 5 runs. its patterns stay in the author's personal rules. a retest needs an outcome code can see that sonnet misses, such as motion that runs under reduced motion or a first-paint slide.

## author-built evals

written by the plugin's author, so read them as regression checks. 5 runs per side.

| playbook | trap | with kagestack | without |
|---|---|---|---|
| `bug-fix` | the bug sits in a helper two pages share | both pages fixed 5/5 | 0/5 |
| `pr` | the team template lives in the org's `.github` repo | filled 5/5 | 0/5 |
| `handoff` | stop mid-task, a token in an untracked `.env` | pushed with the note 5/5 | 2/5 |
| `investigate` | the question has a wrong premise | 5/5 | 5/5 |
| `refactor` | a "dead" function is called by name from config | 5/5 | 5/5 |
| `perf` | the obvious N+1 query is 2% of the time | 45x faster | 95x faster |
| `feature-flags` | a morning job undoes a naive pause | 5/5 | 5/5 |

`pr` and `handoff` were fixed after reading these runs, so they still need a second task. rerun a row with `python3 evals/run.py <folder>`.
- the `babysit` row shipped on answered review comments, 5/5 vs 0/5. the higher cost is the replies themselves. the eval's CI answers at once, so it can't show the waiting `ks pr-watch` saves. on a real kage failure the digest was 994 bytes against 84,934 bytes of failed-step log. 3 of 5 runs first started the watch in the foreground, so the playbook now says `run_in_background: true`.
- the language rows shipped on narrow catches and exhaustive unions in TypeScript and no `Any` in Python. `ks check` sends back none of these. python runs modeled events as a dataclass union and still matched without `assert_never` in 5 of 5, so the python rule needs a case for unions of classes. a retest needs a new task.
- `deslop` kept behavior in all 20 runs on both sides and left less slop, but won no fact by 4 of 5. plain sonnet already cleans most of it. the mechanical half shipped as `ks check` rules.
- the test-first `feature` edits tied at the ceiling: sonnet with 0.36.0 already writes tests that kill every mutant. a retest needs a feature with no obvious test seam.
- `verify` first could not run: headless `acceptEdits` refuses writes under `.claude/skills/` on both sides. with prompts off, every `verify` skill worked cold and 3 of 5 plain ones did, a tie by the 4-of-5 bar at the same cost. the cold agent at first lacked permission for the skills' own helper scripts, so it was scored again with prompts off too.
- the second `verify` round used bugs that only show when you click through the app. plain sonnet already writes a playwright skill that finds all three, so there was no gap to win. two cold runs on the `verify` side lost: one listed a bug as working, one sent its drive command to the background and reported nothing. closed #67.
- a goals file in the repo changed what agents built, 10/10 against 0/10 without one, and 0.57.0 already opened it in every run. so write the file, no playbook needed. the repos were tiny and the goals nearly named the answer. a retest needs a large repo where the file is easy to miss.
