```mermaid
sequenceDiagram
  participant S as Session
  participant K as kagestack
  S->>K: starts
  K-->>S: playbook map, "decide, don't ask", and how to report
  S->>K: gets a message from you
  K-->>S: stops it if it holds an API key
  S->>K: starts a subagent
  K-->>S: worker rules for that subagent
  S->>K: runs a shell command
  K-->>S: sends a foreground wait loop to the background
  S->>K: edits a file
  K-->>S: sends back a new comment, skipped test or long function
  S->>K: ends a turn
  K-->>S: review new commits, and decide instead of asking
  S->>K: resumes after its third compaction
  K-->>S: finish the step, then hand off
```

# What runs on its own

These hooks run inside every Claude Code session that has kagestack installed, kind of like the checks a pilot runs without thinking about them. You never type anything. Each hook either adds a short note to what the agent reads, or sends its work back with the reason.

## When a session starts

The agent reads the map from kinds of task to playbooks, so it picks up the right one without being asked. The same note tells it to decide instead of asking you, because a pile of "should I go ahead?" questions is pretty much the opposite of help. It asks only before a deploy, a production write, money, a migration, a delete it can't undo, or a message to people. Before a production write it names the exact account or environment, so you can check it is the one you meant.

The note also says how to talk to you. A report on a change starts with what you'll see before and after, or says nothing changes for you. A money check comes as one table that adds up, each row with its source. And before the agent jumps to an unrelated task, it saves where the current one stands, so a compaction loses nothing.

## When you send a message

If your message holds an API key, a token or a webhook URL (OpenAI, Anthropic, OpenRouter, Slack, GitHub, AWS or a Stripe live key), it stops before the agent sees it. The note names the kind of key without repeating it, and tells you to put the value in your environment and send the variable name instead. Claude Code can still save the stopped message in its local transcript, so rotate the key. `KS_SECRETS=0` turns the check off.

## When a subagent starts

A plain subagent gets the worker rules: do the job in its brief, back every claim with a command and its output, and stop after the third failed try on one idea. Named agents with their own instructions are left alone.

## Before each shell command

A command that waits in the foreground is sent back before it runs. That means a loop that sleeps between checks, `gh run watch`, `gh pr checks --watch`, or `watch`. The session freezes on that wait and can't work on anything else. So the agent runs the wait in the background and keeps working until the notification arrives. For any other condition, it waits with the Monitor tool. `KS_WAIT=0` turns the check off.

## After each edit

An edit that adds a code comment, skips a test, or grows a function past 60 lines is sent back. The agent puts the reason in a name, a test or the commit message instead. `ks check` applies the same rule to a whole branch.

## When a turn ends

If the turn made commits that nobody reviewed, the agent starts a fresh reviewer before it may finish. See [How work gets reviewed](review.md). If the reply ends by asking you something it could decide, it is sent back to decide and list its calls. A question before production, money or a migration goes straight to you.

## After the third compaction

Once a session you watch has been compacted three times, it keeps only summaries of its early decisions. The agent is asked to finish its step, write a handoff and tell you to continue in a fresh session. `KS_HANDOFF_AFTER` sets the count.
