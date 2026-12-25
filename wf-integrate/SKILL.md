---
name: wf-integrate
description: "Implement $wf integrate: locally integrate one ready registered task into its target, verify the combined result, and finish check-owned closeout without push or PR."
---

# WF Local Task Integration

Enter through `../_shared/phase-lifecycle.md` in each new context.

The lifecycle entry resolves ownership and consent. Read
`../_shared/git-policy.md` and `../_shared/security.md` before candidate preparation.
Read the applicable operation in `../wf-check/SKILL.md` for prepare/finalize;
load `../_shared/archive-contract.md` before journal/cleanup/archive work.
At combined checks invoke `../wf-verify/SKILL.md`; assess
`../_shared/review-continuation.md` before any review reuse and load
`../wf-review/SKILL.md` only for required review work. Do not preload all stages.

A direct `$wf integrate <backlog-id|directory-key>`, `$wf run`, or an autonomous
task approved under `../_shared/phase-lifecycle.md#execution-intent-and-continuation`
authorizes that task's local squash commit, conditional target update and
check-owned closeout. An autonomous caller invokes integration itself after
readiness; it does not need a separate user command.
It never authorizes push, PR creation, remote branch changes, deleting task
worktrees/branches, stashing or overwriting user changes. Do not interpret a
legacy unregistered task as permission to register or relocate it; report that
its existing check/submit workflow remains available.

Within an already authorized integration, continue through applicable checks,
publication and closeout in the same invocation. A successful intermediate step
or a context-only change is not a reason to return control or request the same
permission again. Stop only for a concrete failed gate, consent boundary,
conflict, ownership/input drift or exhausted quality budget, recording evidence
and the exact next action. `$wf run` invokes this same integration process after
a passing readiness check or when resuming its current ready task.

## Current checkout

If the resolved binding has `location: current`, follow
[Commit and close](../_shared/current-checkout.md#commit-and-close) instead of
the isolated procedure below. Use the same readiness, scope, security, tracker,
and exact-journal recovery checks. Reuse the current invocation's two locks
or claim them for the exact run. Check still owns PREPARE and FINALIZE. The
reservation replaces the FIFO ticket and the combined candidate is built in a
temporary index.

## Resolve and serialize

1. Resolve task identity and its registry binding BEFORE requiring Open state
   or active artifacts. Resolve numeric IDs uniquely across canonical Open AND
   Done rows, never by directory search. Check only its exact integration and
   closeout journal paths. A proved completed transaction with the registry's
   completion receipt takes the read-only no-op path. A historical completed closeout with
   no receipt and no remaining original ownership is also a read-only no-op.
   If its original locks remain, resume step 14 under that ownership, including
   after `finish`; an unfinished transaction takes recovery even if the row is already Done
   or active artifacts have moved. A Done row without proof blocks; never infer
   success. For a NEW transaction only, require Open/in-progress, matching
   task-worktree/target, non-empty active artifacts, `ready-to-integrate` and
   current passing verify/review including accepted non-blocking risks. Use
   read-only resolution before entering the queue; do not mutate task artifacts
   without owning the task resource. Recovery retains proved existing ownership
   under its current journal; never release an unfinished transaction to queue it.
2. For a new integration, use the [FIFO waiting procedure](#fifo-waiting) below.
   It atomically acquires `integration` and `task-<directory-key>` with one token.
   The registry supports one hub/target; this serializes publication, not task
   implementation. After acquisition, reread the task's status, row, source and
   verification/review fingerprints and current target HEAD. Recheck readiness;
   a changed source or requirement returns to verify/review, never publishes
   the pre-wait candidate. Preserve user authorization within its agreed scope.
3. Check for this task's exact hub `.wf/integrations/<directory-key>.md` and
   `.wf/closeout/<directory-key>.md`. Reject symlinks and unsafe ancestors. If
   either indicates an unfinished transaction, use recovery below, not a new
   commit. An unfinished integration for a different task is reported by the
   persistent resource lock; never scan all journals or steal its lock.
4. Record target HEAD and require the hub still has the recorded target checked
   out. Reject unmerged entries, staged user changes, and dirty tracked source
   files. Preserve unrelated untracked files; block collisions with candidate
   paths. Allow unrelated unstaged generated output only when its generated status
   is established by project instructions or configuration (including the shared
   `graphify-out/**` rule). Exclude it from the candidate, commit, reconciliation,
   and cleanup; preserve it byte-for-byte, including any unrelated index state.
   Do not exempt a path that overlaps the candidate or is an input to its checks,
   policies, or runtime. Unknown or ambiguous files remain user work and block.
   The canonical backlog may be dirty only when ALL differences are proven
   WF-owned lifecycle row edits for registered tasks.
   Unknown edits, changed descriptions/dependencies, table structure edits, or
   staged backlog content block publication. Never infer ownership merely from
   `in-progress` text or an existing task name: use recorded row before/after
   evidence. The real index must equal target HEAD on all candidate paths.

## FIFO waiting

For a new authorized integration use the installed `../scripts/wf_workspace.py`:

```text
queue enqueue --hub HUB --task KEY --owner TOKEN
queue acquire --hub HUB --task KEY --owner TOKEN --ticket N
queue cancel  --hub HUB --task KEY --owner TOKEN --ticket N
queue status  --hub HUB --task KEY --owner TOKEN
```

Use one unique invocation TOKEN throughout an attempt. `enqueue` returns a
monotonic ticket, position, deadline and `waiting` status; repeating the same
live request keeps its ticket/deadline. One task can have only one live request.
Release only your own pre-integration task lock before enqueueing; do not release
another invocation's lock or a lock guarding an unfinished transaction. While
waiting, hold neither task nor integration resources, dispatch no waiting worker,
and write no task artifacts. Queue state itself is helper-owned operational data.

Call `acquire` every 15 seconds using interruptible waits in the current chat,
for at most 15 minutes from enqueue (including control-lock retries). Each valid
call renews the waiting lease for 90 seconds, capped by the original deadline.
Only the first live request can atomically acquire both free resources. `waiting`
means keep waiting; `acquired` means continue in this invocation without another
permission question. A repeated acquire after success confirms ownership without
creating another transaction; use normal journal recovery after ambiguous results.
`target_head` is fresh acquisition provenance, not readiness or publication proof.
Read-only `status` reports live positions and the integration owner; it does not
renew leases. Expired/missing acquire tickets return `expired`; never silently
reenqueue an expired attempt or extend the 15-minute budget.

Report enqueue, changed position, acquisition and eventual completion or timeout;
do not narrate unchanged polls. On cancellation call `cancel` for your ticket;
on timeout cancel if still live and leave the task ready-to-integrate. Preserve
existing consent, reports and source. A stopped agent's unrenewed request expires
within 90 seconds; other queue mutations prune it. A read-only status only filters
expired requests. Cancel cannot release acquired locks, and leases never apply
to active integration/task ownership. Failed/crashed active integrations require
the existing explicit recovery, with the owner reported to waiting agents.

The short registry guard retries only OS lock contention for up to 5 seconds.
For that exact `shared state busy` result, continue queue polling within the same
15-minute budget; errors involving access, invalid state/identity or approval
denial stop the affected attempt under Runtime access. Do not issue generic
retries of start/commit/publication. Direct `lock integration` cannot bypass live
queue entries; legacy locks already held remain intact until their owner releases.

## GitHub tracker branch

When `../_shared/tracker-adapter-contract.md` selects GitHub, preserve every
source/index/target/ownership/check invariant below, replacing only row state:
use pinned live issue/dependency observations, omit backlog projection from the
candidate and omit all overview writes during reconciliation. Check prepares
and finalizes local closeout against that issue identity. Record result commit,
target and requirements fingerprint; record awaiting-push via the tracker and
refresh the overview after local closeout. A tracker failure leaves a recoverable
local result and pending operation, never another squash commit. `finish`
records LOCAL lifecycle completion; the Issue remains open until verified push.
Do not route a pending Issue into fresh implementation just because its local
artifact has been archived. Submit owns the later remote completion boundary.

For an isolated standalone light task, use the same source, index and local
closeout invariants with its exact `L_` key. Omit row projections, overview
refresh and Issue mutations. End at the local commit and archive.

## Alternate isolated target

When the isolated run names an explicit target different from the hub default,
keep that branch **unchecked out in every linked checkout**. Resolve the full
local ref and pin it after FIFO acquisition. The same detached combined candidate,
checks, evidence, and check-owned closeout apply. Omit hub working-tree/index
reconciliation for this branch because no checkout is attached to it. Keep
hub source and index untouched. Check the target is still unchecked out and
unchanged before the guarded ref update. Record in the journal why the working
tree and index reconciliation do not apply. Do not move or switch the default
hub branch. Use the recorded target for finish, submit, and issue reconciliation.

## Prepare an immutable combined candidate

5. Pin the task's reviewed source candidate: base, branch HEAD, exact owned path
   manifest, type/mode/content hashes including new files and deletions, portable
   binary patch and checked supporting context. Reject unrelated task-worktree
   edits in candidate paths, unproven untracked inputs and scope expansion.
   Exclude task-worktree backlog and operational artifacts. Use the existing
   security policy before reading/materializing any source.
6. Apply [auxiliary workspace placement](../_shared/multi-task-contract.md#auxiliary-workspaces-and-scratch).
   Use `<parent-of-registered-task-worktree>/.wf-candidates/<directory-key>/<transaction-id>`
   for the detached integration worktree at the recorded target HEAD. Claim
   ownership before creating it; require an unused path and never fall back to
   an OS temporary directory. This is a local preparation workspace, not
   another independent task. Materialize ONLY the recorded task code delta there. A changed target is
   permitted as input, but a three-way application must prove exact base and
   resulting paths; never blindly copy whole task files over newer target work.
   Any conflict stops this task and preserves both workspaces. Record candidate
   files and target changes; resolve conflicts only inside the authorized task
   scope through fix, verify and review before a later integration invocation.
7. For a local row, ask check to PREPARE, not apply, its selected Done transition.
   Project it against the target HEAD's backlog, preserving every other committed
   row byte-for-byte. Require a unique matching item; if the task's row was newly
   created since HEAD, project only that proven new row into Done, never other
   live rows. Validate Slug/Directory shape, dependencies and identity against
   the canonical live row. A semantically changed or duplicate row blocks.
   Record both this commit-ready backlog and the separate live-backlog
   transition preserving all other current rows. The task commit must not
   publish other tasks' starts, state changes or completions.
8. Before invoking verify/review/check, durably record a `candidate-context`
   transaction journal binding task ID, owning token, original artifact root,
   temporary source worktree, expected target HEAD and candidate tree/hash.
   The temporary worktree must belong to the same Git repository, be detached
   at the recorded target, and contain only the declared combined candidate.
   Register this execution context in the original task STATUS.md; do NOT
   register the temporary worktree as another task. Phase commands resolve and
   lock the ORIGINAL task; their source/check cwd and fingerprint root are this
   validated temporary candidate, while all reports/checkpoints are written to
   the original task artifact. This narrow explicit context is the exception
   to rejecting unregistered worktrees; a bare phase invocation there without
   the proved transaction remains invalid. In recovery compare each fingerprint
   against its recorded source context, never against the original task files.
   Materialize the commit-ready backlog in the integration candidate, but use
   the hub's still-Open row for WF routing. Check that the final diff from target
   HEAD contains exactly task code and its projected row transition. Run project
   mandatory checks on THIS combined tree via verify. Before reviewer dispatch,
   compare prior candidate/context with this combined tree: assess code, direct
   dependencies, accepted requirements and policies separately, recording impact
   and the per-axis coverage plan in ReviewRun. A moved target or changed Markdown
   file alone does not require full review: inspect its meaning and preserve
   applicable evidence. A requirements or policy change follows the continuation
   escalation rules regardless of file extension. Assess review continuation
   against this tree and current supporting context, executing affected axes as
   needed. Ordinary task evidence alone or a clean textual application is
   insufficient. Respect the shared worker budget and quality-cycle count;
   queued/fallback work creates no extra quality cycle. Stop if a pass requires
   new product consent, exceeds scope, or exhausts the existing retry budget.
9. Write self-contained integration evidence into task reports and a durable hub
   integration journal BEFORE any target publication or cleanup. Record task,
   exact source/temporary/hub roots, base and expected target HEAD, exact source
   and combined tree/patch hashes, candidate path/mode/content manifest, own-row
   before/after and target-vs-live backlog hashes, relevant context fingerprints,
   verify/review verdicts and accepted risks. Record the real index fingerprint
   and allowed hub working-file differences, intended final commit tree, phase
   and pending operation. Create exclusively; atomically replace only a proved
   journal belonging to this transaction. Fsync writes. Unknown journals block.
   Do not store copied secrets or raw source in this durable record.

## Publish and finish

10. Have check prepare its durable closeout journal, final report identities,
    cleanup registration and archive collision validation, without deleting or
    changing lifecycle state. Require active source and hub archive destination
    on the same device before publication. Recheck source candidate/context,
    hub working files, selected live row, index and target HEAD immediately
    before committing. Unrelated proven backlog row changes may be rebased onto
    the LIVE projection only; the committed backlog candidate remains pinned.
11. Create exactly one parented squash commit from the checked combined tree,
    with recorded target HEAD as its sole parent, using an isolated index/tree
    or commit-tree; do not commit the user's index or the private task branch.
    Record the result SHA and expected tree durably BEFORE updating the target.
    Recheck target HEAD and publish only by atomic expected-old-SHA ref update.
    If HEAD changed, preserve the unpublished commit/workspaces and end safely;
    never automatically restart checks, overwrite the newer tip or force reset.
12. Reconcile the hub to that commit without a whole-tree reset. While holding
    integration ownership, verify the recorded hub index and each affected
    working path still match prepublication evidence, then update ONLY the
    committed source paths and their index entries. For backlog set its index
    entry to the committed projected blob, but have CHECK apply the selected-row
    transition to the latest live working file by expected hash, preserving all
    other tasks' uncommitted rows. Record every pending reconciliation before
    acting and completion after. Detect external edits between steps and stop
    with the commit and journal retained. Never restore the entire live backlog
    from HEAD, stage other rows, or claim an incomplete reconciliation succeeded.
13. After code publication/reconciliation, invoke check's FINALIZE path: recheck
    integration identity, evidence freshness, target commit/tree and selected-row
    outcome; clean only registered review and prototype artifact scratch files,
    then atomically move the task's retained artifact directory to the exact hub archive. Finalize
    the closeout and integration journals. Done is successful only when target
    ancestry, selected row Done, active artifact absence, exact archive presence
    and final report identity all agree. A journaled row transition published
    by step 11 does not by itself constitute successful closeout.
14. After check confirms the exact completed closeout, write its confirmation
    under `archive-contract.md`, then call `wf_workspace.py complete --hub HUB
    --task KEY --owner TOKEN --commit FULL_SHA`. This records closed lifecycle,
    runs the optional project CodeGraph hook and releases both owned locks.
    Resume the same command after interruption; never create another commit.
    Retain the task branch/worktree unless explicitly retired under
    [the closed-worktree retirement contract](../_shared/multi-task-contract.md#retirement-of-a-closed-isolated-worktree).
    After proved completion, dispose only of
    the exact integration candidate created by this transaction, and only if
    inactive, its contents are proved published or reproducible, and ordinary
    `git worktree remove` accepts it without force. Use the journaled result
    commit and candidate evidence after squash; ancestry of the detached HEAD
    proves only the base. Otherwise retain it and report the reason. A
    historical journal path is not migrated or swept.
    Report target, commit, checks, hook warnings, archive and retained paths.
    No push or PR. A no-op invocation on proved completed integration validates
    its exact record and returns without creating another commit or reading
    unrelated archives.

## Recovery and stopping

Use phases `candidate-context`, `prepared`, `commit-created`, `published`, `reconciling`, `closeout`,
`complete`; record pending operation before each mutation and completion after.
Use a unique transaction ID and associate the check closeout journal. Maintain
exact expected pre/post state for files, index entries, selected row, refs and
report hashes; never reconstruct success after the fact.

- Before publication: a changed target/context requires fresh combined-candidate
  verification and review-continuation assessment on a later explicit invocation;
  preserve previous evidence and any unpublished commit. No duplicate commit is
  created for the same proved candidate.
- After publication: resume only when the recorded result commit remains in
  target ancestry, exact touched paths/index match a known journaled pre/post
  state, and checked evidence still proves the result. Never reapply the code
  patch or create a second commit. Recover check-owned backlog/cleanup/archive
  operations through `archive-contract.md`, with its registered-task row-scoped
  exception. Unknown/interleaved user edits stop recovery without overwriting.
- Failed combined checks/conflicts: preserve task and integration workspace,
  release locks on a normal prepublication exit, and record the exact next action.
- An unfinished postpublication transaction retains its integration lock and
  journal until explicitly resumed; it blocks integration into this target only.
  A crash also leaves persistent ownership. After inspection, the user must
  explicitly authorize recovery/release of an abandoned token; no age-based
  takeover. Acquire any missing task ownership without overriding another owner.
- A completed matching closeout uses the archive contract's exact-path no-op
  proof. Integration may inspect its own journal and commit; it must not read
  archived report contents outside that contract's permitted exceptions.

This is an agent-executed workflow, like existing verify/check/submit; the
workspace helper provides deterministic ownership/CAS, not an automatic merge
or test engine. Never treat helper success as evidence of semantic verification.

Use snapshot/compare from `../_shared/evidence-contract.md` for source and
combined-context evidence. Record new pending-operation JSON in the exact
existing journal before mutation; use check-state before recovery. The helper
does not replace integration's semantic checks. Existing historical journals
retain guarded recovery without automatic conversion.
