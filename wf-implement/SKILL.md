---
name: wf-implement
description: "Implement $wf implement: execute one unblocked task with minimal code, public-seam tests, and targeted checks."
---

# WF v2 Implement

Only the root coordinator dispatches under the shared agent budget. If this
skill is running inside a stage worker, implement locally and return evidence;
do not delegate recursively. No free or known slot means immediate sequential
fallback, not an implementation failure or retry. Internal worktrees integrate
into the bound task workspace, never directly into the hub target.


Enter through `../_shared/phase-lifecycle.md` in each new context.

Read `../_shared/workflow-contract.md`, `../_shared/phase-lifecycle.md`,
`../_shared/artifact-contract.md`, `../_shared/consent-policy.md`, and
`../_shared/security.md`, `../_shared/test-seam-contract.md`, and
`../wf-tdd/SKILL.md`.

Select unblocked tasks. First trace the existing flow and reuse code already
in the repository. Apply ponytail: choose the smallest correct native, stdlib,
or existing-dependency solution. Parallelize independent tasks with disjoint
declared paths under `../_shared/parallel-policy.md`; otherwise select one.

Apply `../_shared/consent-policy.md#ui-approval` before any source edit or
worker dispatch. Include the approved mockup and scope from `TASKS.md`, or the
expected absence of a UI effect, in the handoff. The coordinator checks the
returned patch for effects outside that approval before applying it.

Once the gates pass, set `Implementation started: yes` in the tracked run's
`STATUS.md` under task ownership before any source edit or worker dispatch.
Preserve this marker on subsequent entries.

When an isolated worker is available and delegation is permitted by higher-priority
instructions, delegate every implementation task to one worker, whether called
directly or by `$wf run`; independent tasks may be dispatched together only under the
parallel-work policy. Each parallel worker receives its own linked worktree
from the same recorded base commit. Confirm that the base contains its required
inputs and that its declared paths have no existing local changes; otherwise
run that task sequentially after the inputs are integrated, using the exact
uncommitted-input snapshot handoff in `../_shared/parallel-policy.md`. The
invoking agent is the coordinator; workers do not run `$wf implement` recursively.

The coordinator owns all writes to `TASKS.md` and `STATUS.md`. Before dispatch,
record each task's affected paths, acceptance criteria, and (for non-trivial
behavior) highest public seam in `TASKS.md`; record each delegation and waiting
next action in `STATUS.md`. Give each worker its task, base commit, relevant
instructions, acceptance criteria, public seam, and authorized paths. A worker
implements only within those paths, performs the targeted check, and returns a
binary patch, changed paths, base commit, check command and result, and any
scope change or blocker. For a sequential uncommitted-input task, the patch is
relative to the verified input snapshot, and the worker also returns its snapshot
identity. It must not commit, edit `TASKS.md` or `STATUS.md`,
dispatch another worker, or modify undeclared paths. The coordinator checks
that the patch changes only declared paths and passes `git apply --check`
before integration. If a patch collides with current work, block only that
task and preserve its worktree; never overwrite either version. If a worker
discovers more required paths, it reports them and waits for the coordinator to
update the task scope before editing them.

The coordinator waits for every dispatched worker, inspects each patch and
evidence, integrates only non-conflicting patches, then records outcomes in
`TASKS.md` and `STATUS.md` and rereads both files. Do not edit worker-owned
paths while those workers are running. Remove a task worktree only after its
patch is integrated and its outcome recorded; preserve blocked worktrees.

If an isolated worker is unavailable or delegation is prohibited by higher-priority
instructions, notify the user that implementation uses single-agent fallback and
immediately perform the task sequentially in the current context. Do not simulate
failed dispatches or require two attempts before fallback. Before editing, record
the same affected paths, acceptance criteria and public seam in `TASKS.md`, and
the fallback and next action in `STATUS.md`. Apply the same scope, consent, UI,
validation and targeted-check rules; preserve unrelated user changes and existing
uncommitted inputs. Record the actual changed paths and check evidence in the
artifacts and reread them. Do not describe fallback as delegated or independent.

If a dispatched attempt fails to produce a reviewable implementation and evidence, inspect
any partial changes and retry the same task once, including that current state
in the retry handoff. If the second attempt also fails, the coordinator
completes the implementation from the current working state. A product decision
or external blocker is reported and stops the phase; it is not retried or
bypassed by coordinator fallback.

Before changing behavior or a documented contract, identify its owning current-state
document and related descriptions, including repeated sections in unchanged files.
Record the affected paths in `TASKS.md`; follow the repository's documentation policy
and update those descriptions with the implementation. Distinguish stale prose from
an implementation regression against an accepted decision; do not weaken the decision
to match a bug. Keep detailed behavior in one owner and link from other documents.

For non-trivial behavior, record the highest public seam in `TASKS.md`, then
use `wf-tdd`: one failing behavior test, minimum code, targeted check. Do not
write implementation-coupled tests. Update `TASKS.md` and `STATUS.md`; update
other docs only when their stated contract changed.

For dependency setup and changes, follow `../_shared/consent-policy.md`. Install
the project's existing locked dependencies in the current task checkout without
asking. Ask before changing declared dependencies, resolved versions or the
lockfile unless that change is already authorized.

## Accepted prototypes

When `prototype/PROTOTYPE.md` exists, include its accepted scenarios, code and
temporary-change inventory in the implementation scope and worker handoff.
Continue from the approved code and replace stubs; for UI prototypes connect
the normal screen rather than rebuilding the same UI separately. Before final
verify/review, remove remaining temporary source parts, including the UI
prototype's `/__prototype/t-{task_number}` route and registration, retaining
adopted code and unrelated user edits. Record each source outcome in the report.
Follow
`../wf-prototype/SKILL.md#handoff-and-cleanup-ownership`; leave artifact scratch
files for check-owned closeout. Unfinished source cleanup is unfinished work.

## Module boundaries

Prefer a deep module: substantial behavior behind a small public interface at a
clean seam. Check locality, callers, adapters, and test leverage before adding
an abstraction. Reuse the existing boundary when it is adequate; document a
new durable boundary in `docs/DECISIONS.md` only when it changes future work.
