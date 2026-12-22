```mermaid
sequenceDiagram
  participant S as Session
  participant K as kagestack
  S->>K: starts
  K-->>S: playbook map, decision rules and how to report
  S->>K: gets a message from you
  K-->>S: stops it if it holds an API key
  S->>K: starts a subagent
  K-->>S: worker rules for that subagent
  S->>K: runs a shell command
  K-->>S: sends a foreground wait loop to the background
  S->>K: edits a file
  K-->>S: sends back a new comment, skipped test or long function
  S->>K: ends a turn
  K-->>S: check review and proof for new commits
  S->>K: resumes after its third compaction
  K-->>S: finish the step, then hand off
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

A command that waits in the foreground is sent back before it runs. That means a loop that sleeps between checks, `gh run watch`, `gh pr checks --watch`, or `watch`. The session freezes on that wait and can't work on anything else. So the agent runs the wait in the background and keeps working until the notification arrives. For any other condition, it waits with the Monitor tool. `KS_WAIT=0` turns the check off.

## After each edit

An edit that adds a code comment, skips a test, or grows a function past 60 lines is sent back. The agent puts the reason in a name, a test or the commit message instead. `ks check` applies the same rule to a whole branch.

## When a turn ends

The review and proof hooks check new commits. See [How work gets reviewed](review.md). The old question filter is retired. Historical Decide counts still appear in `ks weekly`. A zero there cannot tell you how often the agent asked a question.

## After the third compaction

Once a session you watch has been compacted three times, it keeps only summaries of its early decisions. The agent is asked to finish its step, write a handoff and tell you to continue in a fresh session. `KS_HANDOFF_AFTER` sets the count.
