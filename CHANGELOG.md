# Changelog

## Unreleased

- Record read-only shadow JSON diagnostics for new `REVIEW.md` reports against
  the frozen evidence and run ledger. Review and closeout decisions remain independent.
- Moved project workflow data to `.wf/` and removed the previous command alias.

## 2026-11-17 — GitHub Issues tracker

- GitHub Issues are canonical for GitHub projects; local projects keep the guarded backlog.
- Keep a generated Open/Done overview with explicit refresh and live issue identity/freshness.
- Migrate Open rows with resumable origin markers, legacy dependency proofs and preserved Git history.
- Local integration awaits publication; close Issues only after verified push to the recorded target.
- Preserve report archives, manual issue fields, local ownership and project push consent.

## 2026-11-10 — independent task workspaces

- Add bound task worktrees, hub-owned backlog and exclusive ownership/CAS helper.
- Add explicit local integrate with combined-candidate checks and recoverable check-owned closeout.
- Bound all delegation by runtime capacity; retain sequential fallback and legacy workflows.
- Keep task publication explicit and avoid duplicate integrated-task commits.


## Unreleased

- Pause started tracker tasks before implementation with `$wf backlog pause #N`
  and resume the same run through `$wf #N` or `$wf run #N`.

- Require checkout-local Node dependencies and check their resolved directories
  before installs and tests in WF worktrees.

- Isolate evidence test fixtures with their own Git repositories so unrelated
  metadata in a cloud temporary-directory ancestor cannot affect snapshots.
  Keep production tracking/ignore checks and corrupt-repository rejection intact.

- Read status/backlog with an existing read-only shared guard; preserve exclusive
  writers, contention and fail-closed missing/unsafe state.
- Distinguish runtime access errors from explicit approval denials; request narrow
  native permission for authorized operations only after side-effect/recovery checks.

- Require an installed Git and working tree with HEAD for every WF project
  command; add read-only preflight before project state access, without automatic
  initialization/commits. Preserve Git-backed legacy tasks and portable bundles.

- Consolidate lifecycle transitions and rule ownership, preserving registered and
  legacy behavior, review independence and existing consent/recovery gates.
- Add read-only schema-1 snapshot, compare and pending-operation observations;
  isolate per-task status errors and retain compatible direct discipline entries.
- Replace wording-based package guards with structural and behavioral checks;
  instruction scenarios remain necessary for semantic coverage.

- Require an evidence-backed per-axis plan before repeat review dispatch; retain
  bounded fix workers for verification while preserving independent review.
- Record review timing at dispatch/result receipt and use runtime-aware activity
  deadlines, without retroactively approving incomplete historical runs.
- Assess integration context changes before scheduling review and finish already
  authorized integration without intermediate permission stops.

- Retain raw review snapshots only until successful check. Register generated
  temporary paths in the existing run manifest; validate readiness and freshness
  before safe cleanup, then archive reports without copied source or compressed
  bundles. Preserve unknown files and all unclosed failure diagnostics. New
  reviews after closeout take a fresh baseline; existing archives are untouched.

- Keep full initial review; schedule evidence-backed reuse, targeted or full
  review after corrections. Preserve reproducible active-task review history and run extra
  Security/verifier passes only when justified; recommendations do not force fixes.

- Require concrete Documentation impact evidence in verification and closeout,
  checked against final behavior and accepted intent; include related unchanged
  documents and policies in verification/review fingerprints.

- Routed unresolved material trade-offs through discussion before or within
  discovery, without making discussion a required phase.
- Standardized the public command surface on one router with spaced
  subcommands such as `$wf discussion` and `$wf verify`.

## 2.2.0 — 2026-08-11

- Added Git-tracked archival outside the active artifact scan path.
- Added automatic reconciliation for Done v2 and completed legacy v1 artifacts.
- Added collision-safe completion moves to check and submit.

## 2.1.0 — 2026-07-18

- Removed the intermediate local issue tracker.
- Added a command to start an Open backlog item directly as a feature.
- Added backlog `in-progress` and automatic Done transitions.

## 2.0.0 — 2026-07-18

- Added adaptive light/full routing and local issue tracking.
- Simplified phase skills around shared v2 contracts.
- Added v1 artifact migration rules and read-only completed history.
- Added Standards/Spec review and proportionate verification.
- Added a stdlib package validator.
# WF migration

- Renamed the primary workflow command to `$wf`.
- Renamed internal modules to use the `wf-*` prefix and added composable engineering
  disciplines and shared contracts.

## 2026-11-01

- Run independent WF implementation tasks concurrently in per-task worktrees;
  scope readiness to declared paths while scanning all files for likely secrets.
