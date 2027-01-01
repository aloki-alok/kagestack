```mermaid
flowchart TD
  N0["ks setup finds your<br/>lint and test commands"]
  N1["ks git-hook checks<br/>every commit"]:::check
  N2["ks ci adds lint and tests<br/>on the pull request"]:::check
  N0 --> N1 --> N2
```

# The ks command

`ks` is the command-line half of kagestack. Hooks only live inside Claude Code, so `ks` carries the same checks into CI and to any other agent, Codex included.

Install it with `uv tool install git+https://github.com/aloki-alok/kagestack`.

## Checks

- `ks check` fails a branch that adds a comment in code (Python, JS, TS or Go), YAML, CSS or shell, a lint suppression that names no rule, a skipped test, a function grown past 60 lines, a swallowed error, a TypeScript `any`, a block nested 4 deep, or an all-caps booster (`MUST`, `NEVER`, `CRITICAL`) in an instruction file. A swallowed error is an empty handler, or an `except Exception` that returns a fallback without raising, logging or using the error. `ks check --all` counts what is already there.
- `ks check` also runs the linters listed under `[warnings]` in `kagestack.toml` and fails a branch that adds a warning on a line it changed. Old warnings on untouched lines pass.
- `ks check` passes in a repo that holds only copies, such as a backup, once `only_copies = true` is under `[check]` in `kagestack.toml` on the default branch. A branch that adds the setting is still checked.
- `ks git-hook` runs `ks check` on each commit you make, in every repo on the machine that has no git hooks setup of its own. It skips merges, cherry-picks and reverts, and lets a commit through with a note when `ks` is not installed.

## Setting up a repo

- `ks setup` finds the repo's install, lint and test commands and writes them to `kagestack.toml`, with a CI job pinned to this release. It shows both files and asks first. It never guesses a test command.
- `ks ci` runs those commands in order, then `ks check`. That is the CI job.
- `ks doctor` says whether the setup is complete and whether CI runs a current release.

## Helpers

- `ks stuck` lists your open pull requests that can't move and your open sprints, with the reason and who moves each one next: an agent or a person. `--org <name>` covers a whole org.
- `ks memory <folder>` checks that agents can find and trust the notes in a memory folder. Each note needs a description of 20 to 300 characters and a known type. `MEMORY.md` must fit in the 24 KB and 200 lines that load at the start of a session, and its links must open. A `Limit: 12 KB` line in it sets a lower limit. If it has a `## Live now` section, that holds at most 10 rows, each with a date to check it again: `(until 2027-01-07)`. A passed date is reported.
- `ks tools` names faster, maintained replacements for old dev tools, such as ruff for flake8.
- `ks screens <url or file>` screenshots a page on phones, a tablet and desktops in Chromium, WebKit and Firefox, and lists sideways scroll, page errors and console errors.
- `ks iphone <url or file> '<step>'` uses a page as an iPhone would, with no window: it taps, types and checks for text, then prints only what broke. `ks iphone --help` lists the steps.
- `ks package` copies the playbooks to `.agents/skills`, for Codex and OpenCode.
