```mermaid
flowchart TD
  N0["Session starts:<br/>the playbook map loads"]
  N1["You send a message:<br/>API keys are stopped"]:::check
  N2["A command runs:<br/>long waits go to the background"]
  N3["A file is edited:<br/>comments and skipped tests go back"]:::check
  N4["A turn ends:<br/>new commits need a review"]:::check
  N5["Work goes live: it needs proof"]:::check
  N0 --> N1 --> N2 --> N3 --> N4 --> N5
```

# What runs on its own

These hooks run inside every Claude Code session that has kagestack installed, kind of like the checks a pilot runs without thinking about them. You never type anything. Each hook either adds a short note to what the agent reads, or sends its work back with the reason.

## When a session starts

The agent gets a map of tasks to playbooks and the same decision rules as its workers. It checks the request, the target and what would happen if the choice were wrong. It can make authorized, reversible choices and verify the result. If it needs permission or a fact only you have, it keeps working on the independent parts.

For example, you can ask the agent to prepare a draft while reserving publication for yourself. The agent can check the draft without asking again. Publication still needs your approval. Keep access controls in place because these instructions guide the agent and cannot enforce permissions.

The note also says how to talk to you. A report on a change starts with what you'll see before and after, or says nothing changes for you. A money check comes as one table that adds up, each row with its source. And before the agent jumps to an unrelated task, it saves where the current one stands, so a compaction loses nothing.

## When you send a message

If your message holds an API key, a token or a webhook URL (OpenAI, Anthropic, OpenRouter, Slack, GitHub, AWS or a Stripe live key), it stops before the agent sees it. The note names the kind of key without repeating it, and tells you to put the value in your environment and send the variable name instead. Claude Code can still save the stopped message in its local transcript, so rotate the key. `KS_SECRETS=0` turns the check off.

## When a subagent starts

A plain subagent gets the worker rules: do the job in its brief, back every claim with a command and its output, and stop after the third failed try on one idea. Named agents with their own instructions are left alone.

## Before each shell command

A command that waits in the foreground is sent back before it runs. That means a loop that sleeps between checks for 30 seconds or more, or with no known end, `gh run watch`, `gh pr checks --watch`, `watch`, or a `sleep` of 30 seconds or more. The session freezes on that wait and can't work on anything else. So the agent runs the wait in the background and keeps working until the notification arrives. For any other condition, it waits with the Monitor tool. A subagent may still use a long `sleep`, because ending its turn would hand back unfinished work. `KS_WAIT=0` turns the check off.

You can add rules of your own. Put them in `~/.config/kagestack/commands.json`:

```json
[
  {
    "command": "(npx )?next dev\\b.*--webpack\\b",
    "instead": "Run `npx next dev` without --webpack."
  }
]
```

`command` is a regular expression, matched from the first word of each command in the line. Quoted text and heredocs don't count, so a commit message can mention a listed command. `instead` is the note the agent gets, so name what to run. These rules save an agent from a known mistake. They are not a security limit, because a command inside `bash -c "..."` is not read. Without the file, nothing is checked.

A rule can also carry `with`, a second regular expression that must appear somewhere in the whole line, quoted text and heredocs included. Use it when the mistake sits inside the quotes of a longer command:

```json
{
  "command": "ssh\\b",
  "with": "[<>][ \\t]*/dev/tcp/",
  "instead": "Check the port with python3 on the server. Bash opening a socket looks like a break-in to security scanners."
}
```

This one stops `ssh web 'bash -c "</dev/tcp/mail.example.com/465"'` and lets `ssh web 'uptime'` through.

## After each edit

An edit that adds a code comment, skips a test, or grows a function past 60 lines is sent back. The agent puts the reason in a name, a test or the commit message instead. `ks check` applies the same rule to a whole branch.

An edit to a note in Claude Code's memory folder gets the memory check instead. The note is sent back if a search would miss it: no description, one under 20 or over 300 characters, or an unknown type. The folder's `MEMORY.md` is checked at the same time. See [`ks memory`](ks-command.md#helpers). Notes written from the shell skip this check until the next edit of that note.

## When a turn ends

The review hook checks new commits. See [How work gets reviewed](review.md).

The decide hook reads a reply that ends in a question. If you keep a `~/.config/kagestack/decide.md`, a small Sonnet judge compares the question with it and with your last eight messages, so a limit you set there holds. If one of those is over 6,000 characters, you see the question. A question your file already answers goes back to the agent once, with the rule that answers it. If the agent asks again, you see it. You also see it when the judge is unsure, fails or takes over 45 seconds. With no file, nothing runs. `KS_DECIDE=0` turns it off. `ks weekly` counts the questions sent back.

## When work goes live

The proof hook reads each `gh pr merge` into the default branch, `main`, `master` or `production`, and each push to the last three. If the commit has no passing `ks proof`, the command is sent back before it runs. Proof made in any worktree of the repo counts. Merges into staging or a feature branch, and changes to only `.md` or `.rst` files, need no proof. If you cannot prove a change, put `KS_NOT_VERIFIED="<why>"` before the command. `KS_PROOF=0` turns it off.

## After the third compaction

Claude compresses earlier turns into a summary when a chat gets long. Recovery means picking up unfinished work in the same chat. On the third compaction in an attended session, the hook asks Claude to find the latest goal, decisions and unfinished step in the summary. Claude should check the evidence before acting. If the summary says a test passed and the code has changed, that result may be stale.

The reminder grants no permission and saves no copy of the chat. It cannot restore details missing from the summary. The handoff playbook remains available when you want to switch sessions.

`KS_HANDOFF_AFTER` sets which compaction triggers the reminder. The default is 3. Set it to 0 to disable the reminder. Unattended sessions get none. In `ks weekly`, “Compaction reminders” includes both older handoff prompts and current recovery prompts. The count tells you how often the hook spoke, not whether the agent recovered.
