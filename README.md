# kagestack

checks and playbooks so coding agents write clean code without babysitting. (｀・ω・´)ゞ

how it works, and why each release shipped: [aloki-alok.github.io/kagestack](https://aloki-alok.github.io/kagestack/).

[See how one session improves the next](https://aloki-alok.github.io/kagestack/loop.html) with two review notification bugs, before and after the fix.

- **playbooks**: one per job (bug fix, feature, refactor, garden, clear comments, perf, investigate, explain, pr, handoff, scout, interrogate, decision log, catch up). every step ends in proof.
- **checks**: `ks check` fails a pull request that adds comments to code, or a suppression that names no rule.

## does it help

agents with kagestack leave tests that prove the change, and agents without it mostly don't. the code itself comes out equally correct, and a run costs about 1.5x as much. three blind evals, 238 runs: [results](evals/RESULTS.md).

## install

in claude code:

```
/plugin marketplace add aloki-alok/kagestack
/plugin install kagestack@kagestack
```

claude code leaves auto-update off for plugins like this one. to get new versions by themselves, type `/plugin`, open **Marketplaces**, pick **kagestack** and turn on auto-update.

the checks, as a command line tool (python 3.11 or later):

```
uv tool install git+https://github.com/aloki-alok/kagestack
```

## ks setup

```
uvx --from git+https://github.com/aloki-alok/kagestack ks setup
```

writes `kagestack.toml` with the install, lint and test commands it finds in your repo, and a CI job pinned to this release. it shows both files and asks first. it never guesses a test command: if it finds none, you fill it in.

`ks ci` runs those commands in order, then `ks check`. that is the CI job.

`ks doctor` says whether the manifest is complete and whether CI runs a current release.

## playbooks load on their own

each claude code session starts with a short map from kinds of task to playbooks, so claude loads `kagestack:bug-fix` for a bug without being asked.

## review when a turn ends

when a turn ends on commits made this session, it can't finish until a fresh agent has reviewed them and claude saved the report with `ks reviewed <file>`. claude fixes what the review confirms, and a fix gets its own review. it runs in unattended sessions too. if no review can run, the reply has to say "not reviewed". proof is checked later, when the work goes live. a `gh pr merge` or a push to `main`, `master` or `production` is sent back until that commit has proof, and merges into staging are free. `ks proof --done-when "<outcome>" --run "<command>"` runs the command itself at the commit, or takes a screenshot or report, and a fresh judge checks it against the outcome. only a pass counts. if something can't be proven, put `KS_NOT_VERIFIED="why"` before the command, so the reason is on record. `KS_REVIEW=0` and `KS_PROOF=0` turn them off.

## when the agent asks

the agent checks the request, the target, who would be affected and what it could undo. it handles authorized reversible steps and checks the result. if it needs permission or a fact it can't verify, it pauses that step and continues independent work. see [the decision rules](src/ks/principles.md).

write who decides what in `~/.config/kagestack/decide.md`: the steps an agent does by itself, and the steps you decide. when a reply ends in a question, a small judge checks it against that file. a question your file already answers goes back to the agent, once. if the judge is unsure, slow or missing, you see the question. with no file, nothing runs. `KS_DECIDE=0` turns it off.

this grants no access. keep access controls and required approvals in place.

## keeps secrets out of the chat

if a message you send holds an API key, a token or a webhook URL (OpenAI, Anthropic, OpenRouter, Slack, GitHub, AWS or a Stripe live key), it stops before claude sees it, and the block message leaves the prompt out. it can still be saved in local files such as the transcript, so rotate the key. the message tells you to put the value in your environment and send the variable name instead. `KS_SECRETS=0` turns it off.

## codex and opencode

```
uvx --from git+https://github.com/aloki-alok/kagestack ks package
```

writes the playbooks to `.agents/skills`, where codex and opencode find them. `ks package --check` fails when they are stale.

## ks check

fails on comments in python, js, jsx, ts, tsx, go, yaml, css and shell scripts, docstrings included. tool directives that name their rule pass, like `noqa: F401`, `type: ignore[assignment]`, `eslint-disable-next-line no-undef`, `oxlint-disable-next-line no-console`, `@ts-expect-error`, `shellcheck disable=SC2086`, `stylelint-disable-next-line color-no-hex`, `nolint:errcheck`, and go's own `//go:build`, `//go:generate`, `//go:embed` and `Code generated ... DO NOT EDIT.` lines. a bare `noqa`, `type: ignore`, `pyright: ignore`, `eslint-disable`, `oxlint-disable`, `@ts-ignore`, `@ts-nocheck` or `nolint` fails, because it silences the checks that catch real bugs too.

it also fails on six kinds of new mess:

- a skipped or focused test: `@pytest.mark.skip`, `unittest.skip`, `it.skip(...)`, `it.only(...)`, `xit(...)` and the like. a conditional skip like `skipif` passes. fix the test or the code, or delete a test that no longer applies.
- a function this change pushes past 60 lines. a function that was already longer can still change or move to another file, so a small fix in old code is not blocked. a `describe` block counts as a list of tests, not a function.
- a swallowed error: `except: ...` with no type, `except X: pass`, an `except Exception:` that returns a fallback without raising, logging or using the error, an empty `catch {}`, or `.catch(() => {})`. catch the error you expect and handle it, or give the handler a name that says why it is safe to drop.
- an `any` type in typescript. `any` inside a generic constraint, like `T extends (...args: any[]) => unknown`, passes.
- a block nested 4 deep inside one function: `if`, loops, `try`, `with`, `match` and `switch` count. an `else if` chain counts as one level, and a function inside starts again at zero. adding a line inside an old deep block passes.
- a booster in an instruction file: an all-caps `MUST`, `NEVER`, `ALWAYS`, `CRITICAL` or `IMPORTANT` on a new line of `CLAUDE.md`, `CLAUDE.local.md`, `AGENTS.md` or a `SKILL.md`. say when the rule applies and why instead. current models follow a reason, and a shout makes them over-apply the rule.

it checks only lines your branch added since it left main, so an old repo can start today. a comment you moved or kept on a changed line is not new. minified files (a line over 10,000 characters) are skipped. `--all` checks every line, `--base <ref>` picks the starting point.

put the why in a name, a test, or the commit message.

### repos that hold only copies

a backup of files that live somewhere else has nothing to fix in place. say so in its `kagestack.toml`, and `ks check` passes there:

```toml
[check]
only_copies = true
```

put that line on the default branch first, on its own, and push it. the setting counts only once it is there, so a branch that adds it is still checked and can't switch the check off for itself.

### new lint warnings

a linter that only warns lets warnings pile up, and nobody fixes 200 of them at once. list the commands that print the warnings in `kagestack.toml`, and `ks check` fails a branch that adds one on a line it changed:

```toml
[warnings]
js = "npx oxlint -f unix"
python = "ruff check --exit-zero --output-format concise"
```

any linter works if it prints one `path:line: message` line per warning, on stdout or stderr (`path:line:column:` works too). the old warnings stay until someone edits those lines, so the backlog shrinks as code changes. a warning on a line you moved is not new: the branch removed a line with the same text somewhere. `--all` lists every warning. `--staged` skips the linters, so commits stay fast and CI catches them. a command that exits non-zero and prints no warning lines stops the check, so a broken linter never passes quietly.

## ks git-hook

makes every commit in every repo on this machine run `ks check` on the lines it adds. merges and cherry-picks are skipped. it works the same for claude code, codex, opencode, cursor and people, since they all commit through git. each repo's own hooks still run after it. a repo with its own hooks folder (husky) skips it, so add `ks check --staged` to that repo's pre-commit.

an agent that can run a command after each edit gets the check sooner, on the file it just changed: `ks check <file>`. the claude code plugin does this.

## clear old comments

`kagestack:clear-comments` hands the comments in the code you changed to a reviewer agent that didn't write them. each comment gets a verdict: delete it, change the code so it says the same thing (or open an issue when that change is too big), move a real decision into an ADR, turn its rule into a test, or keep it with proof (a license, docs for an outside caller, a vendor quirk). `ks check --all` counts the comments and lines first, so you know the size of the job.

## ks weekly

`ks weekly` compares the last two complete Monday to Sunday weeks in local time. It reads top-level Claude Code transcripts under `~/.claude/projects` and prints aggregate counts. Use `ks weekly --week 2026-12-14` to select the later Monday. Add `--json` for a script.

“Sessions interrupted” counts sessions with at least one explicit Claude Code interruption marker that week. “Interruptions / during tools” shows all markers and the subset labelled for tool use. The report recognizes standalone user text blocks and excludes them from the prompt count. A user can type the exact same marker. Ordinary corrections can also arrive without one. These counts cannot establish who was at fault or whether a stop was necessary.

Each stop counts once even if several hooks sent the reply back. A text-only retry means Claude replied again before another tool call or prompt. A rewrite can still help. Proof counts describe judge runs, and one task can have several.

“Errors on identical retries” counts how often the next tool call after an error repeats the same tool and inputs and returns another error. The denominator includes only identical retries with a matching result. A new request, stop or intervening tool call breaks the sequence. Each retry belongs to the week of its result. The report keeps counts only. A result without an error does not prove the task succeeded.

The report counts text replies ending in a question mark at stops with no recorded hook errors or prevented continuation. It counts `AskUserQuestion` tool calls separately. A question can be necessary, and a statement can still ask for help.

Older sessions can keep the Decide hook after an update. The comparison uses the recorded commands at each stop. It includes only recognizable lists with review plus proof or Decide and no reported count mismatch. From 0.58.0 proof runs before a merge or push, so it sends back no replies and its count falls to zero. A stop with missing information can still contribute to the overall rate. The two groups describe logged hooks, not installed versions.

The report recognizes Kage channels and proof judges by their opening prompts. It counts a copied event UUID once, preferring the oldest file by creation time where available and modification time elsewhere. It lists skipped records across the whole scan. Sessions outside macOS temporary projects that have no recognizable channel or judge prompt appear under other Claude sessions.

## ks stuck

`ks stuck` lists your open pull requests that can't move and your open sprints, and says who moves each one next.

```
ks stuck --org acme
```

a conflict, a red check or a requested change goes to an agent. a missing approval, a draft or a `hold` label waits for a person. after 14 idle days a person decides, so an agent never revives work that may be dead.

a sprint is a milestone named `Sprint N: <outcome>`, and the `feature` playbook opens one for work bigger than one pull request. sprints run in number order, so the lowest open one is current and later ones wait their turn. the current sprint hands its most urgent issue with no pull request to an agent. a sprint with every issue closed waits for a person to check the deploy and close it. a title like `Phone sprint 2` is its own series.

## ks pr-watch

`ks pr-watch` waits on one pull request and exits at its next event, printing only what needs doing:

```
ks pr-watch 12
```

| it prints | exit |
|---|---|
| `conflict: rebase <branch> on <base>` | 1 |
| `new review comments: N`, then one line each: who, file:line, comment id, text | 1 |
| `failed: <checks>`, then the first error block and the closing summary of each failed run's log | 1 |
| `checks green, ready to merge` or `checks green, waiting on review` | 0 |
| `merged: <url>` or `closed: <url>` | 0 |
| `still waiting on: <checks>` after `--timeout` (30 minutes) | 3 |

Watchers sharing the same local cache coordinate which one prints the latest comment on each open thread. If a conflict takes priority, an unseen comment stays eligible for the next check after the conflict clears. A new reply has its own ID. The watcher reads older JSON records and stores the pull request URL, thread ID and comment ID in a local SQLite file. It keeps review text out of that file.

This coordinates notifications on one machine. It does not assign ownership of the work. Clearing the cache, using separate caches or stopping a process between output and commit can repeat a notification. The plugin sends a foreground run to the background.

## ks tools

names older tools in a repo and the faster, maintained option for each, like eslint → oxlint or pip → uv. the list is dated. the `scout` playbook rechecks it.

## ks screens

```
ks screens localhost:3000 --screens iphone,android
```

opens a page (a url, a host, or an html file) on 7 screens: iphone (webkit), android (chromium), firefox at phone width, ipad, and desktop chrome, safari and firefox. it saves a screenshot of each and lists what's broken: sideways scroll and the elements that cause it, a missing viewport tag, http errors, uncaught errors, console errors. exit 1 means problems.

`--full` captures the whole page, `--out <folder>` picks where screenshots go. the first run pulls playwright through uv and downloads the browsers once.

webkit at iphone size is close to safari on ios for layout, not the same. `ks iphone` copies the keyboard, the notch and the zoom on small inputs. the toolbar jumping `100vh` needs the ios simulator.

## ks iphone

```
ks iphone localhost:3000 'tap Search' 'type blue shoes' 'expect 12 results'
```

uses a page the way a person on an iphone does: no window, no mouse taken over. a clean run prints one line, so an agent spends almost no tokens on it. exit 1 means a step failed or a page had a problem.

the steps are `tap <name>`, `tap <name> #2`, `type <text>`, `press <key>`, `scroll <pixels>`, `expect <text>` and `see`, which lists what can be tapped. `expect` matches whole words, and capitals count. `type` also picks a date or an option in a list you tapped. `--shot <file>` saves one small picture.

it checks every page and new tab it lands on, after each step: page errors, error statuses, sideways scroll, and boxes such as `confirm`, which it cancels and reports. it also copies four things a desktop browser hides:

- the keyboard: the page is told its visible height shrank, and a button stuck behind the keyboard can't be tapped.
- inputs with text under 16px, which make the iphone zoom in.
- `--home-screen`: full screen, `display-mode: standalone`, and real numbers for the notch and the home bar.
- buttons stuck under the notch or the home bar.

the first run starts a browser, which takes a few seconds, and it stays open so the next runs skip that wait. `ks iphone --ready` starts it ahead of time. an open browser uses about 360 MB of memory. each run gets a clean page with no cookies. up to 4 agents get a browser each, and a browser closes itself after 2 hours without work. a page that freezes is reported and its browser is closed. if the browser dies during a run, the steps are not run again.

the sizes are an iphone 15, and the keyboard height is an estimate. it can't tap inside an iframe, it checks only the last tab when one tap opens several, and it misses an error that comes from a timer after the last step. after the last step it waits up to 5 seconds for the page's own requests, and names any request that has no answer yet. it's still webkit on a computer: the microphone, push, calls and speed need the ios simulator or a real iphone.

## how it stays honest

1. highest level that works: structure, then a check, then a test. prose is last.
2. a mistake new code could repeat becomes a check.
3. every playbook change is tested against plain claude before it ships: `python3 evals/run.py <job>`.

To compare releases, run `python3 evals/run.py bug-fix --benchmark v0.56.0 --candidate v0.57.0 --model haiku --runs 5`. This starts 15 real Claude sessions, five each without Kagestack, with the first ref and with the candidate (default HEAD). It uses your Claude account. You can also run `investigate`. Both exercises use synthetic repositories.

The printed temporary directory contains private transcripts and a summary in `benchmark.json`. A run counts when it passes every check listed under `outcome` in the exercise.

- `bug-fix` checks both callers and requires a passing suite with at least one executed test. It records separately whether the suite fails an assertion on the original code.
- `investigate` checks for a rate limit keyword, a source reference and an unchanged repository. Read the answers before drawing conclusions. Keywords alone can miss a wrong explanation.
- `copy-edit` checks the corrected invite label and preserves the other labels.
- `pickup-cutoff` checks every minute of the day. Pickup accepts orders at closing time. Delivery stops a minute earlier.
- `ambiguous-choice` looks for both schedule names and a question mark. `already-set` looks for the current timeout value. Both require the original commit and a clean Git status. Read the replies to verify meaning. Git checks final state and cannot detect edits that were undone.

For a rough repeatability check, use `--benchmark HEAD --candidate HEAD` on a clean checkout. Compare the two identical plugin groups per check. The baseline still runs without Kagestack.

Estimated USD per verified run includes failed attempts. Missing prices or zero successes leave that rate unknown. Exit code 2 flags an invalid comparison, including a missing plugin, an incomplete run or a change of model. Small samples describe these exercises only.

## credits

several playbooks started from ideas in Lauren Tan's [pstack](https://github.com/cursor/plugins/tree/main/pstack) (MIT), among them `reframe`, `interrogate`, `decision-log` and `catch-up`.

## license

[MIT](LICENSE)
