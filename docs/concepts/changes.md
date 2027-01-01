```mermaid
flowchart TD
  N0["Nov 18: the first playbooks"]
  N1["Nov 22:<br/>ks check runs on every commit"]
  N2["Dec 7:<br/>work needs a review and proof"]:::check
  N3["Dec 22: fewer interruptions"]
  N4["Dec 30:<br/>agents stop asking what you answered"]
  N0 --> N1 --> N2 --> N3 --> N4
```

# Changes, release by release

kagestack changes almost every day, and I kept losing track of why. So each release here says what you or an agent saw before it, what changed, why, and the test behind it. The ideas that tied in a blind test are here too, marked as not shipped, because a failed idea is still worth remembering.

## 0.63.0 · Jan 1 · An agent can use a page the way an iPhone does

**Before.** I wanted an agent to test a page on my iPhone. The way that worked took over my mouse and keyboard, so I had to sit and wait for it. `ks screens` takes pictures, but nobody taps anything in a picture.

**After.** `ks iphone localhost:3000 'tap Search' 'type blue shoes' 'expect 12 results'` opens the page in WebKit with no window and does the steps. A clean run prints one line. A bad one says what broke: an error on the page, a failed request, sideways scroll, a button stuck behind the keyboard or under the notch, or a small input that makes the iPhone zoom in.

It is not a real iPhone. The keyboard height is my estimate, and the microphone, push and calls still need the simulator or a phone.

**How it was checked.** A reviewer with none of my reasoning tried to break it, round after round. The first version called broken pages clean. The second ran every step again when its browser died, so a tap on "Pay" could have paid twice! Now steps never run again, and each kind of mistake it found has a test. On my busy laptop, a small local page with two steps took about 0.4 seconds once the browser was open.

## 0.62.0 · Jan 1 · Agents keep speed in mind without being asked

**Before.** One of my pages took half a minute to load. It asked the database about the same people in hundreds of small requests, one after another. Each request looked fine alone, so no agent that worked on it ever said a word. Agents thought about speed only when I typed "this is slow".

**After.** An agent keeps the code it writes fast as the data grows. When it passes a slow spot outside its task, it leaves it alone and ends with one `Speed:` line: where, what it costs, the fix. Helper agents list slow code they see in their report, and the reviewer flags new work that repeats per row. The `perf` playbook lists every query a page makes and marks the repeats, compares the whole old and new answer, and asks for a test that counts the calls.

It also checks memory now, because I nearly got that wrong. My fix for a second page was five times faster with the same answer. It also sent everything in one huge reply, and the service behind it would have run out of memory and taken every page down with it. Four more steps come from a file converter I built: change the design before the language, try the worst input, time the build people get on a quiet machine, and compare with the best rival.

**How it was checked.** A fresh agent that had not read the change built three ordinary jobs and ran each 5 times with the old text and 5 times with the new. In the job beside a slow spot, the new side named it with the place and the fix in 5 of 5 runs, and the old side in none, though every old run had read that code. With nothing slow there, neither side raised a false alarm. Every job passed on both sides, at about the same cost. New code came out fast on both sides, so that half of the rule proved nothing here. The `perf` steps for memory, worst input and rivals were not in this test.

## 0.61.0 · Jan 1 · A command rule can look inside quotes

**Before.** An agent wanted to know if a mail port was open from one of my servers. It ran `ssh web 'bash -c "</dev/tcp/mail.example.com/465"'`. Bash opening a socket is also how a break-in looks, so the security scanner reported one. My command rules could not stop it, because they skip quoted text and the whole mistake sat inside the quotes.

**After.** A rule in `~/.config/kagestack/commands.json` can carry `with`, a second pattern that must appear anywhere in the line, quotes and heredocs included. So a rule can stop `ssh` with `/dev/tcp` inside it and leave every other `ssh` alone. Rules without `with` work as before.

**How it was checked.** With that rule in my file, the exact command behind the alarm is sent back. A plain `ssh`, a `grep -rn /dev/tcp/` over `ssh` and a commit message that mentions the trick all run. My six older rules gave the same answer on 211,647 commands from my past sessions, before and after the change.

## 0.60.0 · Jan 1 · A backup repo can say it holds only copies

**Before.** I keep a backup of my skills, scripts and notes in its own repo. `ks check` refused the commit, because the copied scripts have comments, and a copy is the wrong place to fix them. The last backup commit was two weeks old when I noticed.

**After.** A repo says `only_copies = true` under `[check]` in `kagestack.toml`, and `ks check` passes there. The setting counts only once it is on the default branch, so a branch that adds it is still checked.

**How it was checked.** On a clone of that backup, the old check refused a copied script with comments and the new one let it through. A fresh review found that a second commit on a branch, or a repo with no default branch, could still switch the check off. Each case got a test that failed first.

## 0.59.0 · Dec 30 · The Python check finds lost background work

**Before.** With no lint config in a repo, the `python` rules ran `ruff` for plain bugs only. One of my services had 6 background tasks that nobody held, so the loop was free to drop them, and 14 blocking path calls inside async code. Nothing flagged them.

**After.** The fallback `ruff` line catches a dropped task, a blocking call and a time with no zone, for the Python version the code ships on. The `typescript` rules run the repo's own `typecheck` script and replace deprecated calls. The web page rules stop using a `mounted` flag.

**How it was checked.** `ruff` found all 20 on that service. I also wrote rules on async style, Go and Rust, and threw them away. In 8 runs each way, 6 modules used `asyncio.gather` without the async rule and 5 with it. In 3 runs each way, the Go and Rust code was current with or without rules.

## 0.58.0 · Dec 30 · Agents stop asking what you already answered

**Before.** Four in ten of my messages answered a question from an agent, and about half of those questions needed no answer from me: "should I push this to staging?" I had written "ask less" in many places. Agents kept asking. The proof check had the opposite fault. It ran on every reply, so 23 of 30 replies it sent back had made no claim that anything worked.

**After.** You write who decides what in `~/.config/kagestack/decide.md`. When a reply ends in a question, a small judge compares it with that file, and a question the file already answers goes back to the agent once. When the judge is unsure, you see the question. Proof moved to the moment it matters: a `gh pr merge`, or a push to `main`, `master` or `production`, is sent back until that commit has proof. Staging is free.

**How it was checked.** I labelled 110 of my own real questions by hand before running the judge on them. Half were held back until the prompt was written. They showed one gap, which I fixed. A fresh review then found that the judge could miss a limit I had set in a long or an earlier message, so it now reads my last eight messages whole. After that fix, the hook caught 31 of 37 questions that agents could have settled, and wrongly sent back none of the 73 that were mine. An older version matched words in the question and was deleted because it also stopped real approvals. A wrong call now costs one extra turn, because the agent can ask again and get through.

## 0.57.1 · Dec 29 · A file that becomes a link no longer stops ks check

I was turning `AGENTS.md` into a link to `CLAUDE.md` in four repos, and every commit died with a Python error before the check read a line. Git lists such a swap once in its summary and prints two patches for it, a delete and a create, and `ks check` expected one of each. It now counts both, for a file that becomes a link and for a link that becomes a file.

## 0.57.0 · Dec 28 · Your own command rules run as a check

**Before.** I had written "never pass `--webpack`" and "typechecks go through the queue" in my instructions. In one week agents still started 64 webpack servers and ran 1,031 typechecks outside the queue. The wait check also sent back loops that would have ended in a few seconds.

**After.** You list the commands you don't want in `~/.config/kagestack/commands.json`, each with what to run instead. A command on the list is sent back before it runs, and the note names the replacement. A counted loop whose sleeps add up to less than 30 seconds now runs, the same limit a plain `sleep` already had.

**How it was checked.** I replayed one week of my own shell commands, about 34,000 of them. The wait check lets 41 of 427 blocked commands through and blocks nothing new. The command rules have only been replayed, so whether agents follow the note is not measured yet.

## 0.56.0 · Dec 28 · Memory notes get a check

My `MEMORY.md` had grown past the size Claude Code loads, so the last four rules in it were cut off. Trimming it by hand would only last until the next busy week. Now an agent that saves a memory note gets it back if a search would miss it, and `ks memory <folder>` checks the whole folder. The index has a size limit, its links must open, and dated rows are reported once their day passes.

On my 748 notes, the first run found 14 descriptions that had turned into histories. In a blind test of 14 questions, agents with a 6.7 KB index of rules plus a search hint answered all of them, the same as with the 24.9 KB list. The questions were too easy to rank the two, so take that as "no worse here".

## 0.55.0 · Dec 27 · A bug gets its check the first time

The `bug-fix` playbook used to add a check only when the same kind of bug came back. So a person had to catch it twice. Now, if new code could repeat the mistake, the first fix adds the earliest check that covers every such place, and shows it failing on the mistake. A one-off bug still gets a small fix: in the test, one changed line plus a short test, about 10 added lines against 3 before.

In a blind test, new code with the same mistake was caught in 38 of 40 tries, against 26 of 40 before. Most of that gap came from one task, a search that built its SQL from text. On the other, an invoice date bug, the lead in the first round was gone in the repeat. The [results](https://github.com/aloki-alok/kagestack/blob/main/evals/RESULTS.md) list both. On the search task, the new checks also rejected one safe query in every run, and so did nearly all the old ones.

The idea is from [Addy Osmani](https://x.com/addyosmani/status/2137071457217786299) and [Lauren Tan](https://x.com/poteto/status/2134680206749352047): when you correct an agent, ask it to shift left.

## 0.54.2 · Dec 27 · Long sleeps go to the background

The wait hook caught loops but let a plain `sleep 330; tail build.log` through. In one week of my own sessions, 131 sleeps of 30 seconds or more held main sessions for 2.8 hours. The hook now sends those back too. Shorter sleeps still run, and so do sleeps inside a subagent.

Run `python -m pytest -q tests/test_wait_hook.py` to see each case.

## 0.54.1 · Dec 23 · Keep review comments visible across conflicts

[See both bugs before and after](https://aloki-alok.github.io/kagestack/loop.html) to compare the old and new behavior.

When a conflict took priority, `ks pr-watch` used to remember comments it never showed. Two watchers could also report the same comment. Watchers using the same local cache now coordinate delivery. After the conflict clears, the next watch can report an unseen comment that remains open. A new reply still gets through.

Run `python -m pytest -q tests/test_pr_watch.py` to exercise the watcher against a simulated GitHub service.

## 0.54.0 · Dec 23 · Count interrupted sessions

Claude Code records some interruptions as user text. The weekly report used to count these markers as prompts. Run `ks weekly` to see how many sessions had a marker and how many interruptions involved tool use. Several interruptions in one session count once in the session rate. The report does not infer intent or store messages.

## 0.53.0 · Dec 22 · See what happened on the next attempt

One failed tool call used to look the same whether an identical retry worked or failed again. Run `ks weekly` to see how many immediate, identical retries returned another error in each group. A changed approach falls outside this measure. The report saves no arguments. The agent can still retry.

## 0.52.0 · Dec 22 · Keep working in the same chat

The third compaction used to tell Claude to hand off the task and ask you to start a fresh chat. That playbook includes a commit and a push.

The [compaction reminder](hooks.md#after-the-third-compaction) now asks Claude to check the unfinished step against current evidence and continue here. The hook tests cover the trigger, the off switch and unattended sessions. Run `python -m pytest -q tests/test_handoff_hook.py` to check them.

## 0.51.0 · Dec 22 · Compare replies across a hook change

An older session can keep running the retired question filter. Looking only at the install date would mix the two kinds of sessions.

`ks weekly` shows how many unblocked replies ended in a question mark, split by whether the stop log lists Decide. It counts direct `AskUserQuestion` calls separately. The report stores counts only. Read a sample in context before deciding whether questions were necessary.

## 0.50.0 · Dec 22 · Let requested confirmations through

A user asked the agent to wait for a signal. When the agent asked “Should I run the rehearsal now?”, the old hook sent it back because the sentence looked like a routine offer. In a controlled replay, Claude returned the same question in two turns with the filter and one without it.

Sessions and workers now check scope, authority, consequences and evidence before acting. If a step needs approval, they can continue independent work. The question filter and `KS_DECIDE` are gone. Review and proof checks still run.

The instructions guide judgment. They cannot guarantee a correct decision. A lower Decide count in historical reports reflects removal of the hook. It says nothing about how often the agent now asks for help.

## 0.49.0 · Dec 22 · See what happens after a hook intervenes

A stop can trigger several hooks. Counting every reason as a separate interruption made busy sessions look worse. `ks weekly` counts the stop once and shows each reason separately.

Run `ks weekly` to compare the last two complete weeks on this machine. It shows how often Claude replied again without calling a tool, alongside tool errors, handoff reminders and independent proof verdicts. The command reads local transcripts and prints only dates, labels and counts. It makes no changes to the hooks.

## 0.48.1 · Dec 22 · Fewer interruptions during long tasks

Claude can ask for missing details and approval while the decision hook still sends routine offers back for action. The hook uses wording as a clue. It can miss an offer or ask Claude to reconsider a real question.

Monitor can poll while Claude keeps working. The handoff reminder appears when an attended session reaches its configured compaction count.

On macOS and Linux, a running `ks proof` lets Claude report “Proof is still running.” The hook still checks success claims. If HEAD changes, or Git records a switch away and back in its reflog, the proof command refuses to save the verdict. Run it again on the intended commit.

## 0.48.0 · Dec 14 · ks check sends back new lint warnings

- **Before:** A linter that only warns never stopped anyone. The dashboard holds 2,566 oxlint warnings, 224 of them in two React rules its config keeps at "warn" until the backlog reaches zero. Nothing blocked the next one, so the backlog only grew.
- **After:** A `[warnings]` table in `kagestack.toml` lists commands that print `path:line: message` lines. `ks check` runs them and fails a branch that adds a warning on a line it changed. Old warnings on untouched lines pass, and a moved line is not new. `--staged` skips the linters.
- **Why:** An audit of the dashboard found the same React habits in 20 of 30 issues. The linter already flags two of those habits, but its warnings never blocked a change. Blocking only new warnings stops the growth without a big-bang cleanup, for any repo and any linter.
- **Proof:** On the dashboard, a clean edit to a file with 14 old warnings exits 0. A component that copies a prop into state and defines a component inside render exits 1, listing only its 2 lines. Two fresh reviews found a stderr gap, a substring match that excused `foo = unused` becoming `unused`, and an untested indent case. Each fix came with a test that was red first.

## 0.47.2 · Dec 11 · ks proof finds the verdict past a greeting

- **Before:** `ks proof` read only the judge's first line, and only a bare `PASS` counted. A CLAUDE.md that asks for a greeting put a name on line one, and a judge that wrote `PASS: <reason>` on one line was also thrown away. Real passes never saved, so the stop hook sent every turn back.
- **After:** The first line that starts with PASS or FAIL decides, alone or followed by `:` or `.` and a reason. `PASSED` and `PASS? no, FAIL` still do not count. `ks proof` and the stop hook share the rule.
- **Why:** Found on mctop, where proofs of working changes kept failing with a PASS verdict on screen.
- **Proof:** `test_a_greeting_line_before_the_verdict_does_not_hide_it`, `test_a_verdict_with_its_reason_on_the_same_line_counts` and `test_a_pass_verdict_after_a_greeting_line_is_proof` were red before the change. `test_the_first_verdict_line_decides` keeps a FAIL ahead of a later PASS.

## 0.47.1 · Dec 9 · Files ks setup writes pass ks check

- **Before:** `ks setup` marked `ks.yml` with a `# written by ks setup` line, and `ks check` rejected that line. A repo failed its first `ks ci` right after setup.
- **After:** The mark counts as a tool directive, built from the same constant that setup and doctor use to find their workflow.
- **Why:** Found while setting up mctop: setup, then `ks ci`, failed on the file setup had just written.
- **Proof:** `test_files_written_by_setup_pass_ks_check` runs setup, then `ks check --all`. It was red on exactly that line before the change.

## 0.47.0 · Dec 9 · ks check reads Go comments

- **Before:** `ks check` never looked at `.go` files. mctop carried 433 Go comment lines, and `ks check --all` reported none of them.
- **After:** Go comments fail like any other. Go's own tool lines pass: `//go:build`, `//go:generate`, `//go:embed`, `// +build`, the `Code generated ... DO NOT EDIT.` marker, and a `nolint` that names its rule. A bare `//nolint` fails, like a bare `noqa`.
- **Why:** Go repos got a clean `ks check` while every comment stayed unseen.
- **Proof:** `tests/test_check.py` has 3 Go tests that were red before the change. Dropping the Go directive pattern turns `test_go_tool_directives_pass` red. On mctop, `ks check --all` went from 0 Go comments to every one, and the comment review cleared them.

## 0.46.0 · Dec 9 · Frontend rules load when an agent edits UI files

- **Before:** The rules that keep a page working (feedback on every action, phones, no layout jumps, worst-case data, the checks before ship) lived in one user's private rules file. Nobody else's agent saw them, and half the file repeated a design skill.
- **After:** A `frontend` rule table loads beside the job's playbook when an agent edits `.tsx`, `.jsx`, `.vue`, `.svelte`, `.css`, `.scss` or `.html` files. It covers how the page works, not how it looks, so it sits next to any design system or design skill. It ends on `ks screens` in light and dark.
- **Why:** These rules are not about one brand's look, so every user's agent should get them. The look stays with each repo's design system.
- **Proof:** `tests/test_plugin.py` and `tests/test_package.py` pass with the new skill routed from the session context. Not yet measured in a blind eval.

## 0.45.0 · Dec 9 · A message holding an API key stops before it is sent

- **Before:** A key pasted into chat went to the model, and the agent often echoed it back. In one week a user pasted a Slack webhook and an OpenRouter key, and both had to be rotated.
- **After:** A message holding an OpenAI, Anthropic, OpenRouter, Slack, GitHub, AWS or Stripe live key is blocked before Claude sees it. The block message names the kind of key, leaves the prompt out, and says to rotate the key and send an environment variable name instead. `KS_SECRETS=0` turns it off.
- **Why:** Claude Code still saves a blocked prompt in the local transcript, so the key has to be rotated anyway. Stopping it keeps it out of the model's context and out of anything the agent writes next.
- **Proof:** Replayed over that week's 1,492 user messages, it flagged exactly the two real secrets and nothing else. `tests/test_secrets_hook.py` covers each key kind, long dashed words like `task-management-...` that must pass, and the hidden prompt. Documentation placeholders such as `AKIAIOSFODNN7EXAMPLE` are blocked too.

## 0.44.0 · Dec 9 · Asks before prod reach the user, reports lead with what users see

- **Before:** The decide hook sent back every reply that ended in a question, so an agent asking before a prod deploy, a Stripe write or a migration lost a full turn and then asked again unchanged. In one week it sent back 190 replies. Reports on a change often skipped what users would see, money checks came in pieces that did not add up, and a prod write could land on an account nobody named.
- **After:** A last paragraph that names prod, a migration, a refund, Stripe, an invoice or a force-push finishes. The session text has three new rules: lead a report with what users see before and after, show a money sum as one table that adds up, and save the current task's state before switching to an unrelated one. The one-way door also says to name the exact target of a production write and check it.
- **Why:** In a week of sessions (Dec 2-8, 1,247 user messages) the user asked "what do you mean" or said they were confused 38 times, asked "before vs after" 16 times and asked for a fresh start 18 times.
- **Proof:** Replaying the 190 sent-back replies, 56 now finish and 134 real "should I?" asks are still sent back. `tests/test_decide_hook.py` pins a staging deploy and `git push -u` as still sent back. `tests/test_plugin.py` pins the session text to the principles word for word. Not run through `evals/run.py`: the new rules add about 120 words to every session, and whether they change behavior is not measured yet.

## 0.43.0 · Dec 9 · Playbooks are offered, not forced

- **Before:** The session text told the agent to pick a playbook before its first action on every task. A new MUST or NEVER in a CLAUDE.md, AGENTS.md or SKILL.md went in unchecked. `ks check` blocked every new Odoo JS file, because it read the `/** @odoo-module **/` line as a comment.
- **After:** The session text lists the playbooks and says why a matching one helps, and small edits and quick lookups go without one. `ks check` sends back a new all-caps MUST, NEVER, ALWAYS, CRITICAL or IMPORTANT in an instruction file and asks for the condition and the reason. The Odoo module marker passes. The eval playbook has a step to test a cut against `HEAD`.
- **Why:** Newer models overdo a rule that shouts, and a reason steers them better. A rule the model already follows costs tokens on every run and buys nothing, so a cut ships on a tie.
- **Proof:** `evals/run.py bug-fix --against HEAD~1`, 5 runs each: every fact 5 of 5 before and after, the playbook loaded 5 of 5 both times, median cost $0.25 both. `tests/test_check.py` covers the booster lint and the Odoo marker. Still open: the new session text reaches a session only after the plugin updates.

## 0.42.0 · Dec 7 · Proof is judged, not just present

- **Before:** Any non-empty file counted as proof, so a typed note or an unrelated screenshot passed the gate, and someone still had to look at every proof.
- **After:** `ks proof --done-when "<outcome>"` takes either `--run "<command>"`, which ks runs itself on a clean checkout of the commit, or a screenshot or report. A fresh headless Claude judge on Sonnet compares the evidence to the outcome, and only a first line of exactly PASS is saved. The proof gate counts only records with a PASS verdict. The evidence reaches the judge inside a fence with a random tag for each call.
- **Why:** Real output shows a command ran, not that it shows the outcome, so `--run "true"` would have proved anything. The judge closes that gap without a person.
- **Proof:** `uv run --locked pytest tests/test_proof_command.py tests/test_proof_hook.py`, with a fake `claude` on PATH. The real judge passed "the proof command tests all pass" against the real pytest output, and failed "the dashboard shows a new billing chart" against the same output. Still open: the agent writes `--done-when`, so it has to come from the issue, and a screenshot isn't tied to the commit.

## 0.41.0 · Dec 7 · What the commits touch picks the reviewer

- **Before:** Every turn that added commits spent one reviewer on the session's model, so a README typo cost as much as a billing change.
- **After:** The hook reads the changed paths. Commits that only touch `.md` or `.rst` need no review. A path that matches a glob in the repo's own `.kagestack/risky-paths` gets the `interrogate` playbook with an Opus reviewer. Everything else gets one Sonnet reviewer. The list counts as it was at the last reviewed commit and as it is now, and a change to the list is risky itself, so editing it can't skip the stronger review. `interrogate` now saves its report with `ks reviewed`.
- **Why:** The agent shouldn't judge whether its own change deserves a review. kagestack ships no list of risky words, because only the repo knows which of its paths move money or data. A word list guessed at other repos' folder names and was cut in review.
- **Proof:** `uv run --locked pytest tests/test_review_hook.py tests/test_plugin.py`: 43 pass. Two-edit checks on renames, the text-only skip, the glob read and the read at the last reviewed commit each fail a test. Runs on macOS's system `python3` 3.9. Not an eval: a hook with exact inputs and outputs.

## 0.40.0 · Dec 7 · Proof and review are gates, not reminders

- **Before:** "Done means proven" and "a fresh agent reviews the work" were rules in text. An agent working fast could report work as finished with no proof, and the review hook asked once, only when you were watching, so unattended runs shipped commits nobody else read. The rule for when to ask lived in six places with four different lists.
- **After:** A turn that ends on commits made this session can't finish until proof is saved with `ks proof <file>` and a fresh reviewer's report with `ks reviewed --commit <sha> <file>`. If either can't happen, the reply has to say "not verified" or "not reviewed" and why. A fix after a review gets its own review. Both gates run in unattended sessions too. One-way and two-way doors are defined once in `principles.md`, and the decide hook, session rules and worker rules all quote that definition.
- **Why:** A rule an agent has to remember gets skipped at speed. A check in code doesn't. Matching words like "done" in the reply leaked both ways in review ("Tests are done, 3 failed" was blocked, "Shipped it" passed), so the gates check state: proof and review exist for the commit, or the reply says they don't.
- **Proof:** `uv run --locked pytest tests/test_proof_hook.py tests/test_review_hook.py tests/test_plugin.py tests/test_decide_hook.py`. Every behavior test went red first, and two-edit checks on each rule fail when the rule is broken. Five fresh reviews across the three pull requests (#95, #96, #97). Not an eval: these are hooks with exact inputs and outputs. Not proven: how Claude Code merges two blocking Stop hooks in one turn. Both gates check that a file exists, not that the proof or review is right.

## 0.39.1 · Dec 6 · The issue number follows the work

- **Before:** Given "fix #7", an agent put `Closes #7` in the pull request but often left the number off the branch and the commits. `git log` and the branch list did not say which issue the work was for.
- **After:** `feature`, `bug-fix` and `refactor` name the branch `<n>-<slug>` and put `#<n>` in each commit body when the work has an issue. `pr` says `Part of #N` when the change is one piece of an issue. The `handoff` note names the issue. With no issue, nothing is made up.
- **Why:** One number ties the branch, commits, pull request and handoff together, so a reader goes from any of them to the reason for the work.
- **Proof:** Author-built eval `issue-number` ("can you fix #7 and open a pr"), Sonnet 5.5, 5 runs against 0.39.0, one pair at a time. Number in the branch 5/5 vs 3/5 (named exactly `7-<slug>` 5/5 vs 0/5), in every commit 5/5 vs 3/5, in the pull request body 5/5 vs 5/5, all three 5/5 vs 2/5. Bug fixed 5/5 vs 5/5. Median cost $0.12 vs $0.13 a run.

## 0.39.0 · Dec 6 · Ask before you write a skill, plan or job

- **Before:** An agent asked to write a skill, a plan or a recurring job wrote it from the request alone. The decisions the person never said (which source wins, what counts as done, when to stop) were guessed, and the guesses were wrong in most runs.
- **After:** The `interview` playbook reads the repo first, then asks the person one question at a time, each with its own recommended answer, until the goal, the sources and which one wins, the check, the stop rule and two real examples are settled. Unattended, it takes its recommendation and marks it as an assumption. The `feature` playbook points to it when the goal or the check can't be named.
- **Why:** The calls an author makes without thinking are the ones an agent most often gets wrong, and nobody writes them down.
- **Proof:** Blind eval, 3 tasks (a skill, a plan, a nightly job), 5 runs per variant, a simulated person holding 3 hidden decisions per task, a blind grader. Wrong guesses per run, with the playbook against without: 0.6 vs 3.0, 0.2 vs 2.8, 0.0 vs 1.8. The playbook won 5 of 5 pairs on every task and asked no question the repo already answered. It costs about 2.6 times the model time (102 s against 39 s a run).

## 0.38.0 · Dec 4 · Words for what you're building

- **Before:** An agent asked "what's this called?" gave one or two words from memory, with no source and no wider view. A user who couldn't name a technique couldn't ask for it, so "make the save feel instant" got a spinner.
- **After:** The `reframe` playbook reads what you are building and teaches 8 to 12 expert terms, ranked by how much each changes the build. Each term has a meaning, a real source that it opened and checked, and what it lets you ask an agent for. It also borrows terms from neighboring fields, names what you left out, and rewrites your description with the new words.
- **Why:** You can only ask for what you can name. Optimistic UI, perceived latency and graceful degradation are words that change what an agent builds. Idea from pstack's `reframe` skill (MIT).
- **Proof:** No eval. A new playbook you load by asking, the same kind of change as 0.33.3.

## 0.37.2 · Dec 4 · Proof on main, a fix that already exists, and a checker for every codemod

- **Before:** The `pr` playbook ended at `merged`, so nothing showed the fix still worked on the base branch after other merges landed. `bug-fix` went from a red repro straight to its own fix, even when an open pull request already fixed the bug. The "build the tool" principle asked for a rerunnable codemod but not for a way to prove its output.
- **After:** `pr` step 8 reruns the Proof command on the base branch's new head and posts the output on the pull request. `bug-fix` step 1 searches open pull requests and runs the repro on any that touches the bug. The principle says to do the first unit by hand, then write the codemod and a checker that proves each unit it changed.
- **Why:** Lauren Tan's "Loops You Can Trust" names three habits kagestack lacked: "if the fix merged, run it again on main and show me that too", checking for an open pull request that already fixes a report, and a lever that comes with its own checker.
- **Proof:** No eval. Text only, the same kind of change as 0.33.3.

## 0.37.1 · Nov 30 · A broad except that hides the error gets sent back

- **Before:** `ks check` caught `except: pass` but let `except Exception: return 0` through. In the second blind `deslop` eval, plain Sonnet kept both of those handlers in 5 of 5 runs.
- **After:** `ks check` sends back a new `except Exception` or `except BaseException` that returns a fallback without raising, logging or using the error. A handler that prints the error, logs it with `exception` or `exc_info`, or catches a narrow error like `ZeroDivisionError` passes.
- **Why:** This was the one slop kind the `deslop` playbook removed that plain Sonnet left behind. A check catches it every time, and a playbook only catches it when an agent loads the playbook.
- **Proof:** Plain Sonnet's final file from that eval, committed as new code: 0.37.0 flagged nothing, 0.37.1 flags both handlers. In omni-odoo, 309 of 1,689 existing broad excepts match. Only new lines fail.
- **Not shipped:** `deslop` is closed: its only measured edge is now this check. `verify` tied again on a harder app, with three bugs you only hit by clicking through it. Both sides wrote a browser skill that found all three. A fresh agent following the skill cold named the bugs 3/5 vs 5/5, at $0.41 vs $0.28 a run.

## 0.37.0 · Nov 28 · Less slop gets in, and watching a pull request costs nothing while it waits

- **Before:** Agent code kept adding empty catches, `any` and ifs nested four deep, and a reviewer asked for each by hand. Getting a red pull request green meant polling `gh` turn after turn and pasting whole CI logs. No playbook said how to type TypeScript or Python.
- **After:** `ks check` sends back a new swallowed error (`except: pass`, an empty `catch`, `.catch(() => {})`), a TypeScript `any`, and a block nested 4 deep. `ks pr-watch` waits on one pull request in the background and exits at its next event with only what needs doing: a conflict, each new review comment once, or a failed run's first error and summary. The `pr` playbook watches to merge with it and checks each review comment against the code before acting. `typescript` and `python` rule tables load when an agent edits those files.
- **Why:** Alok compared kagestack against pstack, Matt Pocock's skills and Superpowers. These were the gaps none of them filled well, or filled only as text that tied in past tests.
- **Proof:** On the last 30 days of omni-dashboard-new, the new check rules would have flagged 16 swallowed errors and 3 deep blocks. The `babysit` eval answered review comments 5/5 vs 0/5 against 0.36.0, at $0.14 vs $0.09 a run. On a real failed kage run the watch printed 994 bytes against 84,934 bytes of failed-step log. A blind eval of the language rules: TypeScript narrow catches 5/5 vs 0/5, exhaustive unions 5/5 vs 0/5, Python with no `Any` 5/5 vs 0/5.
- **Not shipped:** `deslop`, a harsh audit then cleanup, kept behavior 10/10 on both sides and left less slop (26 vs 34 median) but won no fact by 4 of 5 in two blind rounds. Test-first edits to `feature` tied 5/5 vs 5/5 on every fact over 20 runs. `verify`, a per-repo skill that drives the real app, worked cold for a fresh agent 5/5 vs 3/5 at the same cost, a tie by the 4-of-5 bar. Its eval needed permission prompts off, because headless Claude Code refuses writes under `.claude/skills/`.

## 0.36.0 · Nov 26 · Risky diffs get reviewers on two models

- **Before:** One fresh reviewer on one model checked every diff, a refund change the same as a typo fix. A long or unattended run left no record of why it chose what it did, and coming back to one meant reading the whole session to find what waited on you.
- **After:** `interrogate` runs a Claude reviewer and Codex on a diff that touches money, auth, permissions, call dispatch, data writes or a migration. Each works in its own worktree, and a finding counts only when a rerun at the head shows it. `decision-log` keeps one row per decision, with its proof, inside `.git`. `catch-up` opens with every call that waits on you.
- **Why:** These are the parts of pstack, Cursor's skill pack, that kagestack had no twin for. pstack's other lessons were already in a playbook, or tied when tested (below).
- **Proof:** No eval for the three new skills: `evals/run.py` runs one headless prompt, so it can't stage two reviewers or a user who leaves and comes back. On a refund diff with a planted over-refund bug and green tests, both reviewers found the bug, the rerun kept it, and a Claude finding about `int()` was dropped because its rerun kept the total under the charge. The decision log ran on the sprint that built it and caught its own relative path and a wrong file:line.
- **Not shipped:** `bug-fix` bisecting a regression, `perf` reverting a change inside the run-to-run spread, and `handoff` with a pick-up half. All three tied on every fact in blind evals, bisect and pick-up on two tasks each: sonnet already does them.

## 0.35.1 · Nov 26 · The lowest open sprint is current

- **Before:** `ks stuck` matched only titles that start with `Sprint N`, so the dashboard's `Phone sprint 2` to `4` never showed. It also took the newest sprint as current. A team that plans sprints ahead would see the planned sprint handed to an agent and the live one flagged as left behind.
- **After:** Any title with `sprint N` counts, and each prefix is its own series. The lowest open sprint in a series is current, later ones wait, and a sprint with every issue closed is still listed to close.
- **Why:** The first real repo with sprints planned ahead broke both rules the day they shipped.
- **Proof:** No eval. Four tests were red before the fix. On the dashboard, Phone sprint 2 now hands #2301 to an agent. On Kage, Sprint 2 is current with #433.

## 0.35.0 · Nov 26 · Big features run as a sprint of issues

- **Before:** A feature that took several pull requests had no list of its parts. Sprints existed only where someone opened them by hand, and they piled up: Kage had five open at once, and the four older ones still held 9 issues nobody moved.
- **After:** The `feature` playbook opens a `Sprint N: <outcome>` milestone for work bigger than one pull request. Each pull request gets one issue with a `P0`, `P1` or `P2` label and a "Done when" line, and its body says `Closes #N`. The sprint closes only after the outcome works on the deployed app. `ks stuck` lists open sprints: the newest hands its most urgent issue with no pull request to an agent, and older ones go to a person to move their leftovers.
- **Why:** Merged is not done. A sprint gives a big change one place where "finished" means deployed and checked, and `ks stuck` makes a stalled sprint as visible as a stalled pull request.
- **Proof:** No eval. An agent without the step never opens a sprint, so there is no tie to test against. 12 new `ks stuck` tests run against a stand-in `gh`. On the real Kage repo it named #659 (P1) as Sprint 7's next issue and skipped #661, which has a pull request. `ks stuck --org Omnidim --org aloki-alok` ran in 20 s.

## 0.34.1 · Nov 26 · A version tag after a pinned action passes

- **Before:** `ks check` counted `# v7.0.1` after `uses: actions/checkout@<hash>` as a comment. A pull request that bumped a pinned action failed on its new tag.
- **After:** A `#` comment that holds only a version, such as `# v4` or `# v7.0.1`, passes. Any word after the version fails as before.
- **Why:** The tag is the only record of which release a hash is. A sweep that deleted every comment in the dashboard removed 8 of them, and a reviewer caught it.
- **Proof:** No eval. One test passes the tag, and it was red before the change. A second test fails prose after a tag, and it goes red if the pattern loses its end anchor.

## 0.34.0 · Nov 26 · ks stuck says why each pull request waits

- **Before:** Open pull requests piled up and nobody could see why. One count found 129 open: 41 with a conflict, 35 with red checks, 31 waiting on an approval. Most had not moved in weeks, because each one waited for somebody to open it and look.
- **After:** `ks stuck` lists your open pull requests that can't move. Each one gets a reason and a next move, for an agent or for a person. A pull request with running checks or a queued merge is left out. After 14 idle days the move goes to a person, so an agent never revives work that may be dead. `--org` covers a whole org and `--json` feeds another tool.
- **Why:** An agent can rebase a branch or fix a red check, but only once something tells it which pull request needs that. This list is that signal.
- **Proof:** No eval, since no agent text changed. 22 tests run the command against a stand-in `gh`. On the real backlog it named 37 for an agent and 93 for a person.

## 0.33.4 · Nov 26 · Comments in yaml, css and shell scripts fail too

- **Before:** `ks check` read python and js-family files only. An agent added a three-line comment to a GitHub workflow in a dashboard pull request, and the check passed it. `oxlint-disable` lines in js files were counted as comments.
- **After:** Comments in yaml, css and shell scripts fail like any other. Their tool directives pass when they name a rule: `yaml-language-server:`, `yamllint disable`, `stylelint-disable`, `shellcheck disable=`. `oxlint-disable` is read like `eslint-disable`, so a bare one fails.
- **Why:** The owner caught the workflow comment by eye. The rule "no comments" lived in the check for some files and only in text for the rest.
- **Proof:** No eval. Each language and directive has a test that failed before the change. `ks check --all` on the dashboard's `pr-check.yml` now lists its comments.

## 0.33.3 · Nov 25 · Queue the merge after the fresh review

- **Before:** The `pr` playbook queued auto-merge right after opening the pull request. The fresh review runs when the turn ends, so the review came after the merge was already queued.
- **After:** The playbook queues auto-merge once the review's findings are fixed and pushed.
- **Why:** On Nov 25, #44 and #45 each merged at a green head before their review fixes were pushed, and each fix needed another pull request.
- **Proof:** No eval. Seen on two pull requests.

## 0.33.2 · Nov 25 · The wait check reads shell quoting the way bash does

- **Before:** 0.33.1 stripped quotes with a regex. A comment like `# it's here` or an escaped quote fooled it and hid a real `gh run watch`. A 20 KB unclosed heredoc made every shell command wait 2 seconds, and 50 KB took more than 8.
- **After:** A small scanner reads quotes, escapes and comments the way bash does, in one pass. Loop words inside a commit message or a heredoc no longer trip the check. A wait inside `bash -c "..."`, an `if` block, braces, backticks, an `env` prefix, `gh -R` or `gh pr checks -w` is caught. The code is split into simple commands first, and each one is matched from its start, so the check takes time in line with the command's length.
- **Why:** A fresh reviewer found both in 0.33.1. Python's `shlex` was the first choice, but it drops the newline that ends a comment, so two commands read as one. Three later reviews each found one more slow input for a single regex over the whole command, which is why the split came in.
- **Proof:** No eval. Each case has a test that failed before the fix. A fuzz of 1,001 commands of 50 KB, made from every separator, prefix and command pairing, finished in at most 0.25 seconds each. The slowest one took 0.18 seconds at 200 KB.

## 0.33.1 · Nov 25 · A commit message that mentions watch runs

- **Before:** The wait check refused a commit message or heredoc with a line like `x; watch tests`. A `time` or `sudo` prefix hid a real `gh run watch`.
- **After:** Quoted text and heredoc bodies are ignored when the check looks for a watch command. A `sudo`, `time`, `timeout N` or `VAR=value` prefix no longer hides one.
- **Why:** A fresh reviewer found both cases in 0.33.0.
- **Proof:** No eval. Each case has a test that failed before the fix.

## 0.33.0 · Nov 25 · A foreground wait loop is sent to the background

- **Before:** An agent waited for a staging deploy with a `for` loop that slept 15 seconds between checks. The session sat frozen for 2 minutes 22 seconds. Claude Code blocks a bare foreground `sleep`, but it lets the same `sleep` run inside a loop.
- **After:** A new hook runs before each shell command. It sends back a foreground loop that sleeps, `gh run watch`, `gh pr checks --watch` and `watch`. The reason it gives names the better tool: run in the background, or wait with Monitor.
- **Why:** The owner's rule "never block on a wait" lived only in text, and the agent skipped it at the exact moment it mattered.
- **Proof:** No eval. One headless session, shown in the pull request: the wait loop was refused, and the agent moved the wait to the background.

## 0.32.1 · Nov 25 · Queue a merge only where the repo allows auto-merge

- **Before:** On a repo that does not allow auto-merge, `gh pr merge --auto` merged the pull request at once, before CI finished, wherever branch rules required no checks.
- **After:** The `pr` playbook reads the repo's `allow_auto_merge` first, and passes `--auto` only when it is on.
- **Why:** A pull request merged 2 minutes before its CI passed, on the day 0.32.0 shipped.
- **Proof:** No eval. Seen on one pull request.

## 0.32.0 · Nov 25 · Agents queue the merge instead of waiting on CI

- **Before:** After opening a pull request, a session sat and polled CI until it could merge, and a long CI run stalled the whole task.
- **After:** The `pr` playbook queues the merge with GitHub's auto-merge (`gh pr merge --auto`) and moves on. GitHub merges once the required checks and reviews pass.
- **Why:** The polling loop was one of four stall causes in the owner's Nov 24 retro.
- **Proof:** No eval. The `pr` eval runs in a local repo with no GitHub, so it cannot reach a merge.

## 0.31.0 · Nov 24 · A docs site explains each hook, playbook and release

- **Before:** The reason for each change lived only in commit messages and an eval table. Two features merged without a version bump, so installed copies missed them for about 2.5 hours.
- **After:** aloki-alok.github.io/kagestack explains what runs, how review works, and why each release shipped. A test fails a release that has no entry on this page.
- **Why:** The owner wants to understand each change without reading commits.
- **Proof:** No eval.

## 0.30.0 · Nov 24 · Agents find the mistakes a repo keeps repeating

- **Before:** Review caught the same repeated mistake by hand, and nothing read a repo's own fix history.
- **After:** The `garden` playbook reads fix commits, reverts and review comments, groups them by mistake, and adds a check for each repeated one.
- **Why:** Old bad code keeps teaching new code the same mistakes, and no part of kagestack learned from a repo's own history.
- **Proof:** When the ask names the mistake, agents guarded the old bugs 10/10 vs 10/10 and cited 2 past fixes 8/10 vs 3/10. When it does not, guard catches the old bugs 5/5 vs 2/5, cited past fixes 5/5 vs 0/5, cost 1.16x. "The old code here is bad" went to `refactor` 0/5 vs 0/5.

## Tried, not shipped: read the ask first (Nov 24)

- **Before:** Agents sometimes read "see how we can reuse" as a request for advice, not a build.
- **After:** Session text that makes the agent read the ask first tied with 0.29.0 on every outcome, so it did not ship.
- **Why:** In RESULTS.md, Sonnet already picks the likely job and keeps scope on these asks. A retest needs real past asks that agents got wrong.
- **Proof:** Right fix or cause 10/10 vs 10/10, no added work 14/15 vs 13/15, named its reading 5/10 vs 6/10, expert word glossed 9/10 vs 9/10, raw log quoted 4/5 vs 5/5, cost 1.0x.

## 0.29.0 · Nov 24 · Review finds rebuilt code, and long sessions get a handoff

**The reviewer looks for code that already did the job**

- **Before:** The end-of-turn review passed new code that rebuilt something the repo already had.
- **After:** The reviewer searches for each new piece. A duplicate becomes a finding that names the existing code's file and line.
- **Why:** In two days, review passed three changes that rebuilt something the repo already had.
- **Proof:** No eval.

**Agents get a handoff prompt after the third compaction**

- **Before:** One session ran 24 days and was compacted 153 times, and agreed decisions got undone after compactions.
- **After:** After the third compaction, the agent finishes its step, runs the handoff playbook, and points the owner to a fresh session.
- **Why:** Each compaction drops about 440k tokens to a summary, and 31 of 244 sessions in the last week passed three.
- **Proof:** No eval.

## 0.28.1 · Nov 23 · Component tests pass `ks check`

- **Before:** `ks check` sent back the `@vitest-environment jsdom` line at the top of a component test as a new comment.
- **After:** `ks check` treats that line, and the `@jest-environment` form, as a runner directive.
- **Why:** A frontend repo with 44 such files couldn't take a new component test without a workaround.
- **Proof:** No eval.

## 0.28.0 · Nov 22 · Agents cannot hide a failing test or grow a function past 60 lines

- **Before:** Agents skipped a failing test, or piled new logic into one function, and `ks check` let both through.
- **After:** `ks check` sends back a new unconditional skip or focus, and any function this change pushes past 60 lines.
- **Why:** Agents hide a failing test by skipping it. Old long functions can still change, so small fixes in old code stay unblocked.
- **Proof:** No eval.

## 0.27.1 · Nov 22 · The git hook explains a read-only git config

- **Before:** `ks git-hook` crashed with a traceback when Nix home-manager owned the git config.
- **After:** It prints git's error and the `core.hooksPath` line to add by hand. A rerun then only refreshes the hook scripts.
- **Why:** A config managed by home-manager is a read-only symlink, so `git config --global` fails.
- **Proof:** No eval.

## 0.27.0 · Nov 22 · Commits run `ks check`, for any agent

- **Before:** `ks check` ran only in CI, and the repos I work in didn't have that job. One of three retry tasks still committed a comment.
- **After:** A hook checks each file Claude edits. `ks git-hook` checks staged lines on every commit, for any agent or person.
- **Why:** Nothing checked comments during a session, and the edit hook only reaches Claude Code.
- **Proof:** No eval.

## 0.26.0 · Nov 22 · Agents decide instead of asking for a plain "go ahead"

- **Before:** An agent ended its reply with a question, and the owner answered "go ahead".
- **After:** `decide.py` blocks such a reply once. The agent keeps the question for a one-way door, otherwise acts and lists the calls it made.
- **Why:** In seven days, 194 of 1,454 human turns answered a closing question, and at least 39 were a plain "go ahead".
- **Proof:** No eval.

## 0.25.0 · Nov 21 · Explain pages shrink to outcomes and approach

**List rows show a name and a before and after outcome**

- **Before:** Each row of an ideas page hid its code but still carried two sentences of explanation.
- **After:** Each row shows a name and a before to after outcome line.
- **Why:** The owner chose the outcome line over a tiny picture, because every item has one and not every item draws well.
- **Proof:** Outcome phrase on 80% of rows 5/5 vs 0/5, rows of 30 words or fewer 5/5 vs 3/5, all items kept 5/5 vs 5/5, cost 1.06x.

**An opened row shows Now and Fix flows**

- **Before:** Opening a row gave a paragraph and a sentence about a file path.
- **After:** An opened row shows short Now and Fix step flows with file and line chips.
- **Why:** The owner skipped the paragraphs. Short flows carry the same facts at a glance.
- **Proof:** Now and Fix steps 5/5 vs 0/5, words per opened row 27 vs 75, all tickets and locations kept 5/5 vs 5/5.

**No evidence and no dropdowns on the page**

- **Before:** Evidence sat behind a click, which still cost a row of noise.
- **After:** A page holds only what is broken or missing, the approach and what gets built. Code locations and tickets stay in the repo.
- **Why:** The owner does not open dropdowns, and hidden evidence taught nothing.
- **Proof:** Nothing hidden 5/5 vs 0/5, no ticket ids or file paths 5/5 vs 0/5, median 172 vs 255 words, cause, fix and feature visible 4/5 vs 3/5.

**Each item picks its form from its content**

- **Before:** One Now and Fix arrow chain was stamped on every item, and the owner could not read it.
- **After:** An item shows a screen mock when the change is visible, a number when it is a number, otherwise one plain sentence each.
- **Why:** The arrow chains were one template forced on every item.
- **Proof:** No code names 5/5 vs 5/5, screen changes as mocks 5/5 vs 0/5, real numbers kept and gaps marked 5/5 vs 0/5, no arrow chains 5/5 vs 0/5, cost 1.09x.

**Each item says why it matters, measured or marked a guess**

- **Before:** The owner could not tell from an ideas page whether any item was worth building.
- **After:** Items carry how often each problem hits customers. A page without that number says so instead of recommending.
- **Why:** Nothing counted how often each problem hit customers.
- **Proof:** No eval.

**Reverted: concept pages built up in steps**

- **Before:** Concept pages did not draw pictures one part at a time.
- **After:** The step-by-step change was dropped and the skill went back to the version that passed.
- **Why:** No run of five built pictures up, and concept pages grew from a median of 237 to 850 words.
- **Proof:** Pictures built up 0/5 vs 0/5, plain definition first 2/5 vs 0/5, median 850 vs 237 words, cost 1.4x, not shipped.

## 0.24.0 · Nov 21 · Agents write one-screen pages for readers

- **Before:** Agents put everything they found on a page, so readers got fourteen sections and ten tables and read none.
- **After:** The `explain` playbook picks the route first, writes the answer in five lines, and caps the visible page at one screen.
- **Why:** Agents treat a page as the place to put everything they found.
- **Proof:** Short page 9/10 vs 0/10 (median 284 vs 1,310 words), one diagram 4/10 vs 0/10, all decisions and key facts kept 10/10 vs 10/10, cost 1.0 to 1.5x.

## 0.23.0 · Nov 21 · Comment cleanup keeps decisions and hacks

- **Before:** Deleting a "why we chose X" comment lost the decision, and an out-of-scope hack was only listed in the reply.
- **After:** A decision comment becomes an ADR in the repo's decision folder. A hack comment opens an issue that names the fix at its source.
- **Why:** In a smoke run the reviewer turned a hack into a helper. The hack stayed and no issue opened.
- **Proof:** No eval.

**`ks check` prints the size of a cleanup**

- **Before:** `ks check --all` on an old repo gave no sense of the cleanup size.
- **After:** The run ends with "N comments on M lines".
- **Why:** The count sizes the cleanup before anyone starts it.
- **Proof:** No eval.

**`scout` says to pin tests before a new linter's autofixes**

- **Before:** A new linter's autofixes could change code with no test to catch it.
- **After:** `scout` tells the agent to pin tests first.
- **Why:** A published monorepo migration hit oxlint fixes that renamed a destructured key and broke a React Native alias.
- **Proof:** No eval.

## 0.22.0 · Nov 21 · Old comments get a verdict, and bare suppressions fail

**Agents clear old comments with a fresh reviewer**

- **Before:** `ks check` stopped new comments, but old comments in touched code stayed, and deleting one lost what it warned about.
- **After:** The `clear-comments` playbook hands each comment to a read-only agent. Each gets a verdict: delete, reshape, encode as a test, or keep with proof.
- **Why:** Deleting a comment loses whatever it was warning about, so an agent that did not write it judges each one.
- **Proof:** No eval.

**`ks check` fails suppressions that name no rule**

- **Before:** A bare `noqa`, `type: ignore` or `@ts-ignore` silenced every check on that line.
- **After:** `ks check` fails them on new lines and asks for the rule name. Scoped forms still pass.
- **Why:** A bare suppression also hides the checks that catch real bugs.
- **Proof:** No eval.

## 0.21.0 · Nov 19 · Agents check a web page on phones and in every browser

- **Before:** Agents testing a web change wrote their own Playwright scripts, each with a different device list and no layout check.
- **After:** `ks screens` opens a page on 7 screens, saves a screenshot of each, and lists sideways scroll and its causes.
- **Why:** Agents kept writing their own scripts, so one tool replaces them.
- **Proof:** No eval.

## 0.20.0 · Nov 19 · Each session starts with the matching playbook

- **Before:** A fresh session had the playbook routes in its CLAUDE.md and still did not load `kagestack:bug-fix` until asked.
- **After:** A SessionStart hook points each session at the matching playbook. A one-line edit or a one-file lookup may skip it.
- **Why:** Skill descriptions alone do not make the model reach for a playbook.
- **Proof:** No eval.

## 0.19.1 · Nov 18 · A fresh reviewer checks new commits when a turn ends

**Interactive turns end with one fresh review**

- **Before:** Nobody reviewed the commits a turn left behind unless the owner asked.
- **After:** A Stop hook asks Claude to start one fresh reviewer on unreviewed commits. `KS_REVIEW=0` turns it off.
- **Proof:** No eval.

**Eval runs ignore the author's own instruction files**

- **Before:** Eval runs loaded the author's `~/.claude` files on both sides, so "without" was not plain Claude.
- **After:** Both sides run with those files excluded.
- **Why:** A probed run knew the author's name and quoted the global file's heading.
- **Proof:** RESULTS.md says every run before 2026-11-19 loaded those files on both sides.

## 0.18.1 · Nov 18 · `ks` help and output read cleanly

- **Before:** `ks` help and output were long and uneven.
- **After:** Help lists commands in the order you use them. Every command ends on one result line, and a step left for you starts with `next:`.
- **Proof:** No eval.

## 0.18.0 · Nov 18 · Playbooks reach Codex and OpenCode

- **Before:** `uvx` installs only `src/ks`, so `ks` could not hand the playbooks to other clients.
- **After:** `ks package` writes the playbooks for Codex and OpenCode, each with a `kagestack-` prefix and its own `principles.md`.
- **Why:** Both clients find skills in `.agents/skills` on their own. `--check` fails on drift, and `ks doctor` warns on a stale copy.
- **Proof:** No eval.

## 0.17.0 · Nov 18 · `ks doctor` checks the setup

- **Before:** Nothing said whether `kagestack.toml` was complete or the CI workflow ran a real release.
- **After:** `ks doctor` reports both. A pin that is no release fails, and an older release warns.
- **Proof:** No eval.

## 0.16.0 · Nov 18 · `ks setup` and `ks ci` write and run the repo's checks

- **Before:** Each repo wired its own checks by hand.
- **After:** `ks setup` drafts `kagestack.toml` from commands it can trace to a file. `ks ci` runs them in order, then `ks check`.
- **Why:** An empty test command fails, so a repo cannot go green without naming its tests or saying "none".
- **Proof:** No eval.

## 0.15.0 · Nov 18 · Agents learn when a faster tool exists

- **Before:** Agents kept the old standard tool without checking for a newer one.
- **After:** `ks tools` names each older tool in a repo with its faster, maintained swap. The `scout` playbook covers categories the list misses.
- **Why:** The list's release dates were checked on GitHub on 2026-11-18. On a typical frontend repo it names eslint, husky and npm.
- **Proof:** No eval.

## 0.14.0 · Nov 18 · CI is pinned and worker rules reach only worker agents

- **Before:** A moved CI action tag could change what runs, and worker rules also reached custom agents such as reviewers.
- **After:** CI actions are pinned by commit. The hook matches only plain worker agents, `pyproject` and `plugin.json` share one version, and `ks --version` prints it.
- **Why:** Custom agents bring their own prompt.
- **Proof:** No eval.

## 0.13.0 · Nov 18 · The playbooks stop contradicting each other

- **Before:** Playbooks and worker rules disagreed. For example, `pr` asked every commit to pass while `bug-fix` commits a red test first.
- **After:** `pr` drops that ask, `feature` lists what it passed, and `handoff` commits your work, not everything, so secrets stay local.
- **Proof:** No eval.

## 0.12.0 · Nov 18 · Fixes cover every form of the fault

**Agents fix every form of the fault**

- **Before:** "Smallest change" stopped short. An Excel CSV fix left CRLF in 6/6 runs while plain Claude fixed both.
- **After:** The principle is the smallest change that fixes every form of the fault. Size matters after the whole fault is listed.
- **Why:** Two blind evals found the smallest change stopped short.
- **Proof:** Hidden tests 39/40 vs 37/40 in the third blind eval, so the loss is gone but correctness did not win. Cost 1.4x.

**A moved comment is not a new comment**

- **Before:** Splitting a module failed CI because every moved comment counted as new.
- **After:** A comment counts as new only if no removed line in the same diff ends with its text.
- **Why:** The failure pushed agents to delete good comments.
- **Proof:** No eval.

**The README fits one screen**

- **Before:** The README was long, with eval tables inside it.
- **After:** It says what the plugin does in one screen, and eval tables live in `evals/RESULTS.md`.
- **Proof:** No eval.

## 0.11.0 · Nov 18 · `bug-fix` keeps what callers rely on

- **Before:** The `bug-fix` playbook changed the bad-input error in 8/10 runs.
- **After:** Step 3 keeps the return type, raised errors and bad-input handling, and checks bad input before and after. Evals now go blind first.
- **Why:** A blind eval found the smaller fix changed the error from `ValueError` to `InvalidOperation`. My own evals rewarded my own steps twice.
- **Proof:** Hidden tests 24/40 vs 28/40, a proven red test 39/40 vs 8/40, cost 1.6x. The plugin left CRLF unfixed in 6/6 runs.

## 0.10.0 · Nov 18 · Evals score outcomes on a clean setup

- **Before:** The baseline loaded the author's whole `~/.claude` setup, and facts mostly copied playbook steps.
- **After:** Both sides run with no user CLAUDE.md, skills, plugins or hooks. Facts check outcomes a user would check, and traps were added.
- **Why:** A critic found kagestack won by definition when facts copied its own steps. The old baseline ran the author's wrap-up skill.
- **Proof:** No eval.

## 0.1.0 to 0.9.0, Nov 18: the first playbooks

- **Plugin foundation (0.0.1):** README with the bar, MIT license and the manifests that let Claude Code install the repo. The README says how kagestack heals: an agent fixes its failing check, and a repeated mistake becomes a check.
- **`bug-fix` playbook (0.1.0, 0.1.1):** Six steps from a red repro to a proven fix, each ending on a done-when line. The repro must be fast and deterministic. Author-built eval: both pages fixed 5/5 vs 0/5.
- **Worker rules for every subagent (0.2.0):** A SubagentStart hook injects `hooks/worker.md` into each subagent, so no brief has to remember it.
- **`feature` playbook (0.3.0):** Nine steps from restating the goal to flagging old code the work passed. Later versions file each flag as an issue after searching open ones.
- **Shared principles (0.4.0):** One file of design, verification and working principles that the playbooks read before step 1.
- **`refactor` playbook (0.5.0):** Seven steps that change structure and keep behavior, pinning current behavior in its own commit first. Author-built eval: 5/5 vs 5/5.
- **`investigate` playbook (0.6.0):** Read-only answers to how and why questions. Author-built eval with a wrong premise: 5/5 vs 5/5.
- **`perf` playbook (0.6.0):** Measure before and after, and tie every change to a number. Author-built eval: 45x faster vs 95x faster.
- **`eval` playbook and `evals/run.py` (0.6.0, 0.8.0):** Test a skill change on a trap task before shipping it. `run.py` copies a small repo per run and scores with plain code.
- **`handoff` playbook (0.7.0):** A 10-line wip note a fresh agent can start from. Author-built eval: pushed with the note 5/5 vs 2/5.
- **Each rule said once (0.7.0):** Worker rules keep only what every subagent needs. Playbook rules live once in `principles.md`.
- **`pr` playbook (0.8.0):** Fill the repo or org pull request template, else write a one-minute briefing. Author-built eval: template filled 5/5 vs 0/5.
- **`ks check` (0.8.0, 0.9.0):** The first check that runs as code. It fails new comments and docstrings, lets tool directives through, and prints a clean line when the change is clean.
- **Evals for each playbook (0.8.0, 0.9.0):** Evals for `pr`, `feature-flags`, `bug-fix`, `refactor`, `perf`, `handoff`, `investigate` and babysit. Author-built `feature-flags`: 5/5 vs 5/5.
- **Babysit tried, not shipped (0.9.0):** The babysit playbook tied a plain agent on every fact, so it did not ship. Its eval is the bar for the next try.
- **README and test setup (0.9.0):** The README says how to stay updated, how to run evals, and what enforces each rule. `pytest` collects only `tests/`, not the eval fixture repos.
