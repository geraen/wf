---
name: wf-plan
description: "Implement $wf plan: turn work into a light task or full vertical slices with blockers and acceptance criteria."
---

# WF v2 Plan

Enter through `../_shared/phase-lifecycle.md` in each new context.

Read `../_shared/workflow-contract.md`, `../_shared/artifact-contract.md`, and
`../_shared/consent-policy.md`.

For `light`, create one task with a user-visible result and acceptance criteria.

For `full`, replace the discovery placeholder with vertical slices: each is
independently demonstrable or verifiable, declares only real blockers, and fits
one fresh context window. Keep every task in the feature `TASKS.md`.

When a prototype was accepted, read its `prototype/PROTOTYPE.md`. Plan from
the accepted code and decisions; include replacing stubs, connecting the normal
screen for UI prototypes and removing temporary source parts before final
verify/review as acceptance criteria. Follow `../wf-prototype/SKILL.md#handoff-and-cleanup-ownership`.

Preserve recorded `UI approval` evidence in `TASKS.md` and carry its scope into
the affected implementation slices when replacing the discovery placeholder.

Create OpenAPI, architecture, code-map, or expanded plan artifacts only if the
task changes that contract. Do not create a document merely because a template
exists.

After valid tasks are recorded, set next action `$wf implement <slug>` under
the lifecycle table. Preserve blockers; do not send unfinished blocked work to verify.
