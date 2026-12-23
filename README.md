# WF — adaptive local-first workflow

**English** · [Русский](README.ru.md)

WF is a set of skills for coding agents. It takes a task from a backlog item
through implementation, verification, review, and integration into the
project's target branch. It records progress so the agent can resume the same
task after a decision, blocker, or interruption.

## How a task moves through WF

```mermaid
---
config:
  flowchart:
    rankSpacing: 24
    nodeSpacing: 24
---
flowchart TD
    Request["Agreed task in the tracker"] --> Start["Validate and start or resume the task"]
    Start --> Mode{"Which mode fits the task?"}
    Mode -->|Light| Implement["Implement in the primary checkout when eligible"]
    Mode -->|Full| Plan["Clarify scope and plan the work"]
    Plan --> Implement
    Implement --> Quality["Verify, review, and check readiness"]
    Quality --> Integrate["Integrate locally and archive reports"]
    Integrate -->|Local tracker| Done["Mark the backlog item Done"]
    Integrate -->|GitHub Issues| Pending["Issue awaits publication"]
    Pending --> Submit["Submit with consent and verify the push"]
    Submit --> Closed["Close the GitHub Issue"]
```

Start with `$wf` to inspect the project and use `$wf backlog` to find the task.
For an agreed item, `$wf run #25` starts or resumes item 25 and continues through
the authorized phases. The runner pauses when it reaches a decision, a blocker,
or an action that needs authorization.

Read the [workflow guide](docs/WORKFLOW.md) for the detailed flows, the worktree
layout, and an example that follows one task through GitHub Issue closure.
The [phase lifecycle](_shared/phase-lifecycle.md#transitions) defines the
transitions shown here.

## Project requirements

WF requires Git and a working tree with an existing `HEAD` commit for every
project command, including status and backlog. A missing/broken repository or
initial commit stops before project changes; WF never initializes Git or commits
automatically to satisfy this prerequisite. No remote is required for the local
tracker; GitHub-backed task operations require GitHub access.

WF v2 uses `light` for small tasks and `full` for risky or multi-layer features.
It keeps local execution safe, leaves remote actions behind consent boundaries,
and keeps only artifacts with a current consumer in the active scan path.

## Execution intent

WF continues autonomously when the user approves an agreed implementation or
fix, even when WF was selected implicitly and no `$wf run` was typed. It launches
authorized next phases itself through local integration and closeout in the
project's configured target. It asks only at real decisions or consent gates.
A directly invoked individual phase or an explicit stepwise/stop request keeps
that boundary; internal phase commands never turn an autonomous run into manual
execution. `$wf run` remains the explicit autonomous entry. Read-only requests
and bug reports alone grant no implementation consent. See
the [execution intent rules](_shared/phase-lifecycle.md#execution-intent-and-continuation).

## Commands

| Command | Purpose |
| --- | --- |
| `$wf` | Status, mode selection, and migration routing |
| `$wf run [#<id>]` | Start or resume a task and carry it through local integration into the configured target |
| `$wf discovery` / `$wf plan` | Clarify and split full work |
| `$wf prototype` | Test a discovery question inside the project; UI at `/__prototype/t-{task_number}` |
| `$wf wayfinder` | Map a large initiative before it becomes a feature |
| `$wf implement` / `$wf verify` / `$wf review` | Build and quality loop |
| `$wf fix` / `$wf simplify` | Root-cause fixes and safe simplification |
| `$wf check` / `$wf integrate` / `$wf submit` | Readiness, local integration, explicit publication |
| `$wf backlog` / `$wf discussion` | Ideas and meaningful decisions |
| `$wf learn` / `$wf evolve` | Durable learning and skill maintenance |

For full work, discussion is a conditional decision gate before or within
discovery. It runs only for unresolved material trade-offs; otherwise WF
continues directly to discovery.

If discovery expands beyond one feature, WF preserves the active feature and
its research while the linked Wayfinder resolves the larger initiative. Research
is an internal operation, not a separate public command. When isolated workers
are unavailable or prohibited, implementation and discussion use explicitly
labelled sequential fallback. Active v2 features are linked to one backlog item
before closeout.

UI prototypes run through the existing application at `/__prototype/t-{task_number}`
(for example `/__prototype/t-150`), using its real components, styles and theme.
Accepted prototype code is developed into the normal screen; its temporary route
and stubs are removed before final verify/review. Check later cleans only
registered artifact scratch files and archives the brief `PROTOTYPE.md` with the
verdict and cleanup outcomes. Logic prototypes use project tooling without a route.

Before implementing a UI change, WF shows a concrete mockup and waits for your
explicit approval of that version. It records the mockup and approved scope in
the task's `TASKS.md` so resumed work can use the same decision. A live prototype
can serve as the mockup. WF creates UI screenshots only on explicit request.

## Task tracker

GitHub projects use their own repository Issues; other projects retain the
local backlog. `$wf #25` and `$wf run #25` use the Issue number on GitHub.
`.wf-tracker.json` records repository binding and migration provenance. Ordinary
status is read-only; a GitHub error never switches to a second local tracker.

Use `$wf backlog pause #25` to pause a started task before `implement`. Both
trackers keep the task open and retain its workspace and phase. Use `$wf #25`
or `$wf run #25` to resume it after the usual checks.

Keep reading `docs/BACKLOG.md` for a local overview of open GitHub Issues, with links,
priorities, dependencies and refresh time. WF regenerates it after task changes;
use `$wf backlog refresh` after editing Issues on the website. Do not edit the
generated rows or include this view in automatic code commits. The last view
remains readable offline, but task operations require live access.

Use `$wf backlog migrate` for an explicitly approved existing backlog migration.
It imports Open tasks only, preserves a mapping from old numbers to Issues and
historic completion proofs for dependencies, and leaves old reports untouched.
It waits for active local tasks to finish. An existing GitHub backlog is never
silently dropped or imported again from its generated view.

After local integration the Issue stays open with `wf:awaiting-push`. `submit`
validates the selected task evidence. After a successful push or proof of prior
publication it checks every awaiting result for that target, closes each verified
Issue and refreshes the overview. It reports failures individually. Retry without
another push, even if the selected Issue already closed. This does not grant automatic push for other projects.
See the [tracker contract](_shared/tracker-adapter-contract.md) for ownership,
recovery, and identity.
The helper uses Python's standard library and existing GitHub authorization
(`GITHUB_TOKEN`/`GH_TOKEN` or Git credential helper); it never saves tokens.

## Independent tasks and capacity

New `light` tasks use the primary checkout when the configured target branch is
already checked out and project policy allows it. This applies to standalone
tasks, GitHub Issues, and local backlog items. The checkout runs one such task
at a time. `full` tasks and projects that require isolation use linked worktrees,
each with its own files and index. Existing tasks keep their recorded checkout.
[Current checkout rules](_shared/current-checkout.md) ·
[Independent task contract](_shared/multi-task-contract.md)

A passing `check` leaves a registered task `ready-to-integrate` and keeps its
review inputs. Autonomous execution immediately continues with integration;
a manual check reports the next command. `$wf integrate <id>` can also be
invoked directly. Integration checks the candidate on the target, creates one
local squash commit, then invokes check-owned
closeout. Conflicts preserve work and block only that task. No push, PR or
worktree deletion is implicit. Submit publishes the existing integration commit.

Runtime capacity, including the coordinator and live descendants, bounds worker
batches; it is never fixed at six. Unknown/unavailable capacity uses sequential
fallback, explicitly labelled for review. Worktrees waiting for integration do
not need live agents. Coordination happens within the current run.
[Worker capacity rules](_shared/agent-budget.md)

Corrections use a pre-dispatch per-axis review plan rather than automatic full
reruns. Bounded fixes may retain their worker for verification, followed by
independent review. The coordinator records observed review times and declares
runtime activity support before dispatch. Integration assesses context changes
and continues within existing authorization; mandatory combined checks remain.

Status and backlog reads use the existing control guard read-only with shared
locking; they do not need write access merely to inspect WF state. Mutations
still need exclusive locking and runtime write permission. Authorized access
errors use the exact per-command approval flow; explicit denials and incomplete
operations retain their stop/recovery rules. [Consent policy](_shared/consent-policy.md)

## Storage

- `.wf/artifacts/<slug>/`: feature state and reports.
- `.wf/archive/<slug>/`: local completed history, excluded from Git submission;
  repository `.gitignore` takes priority. Read only on explicit request and
  never scan it in ordinary WF commands. Explicit submit and PR commands may
  read only the selected task reports under the archive contract.
- `docs/BACKLOG.md`: an editable tracker for non-GitHub projects; a generated
  overview of open Issues for GitHub projects. Start item `#25` with
  `$wf #25`, or start and continue it with `$wf run #25`; WF checks recorded
  dependencies before creating or resuming its feature artifact. The runner continues through checks and local integration in
  the configured target branch unless a decision, consent boundary or blocker
  requires it to stop.
- `.wf/wayfinders/<slug>/`: local pre-feature decision maps; ordinary WF
  status does not scan them; starting a linked backlog item reads its exact map
  and relevant decisions.

For legacy tasks, review snapshots and operational files remain available through successful
review and correction cycles. A successful `$wf check` validates freshness,
removes only registered temporary review and prototype scratch files, then moves
the remaining reports and decisions to the archive when the backlog row becomes
Done. Reports stand alone without copied source bundles. Cleanup needs no commit and does not scan
existing archives; `$wf submit` retains its existing role.

Completed v2 artifacts move to the archive during local closeout. With the local
tracker, closeout marks the backlog item Done. With GitHub Issues, the Issue
stays open until publication is verified.
The router also archives completed v1 history without rewriting it. Migrate an
active v1 feature with `$wf migrate <slug>` after confirmation.

`$wf-run` remains a deprecated compatibility spelling of `$wf run`.

## Codex token accounting

The local [usage adapter](_shared/usage-contract.md) records per-stage/attempt
and per-thread confirmed counters, including linked subagents. It does not
store prompt/response text or change model settings. A report for an explicitly
selected active or archived artifact is read-only:

```sh
python3 scripts/wf_usage.py report --artifact /absolute/path/to/run-artifact
```

Unknown or partial attribution remains visible; do not convert tokens into
subscription cost without separate evidence.

Run `python3 scripts/validate_wf.py .` after editing the package.

## Level-one simplification

The lifecycle contract owns transitions and relocated rules. Phase commands load
only their selected branch; legacy work is not migrated implicitly. Read-only
`wf_evidence` operations create and compare canonical snapshots and observe
pending operations without running phases. [Evidence contract](_shared/evidence-contract.md)

Run `python3 -m unittest discover -s tests -v` as well as the package validator.
Structural validation checks routing, links and rule ownership, not prose meaning.
