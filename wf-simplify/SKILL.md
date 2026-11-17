---
name: wf-simplify
description: "Implement $wf simplify: simplify a substantial verified full-flow diff without changing behavior."
---

# WF v2 Simplify

Enter through `../_shared/phase-lifecycle.md` in each new context.

Read `../_shared/workflow-contract.md`, `../_shared/artifact-contract.md`, and
`../_shared/consent-policy.md`.

Limit changes to the active task's diff. Read necessary direct callers/callees
before editing; do not expand into repository-wide cleanup.

When called by verify, accept its initial `pass` evidence for the current source
snapshot; a finalized `VERIFY.md` is not required yet. For standalone use,
require `VERIFY.md` with verdict `pass` and a source snapshot fingerprint that
matches the current checked source paths and contents, including relevant
untracked files and additions/deletions. Recompute the checked source scope's
path membership, not just the files listed in the old report. Missing or
mismatched evidence returns `skipped`: stop without code changes and set the next action to
`$wf verify <slug>`. An old report without a fingerprint is insufficient.

Skip light work and small diffs unless a concrete duplication or unnecessary
abstraction exists. For full work, assess whether the diff is substantial;
do not introduce a numeric size threshold. Look for duplicated code,
speculative generality, middle men, unnecessary dependencies, and avoidable
complexity. Every change must remove a concrete source of complexity; cosmetic
rearrangement alone does not qualify.

Apply only mechanical, behavior-preserving changes that can be immediately
verified. Report suggestions for changes that alter behavior, public contracts,
or architecture. Dependency removal is a suggestion unless explicit permission
already covers it under the consent policy.
Preserve input validation, security controls, failure handling, and accessibility
requirements.

Run at most one simplification pass per invocation. Finding no useful change
is a valid outcome. Simplify owns the relevant post-change checks: rerun them
after an applied change and return their commands and results to verify. Do not
call verify recursively. On a failed check, stop and return `failed`; do not
automatically roll back or continue simplifying.

Return `skipped`, `unchanged`, `changed`, or `failed`, with the reason, applied
changes, and check results. `skipped` means ineligible or missing current pass
evidence; `unchanged` means inspected with no useful change; `changed` means
changes passed their checks; `failed` means a post-change check failed or could
not confirm the changed behavior. Do not create a separate simplify report.

After any source change, previous verify/review evidence is stale. Inside
verify, return that fact for the caller to record. For standalone use, record
stale evidence in `STATUS.md`, preserve historical reports, and set the next
action to `$wf verify <slug>`, even on failure.

Use compare from `../_shared/evidence-contract.md` for new snapshot formats;
its inputs include freshly recomputed scope membership. Old valid evidence
retains its existing checks and is not invalid solely due to representation.
