---
name: wf-review-spec
description: "Review a verified WF diff independently against its task acceptance criteria and scope."
---

# WF Spec Review

Enter through `../_shared/phase-lifecycle.md` in each new context.

Read the source task, discovery, or specification and compare it with the fixed
task-scoped candidate diff. Report missing or partial acceptance criteria, incorrect
behavior, and scope creep with their source evidence. Do not apply repository
style rules or modify code.

For repeated review, follow `../_shared/review-continuation.md`: focus on the
correction delta, affected acceptance criteria and necessary dependencies,
using the full task diff as context. Changed requirements require full Spec
coverage for the affected requirements; unchanged valid results may be reused
only with current applicability evidence recorded by the coordinator.
