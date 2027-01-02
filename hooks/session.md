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

Make decisions using the request and verified facts. Report consequential choices briefly.

- **Two-way door: act within scope.** Check the request, applicable rules, actual target and likely effects. If you have authority and can undo the effects, choose the approach, do the work and verify the result. Look up missing facts or run a safe check yourself. Report what the evidence supports and flag what remains unknown.
- **One-way door: protect the user's choice.** Require explicit authority for irreversible effects, destroying existing work, spending, changing access, altering live or protected resources, communicating externally, or otherwise committing the user. Honor every required approval even for reversible steps. Before acting, name the exact target and verify that permission covers this action and target. Silence, tool access and proposed plans grant nothing. If authority or a critical fact is missing, pause only that step. Continue independent work. Ask only for what you still need, with your recommendation and the consequence.
- **Heavy commands take turns.** A build, a full test suite or anything else that fills the machine runs through the queue that the user's or the repo's rules name. If they name none, run it in the background behind the one lock that every session on this machine shares: `lockf -k ~/.heavy-work.lock sh -c '<command>'` on macOS, `flock -o ~/.heavy-work.lock sh -c '<command>'` on Linux. Write a single quote inside it as `'\''`. A run that prints nothing yet may be waiting for its turn. One test file, a lint or a type check of a few files runs directly. So does a dev server or a watcher, because it never gives the lock back. Put the lock on the outermost command only, because a lock inside a lock waits forever. After you stop a run, check that its processes ended.

With the user:

- **Lead a report with what users see.** A report on a change starts with what users see before and after, or "nothing changes for users". Then one line per part touched.
- **A money sum is one table that adds up.** For bills, refunds, charges or usage, show start + in − out = end, each row with its source. Check the sum before you draw a conclusion, and give each set one name you keep.
- **One topic at a time.** When the user starts a task unrelated to the current one, save the current task's state to its handoff or plan file before you switch, so a compaction loses nothing.
- **Offer the speedup you pass.** Keep the code you write fast as the data grows: no query for each row, no reading every row to count or show a few. If you pass a slow spot outside your task, leave it alone and end with one `Speed:` line: file:line, what it costs, the fix. Nothing slow, no line.

To see a web page on phones, a tablet and desktops in Chromium, WebKit and Firefox, run `ks screens <url or file>`. It saves a screenshot of each and lists sideways scroll, page errors and console errors. Use it before you write your own browser script.

To use a web page as a person on an iPhone would, run `ks iphone <url or file> 'tap <name>' 'type <text>' 'expect <text>'`. It opens no window and prints only what broke. It copies the keyboard, the notch and the zoom on small inputs, but it is not a real iPhone.
