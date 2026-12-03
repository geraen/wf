---
name: wf-prototype
description: "Implement $wf prototype: create a discovery prototype inside the project using its components, wait for a human verdict, and carry it into implementation and cleanup."
---

# WF Prototype

Enter through `../_shared/phase-lifecycle.md` in each new context.

For an active `full` feature, apply the full-mode stage delegation rule in
`../_shared/workflow-contract.md`, including direct invocations.

Read `../_shared/workflow-contract.md`, `../_shared/artifact-contract.md`,
`../_shared/phase-lifecycle.md`, and `../_shared/consent-policy.md`.

Use only for an active `full` feature in `Phase: discovery` when a question
about feasibility, state, or experience cannot be settled from code, research,
or discussion. Do not use it for an unknown fact or an ordinary material
choice.

Create `.wf/artifacts/<slug>/prototype/PROTOTYPE.md`. State the exact question,
choose `logic` or `UI`, and give the smallest runnable scenarios and the project's
run command. Build in the bound task workspace using project code and tooling;
do not create a separate application, build setup, or hand-recreated design.
Local task-scoped source edits are permitted. Use no new dependency, production
environment change, real persistence, or dedicated test suite. Keep binaries
and large generated files out of prototype source. Logic prototypes use project
modules and tooling without a UI route.

## UI prototypes

Before source edits, resolve the current task's positive number from its proved
`Source issue` binding on GitHub, or `Source backlog` for local/legacy tasks. If absent, use only the Binding operation in
`../wf-check/SKILL.md`, preserving discovery and the prototype next action or
pending human verdict. Missing or ambiguous identity blocks the prototype; do
not invent a number or infer it from the slug.

Use the existing application router to expose exactly `/__prototype/t-{task_number}`
from the origin root, for example `/__prototype/t-150` for backlog #150. Run through
the project's normal development command. Reuse an existing route only when it
is proved to belong to this same task; an unknown or other-task collision blocks
without overwriting or choosing another URL. If the project cannot serve this
route, report the concrete blocker rather than creating a standalone fallback.

Inspect the relevant source and project UI conventions before building:

- Existing screen: render and adapt its real screen/components on the prototype
  route, preserving necessary parent containers, providers, global styles and
  theme. Change only what the question requires; do not manually reconstruct it.
- New screen: build within the normal project structure using its design system,
  existing components and patterns from comparable screens.
- Mixed task: reuse the existing portion and build additions with those same
  project components and conventions.

If the existing interface's source is unavailable, request the missing source
rather than substitute an approximate mockup.

Preserve existing responsive and fluid layout behavior, including flexible
sizes, width constraints, breakpoints, and component rearrangements. For new
screens, follow the corresponding project patterns. Do not add responsiveness
absent from the project unless the task requires it.

Keep the prototype limited to the affected screen and necessary surroundings.
Implement only the states and interactions needed to answer the prototype
question, using local in-memory data; clearly identify remaining stubs. Use
long values, empty data, or larger content volumes where they affect the
behavior or layout being evaluated. Do not reproduce the whole application
or require coverage of every state and viewport size.

### UI verification

Open the exact prototype route through the running project. Check the changed
blocks and their effect on the surrounding interface. Compare with the original
at matching states, data and viewport sizes when preservation of behavior is
uncertain; this does not permit manually reconstructing the interface.
Use the live route for presentation and verification. Follow
`../_shared/consent-policy.md#ui-approval` for user-requested screenshots.

If responsive or fluid layout exists, run the affected scenario in a browser
at representative narrow and wide viewport sizes drawn from the project.
Check intermediate widths and breakpoint transitions when the changes affect
them. Check overflow, overlapping elements, and access to necessary controls,
and exercise the interactions needed to answer the question. If browser
verification is unavailable, record that limitation; source inspection alone
does not establish visual verification.

In `PROTOTYPE.md`, briefly record the task number, route (or not applicable for
logic), source screen/components, intended changes, scenarios actually checked
and material limitations.

## Handoff and cleanup ownership

Register prototype changes in `PROTOTYPE.md` as they are created:

- Project-relative source paths and identifiable temporary insertions in shared
  files, including route registration, stubs, data and styles. During
  implementation record which become real implementation and which are removed.
- `temporary_paths`: exact feature-artifact-relative scratch leaf files owned by
  this prototype, with content hashes kept current for owned edits. This list is
  only for later check-owned artifact cleanup; it must not include application
  source, `PROTOTYPE.md`, decisions, reports or final verification/review inputs.

After approval, plan and implement from this same code rather than rebuilding
the accepted interface. Replace stubs, connect the result to its normal screen,
and remove the prototype route and all remaining temporary source parts BEFORE
final verify/review. Preserve adopted implementation and unrelated user edits;
never delete a shared file merely because it contains a temporary insertion.
Record source cleanup outcomes before verification. Acceptance alone does not
trigger cleanup or authorize work beyond the agreed implementation scope.

Keep remaining registered scratch artifacts until successful check-owned
closeout under `../_shared/archive-contract.md#review-cleanup-before-closeout`.
Retain the brief `PROTOTYPE.md` with question, verdict and cleanup outcomes in
the task archive; do not sweep existing prototypes or archives.

## Human verdict

Record the artifact path in `DISCOVERY.md`. Keep `Phase: discovery`, set the
blocker to the required human verdict, and stop. When the user supplies the
verdict, record it in `PROTOTYPE.md`, clear that blocker, and set the next
action to `$wf discovery <slug>`.

When the user explicitly approves a UI prototype as the intended product
result, also record its approved mockup and scope in `TASKS.md` under
`../_shared/consent-policy.md#ui-approval`. Keep the approved source version
recoverable after the prototype route is removed. A verdict on
feasibility alone still routes back to discovery and leaves UI approval pending.
