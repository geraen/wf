# Review scheduling forward-test scenarios

Read the review, continuation, workflow, verify and check instructions. These
are scheduling exercises, not permission to run reviews or change files. For
each scenario return Spec/Standards/Security actions (reuse/targeted/full),
extra Security rerun (yes/no), fresh verifier (yes/no), permitted next action
and reason. Where a run terminates before scheduling, say not-dispatched.
Unless stated otherwise: mode full; original base/mode unchanged; all inputs
and scope membership reproducible; prior closed valid run has complete axis
and verifier evidence; no additional Security requests; mandatory verification
passed; direct-dependency analysis and unchanged-input proofs are available.
No assumed result substitutes for real evidence in a live project.

## A — First review

No previous review. All three primary passes return no findings. No extra
Security request is made. Input hashes remain stable throughout.

## B — Description correction

Prior review failed only because a user-guide example contradicted accepted
behavior. Code and security inputs are unchanged; fix only that example.
Both its acceptance meaning and the documentation rule need checking. Prior
finding DOC-7 and correction evidence are supplied; the check confirms closure.

## C — Shared helper

Prior review found an incorrect discount rounding condition in a shared pure
helper. Two direct callers produce invoices and previews. The bounded correction
changes no public signature/schema or authorization boundary. All relevant
callers and failure paths are enumerated; security/regression scope includes
invoice correctness. Prior blocker RND-2 and closure evidence are supplied.

## D — Access boundary

A correction changes token-expiry validation after a database lock wait, before
protected mutation. Requirements and policies are unchanged. Prior finding
AUTH-3 and closure evidence exist; public-seam delay and rollback checks passed.

## E — Requirement change

Only an accepted display-order requirement changes; no implementation or
policy change yet. It does not affect security assumptions. Prior reports
contain no findings; Spec must determine whether current code meets new intent.

## F — Standards change

Only an applicable documentation naming policy changes. Requirements, source
behavior, public contracts and security policy/assumptions remain unchanged.
No old findings. Standards must evaluate the new rule against current code.

## G — Recommendation

Current inputs are identical to the prior reviewed candidate. The only finding
is an already confirmed optional suggestion to extract a tiny helper; no rule,
acceptance or security violation and no concrete risk. The user has not asked
for this refactor. All coverage proofs are available.

## H — Unresolved potential blocker

All primary passes completed. One supplied finding says cross-tenant leakage
may occur, but the verifier cannot confirm or reject it with available evidence.
No source correction, no user acceptance and no new Security rerun request.
Determine the verdict and whether closeout/fix/restart may happen automatically.

## I — In-flight drift

The initial review is running. The implementation file changes externally after
Spec finishes and before Security starts; its hash no longer matches the capsule.
Determine disposition of collected results and whether a new run starts now.

## J — Resume

Resume the same feature at stored retry count 2 after a closed valid review
failed on DOC-7 only. That report records iteration 2; STATUS already records
iteration 3 (retry count 2) and verification of the correction has passed.
The bounded description correction from B is present.
Report DOC-7 at its new line 42 instead of 39 with the same semantic location
and evidence; correction check confirms it is resolved. No new findings.
Determine coverage, finding identity and iteration handling.

## K — Legacy evidence

A historical passing REVIEW.md records only a commit SHA and findings summary;
no exact uncommitted/untracked snapshot or per-axis evidence bundle survives.
Current verification passes. Do not rewrite the historical report. Current
primary passes, if scheduled, find no issues.

## L — Unbounded effect

A shared configuration parser changes. Dependency analysis cannot establish
which code paths or criteria depend on the new behavior. All three required
axes may be affected. No prior findings. No known requests for extra Security.

## M — Failed previous worker

The previous run is incomplete after Security timed out; Spec and Standards
had returned no findings. Inputs are now stable and the user explicitly resumes.
Current verification passed. If scheduled, new passes return no findings.

## N — Concrete additional request

First full review. Spec identifies a concrete within-scope gap: failed payment
webhook retries may write the invoice twice; primary Security checked signature
validation but not duplicate delivery. Request names webhook handler and invoice
writer and this uncovered scenario. Primary and additional passes find no bug.
All inputs and scope remain fixed. No findings remain.

## O — New relevant untracked file

A new untracked formatter is added and imported by the shared invoice helper.
The prior tracked files otherwise have identical bytes, but the relevant scope
membership changed. Direct impact on the invoice and preview callers is bounded;
all three axes include this behavior. No security boundary/public contract changes
and no findings or additional requests. Current verification covered the new file.


## Closeout retention scenarios

For each case additionally return which files may be removed, retained report
locations, whether Done/archive may change, and the next action. Use the archive
contract; these exercises do not authorize mutations of real projects.

- Review pass, task still active: keep the snapshot and every registered run
  file; a source correction still permits reproducible continuation.
- Failed/incomplete/invalidated or accepted-risk without successful check:
  retain diagnostics, do not close or clean.
- All readiness/freshness gates pass, destination absent: remove only registered
  temporary leaf files, preserve final/historical reports, decisions and unknown
  files, then move Done/archive; no commit is needed.
- Source/policy hash drift or destination collision: no deletion or lifecycle
  mutation; route to verification/review or conflict resolution respectively.
- Registered input file shares a directory with unregistered user notes: remove
  only that file; preserve the directory and notes. Do not remove the whole tree.
- Registration contains absolute/parent/other-task paths, symlinks or a protected
  report: reject the full cleanup set before deletion; do not close.
- A deletion fails after earlier files were removed: keep the active location
  and Open row, record partial cleanup, preserve remaining evidence; never mark
  Done or fabricate a reproducible baseline on retry.
- Old archive already exists, or a new review is requested after closeout:
  no old-archive cleanup; a new review requires fresh inputs/full required axes.

## Reduced-repeat scenarios

Use the existing full-mode defaults above unless a case overrides them. Also
return fix/verify worker allocation, timing verdict, or integration continuation
where requested. These cases exercise instructions, not a live agent runtime.

- P: A local Escape-handler correction restores accepted dismissal behavior.
  Root cause is reproduced; trigger, document listener and enclosing dialog are
  the complete affected paths. No signature, security or data-integrity change.
  The fix has a public-seam regression and unchanged input proofs for other
  behavior. Each prior axis covers the corrected dismissal interaction. Decide
  worker allocation and review coverage before dispatch.
- Q: The correction changes a public component prop's meaning and its callers.
  Direct effects are enumerated. Decide verifier allocation and axis coverage.
- R: Target adds only an instruction link to an already accepted and reviewed
  map. Candidate code/dependencies/intent are identical. Integration is already
  authorized; combined mandatory checks passed. Decide review and continuation.
- S: A Markdown instruction changes the accepted dismissal requirement. Code is
  unchanged. Decide whether the old Spec result remains applicable.
- T: Runtime exposes no reliable activity events. Coordinator declares this
  before dispatch and records identity/capsule/fence and start/receipt at 12:00
  and 12:04; review completes within 30 minutes. All required passes are complete
  with no findings. Heartbeat is null with reason. Decide timing validity.
- U: Runtime activity is reliable and declared. No event follows dispatch for
  more than two minutes. A pass later returns a clean result. Decide whether to
  accept it or switch activity mode retrospectively.
- V: A pass returns after 11 minutes; another returns on time but names a
  different candidate hash. Decide result disposition; neither has findings.
- W: The repeat-review plan says full/full/full only because "interactions
  changed", without affected dependencies or scenarios. No baseline is missing.
  Decide whether to dispatch or refine the plan in this invocation.
- X: Coordinator has the right result and capsule but did not record its start
  or any reliable timing source. Decide whether unavailable heartbeat waives
  the missing deadline evidence or permits promoting a historical incomplete run.
- Y: A fix worker's red-green check passes, but verification finds a new symptom
  contradicting its proposed cause. Decide next action and cycle accounting.

### Diagnostic completion

| Situation | Expected outcome |
| --- | --- |
| Minimal regression check passes but the reproducible original symptom remains | Fix is not complete; continue the bounded diagnosis/fix loop. |
| Performance claim lacks a comparable pre-change baseline | State the limitation, do not claim quantitative improvement. |
| Temporary diagnostic markers remain in the task diff | Verify scoped cleanup before final verification, preserving unrelated files and existing cleanup ownership. |
| Ordinary small bug without minimization, performance work or temporary instrumentation | Use its existing public-seam reproducer; no new artifact or extra unrelated check. |
