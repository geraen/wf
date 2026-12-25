---
name: wf-plan
description: "Implement $wf plan: turn work into a light task or full vertical slices with blockers and acceptance criteria."
---

# WF v2 Plan

Enter through `../_shared/phase-lifecycle.md` in each new context.

Read `../_shared/workflow-contract.md`, `../_shared/artifact-contract.md`, and
`../_shared/consent-policy.md`.

For `light`, create one task with a user-visible result and acceptance criteria.

For `full`, apply [full-mode stage delegation](../_shared/workflow-contract.md#full-mode-stage-delegation)
and the [worker model policy](../_shared/agent-budget.md#worker-models) after
confirming that discovery is ready for planning. The coordinator gives one
isolated, read-only worker the bound task and source identity, accepted discovery
and decisions, current `TASKS.md` and the accepted prototype when applicable.
The worker returns proposed vertical slices and any blocker. Each slice must be
independently demonstrable or verifiable, include acceptance criteria, declare
only real blockers, and fit one fresh context window. The worker returns the
plan to the coordinator without editing files or starting implementation.

If no worker is available, draft the same plan in the coordinator context.

When a prototype was accepted, read its `prototype/PROTOTYPE.md`. Plan from
the accepted code and decisions; include replacing stubs, connecting the normal
screen for UI prototypes and removing temporary source parts before final
verify/review as acceptance criteria. Follow `../wf-prototype/SKILL.md#handoff-and-cleanup-ownership`.

Preserve recorded `UI approval` evidence in `TASKS.md` and carry its scope into
the affected implementation slices when replacing the discovery placeholder.

Create OpenAPI, architecture, code-map, or expanded plan artifacts only if the
task changes that contract. Do not create a document merely because a template
exists.

Before accepting a full plan, the coordinator revalidates the task binding and
planning inputs and checks coverage, dependencies and blockers against the
accepted scope. When a slice creates or changes a contract consumed by another
slice, reconcile the producer and consumer before accepting the plan: exact
identifiers, types/parameters, results and meaningful invariants/errors. Record
only the necessary shared contract or authoritative reference and matching
acceptance criteria in the existing TASKS.md; no extra fields for independent
slices or unchanged contracts. A mismatch blocks acceptance until resolved
within the approved scope. A stale draft or a material unresolved question cannot advance
the task. Under task ownership, the coordinator replaces the discovery
placeholder with the accepted slices in `TASKS.md` and records the outcome in
`STATUS.md`.

After valid tasks are recorded, set next action `$wf implement <slug>` under
the lifecycle table. Preserve blockers. Verification requires completion of
unfinished blocked work.

## Wide shared-contract changes

If a broad shared-contract change needs compatible intermediate slices, introduce
the new contract alongside the old, migrate consumers in real dependency order
with checks, and remove the old contract only when its removal is authorized
and remaining uses are excluded by evidence. Keep intentional compatibility
(such as stable redirects) when required. If no safe independently green slices
exist, keep the dependent work in the approved isolated integration target and
require its final combined checks before publication; intermediate results are
not release-ready. For a small or safely atomic refactor, keep the simpler
existing path instead of manufacturing adapters or extra slices.
