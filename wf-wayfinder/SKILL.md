---
name: wf-wayfinder
description: "Implement $wf wayfinder: map a large local initiative into actionable backlog handoffs without creating a feature artifact."
---

# WF Wayfinder

Enter through `../_shared/phase-lifecycle.md` in each new context.

Read `../_shared/workflow-contract.md`, `../_shared/backlog-format.md`,
`../_shared/consent-policy.md`, and `../_shared/path-contract.md`.

Use before a feature exists, or for the exact active discovery feature explicitly
paused for this map under `../wf-discovery/SKILL.md`, when a destination has a
material decision tree too large for one feature or session. Preserve the origin
feature and research; do not create another feature. Create or resume the exact
`.wf/wayfinders/<slug>/` with `MAP.md` and numbered decision records under `decisions/`. Before reading
or writing, validate the slug as one safe path component and require the exact
map and decision paths to remain inside this project; reject absolute paths,
`..`, symlinks and symlink ancestors. On unsafe or ambiguous paths stop without
reading or writing. The map contains `Status`,
`Destination`, `Decisions so far`, `Not yet specified`, `Out of scope`, and
`Decision index`. Each decision record contains `Question`, `Status`, `Blocked by`,
`Method`, and `Resolution`. For a discovery-origin map also record its exact
origin directory key and source backlog ID or explicit `none`, cross-checked
against the active feature's `STATUS.md`; a documented pending `none` to ID
transition may be reconciled only as described below. If `TASKS.md` already
records an ID, it must agree or the handoff blocks. Do not rewrite `TASKS.md` solely to add an ID; no origin field is needed for a pre-feature
map. The index lists every decision record as a unique
map-relative path in `decisions/`, including unresolved records;
update it whenever a record is created, removed or renamed. Use `—` only when
there are no records. Never list absolute paths, `..`, symlinks or files outside
this map's `decisions/` directory.

For an incomplete map, on each invocation resolve one unblocked decision record.
For a complete discovery-origin map whose matching handoff is already recorded
and whose blocker has been cleared, verify origin, index and stored handoff hashes,
then return a read-only no-op without requiring discovery to remain the current
phase or resetting later progress.
For a complete discovery-origin map with a pending handoff, validate the complete
backlog mapping and perform only the guarded origin handoff below; if any mapped row is missing or
conflicting, stop without inventing it. This makes an interrupted handoff resumable. Use inspection or
`wf-research` for facts, a small text/source proof under the map for a
prototype, or the material-decision frontier rules from `wf-grilling` for a
human choice. Do not create `.wf/artifacts/<slug>/`, run `$wf run`, or read
unrelated maps.

For GitHub projects use `../_shared/tracker-adapter-contract.md`: create/reuse
Issues and use returned Issue IDs in both association indexes, dependencies,
commands and handoffs. Do not allocate IDs from generated table rows. Local
mapping/CAS wording below applies to the local backend; preserve the same
completeness, provenance, consent and hashed-handoff checks for both branches.

When no decision record or unspecified in-scope question remains, choose one or
more actionable backlog items according to the map: split work when it has
separately deliverable outcomes or meaningful dependencies; keep one item when
the work belongs together. Avoid artificial splits and duplicate items. Record
scope, exclusions, and real dependencies for each item; use existing backlog
items where appropriate and do not invent dependencies just to order work.
For a broad shared-contract migration apply the conditional
[planning rule](../wf-plan/SKILL.md#wide-shared-contract-changes) when splitting work.

Before any completion or backlog writes, compare the intended mapped outcome
with the approved origin scope. If it materially changes the scope or its match
is ambiguous, stop for the user’s decision before binding or changing rows.

Before assigning backlog item IDs or completing a discovery-origin map, verify
the origin directory key, exact map path and discovery blocker against the same
active feature. If the source backlog ID is `none`, first apply the unique Open-row
binding procedure in `../wf-check/SKILL.md`, record its resulting ID in the map,
and keep the feature in discovery. For `none` to ID, the exact feature path in
the new or matched Open row and the same pending map path prove the transition:
update `STATUS.md` Source backlog and map origin to that ID without altering
research or requiring an ID in old `TASKS.md`. Preserve the original pending
origin in `DISCOVERY.md` as history. After interruption, reconcile only a single
exact feature-path row and the matching map/STATUS; finish the missing update
idempotently. If either records a conflicting ID, stop. Require one matching in-progress Open row;
stop for missing or ambiguous identity rather than inventing a match.

Before completing the map, validate the decision index against the actual
numbered records under this exact map; every indexed record must exist, be
readable, and be listed once, and no record may be omitted. Assign IDs for
existing or planned Open backlog items, then associate every indexed decision
with the IDs of all items it applies to, or mark
it `none` with an explanation; use `all` only when it applies to every item.
In the same index add an item-to-decisions list for every item ID, containing
its applicable record paths or `none`; the two lists must agree. This explicit
empty value prevents an absent association being mistaken for an empty one.
For the established GitHub map layout run the read-only
[Wayfinder index and hashes](../_shared/evidence-contract.md#wayfinder-index-and-hashes)
helper on the complete proposed index before declaring completion. On a valid
result reuse its mechanical checks and hashes for the exact handoff;
unsupported layouts retain all original manual checks, blocked results stop.
For an older map without `Decision index`, report that completeness is unknown
and offer to reconstruct and review the index; do not silently declare it
complete or rewrite the old map as a side effect of starting a task.

For a discovery-origin map, before changing its completion status or the backlog,
verify the origin directory key, source backlog ID or explicit `none`, exact map
path and discovery blocker against the same active feature. Require its one in-progress Open row and the previously bound source ID;
if binding needs a decision, stop. If any identity or ownership evidence is absent, ambiguous
or conflicting, stop before completion and report it. Preserve user text and
unrelated rows. Persist the complete intended item-ID mapping in the map before
writing rows, and update/reuse only exactly matching rows; on interruption repeat
the same mapping without duplicates. Mark `complete` only after all mapped rows,
their associations and origin Context are present and revalidated; if a partial
state cannot be reconciled without guessing, stop without overwriting anything.

Add the needed non-duplicate Open rows to `docs/BACKLOG.md`, then set the map
to `complete` after the verified mapping is present. Each new row uses `Source: discovery`, the exact map path in
`Context`, and `$wf #<id>` as its suggested next step. For a discovery-origin
map, reuse the original in-progress backlog row and active feature; associate it
with its applicable indexed decisions, add the exact map path to its Context,
and do not create a duplicate origin item. Preserve its slug, stage, task text,
research and accepted decisions. If delivering the map would materially change
the approved origin scope, stop and obtain the user's scope decision before
altering it; create additional rows only for genuinely separate outcomes.

After completing a discovery-origin map, validate its index, associations and
all required records using the router’s path safety, complete index,
association and record-read checks; compare historical hashes only if a handoff
already exists. Do not require old hashes for the one-time origin bootstrap. Verify that
the origin map, backlog ID, active directory, discovery blocker and existing
feature artifacts still identify the same paused feature; on mismatch, missing
proof or an existing conflicting handoff stop without overwriting anything.
If no handoff is already recorded, append once to the existing `TASKS.md` the
source map path, concise task-specific handoff and SHA-256 hashes of the raw map
and each relevant decision record. This is a one-time bootstrap for this verified
origin, not a general exception for legacy tasks. If an existing handoff matches,
do not duplicate it; if paths or hashes differ, report the drift and stop. Only
after that bootstrap succeeds, clear the Wayfinder blocker and set the existing
`STATUS.md` next action to `$wf discovery <directory-key>`, retaining `Phase:
discovery`. On later `$wf #<id>` resumes apply normal index/hash/drift checks;
never infer unchanged sources for an unverified legacy task. Repeating completion
must not duplicate rows or handoffs, overwrite user text, or reset progress. Preserve the relationship
between items and map, including dependencies in `Depends`; a shared design or
foundation may precede independently deliverable items when actually required. The completed map stays in `.wf/wayfinders/<slug>/` and
is never moved to `.wf/archive/`. `$wf #<id>` reads the linked map and needed
decisions as specified by the router.
