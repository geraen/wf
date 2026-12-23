---
name: wf-run
description: "Implement $wf run: drive an active feature through its adaptive workflow until a consent boundary, blocker, or completion."
---

# WF v2 Runner

Enter through `../_shared/phase-lifecycle.md` in each new context.

Use this loop for autonomous execution selected by
`../_shared/phase-lifecycle.md#execution-intent-and-continuation`, including
approved implementation/fixes with implicit WF. A literal `$wf run` is not
required. A direct manual phase invocation does not enter this loop.

Load each selected phase only when its lifecycle transition is ready. Use
`../_shared/artifact-contract.md` for shared report fields,
`../_shared/parallel-policy.md` for implementation scheduling, and
`../_shared/review-continuation.md` for repeat-review assessment. These references
are conditional; entering the runner does not require loading every phase.

For `$wf run #<id>`, first execute the router's `Start a backlog item`
procedure for that exact ID, including all dependency, Wayfinder, ownership and
resume checks. If it succeeds, immediately continue the runner loop in the bound
workspace using its recorded phase and next action. Continue in this same
invocation through discovery, planning, implementation, verification, review,
readiness and local integration into the configured target branch, including
check-owned closeout. Use the project policy's target (for RelizoR, `develop`);
never assume a target for another project. Do not stop merely because a phase
finished or ask for the same authorization again. If a required decision, consent
boundary or other concrete blocker prevents progress, report it and the exact
next action; never bypass a gate or create a duplicate. An already active item is
resumed through the same procedure.

Without a backlog ID, resolve the active v2 feature and its mode. When the
approved request identifies new standalone light work, start it under the
[current checkout contract](../_shared/current-checkout.md#select-and-start).
Do not modify a legacy-complete artifact or choose an unrelated open task.

`$wf run` is one synchronous runner invocation, not a background scheduler.
Do not send a final answer after a successful phase or task: keep driving the
same feature in the current turn until a terminal state below.

For research, prototype, plan, verify, and fix in `full`, apply the full-mode stage
delegation rule and bounded correction exception in
`../_shared/workflow-contract.md`. Reuse an eligible fix worker for verify;
inspect its fix evidence and record eligibility/phase transition first. Preserve
separate results and the normal quality limit, then use independent reviewers.

## GitHub terminal state

Use the tracker branch in `../_shared/tracker-adapter-contract.md`.
For GitHub, the router starts an Issue rather than a local row. Successful local
integration ends with an open Issue awaiting push and suggests `$wf submit`;
it is not remote completion and does not unblock dependents. Existing explicit
publication authorization may continue to submit; run itself grants no push.

## Runner loop

1. Read the current `STATUS.md` and `TASKS.md`, select one safe next action,
   and run the mapped phase skill before acting.
   For Codex, execute the lifecycle's usage-entry helper as the phase entry, and
   its exit and collection actions at each terminal outcome, including retries.
2. After each phase/task, record evidence and reread STATUS.md/TASKS.md. Apply
   `../_shared/consent-policy.md#ui-approval` before starting or resuming UI
   implementation, including newly discovered UI effects.
3. Select the proved event from the Transitions table in the lifecycle contract.
   Run its next phase immediately unless it says stop. Full discovery completes
   through `$wf plan <slug>`, then `$wf implement <slug>`; light uses its existing
   task. Implementation may schedule independent ready tasks under the parallel
   policy; unfinished blocked tasks cannot enter final verify.
4. Verify owns conditional simplify. Review continuation owns the pre-dispatch
   per-axis coverage plan. Await the complete review barrier, then fix confirmed
   blockers as one batch. Keep independent review and the bounded correction
   exception. Never fix while any required pass is running.
5. Apply lifecycle cycle/attempt accounting once, preserving it on resume.
   Incomplete/invalidated reviews stop this invocation; optional recommendations
   do not cause a fix cycle. Follow recorded human verdicts and risk acceptance.
6. Readiness immediately continues to integration for this registered task.
   Check binding changes follow the table's verify/discovery return rule.

## Terminal states

For the current registered task, a passing readiness check proceeds directly to
`$wf integrate <directory-key>`. Autonomous task approval authorizes the local
squash commit, configured target update and check-owned closeout under the
integration and consent contracts; do not request a separate command launch.
Follow that contract through completion or its stated stopping and recovery
conditions; report the exact outcome and next action. Current tasks use their
checkout reservation. On ordinary isolated integration contention,
follow the agent-serviced FIFO wait in the integration contract and
continue automatically after acquisition. Only timeout/cancellation ends waiting
ready-to-integrate; never consume a waiting worker slot. Do not clean review
evidence outside the integration closeout. On resume, route a ready task or its
unfinished integration through `$wf integrate` and its recovery rules.

For legacy tasks, only finish the response when the feature is archived by a ready or explicitly
accepted non-blocking-risk `$wf check`,
or when a Tier C action, missing product input, conflicting task files, likely
secrets, or the retry limit stops safe progress. Report the exact terminal
state and next action. The run itself grants no remote publication consent.
When publication is already authorized for this repository, continue through
the authorized submit operation; otherwise stop at that consent boundary.
