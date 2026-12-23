# WF Phase Lifecycle

## Git prerequisite

WF project commands require an installed Git executable, a valid Git working
tree and an existing HEAD commit. Before every project entry/start/resume,
including status, backlog, Wayfinder and legacy commands, the coordinator runs
`../scripts/wf_workspace.py` by its installed path with
`preflight --project <project-directory>`. Do this BEFORE reading project
backlog/artifacts or making any project writes; no WF registry is required.
The read-only result supplies the canonical project root and HEAD, not task
ownership or readiness. Resolve registered/legacy identity only after it passes.

Missing Git, a plain directory, a bare repository, broken Git metadata or an
unborn HEAD blocks the command without project changes. State the reason and
required user action; never run git init, create a commit, select a different
repository or substitute file snapshots automatically. Dirty working files are
not rejected here; later task-scope/check/integration gates remain unchanged.

Workers validate the supplied Git-backed task identity and frozen capsule under
the existing handoff protocol. Portable input bundles are data, not another WF
project; hashing a bundle does not bypass the coordinator's project prerequisite.
Package validation and explicitly requested maintenance of installed WF skills
are not project execution and do not require the skills directory to be a repo.

## Worktree dependency isolation

Every checkout used by WF, including temporary worker and combined-candidate
worktrees, must install and use its own `node_modules`. Reuse the package
manager's download cache. Never copy or symlink another checkout's
`node_modules` or its generated contents, including `.bin` and `.pnpm`.

Before each dependency install or project test command, the executing agent
runs the installed `../scripts/wf_workspace.py` helper with
`dependencies --project <actual-command-directory>` and gates the command on
its success, for example with `&&`. Apply this in every phase and delegated
worker, using the directory in which the command will actually run.
Include the command directory, this gate and the inherited authorization for
locked dependency setup in every worker handoff that can install dependencies
or run tests.
The read-only helper checks the root and nested workspace packages for
`node_modules`, `node_modules/.bin` and `node_modules/.pnpm`. Paths may be
absent in a clean checkout. If a path resolves outside the checkout or cannot
be resolved, stop before running the command and report the offending path.
A [locked, project-local install](consent-policy.md#tier-a-automatic) required
by an authorized phase is already covered by that authorization. After the
dependency check passes, install and continue in the same invocation. Workers
inherit this scope. Follow the existing consent policy for changes to dependency
declarations or versions, and for cleanup.

## Tracker prerequisite

After Git preflight resolve `tracker-adapter-contract.md#backend-selection`
before any task/backlog operation. Use its GitHub branch across all phases;
local row procedures are not an alternative when GitHub is selected. Status
remains read-only, including when reporting a stale generated overview.

## Entry and context

In each new coordinator or worker context, read this contract and
`consent-policy.md`. Resolve identity through `multi-task-contract.md` once:
registered Git task or existing unregistered legacy task inside a Git working tree.
For new tasks classify and route before creating a workspace under the
[current checkout contract](current-checkout.md#select-and-start).
Never infer ownership from chat history or silently register/move existing work.
Registered rules apply only to the registered branch; legacy procedures below
are selected only for unregistered work. Carry this proved binding through nested
steps; revalidate it after context/source drift rather than rereading all policies.
Read `agent-budget.md` before dispatch, not for an operation with no delegation.
Workers cannot dispatch workers. Acquire task ownership before task mutations
and release it at normal handoff under the multi-task contract. Current tasks
use their checkout reservation and shared integration lock. Isolated integration
requests use the helper-owned [FIFO wait](../wf-integrate/SKILL.md#fifo-waiting)
before atomically acquiring task/integration ownership. For runtime access failures,
follow `consent-policy.md` Runtime access before declaring the task blocked;
never bypass an explicit approval denial or an incomplete recovery. A new worker independently
validates its supplied task/source binding; a handoff does not transfer a lock.

Before requiring an Open row or active directory, route a registered task's exact
unfinished integration/closeout journal to recovery. Never enumerate journals or
archives. A verified completed transaction is a read-only no-op. Missing or
conflicting proof blocks; it is not permission to start a replacement task.
Apply the [task pause gate](#task-pause) before a tracked task's phase actions.

Load the selected phase and its applicable references only. Nested operations
reuse already-read unchanged policies. Before any phase changes product behavior
or dispatches work that could change it, apply `consent-policy.md#ui-approval`
to the expected user-visible result. This includes direct phases, corrections,
and changes discovered after dispatch or on resume. Record evidence, next action,
blockers and the existing retry count in STATUS.md; reread STATUS.md/TASKS.md
after each phase or vertical task. Do not recreate accepted project context or
decisions.

## Codex usage accounting

After the exact task/artifact binding and ownership are proved, use the
[usage adapter](usage-contract.md) as the phase/attempt entry and exit action
for Codex runs. The coordinator records boundaries through the helper, not
handwritten token estimates or transcript excerpts. Close/collect the measured
phase before switching to another phase or moving its artifact. Workers don't
append to a coordinator's marker file; their confirmed child session metadata
supplies the agent breakdown. Missing or ambiguous runtime telemetry is
explicitly incomplete and does not relax any quality gate.

## Task pause

An explicit `$wf backlog pause #N` is available for a started, open tracked run
during discovery or planning, including a plan ready for implementation. Use
the exact bound artifacts and normal ownership rules. An existing run without
an implementation marker must have a recorded discovery or plan phase and no
implementation or later-phase evidence. Any ambiguity blocks the pause.

Under task ownership, read the canonical tracker state before executing a mutating
phase and at each autonomous phase handoff. If paused, stop and report
«На паузе» and `$wf #N`. Status reads do not advance the task. Only an explicit
user `$wf #N` or `$wf run #N` resumes a paused task after the normal checks.
An internally selected next action, direct phase or run without an ID leaves the
task paused. The same workspace, phase, next action and check evidence are reused.
Once `implement` starts, a manual handoff can still leave work idle.

## Transitions

Select the row whose event is proved by current artifacts. These are event
identifiers, not new persisted phase names. Safety/consent blockers and recovery
take precedence. `stop` ends this invocation; `return` resumes the calling stage.
The agent establishes semantic conditions; the table does not execute phases.

### Execution intent and continuation

Determine intent from the user's top-level request, not from command names in
artifacts, next actions, worker handoffs or nested calls.

- Autonomous: `$wf run`, or explicit approval to carry out an agreed
  implementation/fix when WF is selected implicitly. Use the runner loop even
  without a literal run command. Approval covers the agreed local cycle through
  verification, review, integration into the project's configured target and
  check-owned closeout; it does not authorize a different task or scope.
- Manual: the user directly invokes an individual phase or requests stepwise
  execution. Run that phase's complete documented operation and return its next
  action; do not start the next phase. A direct integrate command still completes
  its own guarded transaction and closeout. An explicit user stop boundary takes
  precedence over autonomous continuation, including inside a run request.

Status, advice, planning and a bug report alone are not implementation consent.
Record the chosen intent and originating instruction in existing STATUS.md once
task ownership permits writes. Nested phases inherit the caller's intent; an
internally selected phase command never changes it to manual.

In autonomous mode, immediately execute each proved, authorized next action.
Do not end the turn at a successful phase, ready-to-integrate, or a suggestion
to launch another command. In manual mode, report that next action without
launching it. Phase-local returns resume an autonomous caller; they are not
fresh approval gates. Product decisions, safety/quality gates, conflicts and
missing authorization still stop progress. No new push, PR or deployment
consent is implied; use already granted publication consent without asking again.

These transitions drive the autonomous caller; manual phase entry remains
phase-scoped. At integration-awaiting-push, existing publication consent for
this repository permits continuing to submit instead of stopping for consent.
No other stop gate is bypassed.

| Event | Mode | Required evidence | Next | Stop |
| --- | --- | --- | --- | --- |
| git-unavailable | any | git-preflight-failed | blocked | true |
| recovery | any | exact-owned-journal,known-operation | recovery | false |
| discovery-open | full | unresolved-questions | discovery | false |
| discussion-needed | full | material-tradeoff,unresolved-decision | discussion | true |
| discussion-accepted | full | accepted-decision | discovery | false |
| prototype-needed | full | feasibility-question | prototype | false |
| prototype-awaiting | full | prototype-present,human-verdict-missing | await-user | true |
| prototype-accepted | full | human-verdict-recorded | discovery | false |
| wayfinder-pending | full | proved-origin,incomplete-map | wayfinder | false |
| wayfinder-complete | full | validated-origin-handoff | discovery | false |
| discovery-complete | full | acceptance-clear,decisions-settled,no-blockers | plan | false |
| light-ready | light | one-valid-task,acceptance-clear,no-blockers | implement | false |
| plan-complete | full | valid-vertical-tasks,no-open-product-questions | implement | false |
| task-ready | any | unblocked-task,authorized-paths | implement | false |
| tasks-blocked | any | unfinished-tasks,no-ready-task | blocked | true |
| tasks-complete | any | all-tasks-done-or-deferred,no-blockers | verify | false |
| verify-pass | any | current-verification,documentation-pass | review | false |
| verify-risk-accepted | any | current-verification,explicit-nonblocking-risk-acceptance | review | false |
| verify-risk-unaccepted | any | risk-acceptance-missing | await-user | true |
| verify-fail | any | failed-verification,quality-budget-available | fix | false |
| fix-complete | any | evidenced-cause,regression-evidence,quality-budget-available | verify | false |
| review-pass | any | complete-barrier,current-coverage,no-blockers | check | false |
| review-risk-accepted | any | complete-barrier,current-coverage,explicit-nonblocking-risk-acceptance | check | false |
| review-risk-unaccepted | any | risk-acceptance-missing | await-user | true |
| review-fail | any | closed-barrier,confirmed-blockers,quality-budget-available | fix | false |
| review-incomplete | any | incomplete-review | stop | true |
| review-invalidated | any | capsule-drift | stop | true |
| binding-changed | any | changed-task-binding-or-format | verify | false |
| ready-registered | any | registered,current-readiness | integrate | false |
| ready-legacy | any | legacy,current-readiness,valid-closeout-journal | finalize | false |
| integration-checked | any | registered,combined-checks,conditional-review,prepared-journals | publish | false |
| integration-published | any | proved-result-commit,reconciled-source | finalize | false |
| integration-complete | any | local-backend,target-ancestry,own-row-done,active-absent,archive-proved | done | true |
| integration-standalone-complete | light | standalone,target-ancestry,active-absent,archive-proved | done | true |
| integration-awaiting-push | any | github-backend,target-ancestry,local-closeout,issue-result-recorded | submit | true |
| issue-published | any | github-backend,remote-target-ancestry,issue-completed,local-closeout | done | true |
| tracker-unavailable | any | tracker-access-failed | blocked | true |
| legacy-complete | any | own-row-done,active-absent,archive-proved | done | true |
| quality-exhausted | any | fifth-cycle-without-pass | retry_exhausted | true |
| consent-required | any | unauthorized-action | await-user | true |

`discussion-needed` preserves the existing decision gate: do not choose for the
user. A pending Wayfinder or prototype that needs human input also stops. For a
Wayfinder-origin binding, `binding-changed` returns to discovery with its blocker
instead of verify. Integration runs verify/review on the journal-bound combined
source context and follows its own publication/recovery protocol; it does not
start another task or bypass mandatory checks. Check binding/finalize details
remain owned by the check skill. Optional recommendations never create a fix
event. Completed or deferred tasks cannot conceal unresolved blockers.
`documentation-pass` includes a concretely justified not-applicable result under
the documentation-impact contract; it never includes a missing or failed check.

## Quality cycles and attempts

There are at most five quality iterations, including the first verify/review
after implementation. STATUS.md stores additional cycles: retry count 0 means
iteration 1; iteration N is stored as N-1. A failed verify, closed actionable
review failure, or incomplete/invalidated cycle consumes one iteration; multiple
axes count once. Preserve the count across resume. Advance once at the first
verify of a new cycle after the previous closed non-passing cycle, unless STATUS
already records that next cycle. Compare the previous report's iteration; missing
proof stops incomplete rather than resetting or guessing. Review after verify,
another axis, nested simplify, worker retry and resume of the same cycle do not
advance it. At iteration 5 without pass stop retry_exhausted/incomplete.

Reviewer attempts are separate: allow one retry only for an explicitly transient
dispatch failure before usable output, in the same ReviewRun/capsule, with a new
attempt_id and fencing token. Never retry a terminal pass state. A second failure
closes incomplete. Timeout or invalidation ends the invocation, without an
automatic restart. Implementation's separate attempt fallback remains in its
owning skill. Capacity rejection consumes neither a quality cycle nor an attempt.

## Rule ownership and relocation

Each row has one owner. Read it when the named operation applies; these links
are not an instruction to load every owner. Former locations identify moved
or consolidated rules, not files to migrate in user projects.

| Rule | Former locations | Owner |
| --- | --- | --- |
| project-git | former non-Git fallback | phase-lifecycle.md#git-prerequisite |
| identity | all phase preambles | multi-task-contract.md#canonical-state-and-resolution |
| tracker | local-only backlog | tracker-adapter-contract.md#backend-selection |
| consent | repeated phase gates | consent-policy.md#tier-c-explicit-confirmation-required |
| runtime-access | implicit guard write access | consent-policy.md#runtime-access |
| ui-consent | implement,run | consent-policy.md#ui-approval |
| publication | submit,shared summaries | git-policy.md#submit |
| isolation | implement,run summaries | parallel-policy.md#parallel-work-policy |
| capacity | phase preambles | agent-budget.md#bounded-agent-capacity |
| transitions | run,discovery,plan | phase-lifecycle.md#transitions |
| quality-cycles | workflow,run,review,continuation,artifact | phase-lifecycle.md#quality-cycles-and-attempts |
| evidence | verify,review,check,integrate | evidence-contract.md#snapshot-and-compare |
| recovery-observation | archive,integrate | evidence-contract.md#pending-operation-check |
| review-initial | workflow,review | ../wf-review/SKILL.md#initial-coverage |
| review-runtime | workflow,artifact,review | ../wf-review/SKILL.md#runtime-and-checkpoints |
| review-fencing | workflow,review | ../wf-review/SKILL.md#fencing-and-finding-limits |
| review-continuation | phase summaries | review-continuation.md#per-axis-decision |
| findings | workflow,review summaries | review-continuation.md#additional-passes-and-findings |
| review-cleanup | check,workflow,review summaries | archive-contract.md#review-cleanup-before-closeout |
| archive-recovery | check summaries | archive-contract.md#interrupted-closeout-recovery |
| documentation | phase summaries | artifact-contract.md#documentation-impact-evidence |
| dependencies | router | backlog-format.md#field-defaults |
| wayfinder-handoff | discovery summaries | ../wf-wayfinder/SKILL.md#wf-wayfinder |
| diagnosis | wf-diagnose,fix | ../wf-fix/SKILL.md#diagnosis |
| test-seam | wf-tdd,implement | test-seam-contract.md#wf-test-seam-contract |
| material-choices | wf-grilling | ../wf-discovery/SKILL.md#material-choices |
| vocabulary | wf-domain-modeling | ../wf-discovery/SKILL.md#vocabulary |
| module-boundaries | wf-codebase-design | ../wf-implement/SKILL.md#module-boundaries |
| check-operations | check mixed procedure | ../wf-check/SKILL.md#operations |
