---
name: wf-discussion
description: "Implement $wf discussion: resolve a real product or architecture trade-off with independent delivery, architecture, and risk perspectives."
---

# WF v2 Discussion

Enter through `../_shared/phase-lifecycle.md` in each new context.

Read `../_shared/workflow-contract.md`, `../_shared/consent-policy.md`, and
`../_shared/decisions-protocol.md`.

Use this only when alternatives have material trade-offs. When isolated reviewers
are available and delegation is permitted by higher-priority instructions, ask
three independent reviewers for delivery, architecture, and risk perspectives.
Otherwise notify the user of single-agent fallback and immediately examine the
three perspectives sequentially in the current context; do not simulate failed
dispatches or present the analysis as independent. Identify that fallback in the
decision record. Synthesize one decision, rejected alternatives, and consequences
in the feature decision record. Product choices remain with the user; never infer
acceptance from the fallback. Do not convene reviewers for an obvious choice.

For an active feature, require the workflow contract's decision gate and do
not repeat an accepted decision. Write the result to
`.gwf/artifacts/<slug>/DECISION.md`, keep `Phase: discovery` in `STATUS.md`,
and set its next action to `$wf discovery <slug>` so discovery resumes with
the accepted decision. If the gate does not qualify, make no decision record
and return the same discovery next action.
