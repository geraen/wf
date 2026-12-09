# How WF works

**English** · [Русский](WORKFLOW.ru.md) · [README](../README.md)

WF gives a coding agent a repeatable way to deliver an agreed task. The tracker
holds tracked tasks and their requirements. The agent selects a workspace,
records what it checked, and integrates the result into the project's
configured target branch. This guide follows a newly registered WF v2 task.

## 1. Start a task and choose a route

```mermaid
---
config:
  flowchart:
    rankSpacing: 22
    nodeSpacing: 20
---
flowchart TD
    Entry["Start or resume an agreed task"] --> Git{"Valid Git worktree with a HEAD commit?"}
    Git -->|No| StopGit["Stop before reading task state"]
    Git -->|Yes| Tracker{"Where does the task come from?"}
    Tracker -->|GitHub| Issue["Read the live Issue"]
    Tracker -->|Local| Backlog["Read the Open backlog item"]
    Tracker -->|Standalone| Gate
    Issue --> Gate{"Task, dependencies, and any handoff valid?"}
    Backlog --> Gate
    Gate -->|No or tracker unavailable| Blocked["Report the blocker"]
    Gate -->|Yes| Progress{"New task or existing run?"}
    Progress -->|Existing| Resume["Resume the recorded phase"]
    Progress -->|New| Mode{"Which mode fits the task?"}
    Mode -->|Light| Current["Reserve the target checkout when eligible"]
    Current --> UI{"UI change pending approval?"}
    Mode -->|Light with isolation required| LightIsolated["Bind an isolated worktree"]
    LightIsolated --> UI
    Mode -->|Full| Workspace["Bind an isolated worktree"]
    Workspace --> Choice{"Known unresolved material trade-off?"}
    Choice -->|Yes| Discuss["Discuss and wait for a decision"]
    Choice -->|No| Discover["Clarify scope and acceptance criteria"]
    Discuss --> Discover
    Discover --> Question{"What still needs resolution?"}
    Question -->|Material trade-off| Discuss
    Question -->|Uncertain feasibility or experience| Prototype["Prototype and wait for a verdict"]
    Question -->|Initiative spans several features| Wayfinder["Map the initiative and validate the handoff"]
    Prototype --> Discover
    Wayfinder --> Discover
    Question -->|Scope and decisions settled| Plan["Plan independently verifiable slices"]
    Plan --> UI
    UI -->|Yes| Mockup["Show the mockup and wait for explicit approval"]
    Mockup -->|Approval recorded in TASKS.md| Implement["Implement"]
    UI -->|No| Implement
```

WF checks Git before reading task state. It then resolves the tracker and checks
that the selected item can start or resume, its dependencies are complete, and
any linked Wayfinder handoff is valid. An unavailable GitHub tracker blocks a
GitHub-backed task. A new `light` task uses the primary checkout if the
configured target is already checked out and project policy allows it. WF
reports checkout conflicts before editing or starting the tracker item.
An existing run keeps its recorded workspace, phase and next step.
At a handoff before `implement`, `$wf backlog pause #N` pauses an existing
tracked run. `$wf #N` or `$wf run #N` resumes it after checking dependencies,
scope and any handoff. Other phase commands leave the pause in place.

Use `light` for one low-risk change with clear acceptance criteria. Use `full`
when scope is unclear or the change spans layers, a public API, a data
migration, a security boundary, or an architectural decision. In `full`,
discovery uses research to resolve factual questions. A material choice can
require discussion before or during discovery. A prototype pauses for a human
verdict. When discovery finds an initiative wider than the feature, the linked
Wayfinder maps it and hands back the agreed scope before discovery resumes.

`$wf run #25` starts or resumes an item and drives the authorized phases through
local closeout. An approved implementation can run autonomously even when the
user omitted `$wf run`. A direct phase command such as `$wf check` completes
that phase and reports the next action. A request to work step by step or to
stop at a particular phase keeps that boundary.

[Phase lifecycle](../_shared/phase-lifecycle.md#execution-intent-and-continuation) ·
[Mode and discovery rules](../_shared/workflow-contract.md#discovery-routing) ·
[UI approval](../_shared/consent-policy.md#ui-approval) ·
[Tracker selection and dependencies](../_shared/tracker-adapter-contract.md)

## 2. Where a task lives

```mermaid
---
config:
  flowchart:
    rankSpacing: 26
    nodeSpacing: 22
---
flowchart TD
    Issue["GitHub Issue: requirements and status"] -->|GitHub mode: generates a local view| Backlog
    subgraph Hub["Primary checkout (hub)"]
        Backlog["docs/BACKLOG.md"]
        Archive[".wf/archive/: completed reports"]
        Target["Configured local target branch"]
    end
    Backlog -->|Local mode: source of task state| Binding
    Issue -->|GitHub mode: source of task state| Binding
    Binding["Registry in the common Git directory"] --> Worktree
    Binding -->|Eligible light task| Target
    subgraph Task["Isolated task worktree"]
        Worktree["Private local branch and working files"]
        Reports[".wf/artifacts/: active task state and evidence"]
        Worktree --- Reports
    end
    Worktree -->|Checked change| Target
    Reports -->|After local integration| Archive
```

The **hub** is the primary checkout WF uses to coordinate tasks. In local mode,
its `docs/BACKLOG.md` is the editable source of task status. In GitHub mode, the
repository's Issues hold the requirements, dependencies, and status. The same
Markdown file is a generated overview of open Issues. `$wf backlog refresh` updates
that overview after Issue edits on GitHub. A task worktree may contain a
snapshot of the file. WF routes task operations using the hub's tracker binding.

The common Git directory holds the registry and locks that bind a task to its
workspace. The primary checkout handles one current task at a time. Isolated
tasks have their own linked worktree and private branch. The selected checkout's
`.wf/artifacts/<directory-key>/` contains `STATUS.md` (current
phase, blockers, and next action) and `TASKS.md` (scope and acceptance criteria),
followed by `VERIFY.md` and `REVIEW.md` as those phases finish. These records help
WF resume the exact run. The hub holds local closeout journals and the archived
reports. The checked change lands in the configured target branch.

[Worktree ownership and state](../_shared/multi-task-contract.md#canonical-state-and-resolution) ·
[Tracker overview](../_shared/tracker-adapter-contract.md#local-overview) ·
[Artifact contract](../_shared/artifact-contract.md)

## 3. Implement, verify, review, and check readiness

```mermaid
---
config:
  flowchart:
    rankSpacing: 24
    nodeSpacing: 18
---
flowchart TD
    Implement["Implement the agreed work"] --> Verify["Verify the result and documentation impact"]
    Verify --> VerifyResult{"Verification verdict?"}
    VerifyResult -->|Pass or risk accepted| Review["Review the change"]
    VerifyResult -->|Acceptance pending| Wait["Wait for the user's decision"]
    VerifyResult -->|Fail| Budget{"Another quality cycle available?"}
    Review --> ReviewResult{"Review outcome?"}
    ReviewResult -->|Pass or risk accepted| Check["Check readiness"]
    ReviewResult -->|Acceptance pending| Wait
    ReviewResult -->|Confirmed blockers| Budget
    ReviewResult -->|Incomplete or stale| StopReview["Stop this invocation"]
    Budget -->|Yes| Fix["Fix the evidenced cause"]
    Fix --> Verify
    Budget -->|No| Exhausted["Stop: retry_exhausted"]
    Check -->|Pass| Ready["ready-to-integrate"]
    Check -->|Blocked or stale| Reassess["Report or reassess"]
    Ready -->|Autonomous| Integrate["Continue to integration"]
    Ready -->|Manual check| Report["Report the next command"]
```

Once the agreed work is implemented, `verify` checks the result against the
acceptance criteria and examines its documentation impact. `review` checks the
verified change for correctness and fit with the agreed scope. Confirmed
blockers from a completed review, or failed verification, lead to `fix` and
fresh verification when another cycle is available. WF allows up to five
quality cycles, including the first. An incomplete or invalidated review ends
the current invocation. Non-blocking risk that needs explicit acceptance waits
for a user decision before the flow continues.

`check` requires current verification and review evidence and a clear scope.
If readiness cannot be proved, WF reports the blocker or routes stale evidence
back for reassessment. A pass sets `ready-to-integrate` and keeps the review
inputs available for integration. An autonomous run continues immediately. A
manual check ends with the next command, `$wf integrate <directory-key>`.

[Quality cycle rules](../_shared/phase-lifecycle.md#quality-cycles-and-attempts) ·
[Verification](../wf-verify/SKILL.md) · [Readiness](../wf-check/SKILL.md#readiness)

## 4. Integrate locally and publish to GitHub

```mermaid
---
config:
  flowchart:
    rankSpacing: 24
    nodeSpacing: 24
---
flowchart TD
    Ready["ready-to-integrate"] --> Prepare["Prepare the checked candidate on the local target"]
    Prepare --> Checks{"Candidate passes checks?"}
    Checks -->|Conflict or failed checks| Blocked["Stop integration and preserve the task"]
    Checks -->|Yes| Commit["Create one squash commit on the local target"]
    Commit --> Closeout["Finalize local closeout and archive reports"]
    Closeout -->|Standalone| Local["Local commit complete"]
    Closeout -->|Local tracker| Done["Backlog item is Done"]
    Closeout -->|GitHub Issues| Pending["Open Issue: wf:awaiting-push"]
    Pending --> Consent{"Publication authorized?"}
    Consent -->|No| Pause["Report the pending publication"]
    Consent -->|Yes| Submit["Submit the checked commit or reuse a verified push"]
    Submit --> Remote{"Remote target contains the result commit?"}
    Remote -->|No| PushBlocked["Keep the Issue open and report the blocker"]
    Remote -->|Yes| Close["Close the Issue as completed"]
    Close -->|Success| Closed["Issue completed"]
    Close -->|Closure fails| Retry["Resume the same submission"]
    Retry --> Submit
```

Integration checks the candidate on the current local target. In the primary
checkout, WF builds it in a temporary index. For an isolated task, WF checks the
combined result in a preparation worktree. Integration creates one squash commit
and runs closeout. Closeout archives the reports
and, with the local tracker, marks the item `Done`. If the task uses GitHub
Issues, local closeout records the result and leaves the Issue open with
`wf:awaiting-push`. Dependent Issues still wait for completion.

`$wf submit` verifies the recorded result and publishes it to the configured
remote target when authorized. It may reuse a push that already delivered that
commit. The Issue closes as `completed` only after WF proves the remote target
contains the result and the Issue still matches the checked task. A failed
push leaves the Issue open. If only closure failed, resuming the same
submission can finish closure using the existing commit.

[Local integration](../wf-integrate/SKILL.md) ·
[Tracker publication and recovery](../_shared/tracker-adapter-contract.md#integration-and-publication) ·
[Submit](../wf-submit/SKILL.md#github-publication-completion)

## Example: follow item 25

Imagine Issue 25 tracks a small, agreed change to clarify an error message.
Its dependencies are complete and the acceptance criteria fit `light`.

1. Run `$wf run #25` in the project's primary checkout with its target branch
   open. WF validates the Issue and reserves that checkout for the new light
   run if project policy allows it. It implements the change, verifies it,
   reviews it, and checks readiness.
2. When the checks pass, WF integrates the result into the configured local
   target and archives the reports. The GitHub Issue remains open with
   `wf:awaiting-push`. In a local-tracker project, the same local outcome would
   mark backlog item 25 `Done`.
3. For the GitHub run, use `$wf submit <directory-key>` to authorize publication
   of the checked result. If the run already has publication authorization, it
   can continue through `submit`. Once WF verifies the remote target contains
   the commit, it closes the Issue.
4. If the push succeeds but closure fails, resume with the same
   `$wf submit <directory-key>`. WF rechecks the archived evidence and remote
   target, then completes the pending closure with the already published commit.

Use `$wf` to inspect the current task phase or pending publication when you come
back to the project. [Runner terminal states](../wf-run/SKILL.md#terminal-states)
