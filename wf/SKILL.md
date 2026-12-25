---
name: wf
description: "Route all WF commands, start backlog work, classify light or full workflow, and migrate active v1 artifacts. Use for $wf with any subcommand, workflow status, what next, or a backlog number."
---

# WF v2 Router

Enter through `../_shared/phase-lifecycle.md` in each new context.

Read `../_shared/workflow-contract.md` when classifying new work,
`../_shared/artifact-contract.md` when creating/resuming artifacts, and
`../_shared/path-contract.md` before resolving artifact/map paths. Load
`../_shared/archive-contract.md` only for legacy reconciliation or migration.
Registered status uses the read-only binding resolution from lifecycle entry.

Before routing ANY public project command, apply the Git prerequisite in the
lifecycle entry. Failure stops before backlog/artifact reads or legacy archival;
never treat a Git error as permission to select a legacy/non-Git path.

## Commands

`$wf` is the single public entrypoint. For a named subcommand, read the mapped
implementation skill completely and follow it; the `wf-*` package directories
are implementation modules, not separate documented commands.

| Command | Implementation |
| --- | --- |
| `$wf backlog` | `../wf-backlog/SKILL.md` |
| `$wf check` | `../wf-check/SKILL.md` |
| `$wf discovery` | `../wf-discovery/SKILL.md` |
| `$wf discussion` | `../wf-discussion/SKILL.md` |
| `$wf evolve` | `../wf-evolve/SKILL.md` |
| `$wf fix` | `../wf-fix/SKILL.md` |
| `$wf integrate` | `../wf-integrate/SKILL.md` |
| `$wf implement` | `../wf-implement/SKILL.md` |
| `$wf learn` | `../wf-learn/SKILL.md` |
| `$wf merge` | `../wf-merge/SKILL.md` |
| `$wf plan` | `../wf-plan/SKILL.md` |
| `$wf prototype` | `../wf-prototype/SKILL.md` |
| `$wf pr` | `../wf-pr/SKILL.md` |
| `$wf review` | `../wf-review/SKILL.md` |
| `$wf run` | `../wf-run/SKILL.md` |
| `$wf simplify` | `../wf-simplify/SKILL.md` |
| `$wf submit` | `../wf-submit/SKILL.md` |
| `$wf verify` | `../wf-verify/SKILL.md` |
| `$wf wayfinder` | `../wf-wayfinder/SKILL.md` |

Apply `../_shared/phase-lifecycle.md#execution-intent-and-continuation` through
the lifecycle entry: an implicitly selected WF for an approved end-to-end task
uses `../wf-run/SKILL.md`, while a direct manual phase keeps its own boundary.
Internal next-action commands do not require the user to invoke them again.

For `$wf run #<id>`, the runner first uses the `Start a backlog item` procedure
below, then continues automatically through local integration and closeout in the
configured target branch; all start, resume and safety gates still apply.

No subcommand means status. Router-owned arguments remain `$wf #<id>`,
`$wf light`, `$wf full`, and `$wf migrate <slug>`.

`$wf-run` is a deprecated compatibility spelling of `$wf run`: route it to
the same `wf-run` implementation and preserve its arguments.

## Tracker routing

Resolve `../_shared/tracker-adapter-contract.md` after Git preflight. For GitHub
use the live issue start/resume branch below; the legacy row procedures remain
for the local backend only. `$wf backlog pause #N`, `$wf backlog refresh` and `$wf backlog migrate`
route to backlog, without adding another top-level command.

## Start a GitHub issue

1. Resolve the hub and bound repository, then read Issue N via tracker `get
   --raw`. Require an open non-PR issue and inspect its title, body and
   fingerprint. Never select by an old backlog number accidentally.
   When a top-level explicit `$wf run #N` selects an issue without `wf-task`,
   perform the automatic adoption procedure in the tracker contract, then
   continue using the returned fresh fingerprint. This permission does not
   extend to `$wf #N`, implicit execution, list or status. Those paths stop on
   missing metadata and never adopt. Malformed or conflicting metadata blocks.
2. Validate current issue/legacy dependencies, cycles, scope and safe slug.
   Read only the exact linked Wayfinder and its indexed decisions, applying the
   complete-index, association, hash and drift checks below. The index uses new
   Issue IDs after migration; historic associations stay explicitly legacy.
3. Resolve/reuse only this issue's exact existing run. Classify a new run and
   select and reserve its workspace under [the current checkout contract](../_shared/current-checkout.md#select-and-start).
   Use a fresh run for an explicitly reopened issue, preserving its archived reports.
   A paused issue must resolve to its existing open run for the same issue
   generation and to that run's saved artifacts.
   Complete all resume checks before removing the pause.
4. Invoke tracker `start` with the freshly read expected fingerprint; record
   repository/issue identity in STATUS/TASKS as `Source issue: owner/repo#N`.
   Preserve the existing directory key on resume and retain local source
   fingerprints and handoff evidence. Do not write a canonical backlog row.
   For a paused issue pass `--task KEY` under the existing invocation ownership.
5. Route the recorded mode as in the local start procedure; retain the
   recorded phase on resume. Refresh the overview after canonical changes.
   Unknown write outcomes are reconciled through the tracker journal, never
   solved by starting another issue/workspace. Existing safety gates still apply.

For GitHub status use read-only tracker `list --overview` and exact registered
bindings. For each registered run whose current Issue association is reported,
fetch that exact Issue with `get` and prove the generation; if unavailable,
report it unverified. Report publication pending separately from locally closed runs.
Never read archived history just to build this overview.
For both trackers show an open paused task as «На паузе» with `$wf #N` as
the next command, including in status for a legacy local run.

## Registered task routing

Use the workspace helper to resolve the hub, task and branch identity first.
For new starts perform steps 1–4 below read-only against the canonical hub;
classify and reserve the workspace before creating artifacts or updating the row
by compare-and-swap. Apply the [current checkout contract](../_shared/current-checkout.md);
its startup applies equally to an approved standalone light task with no tracker ID.
Existing unregistered items retain their current directory and legacy behavior.
A registered status is read-only. Use helper status --all from the hub;
report both healthy `tasks` and per-task `errors`, without hiding healthy work
or claiming a damaged task is valid. Never clean or archive during this status. Resolve all other phase commands in the bound
worktree; never silently use another chat's task.

If the user names an alternate integration branch, use the isolated route and
the [isolated target contract](../_shared/multi-task-contract.md#explicit-integration-target-for-isolated-tasks).
For an existing task, preserve the recorded target unless the user explicitly
asks to change it and the guarded retarget operation succeeds. Run all normal
dependency and Wayfinder checks before retargeting.

## Status (legacy unregistered artifacts)

1. Read Done rows from `docs/BACKLOG.md`. For each row with a non-empty `Directory` other than `—`,
   validate it under the path contract and check only that exact active path.
   Otherwise check the exact `.wf/artifacts/T<id>_<slug>/` path; if absent, check the legacy
   `.wf/artifacts/<slug>/` path. Apply the archive contract before reading the
   matching artifact. An invalid explicit Directory blocks rather than falling back.
2. Inspect only the remaining `.wf/artifacts/*/` directories. Archive a
   legacy v1 directory immediately after classifying it as `legacy-complete`;
   leave active and invalid directories in place.
3. Never enumerate or read `.wf/archive/`; check only an exact destination
   path required by an archive move.
   Never enumerate or read `.wf/wayfinders/` during status; maps are opened
   only by `$wf wayfinder <slug>` or the backlog handoff below.
4. For active work, select `light` unless a full trigger in the workflow
   contract applies. Respect an explicit `light` or `full` argument.
5. Report archived slugs, mode, phase, blockers, and one next command. Do not
   implement work.

## Start a backlog item

For `$wf #<id>`:

1. Read `docs/BACKLOG.md` and find exactly one matching row in `Open`.
2. If no row exists, the row is Done, or its stage is invalid, stop without
   writing and report why.
3. Before any writes, validate the selected row's `Depends` and the reachable
   dependency graph using `../_shared/backlog-format.md`. Each listed ID must
   resolve to exactly one Done row; Open, missing, duplicate or malformed IDs,
   duplicate references, self-dependencies and reachable cycles block both start
   and resume. Report the blocking IDs and reason without changing the backlog
   or existing artifacts. Do not bypass a dependency automatically.
4. If `Context` names a Wayfinder map, before any reads validate the path as
   `.wf/wayfinders/<slug>/MAP.md` inside the project: reject absolute paths,
   `..`, symlinks and symlink ancestors for the map, index records and their
   directory. For a GitHub map use `wayfinder-check` under
   [Wayfinder index and hashes](../_shared/evidence-contract.md#wayfinder-index-and-hashes)
   before source reads/writes, passing the exact Issue and saved hashes on resume.
   A valid result covers the mechanical index/path/hash checks below; unsupported
   layouts use the full original manual checks, while blocked results stop.
   Read that exact map before any writes and validate its `Decision index` and explicit association for this item
   under `../wf-wayfinder/SKILL.md`; compare its entire index against the actual
   numbered records on every start and resume, and stop on any omission or
   mismatch. Inspect only this exact map and its `decisions/`, never other maps. Read the indexed decision records needed for this item.
   If the map or a required decision record is missing or unreadable, or the index
   or association is missing or invalid, report it and stop; do not start or resume with incomplete context.
   For a legacy map without an index, explain that completeness is unverified and
   offer reconstruction and review, without automatically changing the map.
   Use accepted decisions, scope and exclusions when classifying the item and
   setting its acceptance criteria or discovery task. Prepare the source map path
   and a concise task-specific handoff with SHA-256 hashes of the raw map and
   each relevant decision record in memory only; do not write them at this step. On resume compare those exact paths and hashes before
   writing; if any differ, report the paths and substantive differences, retain
   the existing handoff and accepted decisions, and stop for user direction.
   Compare the old handoff with current source and report demonstrable semantic
   changes; when the earlier content is unavailable, report that limitation
   rather than inventing a diff.
   A pre-existing item with no recorded hashes is unverified: report it and stop
   for user direction rather than assuming the source was unchanged. Items without a map work as before.
5. Reuse its Slug when present; otherwise derive a lowercase hyphen slug from
   its description and write the unprefixed slug into the same row.
6. If the row is `in-progress` or `paused`, resume its matching artifact using the
   existing directory name; do not rename it. Otherwise use
   `T<id>_<slug>` as the artifact directory key.
7. For a new item, classify light/full and reserve the selected workspace before
   marking the row `in-progress`. Create
   `.wf/artifacts/<slug>/STATUS.md` and `TASKS.md` with
   `<!-- wf-schema: 2 -->` and `Source backlog: #<id>`. Here `<slug>` is the
   directory key `T<id>_<backlog-slug>`; keep the backlog Slug unprefixed. Write
   the prepared map handoff and hashes once in the new `TASKS.md` when applicable.
   For an in-progress or paused item, resume the existing valid artifacts without creating,
   overwriting or duplicating their contents; if absent or invalid, stop and report.
   After all resume checks pass, restore `paused` to `in-progress` under exact
   run ownership. Use the same row receipt and CAS as the pause command, with
   `prepare-stage --stage in-progress` and the fresh backlog SHA. Until that
   succeeds, keep the original phase and pause.
8. A new light task receives one acceptance-criteria task and proceeds to
   implementation. A new full task receives a discovery task. For a new full
   task apply the workflow contract's decision gate using the backlog context and existing accepted
   decisions: set the suggested and artifact next action to
   `$wf discussion <slug>` only for an unresolved material trade-off; otherwise
   use `$wf discovery <slug>`. Here `<slug>` is the directory key. Insufficient evidence routes
   to discovery. Discussion is a gate, not a separate task or phase. Use the
   directory key for all subsequent WF commands and artifact paths. On resume
   retain the existing recorded next action and phase.

This local artifact and backlog update is Tier A. Do not create an intermediate
issue file.

## Migration

`$wf migrate <slug>` requires confirmation before writing.

- A completed v1 feature is classified as `legacy-complete` and moved under the
  archive contract without rewriting its contents.
- An active v1 feature keeps existing discovery/plan files and receives v2
  `STATUS.md` and `TASKS.md` only when they are absent or the user approves a
  visible conversion.
- Never delete or rewrite historical reports.

For `pwa-web-client`, preserve `DISCOVERY.md` and `PROJECT_CONTEXT.md`, select
`full`, and begin planning without repeating discovery.
