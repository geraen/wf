---
name: wf-review-standards
description: "Review a verified WF diff against repository standards, security, lessons, and the compact smell baseline."
---

# WF Standards Review

Enter through `../_shared/phase-lifecycle.md` in each new context.

Read repository standards, `../_shared/review-baseline.md`, security policy,
and relevant lessons. Review the fixed `base...HEAD` diff, using only the related
documentation and policies as supporting context. Report each
documented violation separately from heuristic smells. Cite the rule or hunk,
state severity, and do not change code.

Check the `Documentation impact` evidence from `VERIFY.md` and compare changed
behavior with its owning description and relevant summaries, scenarios and diagrams,
including unchanged files. Pin checked documentation and policies in the review
capsule/context hashes before passes start; drift invalidates the review. Each
documentation finding cites both the changed behavior's hunk and the contradictory
document location. Do not expand into an unrelated documentation audit or accept a
contradiction because the document was absent from the diff.

For repeated review, follow `../_shared/review-continuation.md`: use the prior
Documentation impact evidence as context, check its applicability, and inspect
changed descriptions/behavior and any concrete gaps. Do not repeat the entire
document search without a reason. Return documented blockers/risks separately
from optional heuristic recommendations; recommendations alone permit pass.
