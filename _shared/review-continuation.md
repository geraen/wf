# WF Review Continuation Contract

Registered tasks additionally follow `multi-task-contract.md`: pin their exact
candidate tree, not only branch HEAD, and canonical selected-row workflow evidence.
On integration compare against the candidate assembled over the current target;
reuse prior axes only with scope/context proof. A clean textual merge alone is
not a passing verification or review. All dispatch follows `agent-budget.md`.


Use for review preflight, repeated review, and review freshness checks. This
changes review scheduling, not light/full classification or mandatory project
checks. The coordinator records the decision before dispatch.

## Active-task baseline

Keep the task's original comparison base and the exact task-scoped candidate
snapshot from the latest closed, valid review. HEAD alone is insufficient:
preserve raw bytes, normalized paths, additions/deletions, renames, modes,
symlink targets and binary content for task-relevant committed, staged, unstaged
and untracked inputs. Pin candidate paths separately from supporting context
paths; context files inform review but are not candidate changes unless changed
as part of the task. Exclude unrelated working-tree paths from the candidate and
freshness calculation.
Include task/specification, policies/lessons, owning documentation, verification
evidence, per-axis scope and evidence, findings and their outcomes. Exclude
operational review files from the source snapshot. Recompute scope membership,
not only hashes of previously listed paths, so new relevant files are detected.

Before replacing REVIEW.md or its baseline, preserve the prior self-contained
report and its immutable input bundle under
`.gwf/artifacts/<slug>/review-history/<run-id>/`. At finalization, preserve the
current report and input bundle there for the next review, even after pass.
Use existing artifact/hash tooling; do not add a service or dependency. Do not
copy ignored/private inputs outside declared review scope. These raw bundles
remain available until a successful `$wf check` closes the task, including
after review verdict `pass`. Register each generated file in the existing
ReviewRun manifest's `temporary_paths` list at creation, following the cleanup
contract in `archive-contract.md`. Include original base, candidate hash, path
manifest, input bundle location/hash, mode, axis scope and results in each
history entry while the task is active.

Successful check removes registered raw bundles and operational review files
before archival; it preserves self-contained final and historical reports.
Do not compress snapshots as a substitute for cleanup. An archived report is
historical evidence, not a reusable candidate baseline. A new review after
closeout requires a fresh snapshot and full coverage of the required axes.
Under this boundary, ordinary review never reads `.gwf/archive/`; preserve old reports and do not
migrate existing archives.

Compare original base to the current candidate for whole-task context, and the
previous candidate to the current candidate for correction review. Bind both
comparisons, prior evidence and the decision below into a NEW current capsule;
never relabel the old capsule as current. Changed source makes the old aggregate
verdict stale until this assessment and the required work finish.

An initial review or mode change, missing/corrupt snapshot, unreproducible hashes,
or an incomplete/invalidated prior run requires a full review of every required
axis. A changed repository base alone does not require full coverage when the
task-scoped candidate and relevant requirements, policies, dependencies and
assumptions are unchanged, and prior axis evidence remains applicable. Record
base movement as provenance and justify reuse per axis. If scope membership or
applicability cannot be established, perform full review for the affected axes;
if impact cannot be bounded, perform full review for every required axis. A valid closed fail may supply successful axes
and the complete finding set; an axis without complete valid evidence cannot
be reused. Do not reuse a result from an open run, timeout or failed worker.
If the current candidate cannot be materialized, stop incomplete instead.

## Per-axis decision

Record `reuse`, `targeted`, or `full` for Spec, Standards and any required
Security/Regression axis, with previous run ID, input changes, affected paths,
direct callers/callees, evidence and reason. Record Security inclusion/exclusion
separately; full mode still requires coverage of all three axes.

Before dispatch, write a coverage plan in the existing ReviewRun manifest for
every required axis: action, previous run/candidate (or no valid baseline),
changed inputs and direct dependencies, evidence and reason. Bounded corrections
default to targeted coverage for affected axes; use reuse for unaffected axes
only with applicability proof. A full action must identify changed requirements,
applicable policy/public contracts, missing or invalid baseline evidence, or
specific consequences that cannot be bounded for that axis. "Interactions
changed" alone is not an explanation: name the affected paths and scenarios
and why targeted coverage cannot establish them. Missing decisions or generic
full/reuse reasons block dispatch; the coordinator completes the assessment
in the same invocation without requesting new product approval. Initial review
and invalid-baseline rules above still require full coverage. Preserve this
pre-dispatch plan in REVIEW.md so check can validate its completeness.

Choose the strongest applicable action for EACH axis:

| Evidence or change | Decision |
| --- | --- |
| Requirements or accepted intent changed | full Spec for the affected requirements |
| Applicable policy/standards changed | full Standards for the affected rules; full Security/Regression if security policy changed |
| Authorization/security boundary changed | full Security/Regression, plus targeted Spec and Standards for changed behavior/code |
| Shared schema or public contract changed | full Spec and Security/Regression when required; at least targeted Standards |
| Consequences cannot be bounded, or prior axis evidence is insufficient | full for every potentially affected required axis |
| Bounded code or behavior correction | targeted for affected criteria, rules, regression paths and existing findings |
| Documentation-only correction preserving accepted behavior | targeted Spec and Standards consistency checks; reuse Security only if its inputs and assumptions remain valid |
| No relevant input, dependency, assumption or finding changed | reuse only with a recorded evidence-backed reason |

Targeted review checks the correction delta, closes prior findings, and traces
necessary direct callers/callees and failure paths. It is not a changed-lines-only
review. Expand to full for affected axes when impact cannot be bounded. Keep
the original task diff and criteria available; do not restart analysis of
unchanged areas without a reason. Unchanged local bytes alone do not prove
reuse when a shared dependency, requirement or policy changed. If a new scope
need is discovered after dispatch, apply existing capsule-drift/scope rules;
do not silently expand a frozen run or restart it automatically.

Reuse is an explicit current-run coverage entry with prior evidence/hash and
current applicability proof, not a new worker pass. Worker identity and timing
remain attributed to the original pass; heartbeat/attempt fields for reuse are
not-applicable with a reason. Only newly dispatched passes need new timing,
activity-mode evidence and checkpoints under `../wf-review/SKILL.md`. A review
barrier requires valid coverage for every required axis and terminal results
for all dispatched passes.

## Additional passes and findings

Run the single consolidated Security/Regression rerun only when at least one
primary axis supplies a concrete scenario, related code, and an uncovered gap
in primary coverage. No requests means skip and record the reason. Merge
requests within pinned scope; a generic request to look again is insufficient.
Existing scope expansion, timeout and no-recursion limits still apply.

In full mode run the fresh-context verifier only when the deduplicated finding
set is non-empty; otherwise skip with reason. It receives all retained and new
findings, including optional recommendations and closure evidence for prior
blockers; previous confirmation does not waive this current full-mode verifier.
It may confirm, reject or mark unresolved, but cannot invent findings. Preserve
original axes' independent output before deduplication and synthesis.

Deduplicate the same root issue across axes, preserving source IDs, locations
and evidence. Match findings by rule, semantic code location and evidence;
line-number shifts alone do not create a new ID. Keep the original stable ID
when the same issue moves. Reopen a resolved finding only with evidence that
the problem persists or returned; do not erase rejected/resolved history.

Classify findings as blocker, concrete non-blocking risk, or optional
recommendation with a rule/evidence-based explanation. A required rule or
acceptance failure cannot be downgraded to a recommendation. Optional
recommendations do not block pass and do not trigger fix. Concrete risks
require explicit recorded acceptance for pass_with_accepted_risk. Confirmed
blockers fail; unresolved potential blockers or risks make the verdict
incomplete. A clean result or optional recommendations alone permit pass once
all required coverage and verification evidence are valid.

## Resume and completion

Preserve finding lifecycle and use `phase-lifecycle.md` for cycle/attempt
accounting, including resumes and direct phase calls. Address confirmed blockers in one fix batch after the barrier closes, then run
verify for affected behavior and mandatory project checks before this review
assessment. No fix batch is required for recommendations alone. Keep all
runtime-aware activity/deadline, fencing, quarantine and immutable-source
safeguards. Historical incomplete runs are not retroactively promoted to pass.

Check validates the current candidate, coverage decisions, baseline references
and evidence completeness, including checked documentation/policies. It does
not repeat semantic review. Reports predating this contract remain historical;
when needed as a continuation baseline without a reproducible snapshot, use a
full review instead of rewriting them.

For new runs use `evidence-contract.md` snapshot/compare for exact input
identity; applicability of prior axis evidence remains a semantic assessment.
