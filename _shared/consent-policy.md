# WF Consent Policy

Autonomous execution under `phase-lifecycle.md#execution-intent-and-continuation`
authorizes the agreed task's complete local cycle, including candidate
preparation, the task squash commit, configured target update and check-owned
closeout under `multi-task-contract.md`. No separate integrate invocation is
required. Direct `$wf integrate <id>` and `$wf run` grant the same local scope;
manually invoked individual phases retain their documented boundary. It does not authorize push, PR creation or deletion of
worktrees/branches. An already authorized task may create its local isolation
worktree/branch without another product approval. Capacity fallback is automatic. The authorized integration includes its bounded
FIFO wait and subsequent fresh readiness checks; contention does not require
renewed product consent. Waiting cancellation/timeout preserves that consent
within the agreed scope. Queue leases cannot authorize active-lock recovery.


Classify every action before doing it.

## Tier A: automatic

Proceed without asking:

- Read files and inspect project state.
- Create or update local `.wf/artifacts/<slug>/` files.
- Update task checkboxes and acceptance criteria after verifying them.
- Run local build, lint, tests, typecheck, and read-only git status/diff commands.
- Install the project's existing, lockfile-pinned dependencies when needed for
  an authorized task or phase. Use the project's package manager in its locked
  or frozen mode and keep dependency declarations, versions, and lockfile
  unchanged. This covers isolated worker, verification, and integration
  checkouts, as well as retries. Follow the [worktree isolation and path
  checks](phase-lifecycle.md#worktree-dependency-isolation) and proceed without
  a separate consent prompt.
- Fix local code for the active task.
- Retry verify/fix loops up to the configured limit.

## Tier B: report, then continue

Proceed but mention it in the next status update:

- Choose the next unfinished task.
- Make small local fixes required by checks.
- Update docs that are directly tied to the current task.
- Clean generated artifacts created by the current run.
- Move a completed feature directory from `.wf/artifacts/<slug>/` to
  `.wf/archive/<slug>/` under the archive contract.
- Mark a local check as skipped with a reason.

## Authorized tracker operations

For a GitHub project, agreed task capture/edit/start/pause and lifecycle completion
include the corresponding scoped Issue/label/comment operations and overview
refresh under `tracker-adapter-contract.md`; do not ask again for those steps.
A migration still needs explicit agreed source/destination/scope. This grants
no push, PR creation, publication of unrelated data or new product changes.

## Tier C: explicit confirmation required

Ask before doing:

- Add, upgrade, or remove declared dependencies, change the dependency
  resolution or lockfile, install without a reproducible lock, or install
  packages globally or outside the project.
- Run migrations or destructive database commands against developer/production data.
- Delete user files or large artifact trees.
- Change secrets, env files, credentials, or production config.
- `git push` except for the normal post-commit push to the same-named remote
  branch when the user explicitly invokes `$wf submit`, or approved WF package
  publication under `git-policy.md#wf-package-publication`; force push, rebase
  published branches, or create remote MRs/PRs.
- Broad architecture rewrites outside the active task.
- Modify WF skills through `$wf evolve`.
- Migrate an active v1 feature to v2.

Project-provided migrations targeting a validated database whose name ends in
`_test` are automatic when the repository's integration-test workflow requires
the current schema. Do not apply migrations automatically to any other
database; those remain Tier C.

## Runtime access

Product authorization and runtime filesystem permission are separate. For an
already authorized WF operation, an ordinary access error from the restricted
execution environment is not a new product-consent gate or a final blocker.
Distinguish it from lock contention, invalid paths/identity, stale evidence and
an explicit approval-review denial; those are not interchangeable errors.

Before retrying, inspect the exact command, bound task/hub, denied path and
available operation receipts. Retry only when no side effect occurred or the
existing protocol proves the operation safely resumable/idempotent. Partial or
unknown execution follows the existing task/integration/closeout recovery rules;
never rerun a start, commit or lifecycle transition blindly or fabricate proof.

When the harness offers per-command permission requests, use that native path
for the exact authorized operation and necessary paths, with a concise reason.
For exec_command this is sandbox_permissions=require_escalated when available.
After approval, continue the existing WF invocation within its accepted scope;
do not stop merely to tell the user to "grant access to guard" or re-request
product approval. Workers return the exact operation and evidence to their
coordinator when they cannot request it themselves. Never use broad python/shell
approval prefixes, chmod/chown/sudo, Full Access, deleting/recreating guard,
relocating the registry or disabling locks as a permissions workaround.

An explicit auto-review denial must not be retried through wrappers, other tools
or an equivalent command. Follow the harness denial instructions: proceed only
with a materially safer permitted alternative, otherwise stop and name the denied
action/path and stated reason in the user report. Missing approval capability
also stops the affected operation with a precise explanation. Never claim
"auto-review denied" from a plain filesystem error or infer permission from
elapsed time. This protocol neither expands task authorization nor bypasses
Tier C, ownership, recovery or security rules.

## UI approval

Treat changes to visible or interactive product behavior as UI changes, including
screens, layout, on-screen text, interaction and accessibility. Assess the effect
on the shipped interface, including changes from shared components, data or APIs.
Read the project and path-specific instructions for the affected UI and follow
their preview requirements. General implementation consent or an accepted UI
criterion authorizes preparing the preview, within the agreed task scope.

Before changing the product UI or dispatching its implementation, show the user a
concrete mockup of the proposed result, with affected screens and states. Use a
visual preview for visual changes and show the affected flow or states for
interaction and accessibility changes. A preview may live in task artifacts or
in an isolated project preview allowed by project rules. Keep the normal product
UI untouched while preparing it. A live prototype that shows the affected
screens and states is sufficient as the mockup. An in-project discovery
prototype follows its existing human-verdict procedure. Capture or generate UI
screenshots only when the user explicitly requests them. Inspect live previews
directly for verification and record the checked scenarios in the task.

Wait for the user's explicit approval of the specific mockup. If the UI effect
is outside the agreed scope, identify the affected paths and visible effect and
also obtain explicit approval of that scope. One explicit response may cover both.
When approval is missing, record the shown version, blocker and action to resume
in `STATUS.md`, keep the current phase, and use the `consent-required` transition.
A worker returns the blocker to the coordinator before editing. A plan approval,
silence, or approval of a different version leaves the blocker open.

Once the user approves, the coordinator records `UI approval` in `TASKS.md`,
clears that blocker, and resumes the saved action once its other gates pass.
Reuse approval on resume and in handoffs when the approved version is recoverable.
Approval covers the recorded screens, states and user-visible behavior. If
proposed work changes that result or adds UI scope, show the revised mockup and
obtain explicit approval for the change before editing. Existing approval
covers implementation details that preserve the approved result. Verification
compares the final UI with the record, and readiness requires current evidence
for any UI change in the candidate.

## Non-consent phrases

Questions are not permission. Treat phrases like "можно ли?", "стоит ли?", "как лучше?", and "что думаешь?" as requests for advice, not commands to act.
