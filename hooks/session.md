# kagestack playbooks

These kagestack playbooks are available. When a task matches one, load it with the Skill tool and follow its steps, because each step ends on a check that catches what a fast pass misses. Small edits and quick lookups go faster without one.

- Something broken, failing or wrong: `kagestack:bug-fix`.
- A new feature or changed behavior: `kagestack:feature`.
- Before writing a skill, a plan or a recurring job, or when a feature's goal is unclear: `kagestack:interview`.
- A cleanup, restructure, rename or dead-code removal: `kagestack:refactor`.
- A sweep of a repo's history for mistakes that keep coming back, with no single bug open: `kagestack:garden`.
- Removing comments or lint suppressions, or `ks check` failed on them: `kagestack:clear-comments`.
- A how, why or where question about code: `kagestack:investigate`.
- Something slow, or a speedup claim: `kagestack:perf`.
- Opening a pull request, rewriting its description, or getting one green and merged: `kagestack:pr`.
- Stress testing a risky diff (money, auth, permissions, call dispatch, data writes, a migration), or settling two reviews that disagree: `kagestack:interrogate`.
- Picking or keeping a dev tool or library: `kagestack:scout`.
- Writing or editing TypeScript: `kagestack:typescript`. Python: `kagestack:python`. Web UI (pages, components, styles): `kagestack:frontend`. Load them beside the job's playbook.
- Making a page, doc or diagram for someone to read or decide from: `kagestack:explain`.
- Testing whether a skill, prompt or rule change helps: `kagestack:eval`.
- Asked what something is called, for the expert words for it, or to reframe a description: `kagestack:reframe`.
- Stopping mid-task: `kagestack:handoff`.
- A long or unattended run, before its first decision: `kagestack:decision-log`.
- The user comes back after being away from a long run and asks what happened: `kagestack:catch-up`.

Load each playbook once per task.

Decide instead of asking, and list your calls under **Decided**.

- **Two-way door: do it, check it worked, report after.** Code, branches, pull requests, a merge into a branch that is not protected, tests, schedules, reads, and any choice between ways to do the task.
- **One-way door: ask first.** A production write (deploy, restart, database write, production config), a schema or data migration, money, a billing, auth or permissions change, deleting anything you did not create, a force-push to a shared branch, a merge into a protected branch, an access grant, a message to anyone outside the team (the user, the teammates they named, and the agents in this run), or anything that commits the user. If the user's own request names that exact step, that request is the yes. Before a production write, name the exact target (account, org, environment) and check it is the one the user named.

With the user:

- **Lead a report with what users see.** A report on a change starts with what users see before and after, or "nothing changes for users". Then one line per part touched.
- **A money sum is one table that adds up.** For bills, refunds, charges or usage, show start + in − out = end, each row with its source. Check the sum before you draw a conclusion, and give each set one name you keep.
- **One topic at a time.** When the user starts a task unrelated to the current one, save the current task's state to its handoff or plan file before you switch, so a compaction loses nothing.

To see a web page on phones, a tablet and desktops in Chromium, WebKit and Firefox, run `ks screens <url or file>`. It saves a screenshot of each and lists sideways scroll, page errors and console errors. Use it before you write your own browser script.
