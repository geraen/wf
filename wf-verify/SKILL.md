---
name: wf-verify
description: "Implement $wf verify: check work against acceptance criteria using proportionate checks and one recorded verdict."
---

# WF v2 Verify

For registered tasks fingerprint the exact task candidate and canonical selected
task/dependencies: live Issue fingerprints on GitHub, guarded backlog rows for
the local backend under the tracker/multi-task contracts. Exclude unrelated hub
lifecycle edits and generated overview files. During integration verify the actual combined candidate over
the recorded target HEAD; report source and context drift before review reuse.


Enter through `../_shared/phase-lifecycle.md` in each new context.

For an active `full` feature, apply the full-mode stage delegation rule and
bounded correction exception in `../_shared/workflow-contract.md`, including
direct invocations. An eligible fix worker may also perform verify; this is
not independent verification and does not replace independent review.

Read `../_shared/workflow-contract.md`, `../_shared/artifact-contract.md`,
`../_shared/git-policy.md`, `../_shared/security.md`,
`../_shared/tool-policy.md`, `../_shared/review-continuation.md`, and
`../wf-simplify/SKILL.md`.

For a task with `prototype/PROTOTYPE.md`, verify the final implementation against
the accepted scenarios (including logic prototypes). For UI prototypes, verify
the normal screen and confirm the task's `/__prototype/t-{task_number}` route
and registration are absent. For both types, use the recorded inventory to check
that temporary source parts and stubs are gone and adopted code remains. For UI,
exercise the normal screen and confirm the temporary route no longer exposes
the prototype; a generic application fallback is not itself a prototype. Record any
browser limitation honestly. Unfinished source cleanup makes the verdict `fail`;
return through fix and fresh verification, not deletion at closeout. Remaining
artifact scratch files must not be source/check/context inputs to the final
candidate. Record prototype conformance and source-cleanup evidence in VERIFY.md
so check can assess readiness without rerunning these checks.

Check each acceptance criterion against code or a stated non-local limitation.
Run the smallest relevant build, test, lint, typecheck, API, or documentation
check; full-flow features run the project checks justified by their scope. Do
not stash or switch branches to invent a baseline.

When the repository exposes a dedicated integration-test command and its
project-provided test environment exists, run that command before classifying
integration coverage as skipped. Do not infer database availability from an
optional service manager or Docker Compose process list. Record a real
connection failure as a failed check; skip only when the test environment or
command is absent, or its guard rejects the configured test target.

Classify the initial checks as `pass`, `pass-with-risk`, or `fail`. Only after
an initial `pass`, call `$wf simplify <slug>` at most once per verify invocation,
passing the current source snapshot and successful check evidence. On initial
`fail` or `pass-with-risk`, skip simplify and record the reason.

Simplify owns the relevant post-change checks; reuse its commands and results
without rerunning the same checks. Reassess acceptance criteria against the
final code. A simplify `failed` result makes the final verdict `fail`, with
next action `$wf fix <slug>`; do not proceed to review. Do not call verify
recursively. Nested simplify does not consume a separate quality iteration.
Any other final `fail` also sets the next action to `$wf fix <slug>`.

Before the final verdict, run the repository's documentation-impact check against
the final code, including changes from simplify. Follow the changed behavior's
owning document and search related descriptions, examples and diagrams, including
unchanged files and repeated sections; do not audit unrelated docs or archives.
Compare them with source symbols/schema, behavior tests and accepted decisions.
Classify mismatches as stale prose, superseded decisions, target-state material,
or possible implementation regressions before resolving them.

For a candidate with UI effects, compare the final interface, including changes
from simplify, with the `UI approval` in `TASKS.md`. Record the approved mockup
reference, checked screens/states and conformance in `VERIFY.md`. A deviation
that can be corrected within approval follows the normal fix loop. Missing
approval or a proposed change to the approved result routes to `consent-required`
under `../_shared/consent-policy.md#ui-approval`. Do not advance to review on
either outcome until verification passes.

Write `Documentation impact` in `VERIFY.md` using the artifact contract: changed
behavior, owning document, other descriptions checked, evidence, updated files,
intentionally unchanged files with reasons, and `pass`, `fail`, or `not-applicable`.
`not-applicable` requires a concrete behavior-preserving explanation; a generic
“docs checked” statement is insufficient. An unresolved contradiction makes
documentation impact `fail` and the final verification verdict `fail`.

After any source change, mark previous review evidence stale in `STATUS.md`
and require a new review-continuation assessment; preserve the historical
`REVIEW.md` and previous candidate bundle before replacing evidence. A final `pass`
sets the next action to `$wf review <slug>`; a final `pass-with-risk` records
the risk and its required acceptance before continuing.

Write `VERIFY.md` for the final source snapshot with commands, results, skipped
checks and reasons, simplify outcome/reason/changes/post-change checks, and one
verdict: `pass`, `pass-with-risk`, or `fail`. Record the checked source scope and
paths and a source snapshot fingerprint: a content hash of their paths and contents,
including relevant untracked files and additions/deletions. Cover the active
task's checked source scope and necessary direct callers/callees; exclude WF
reports and generated check outputs. Recompute it after any source change.
Include checked documentation and relevant policy files in that same fingerprint,
even when unchanged. Changes to checked code, documentation or policies invalidate
prior verification/review evidence; mark it stale and require verify/review again.

For corrections after review, compare the last reviewed candidate with final
code (including simplify changes). Verify affected behavior, necessary direct
callers/callees, regression paths and all mandatory project checks. Reuse
unchanged check evidence only when inputs, environment assumptions and scope
remain applicable; never skip a required project command. Assess documentation
impact for changed behavior using prior checked context where still valid;
record current evidence and do not repeat unrelated searches. Source drift
requires a new review decision, not automatic full reruns of every axis.
Before reviewers are created, the coordinator completes the pre-dispatch coverage
plan in ReviewRun under the continuation contract. Do not create a new verifier
solely to repeat checks already performed by an eligible fix/verify worker.

Before the final verdict use snapshot from `../_shared/evidence-contract.md`
for the final candidate/context and embed its JSON once in VERIFY.md. Rebuild
current scope membership before comparing earlier evidence.
