# WF Path Contract

For registered tasks resolve the hub/worktree via `multi-task-contract.md`.
Active artifact paths are relative to the bound task worktree; backlog,
Wayfinders, closeout/integration journals and archives are relative to the hub.
The common Git directory's `wf/` stores only local registry, locks and the
default managed worktrees. See [the worktree root setting](multi-task-contract.md#worktree-root-for-new-isolated-tasks)
for external worktrees. Never stage the control directory. Reject unsafe paths
and symlink ancestors before reading/writing control data; do not infer
ownership from a path name.


Use repository-relative paths in project artifacts and package-relative paths inside skill docs.

## Skill package paths

- Shared policies live in `_shared/`.
- Skill-local references live in `<skill>/references/`.
- Cross-skill references should point to `_shared/` unless the content is genuinely phase-specific.

## GitHub tracker paths

The hub owns `.wf-tracker.json` (portable binding and migration provenance) and
its generated `docs/BACKLOG.md`; resolve them through `tracker-adapter-contract.md`.
Existing archive keys and `Source backlog` identity remain legacy even if an
Issue has the same number. Use the exact recorded mapping and historic Git
source for old Done lookup, never a newly numbered issue or archive scan.

## Project paths

- Feature artifacts: `.wf/artifacts/<directory-key>/`.
- Completed feature history: `.wf/archive/<directory-key>/`.
- For a new backlog-sourced feature, `<directory-key>` is
  `T<id>_<backlog-slug>`; keep the Slug stored in the backlog unchanged. Use the
  directory key in subsequent WF commands. Existing feature directories keep
  their current names.
- A Done backlog row may contain an optional `Directory` key for an existing
  nonstandard feature directory. When non-empty and not `—`, it is the authoritative exact
  directory key for status, check, submit and PR; validate it as one safe path
  component and reject absolute paths, `..`, symlinks and symlink ancestors.
  Without it use numbered `T<id>_<slug>` then legacy unprefixed `<slug>`; never
  enumerate archives or rename an existing feature. Before an authorized exact archive read, the selected effective key in either
  lookup mode must not match another Done row’s explicit key or either possible
  historical candidate (`T<id>_<slug>` and `<slug>` when defined); determine
  collisions from backlog rows without reading or enumerating archives. After
  the read, a v2 `STATUS.md` must identify the selected backlog ID before any
  evidence is used. A legacy artifact without an ID needs unambiguous task
  identity from its permitted exact reports; otherwise stop. A missing, duplicate,
  invalid or mismatched exact key is a blocker, not a reason to guess another path.
- Patch lessons: `.wf/patches/`.
- Evolution logs: `.wf/evolutions/`.
- Wayfinder maps: `.wf/wayfinders/<slug>/`.
- Project living files: `docs/PROJECT_CONTEXT.md`, `docs/DECISIONS.md`, `docs/RECOVERY.md`, `docs/BACKLOG.md`.

## Artifact compatibility

When both old and new artifact names exist, read both and prefer the newest non-empty file:

- `VERIFY.md` before `VERIFICATION_REPORT.md`.
- `STATUS.md` before inferring status from scattered reports.
- `LEARNINGS.md` before scanning every patch.

Never fabricate missing artifacts. If an artifact is required and absent, stop with the missing path and the command that creates it.

Normal WF commands never enumerate `.wf/archive/`. Read archived contents only
for an explicit user request or the exact-task exceptions for `$wf submit`,
`$wf pr` and verified interrupted `$wf check` recovery in `archive-contract.md`.
Ordinary WF commands never enumerate `.wf/wayfinders/`. Status does not read
any map. `$wf wayfinder <slug>` opens its exact map; `$wf #<id>` also reads
the exact map referenced by the selected backlog item and its needed decision
records, following the backlog handoff in the router.
