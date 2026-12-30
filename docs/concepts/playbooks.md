```mermaid
flowchart TD
  N0["You ask for something"]:::you
  N1["The session map names<br/>the kind of task"]
  N2["The agent loads that playbook"]
  N3["Each step ends in proof"]:::check
  N0 --> N1 --> N2 --> N3
```

# Playbooks

A playbook is a short list of steps for one kind of job. Each step ends in something the agent has to show before it moves on, so "done" means proven, not just claimed. You don't pick one: the session map reads what you asked, and the agent loads the right playbook by itself.

The seven playbooks that change code or test a change also read the shared principles first: delete before adding, use what exists, prove it on the real thing, and fix the cause where it first went wrong. The list below comes straight from each playbook's own file, so it always matches what agents read.

{{playbooks}}
