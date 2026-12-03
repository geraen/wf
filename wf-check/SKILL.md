---
name: wf-check
description: "Implement $wf check: validate readiness and perform guarded binding, preparation, closeout or recovery for the selected task."
---

# WF v2 Preflight

Enter through `../_shared/phase-lifecycle.md` in each new context.

For readiness read `../_shared/artifact-contract.md`, `../_shared/security.md`
and `../_shared/git-policy.md`. For recovery/prepare/finalize read
`../_shared/archive-contract.md`; for continuation coverage read
`../_shared/review-continuation.md`. Select only the applicable operation.

## GitHub backend

Read `../_shared/tracker-adapter-contract.md` when selected. Bind to the exact
repository/Issue, not a generated row or a legacy ID with the same number.
Readiness compares live issue/dependency fingerprints plus all existing source
and review evidence. Prepare/finalize omit backlog-row projections and writes;
require proved local integration, current issue requirements, exact report
identity and archive safety. Record local completion and publication pending,
not Issue completed. The integration coordinator records awaiting-push before
reporting this terminal state. Missing metadata/binding is a blocker; never
invent a row or overwrite Issue content merely to satisfy local procedures.
The row-specific operations below are for local backlog/legacy tasks.
For a registered standalone run, use its exact key and current-checkout
binding for readiness, prepare and finalize, omitting tracker and row steps.
For every current run use the same checked evidence and archive gates, with
the hub as its source and the helper's reconciled commit as publication proof.
See [Commit and close](../_shared/current-checkout.md#commit-and-close).

## Operations

Resolve the registered/legacy branch through the lifecycle entry. Dispatch the
following operations without changing this public command's authorization:

| Operation | When | Permitted effect |
| --- | --- | --- |
| recovery | exact unfinished/completed journal, before active/Open requirements | guarded resume or proved read-only no-op |
| binding | legacy feature needs unique backlog binding/format preparation | existing guarded binding only; changed evidence returns to verify or paused discovery |
| readiness | valid active task and current evidence | validate; registered pass becomes ready-to-integrate without cleanup |
| prepare | authorized integration before publication, or legacy closeout | prepare exact row projection, durable evidence and journal; no lifecycle mutation |
| finalize | legacy passing closeout, or proved registered publication/reconciliation | guarded cleanup, selected-row Done and archive |

During integration, phase commands keep the original task identity/artifact
root and use its proved source context (the hub for a current run). Unrelated backlog rows do
not stale registered evidence. Binding does not register or relocate legacy work.

## Recovery

Before requiring an active artifact, resolve the exact task and inspect its
exact `.wf/closeout/<directory-key>.md` journal if present. Route a verified
unfinished closeout to the archive recovery procedure below, including when the
active directory is absent. Missing or unproven recovery evidence blocks
mutation. If a matching completed journal proves the tracker-specific outcome and exact archive
destination with no active directory, verify its device/inode by exact-path
`lstat` against the journal and return a read-only no-op without reading archive
contents or requiring an active artifact. If the identity differs or is unavailable,
stop and report the inconsistency. For a new closeout without a journal,
perform normal readiness before creating one; do not inspect unrelated journals
or archives.

For a new schema-1 pending-operation record, run `check-state` under
`../_shared/evidence-contract.md` before resuming. Its result is an observation,
not authorization or evidence of semantic readiness. Unknown new schemas block.
Historical journals without the new record retain the archive contract's guarded
recovery; never fabricate new proof.

## Binding

Apply this operation only to v2 features using the local backlog.
Each needs exactly one matching Open backlog item before closeout.
If the active feature's `STATUS.md` lacks `Source backlog: #<id>`, inspect the
Open and Done rows and active task evidence without scanning archives. Reuse an
Open row only when its connection to this exact feature is unambiguous from the
existing task evidence or an explicit feature path in the row. A similar title
or slug alone is not proof. For that unique match, change Stage from `—` to
`in-progress` and preserve all other row data; an already `in-progress` row is
unchanged. Any other or malformed stage blocks binding. Before updating
`STATUS.md`, ensure this matched row’s `Context` contains the exact active
`.wf/artifacts/<directory-key>/` path once, appending without replacing its
existing text; a conflicting feature path blocks. On retry reuse the same exact
path, never append a duplicate. If matches are ambiguous, duplicated, inconsistent,
or already Done, stop and report; do not create or bind another row. If no row
matches and no possible duplicate remains, create one Open row using a new
unique positive ID, the active task description, an unprefixed slug, `Stage:
in-progress`, and `Source: user`; record the exact active `.wf/artifacts/<directory-key>/`
path in `Context` and preserve all other rows. Search for that exact path again
on retry before creating a row, so interruption before updating `STATUS.md`
reuses the same item; stop on multiple matches. If the backlog file
does not exist, create the minimal Open and Done tables in the shared format.
Do not invent dependencies. Record `Source backlog: #<id>` in the existing
active `STATUS.md`, preserving all other text. Never rename the active feature
directory, rewrite its `TASKS.md`, or touch archived artifacts.

When the binding procedure is invoked by a paused discovery-origin Wayfinder
or by prototype preparation, it may bind before closeout using the same
unique-match rules. Preserve `Phase: discovery` and the caller's blocker and
next action: return to that map or prototype, retaining any pending human
verdict, rather than setting a verify action. If prior verify/review evidence
exists, mark it stale and require fresh verification and review at the normal
later stages. Do not create a closeout journal, clean or archive as part of
this binding.

If `Source backlog` is already recorded, require exactly one matching Open row;
a missing, duplicated, Done or inconsistent row is a blocker, not permission
to create a replacement. Preserve the existing feature directory key even when
it differs from the current `T<id>_<backlog-slug>` convention.

Before closeout, determine whether the existing directory key can be recovered
by the historical lookup for this item: `T<id>_<backlog-slug>` or the legacy
unprefixed `<backlog-slug>`. For any other key the Done table must have the
optional `Directory` column in `../_shared/backlog-format.md`. If absent, add
only its header and separator cell, without rewriting historical rows. For a
standard recoverable key do not add the column solely for this task or force a
new verification/review. If the column already exists, populate only this task's
new Done cell during closeout; never backfill old rows.

Perform required format preparation and any binding before verifying closeout
evidence, cleanup, or creating a closeout journal. For the normal closeout path, if either changed the backlog or active artifacts,
preserve historical reports, mark prior verification/review evidence stale, set
the next action to `$wf verify <directory-key>`, and return to the caller.
An autonomous caller immediately performs that fresh verification/review;
a manual check reports the next action without launching it. For a paused Wayfinder
origin or prototype preparation use the discovery continuation above instead,
marking any prior evidence stale without changing the caller's next action.
Require fresh verification followed by review-continuation assessment before
reattempting check; do not use old verdicts as current or silently repeat the
binding. If the exact row, schema change, task scope, or user data cannot be
safely determined, stop without overwriting it.

## Readiness

Check only readiness: valid task state, unresolved blockers, latest verify and
review verdicts, intended working-tree scope, and secrets. For scope, ignore
`graphify-out/**` and changes outside the active task's declared paths. A path
overlap blocks readiness; unrelated staged, tracked, and untracked changes do not.
Independently scan staged, tracked and non-ignored untracked files for likely
secrets under `security.md`, even outside task scope. Do not read ignored local
secrets unless tracked or staged; for ignored local secrets verify only that they
are ignored. Do not rerun build, tests, lint, or typecheck; that is `$wf verify`.

Require `Documentation impact` in the latest `VERIFY.md`, with useful evidence for
every field or an explicit reason it does not apply. It must be `pass`, or
`not-applicable` with a concrete explanation, and its source snapshot fingerprint
must match the checked code, documentation and policy files, including unchanged
documents. Missing, failed, incomplete or stale documentation evidence blocks
closeout. An old report without this section needs `$wf verify <slug>` again;
do not synthesize a passing report in check. Check freshness and completeness here;
do not repeat the semantic documentation review owned by verify.

For a candidate with UI effects, require current `VERIFY.md` conformance evidence
against the approved mockup and scope in `TASKS.md` under
`../_shared/consent-policy.md#ui-approval`. Missing approval or evidence blocks
readiness. Resolve missing consent before verification; repeat verification if
the recorded approval or checked candidate has changed.

For tasks with a prototype, require current VERIFY.md evidence of conformance
to accepted scenarios and completed source cleanup. Missing evidence or pending
temporary source parts block readiness and return to implement/fix then verify;
check never removes application source after review. Registered artifact scratch
files may remain for finalize under the archive contract.

Report `ready`, `blocked`, or `accepted-risk`, with one next action.
`accepted-risk` is eligible for closeout only when every risk is non-blocking
and its explicit user acceptance and consequences are recorded in the final
reports; missing acceptance or any blocker yields `blocked`.

For continuation reports, validate the current candidate and input hashes,
previous baseline references, the preserved pre-dispatch coverage plan,
per-axis coverage decisions and evidence-backed full/reuse reasons. Missing
coverage or unexplained full/reuse decisions block closeout; do not
repeat semantic review or demand all axes rerun merely because code changed.
Optional recommendations do not block readiness. An old report needed as a
continuation baseline without a reproducible snapshot requires full review;
do not rewrite historical artifacts to fabricate evidence.

Require all tasks done or explicitly deferred and no unresolved blocker. For new
snapshots use `compare` under `../_shared/evidence-contract.md`; check source and
context membership/freshness without rerunning semantic review or project tests.
Registered pass sets Phase ready-to-integrate, retains Open/in-progress and ALL
review inputs, and returns `$wf integrate <directory-key>`.

## Prepare

Before cleanup, record durable `Closeout evidence` in `STATUS.md` for submit:
the original base and HEAD, exact task-scoped candidate paths and, for each,
change type, file type, mode and SHA-256 of raw content (symlink target bytes;
explicit absence for deletions); include renames as old and new paths. Record
the checked verification fingerprint and source scope, a complete sorted manifest
of checked supporting paths with type, mode, SHA-256 or explicit absence, review
candidate hash, final verify/review verdicts and accepted risks. Record the
pre-transition backlog hash when the backlog is part of checked context; use
the recorded post-transition hash as its sole allowed successor. These records survive archival.
The only permitted post-review task change is the exact backlog row transition
described above: verify it contains no other edits and record the resulting
`docs/BACKLOG.md` hash and mode in Closeout evidence after the transition and
before moving the artifact. The final submit candidate replaces its pre-closeout
backlog entry with this post-transition entry; every other candidate entry must
remain unchanged. Preserve the pre-transition entry as verification evidence. Exclude unrelated paths, archives and temporary
review files. If the precise candidate, checked context or backlog transition
cannot be established, block closeout rather than invent evidence.

For registered integration with a local row prepare BOTH the target-HEAD commit projection and
the live selected-row transition under the integration skill. Prepare the
closeout journal and validate same-device archive move before publication;
do not clean or apply the lifecycle transition here.

## Finalize

`$wf check` is the sole closeout owner. Registered finalization additionally
requires proved result commit and source reconciliation from integration;
readiness alone never authorizes it. Apply the journal, registered-file cleanup
and recovery rules in `../_shared/archive-contract.md`. Cleanup failure blocks
closeout; preserve unknown files and self-contained reports. Submit never owns
cleanup or lifecycle changes. A fully accepted non-blocking risk uses the same
gates as ready. Legacy cleanup does not require a commit.

When all completion conditions pass and `STATUS.md` records `Source backlog:
#<id>`, use the active artifact directory name as its directory key. Physically
move that matching row from the `Open` table to the `Done` table, preserving its
number, description, unprefixed Slug, and date in the Done-table shape, and
record the exact existing directory key in its `Directory` cell if the column
exists. If the column is absent, close only when the directory key is recoverable
by the historical lookup above. Do not
merely change the Open row's `Stage` to `Done`; the row must be absent from Open
and present under `## Done`. Do not move an item on `blocked` or an unaccepted
risk; a fully accepted non-blocking risk may close.
Before changing the backlog, verify that the archive destination does not exist at
`.wf/archive/<directory-key>/`; after moving the row to Done, move the complete
feature directory there under the archive contract in the same run. Then verify
the closeout invariant: the feature is absent from Open, exists in Done with the
feature slug (the unprefixed Slug), the exact `Directory` key when the column
exists, the active artifact is absent, and the exact archive destination exists. Any failed invariant is a blocker, not a passing check.

