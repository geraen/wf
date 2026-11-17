---
name: wf-research
description: "Investigate a WF design or implementation question with primary sources and a cited local note."
---

# WF Research

Enter through `../_shared/phase-lifecycle.md` in each new context.

For an active `full` feature, apply the full-mode stage delegation rule in
`../_shared/workflow-contract.md`, including direct invocations.

Research is an internal operation invoked by the calling WF stage, not a public
`$wf research` command. The caller supplies one question, scope, source task
and return point. Return a concise answer, source links, uncertainty and any
blocker to that caller; the caller records the result and next action in its
own artifact and continues its stage. Respect the caller’s authorized scope and
write boundaries. Do not create a feature or change phase merely for research.

Use primary sources: official documentation, source code, specifications, or
first-party APIs. Return a concise cited note to the caller; save it in a project research
location only when a concrete consumer and the caller’s authorized write scope
require it. If permitted and no convention exists, use `docs/research/`. Distinguish facts from
inferences. Research informs discovery and decisions; it does not replace the
user's product choice.
