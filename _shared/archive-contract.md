# WF v2 Archive Contract

Registered tasks follow `multi-task-contract.md`: check before integration is
readiness-only and retains all remaining artifact intermediates. The cleanup/move
rules below run only after the integration transaction has published the verified code; check
remains the sole closeout owner. Source is the task worktree, archive and journals
are in the hub. Record both exact roots in the journal; require an atomic rename
on the same filesystem, otherwise stop before any cleanup or publication.
For registered journals, protect the selected backlog row by its exact before/
after identity and compare-and-swap the whole file on each write; unrelated row
changes can be preserved with proved row-scoped recovery. Never apply this
exception to legacy closeout journals. Integration's prepared Done candidate is
not evidence that closeout succeeded; verify its transaction and invariants.


Archive completed feature history without keeping it in the active scan path.
Preserve any `usage-boundaries.jsonl` and `token-usage.jsonl` in the moved
run as permanent accounting evidence; explicit reports read only that exact
artifact. See [usage contract](usage-contract.md).
The archive is local completed history and is not intended for Git submission.
Repository `.gitignore` rules take priority over WF artifact-staging instructions.
Never use `git add -f` to include ignored archives. Preserve local archive files;
removing previously tracked archives from Git requires a separately authorized cleanup.

## GitHub task closeout

Apply `tracker-adapter-contract.md#integration-and-publication`: local archival
follows proved code integration and exact issue identity/evidence, without a
Done-row write. It preserves reports while the Issue is open awaiting push.
Submit may complete the Issue after verified publication; it does not repeat
local cleanup or archival. The following row/Done completion conditions apply
to tasks with a local backlog row and existing legacy records only.

## Standalone task closeout

A registered standalone task records its exact run key and the proved local
commit in the closeout journal. Check validates the source and archive paths,
evidence and cleanup using the same procedure, with no row observations or
transition. For recovery the recorded commit on the target is the lifecycle
proof in place of the Done row. Compare final report hashes and pre-move
directory identity for the exact archive as usual. The standalone run is done
after local publication, reconciliation and archival.

## Completion source

- A v2 feature bound to a local row is complete only when its slug is in the Done section of
  `docs/BACKLOG.md`. `Phase: complete` alone is not sufficient because submit
  may still need the feature artifacts.
- A legacy v1 feature may be archived only after the router classifies it as
  `legacy-complete` under the workflow contract.

## Move

- A passing `$wf check` is the only owner of v2 closeout: it archives the
  artifact and completes the backlog row where applicable. `$wf submit` must not change either lifecycle
  state.
- After the review cleanup below, move the remaining directory from
  `.wf/artifacts/<directory-key>/` to `.wf/archive/<directory-key>/` without
  rewriting, merging, or deleting retained contents. For new backlog-sourced
  features, the directory key is `T<id>_<backlog-slug>`; keep the backlog Slug
  unchanged. Legacy-complete moves, existing directory names, and reconciliation
  of already-Done directories preserve their contents; they do not initiate cleanup.
- Before starting a new closeout, require the source to exist and the destination
  not to exist. If the destination exists, stop with a conflict and leave both
  directories unchanged. Only a verified interrupted closeout may use the
  recovery procedure below; never merge or overwrite directories.
- The move is Tier B: perform it without separate confirmation and report it
  in the next status update.
- Active, blocked, invalid, and v2 artifacts whose closeout is unproved stay in
  `.wf/artifacts/`.

## Review cleanup before closeout

Successful check is the sole owner of artifact cleanup at closeout. No commit
or push is required. This applies only to the active v2 task being closed;
never sweep old prototypes or archives. Prototype SOURCE cleanup belongs to
implementation before final verify/review under
`../wf-prototype/SKILL.md#handoff-and-cleanup-ownership`; closeout must not alter
application source, routes or any final checked source/context inputs.

1. Validate every readiness gate, current source and review hashes, self-contained
   final reports, source existence and archive-destination absence before deletion.
   Stale evidence, unaccepted risk, blockers or a `blocked` check mean no cleanup.
   Explicitly accepted non-blocking risks may close with preserved risk evidence.
2. Read this task's existing ReviewRun manifests and, when present, the retained
   `prototype/PROTOTYPE.md`. Validate their registered `temporary_paths` before
   deleting anything. Entries are exact feature-artifact-relative leaf files:
   review source/policy copies, patches, capsules, checkpoints, quarantine, worker
   metadata and manifests, or explicitly owned prototype scratch files. For those
   prototype files require the recorded content hash to match and exclude final checked
   source/context inputs. A mismatch or ambiguous ownership blocks deletion;
   do not infer ownership from filename, extension or directory alone. Record
   both kinds in the existing closeout journal's validated cleanup list.
3. Reject absolute paths, `..`, the feature root, paths outside it, symlinks or
   symlink ancestors. Protect original task documents, decisions, learnings,
   source fingerprints, final/historical review reports, `prototype/PROTOTYPE.md`
   and unknown files.
   Copied documents inside a registered input bundle are temporary, not originals.
   A proposed deletion without unambiguous registration blocks cleanup; do not
   guess or expand scope. Unregistered files outside the deletion set are retained
   and do not block closeout.
4. Delete only registered files; remove only empty directories left by those
   deletions. Never recursively delete a directory containing unregistered files.
   Keep manifests until their other registered files are removed. Record the
   removed paths and preserved report locations in the closeout evidence. For
   prototypes preserve the source-cleanup outcomes already in PROTOTYPE.md and
   record artifact-cleanup outcomes in Closeout evidence; do not modify a report
   that is part of the final checked context.
   Do not replace snapshots with compressed archives.
5. Any cleanup error blocks closeout. Leave backlog lifecycle and artifact
   location unchanged, record partial deletion if any, and retain remaining
   evidence. Missing baseline evidence on resume requires fresh verification/review;
   do not invent a passing baseline. Only after cleanup succeeds apply any
   local row transition and archive the remaining documents in the same run.

Review finalization never deletes snapshots, including on `pass`. Failed,
incomplete, invalidated and unclosed accepted-risk runs retain their diagnostics
until a later successful check closes the task. Reports remain useful without
raw bundles; any review after closeout creates a fresh snapshot and runs full
required coverage. No existing archived history is rewritten or cleaned.

## Interrupted closeout recovery

After check and integration have verified both completed journals, exact task,
owner, integrated commit and archive identity, write `.wf/closeout/<directory-key>.confirmed.json`
exclusively or atomically replace only the identical task's verified receipt.
The JSON object has exactly `schema: 1`, `task`, `owner`, `commit`, `phase:
"complete"`, `journal_sha256` (the SHA-256 of the exact completed `.md`
journal), `integration_sha256` (SHA-256 of the exact completed integration
journal), and `archive_device` and `archive_inode` from the archived directory's
`stat`. Reject symlinks and unknown or conflicting existing receipts. Do not
create this confirmation for an unverified or unfinished journal. On recovery
of an old `finish`, verify the same completed journal and archive before making
the receipt; do not reconstruct missing evidence. The helper checks this
receipt against the current journal, directory and invocation identity, but
check remains responsible for the semantic verification it attests.

The completion helper invokes `python3 scripts/wf-codegraph.py FULL_SHA` in
the hub only when that regular file exists, after `finish` and before releasing
integration. The hook should be safe to repeat after interruption. Its output,
nonzero exit or execution failure is reported as a warning; locks are released
after the attempt. Projects without the hook have no additional action. The
helper atomically records completion and releases both owned locks; subsequent
identical calls are no-ops and never release a later invocation's locks.

Before any cleanup or backlog/directory mutation, `$wf check` writes a durable,
task-specific `.wf/closeout/<directory-key>.md` journal. Validate the directory
key as a single safe path component and require the resolved journal path to stay
inside the project. Reject symlinks for the journal and all its ancestors before
reading or writing; reject unsafe or conflicting paths without mutation. Create a
new journal exclusively; atomically replace only a verified journal owned by this
task, without following symlinks. It records a unique
closeout ID, tracker identity when applicable, exact active and archive paths,
readiness verdict and risk acceptance, Closeout evidence and
phase-specific hashes of final task reports, source directory device/inode,
the registered cleanup list and its validated path and ownership evidence, and
current phase (`prepared`, `cleanup`, `backlog`, `archive`, or `complete`).
For a local row also record its backlog ID, exact Open and expected Done row,
and SHA-256 and mode of the full backlog before and after that transition.
Record each pending operation before performing it and atomically record
completion afterwards; capture the expected post-transition `STATUS.md` and
report hashes after updating Closeout evidence and before moving the directory. Never overwrite an
unrecognized journal or user text. The journal remains after completion so
repeated checks can identify the same closeout; it contains no source copies or
secrets. It is not an archive and must never be included in the commit.

`$wf check` can recover only the exact task named by a valid journal, without
scanning other closeouts or archives. Before resuming, verify the journal's task identity, source/target paths, backlog
state and hashes, cleanup registration and known operation state; then verify
final report hashes and source/review freshness using active evidence or the
precisely scoped archive exception below.
Do not infer approval or success from a directory name, `Phase: complete`, or a
Done row. When recovering, if a journal is absent, invalid, inconsistent, stale, or cannot
prove which operation occurred, stop without further mutation and report the reason;
missing verification/review evidence requires fresh verification/review. Never
create evidence after the fact. Preserve unknown files and user changes.

- Open row and active directory, archive absent: if cleanup is partially complete,
  resume only when the journal proves the deletion set and completed operations
  and all remaining readiness evidence is still reproducible. Otherwise stop and
  require fresh verification/review; never reconstruct a missing baseline.
- Done row and active directory, archive absent: after proving the exact recorded
  row transition, successful cleanup and unchanged task evidence, finish the
  planned move. If the journal proves that the row transition completed but the
  planned post-transition Closeout evidence update did not, verify the active
  `STATUS.md` against its recorded pre-update hash, then add only that pending
  backlog hash/mode evidence and record final report hashes before the move.
  Do not move the row again. If any proof is missing, stop.
- Done row, active directory absent, exact archive destination exists: only for a
  verified unfinished journal, inspect the exact archived task's `STATUS.md`,
  `TASKS.md`, `VERIFY.md`, and `REVIEW.md` and compare their recorded hashes and
  directory device/inode against the pre-move values; never modify archived content. If they match and all remaining evidence is
  current, mark the external journal complete. On mismatch or missing evidence,
  stop. A completed matching journal and an exact-path `lstat` matching the
recorded directory device/inode make a repeated check a read-only no-op;
this reports historical closeout, not a new integrity audit of archive contents.
- Any other combination, including both directories, neither directory, duplicate
  rows or unexpected backlog content, is a conflict: stop without overwriting,
  deleting, changing rows, or claiming closeout succeeded.

## Read boundary

Ordinary WF status, start, phase, check and run commands must never enumerate or
read `.wf/archive/`. They may check only the exact destination path before a
move. The sole `$wf check` exception is the exact-task interrupted closeout
recovery above, guarded by a verified unfinished journal; never enumerate the
archive or write to an archived file. Explicit `$wf submit` may read only the exact archived `TASKS.md`,
`STATUS.md`, `VERIFY.md` and `REVIEW.md` of its selected locally closed task; never
enumerate the archive. An explicitly invoked `$wf pr #<id>` may resolve the ID
through the Done backlog row and read only that task's exact archived
`TASKS.md`, `STATUS.md`, `VERIFY.md`, and `REVIEW.md` to prepare its PR; it must not enumerate
the archive or inspect other archived tasks. Read other archived contents only
when the user explicitly asks for that history.

For new pending-operation records use `evidence-contract.md` check-state
after journal identity/provenance is proved. It observes the recorded before/after
state only; all existing readiness, archive-read, cleanup and recovery gates apply.
