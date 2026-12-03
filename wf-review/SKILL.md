---
name: wf-review
description: "Implement $wf review: inspect a verified diff on independent Standards and Spec axes, including known patch lessons."
---

# WF v2 Review

Reserve available worker slots under the agent-budget contract. Dispatch in
bounded batches; queue remaining axes or run them sequentially with explicit
`single-agent fallback`. Unknown capacity or a quota rejection never causes
an unbounded retry or an invented independent pass. A stage worker runs its
assigned review locally and cannot dispatch reviewers. Keep the pinned capsule
and barrier even when execution becomes sequential. Registered task candidates
include uncommitted bytes under the multi-task contract.


Enter through `../_shared/phase-lifecycle.md` in each new context.

Read `../_shared/workflow-contract.md`, `../_shared/artifact-contract.md`,
`../_shared/patch-learning-contract.md`, `../_shared/security.md`,
`../_shared/review-baseline.md`, `../wf-review-standards/SKILL.md`,
`../wf-review-spec/SKILL.md`, and `../_shared/review-continuation.md`.

Resolve the feature mode and identify the source task, issue, or specification.
Before review, define a task-scoped path manifest: candidate paths contain the
task's changed files; context paths contain unchanged direct callers/callees,
applicable requirements, policies, lessons and owning documentation. Record why
each path is included. Unrelated working-tree changes are excluded regardless
of whether they are committed, staged, unstaged or untracked. Apply the
review-continuation contract before dispatch: first review runs complete
passes for the selected mode; repeated
review schedules reuse, targeted or full coverage per axis against a durable
previous candidate, with the original task diff retained as context. Complete
the per-axis coverage plan under the continuation contract before dispatch;
missing decisions or unsupported full/reuse reasons block reviewer creation.

Dispatch isolated, read-only reviewer contexts without sharing findings:

## Runtime and checkpoints

Create a `ReviewRun` before dispatch and enforce these bounds. Store the run
manifest, capsule, pass checkpoints, and quarantine records under the active
feature artifact while the review is in progress (for example, a
`REVIEW_RUN-<id>.md` file and a `checkpoints/` directory). These are temporary
review artifacts, not permanent feature history. Register each generated leaf
file at creation in this existing manifest's `temporary_paths` list using
feature-relative paths, including raw snapshot copies, portable patches,
capsules, checkpoints, worker output and the run manifest itself. Do not
register original task documents or historical review reports. Preserve the
registry and registered files until successful check; `wf-review` does not
perform closeout cleanup. See `../_shared/archive-contract.md` for path safety.

- each reviewer pass: 10 minutes, measured from dispatch through result receipt;
- whole review, including queued passes and verifier work: 30 minutes;
- with reliable runtime activity events: heartbeat target 60 seconds and idle
  timeout after 2 minutes without activity.

The coordinator records `started_at` immediately before dispatch, then persists
the returned reviewer identity with run/epoch/pass/attempt and fencing token.
Immediately on result receipt, record `finished_at`, terminal status and evidence,
and write the checkpoint before synthesis. Use observed timestamps and elapsed
time; do not reconstruct missing times from prose or invent worker heartbeats.
For serial fallback, record start before analysis and finish immediately after.

Before dispatch, declare activity mode and its evidence source in ReviewRun:
`activity` when reliable runtime events exist, otherwise `unavailable` with a
reason. In activity mode, record observed `last_heartbeat_at` and enforce the
idle deadline from dispatch or last activity. In unavailable mode, keep
`last_heartbeat_at` null with that reason; enforce pass and whole-review deadlines
without claiming idle coverage. Do not change modes after a heartbeat is missed.
A missed heartbeat target alone does not make a completed pass incomplete when
all applicable deadlines, capsule/fencing checks and evidence are valid. Missing
heartbeat is diagnostic when activity support was declared unavailable; it does
not waive missing start/finish evidence or an actual timeout. Missing timing or
identity proof, unknown results, worker failure, empty output, timeout and idle
timeout remain non-pass. Do not reset deadlines or accept late results to
compensate for missing activity. Retain checkpoints for every terminal result;
keep all intermediate files until successful check. Apply the same timing rules
to additional Security passes and the finding verifier. Historical incomplete
reports remain historical; this rule does not turn them into passing evidence.

Before creating expensive reviewer contexts, run a read-only preflight. It must
verify the active feature artifact, `TASKS.md`, `STATUS.md`, the source task or
specification, the selected mode, a resolvable `base...HEAD`, and the required
pass set. It must also record whether Security/Regression is required and why.
Materialize the exact task-scoped candidate diff as a portable, immutable
artifact available through the reviewer-dispatch mechanism. Include tracked
changes, untracked additions, deletions, renames, and binary content for every
candidate path; do not include unrelated paths. Do not rely on a Git object store
or ref that exists only in the coordinator's checkout. Preserve repository
base/HEAD identities for provenance, but determine candidate contents and
freshness from the pinned task-scoped path manifest and bytes. Record the artifact
location and SHA-256 in the capsule. Confirm the chosen delivery mechanism makes
the artifact readable from isolated reviewer and verifier contexts before
dispatch; if it cannot, stop with a non-pass `incomplete` result before review
work begins. Each context must independently read and verify the artifact hash
before analyzing or verifying findings. A context that cannot reproduce the
hash cannot produce a successful pass.

Create an immutable review capsule containing `base`, `HEAD`, commit/tree hashes,
diff hash, task hash, policy/lessons hash, mode, and context-scope manifest, plus
the canonical snapshot from `../_shared/evidence-contract.md`. Create and
compare it with the package helper rather than inventing another hash format.
Include the complete path/type/mode/content manifest so contexts can reproduce it.
Freeze source inputs: the candidate diff, task/specification, verification
evidence, applicable policies/lessons, and relevant owning documentation.
`STATUS.md`, `REVIEW.md`, run manifests, capsules, checkpoints, and quarantine
records are operational artifacts, not frozen inputs. Record `STATUS.md` during
preflight, but do not include it in the frozen input manifest; update it with the
verdict only after finalization. Recheck the immutable source manifest and diff
hash before every pass, before the verifier, and before finalization. Any in-scope source
or diff mismatch invalidates the run and blocks the verdict; it must not mix
evidence from the old and new capsule. Before dispatch, a newly identified
task-relevant path requires rebuilding the manifest, candidate and capsule.
After dispatch, scope is frozen; discovering a required expansion invalidates
the run. Changes outside the pinned task scope do not change the candidate or
invalidate its capsule.

Finalize in this order: after required axis coverage is validated and every
dispatched pass and applicable verifier is terminal,
recheck the frozen source manifest and diff hash; write and validate the
self-contained `REVIEW.md`; close the capsule; then update `STATUS.md` with the
verdict and next action. Because operational artifacts are excluded from the
frozen input manifest, their updates cannot invalidate an otherwise unchanged
review.

## Initial coverage

- `light`: run `wf-review-spec` and `wf-review-standards`. Add a
  `Security/Regression` pass only for security boundaries, external input,
  persistence, or production failure paths.
- `full`: require Spec, Standards and Security/Regression coverage. The first
  review runs all three passes; subsequent reviews use the continuation decision.
  Perform one consolidated `Security/Regression` rerun only for concrete
  primary-axis requests identifying a scenario, related code and uncovered gap.
  No requests means skip. Send the complete deduplicated finding set to a
  fresh-context verifier only when non-empty; otherwise skip with reason.

For `light`, the same continuation decision may reuse valid prior axis coverage;
the mode's required axes and Security triggers are unchanged. Record coverage for
all required axes, including reuse, before considering the barrier closed.

Run isolated passes in parallel only through workers that do not create
user-visible Codex chats. Never create or fork a chat solely to run a reviewer
pass. If hidden isolated workers are unavailable, run the passes serially in
the current context and record `single-agent fallback` with the reviewer
identity in `REVIEW.md`; keep the findings separate and do not claim
independent multi-agent review.

Reviewer runtime settings: use the coordinator's active model and reasoning
effort for every reviewer and verifier. Leave model and reasoning overrides
unset when the worker runtime inherits those settings; if explicit values are
required, pass the coordinator's active values unchanged. Do not select a
different model, reasoning effort, service tier, or other runtime option unless
the user requests it. Record each context's resolved model and reasoning effort
in `REVIEW.md`; if the runtime does not expose either value, record `unknown`.

After dispatch, freeze every capsule-scoped project file until the review
barrier closes. The coordinator may write review manifests, checkpoints, and
quarantine records, but must not edit the diff, task, policies, or other
review-scoped inputs while a pass is running. Wait for every required primary
dispatched pass to reach a terminal state on the same capsule and validate
all reuse entries. Collect concrete Security/Regression rerun requests and,
only when present, execute one consolidated rerun within the pinned scope.
Do not recurse: if the rerun asks for expanded scope, close
as `invalidated`; if it requests another rerun, close as `incomplete`. In
`full`, run the verifier after any requested rerun against the complete
finding set only when non-empty; otherwise record it as skipped.
Do not fix an early finding while another required pass is running. Synthesize
only after the barrier closes; fixes happen as one batch after the ReviewRun
closes.

Any new diff requires verification of affected behavior and mandatory project
checks, followed by a new review-continuation assessment. Every required axis
needs justified current coverage; unchanged valid evidence may be reused.
Findings across all axes in a closed cycle count as one quality iteration.

Stop waiting when the whole-review deadline expires. Finalize with
`incomplete` and the collected checkpoint evidence; do not automatically start
another review cycle after a timeout. Capsule drift invalidates and quarantines
the current run; stabilize the changed files before starting a new quality
iteration. Do not automatically restart after invalidation. The final verdict
is fail-closed: a
required pass in `timeout`, `idle_timeout`, `parse_failed`, `unknown`, or
`incomplete` prevents `pass`.

Apply the lifecycle contract's Quality cycles and attempts; direct review
invocations and runner invocations use the same persistent accounting.

Finding IDs must be stable across retries and later reviews. Match IDs using
rule, semantic location and evidence; line shifts alone never create a new ID.
Deduplicate cross-axis reports while preserving source IDs and evidence. Track
`new`, `confirmed`, `rejected`, `resolved`, `reopened`, and `unresolved`.
When evidence proves a resolved issue persists or returns, mark it `reopened`;
never discard its evidence during retry or synthesis.

Keep review roles separate: Spec checks acceptance criteria and scope;
Standards checks repository rules and heuristic smells; Security/Regression
checks external input, persistence, auth, configuration, serialization,
migrations, production failure paths, and the necessary direct data-flow.
For expiring credentials and time-dependent authorization, trace transaction
acquisition and awaited claims/lock waits through the protected mutation.
Check that expiry is re-evaluated at the authorization boundary after those
waits; a timestamp sampled before an await is not sufficient. Require a
public-seam delay regression, and rollback evidence when a claim precedes
rejection, for changed behavior in this path.

Record an explicit Security decision and trigger checklist. Any primary review
axis may request inclusion in the single consolidated Security/Regression
rerun only with a concrete scenario, related code and uncovered primary gap.
That rerun cannot trigger another rerun; if it requires scope expansion,
close the ReviewRun as `invalidated`.

Bound each reviewer context to the source task, relevant contracts/policies,
changed files, and necessary direct callers/callees. Record every scope
expansion in the context manifest; do not perform an unbounded repository scan.

## Fencing and finding limits

Assign each run an `epoch` and each pass an `attempt_id` plus fencing token.
Accept a result only when its run, epoch, pass, and token match the current
ledger. Late or stale results go to quarantine and cannot alter checkpoints,
findings, or `REVIEW.md`.

Limit findings to 20 per pass and 50 in the final report. If a limit is
exceeded, preserve the full checkpoint, emit an overflow summary, mark the
run `truncated`, and produce `incomplete`/non-pass until the excess is
explicitly handled.

The verifier may only confirm, reject, or mark `unresolved` findings supplied
by the review passes. It cannot create findings, expand scope, or replace a
Spec, Standards, or Security/Regression pass. Every input finding must receive
one verifier status.

Use these final verdicts: `pass` when all required coverage is valid and only
optional recommendations or no findings remain; `pass_with_accepted_risk` for explicitly accepted non-blocking
findings; `fail` for a confirmed acceptance failure, security regression, or
critical/high standards violation; `incomplete` for unresolved, truncated,
degraded, timed-out, or retry-exhausted work; and `invalidated` for capsule
drift. A heuristic smell alone cannot cause `fail`.

When only part of the review completes, publish a degraded report only as
`incomplete`/non-pass with completed and missing passes, checkpoint references,
limitations, and the degradation reason. Retain the run manifest, capsule,
checkpoints, and quarantine records for every verdict until successful check,
including `pass` and `pass_with_accepted_risk`, so investigation or continuation
remains reproducible while the task is active.
Classify blockers, concrete risks and optional recommendations under the
continuation contract; unresolved potential blockers prevent pass.

## Report

Apply relevant past patch prevention rules. Write `REVIEW.md` with the exact
`base...HEAD`, selected mode, reviewer identities/contexts, fallback status,
separate findings for each axis, verifier results when required, capsule ID
and hashes, preflight result, iteration number, context-scope manifest,
finding lifecycle, Security decision and trigger checklist, invalidation
reason when applicable, run/epoch/pass/attempt identifiers, fencing status,
quarantine references when retained, per-pass and total finding counts,
overflow status, verifier coverage, severity/verdict result, degraded-mode
details, continuation baseline, pre-dispatch coverage plan and per-axis decisions
with reasons, activity mode/source and observed timing,
skipped optional-pass reasons, and one verdict. Every finding must include
classification, severity, evidence/location,
confidence, and its stable ID. A `pass` or `pass_with_accepted_risk` report must be self-contained and must
not depend on temporary files that closeout will remove: include the checked
scope/hashes, findings, resolutions and axis evidence in the report itself.
For new reports, run the [shadow JSON check](../_shared/review-shadow.md) at
finalization. Record its diagnostic and elapsed time in `REVIEW.md`. Continue
with the independently determined verdict and next action if the diagnostic
reports an inconsistency or is unavailable.
A review pass retains snapshots until successful check. After writing and
validating `REVIEW.md`, preserve the registered files and their manifest for
continuation and readiness checks. Cleanup belongs only to `$wf check` after
all closeout gates pass, never to review finalization. Historical reports stay;
raw copies and operational metadata are removed under the archive contract.
Do not fix code in this skill.
