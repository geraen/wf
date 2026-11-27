# BACKLOG.md Format

For registered tasks `multi-task-contract.md` makes the hub copy canonical.
Every writer uses helper compare-and-swap; worktree copies are never mutated.
`ready-to-integrate` is a task phase, not a new backlog Stage: keep the row
Open/in-progress until integrated closeout. Only the selected row enters its
integration commit; never include concurrent lifecycle edits of other rows.


Use `docs/BACKLOG.md` for ideas and deferred work that should not interrupt the current task.

## GitHub projects

This editable table format applies to the local backend. For GitHub use
`tracker-adapter-contract.md`; `$wf backlog refresh` regenerates the view and
`$wf backlog migrate` explicitly migrates an existing local backlog. Issue IDs
are public task IDs; legacy references are qualified through migration metadata.
Never hand-edit or CAS-write rows under the GitHub overview marker.

## Sections

```markdown
# Backlog

## Open

| # | Stage | Описание | Приоритет | Depends | Source | Context | Suggested next step | Добавлено | Slug |
|---|-------|----------|-----------|---------|--------|---------|---------------------|-----------|------|
| N | — / in-progress / paused | <описание> | P1 | — | user | <короткая причина или контекст> | `$wf #N` | YYYY-MM-DD | — |

## Done

| # | Описание | Slug | Date | Directory |
|---|----------|------|------|-----------|
| N | <что было сделано> | <feature-slug или —> | YYYY-MM-DD | <directory-key или —> |
```

## Field Defaults

- `Source`: use one of `user`, `discovery`, `review`, `verify`, `submit`.
- `Context`: keep it short; explain why the item exists or what must not be forgotten.
- `Suggested next step`: one short action, usually a command or explicit start step.
- `Slug` in Done: use the unprefixed feature slug when available; otherwise `—`.
- `Directory` in Done: optional for historical tables and rows; for newly closed
  features, when the column exists, record the exact existing active directory
  key, including any legacy name. Missing column, missing cell or `—` uses
  historical path resolution. A nonstandard key requires the column before
  closeout; standard historically recoverable keys do not require it.
  Adding the column changes only the header and separator; never rewrite existing
  Done rows merely to fill it.
- `Stage`: use `—` before work begins, `in-progress` after `$wf #N` starts it,
  and `paused` for an explicit pause before implementation. A paused row stays
  in Open, keeps its binding and blocks dependents until Done.
- `Depends`: use `—` for none, or a comma-separated list of unique backlog
  references such as `#12, #34`. IDs must be positive integers; whitespace
  around commas is allowed. A dependency must resolve to exactly one backlog
  row across Open and Done. For start or resume, every direct dependency must
  be Done. Detect cycles through reachable Open rows before starting; Done
  rows have no `Depends` field and are terminal. Missing, malformed, duplicate,
  self-referential, cyclic, or still-Open dependencies block the item.

## Rules

- Do not add duplicates; merge context into the existing item.
- Keep Open actionable.
- `$wf #N` keeps the item in Open, records its slug, and marks it `in-progress`.
  A paused item returns to `in-progress` only after its existing run passes the
  resume checks. The transition changes only the Stage cell.
- A completed wayfinder map adds one or more non-duplicate Open rows with
  `Source: discovery`, its exact map path in each `Context`, and `$wf #N` as
  each suggested next step. Record real dependencies in `Depends`. Starting a
  linked item follows the Wayfinder handoff in `../wf/SKILL.md`. The map’s
  Decision index explicitly associates each item with its applicable decisions
  (or an explicit none) as defined by `../wf-wayfinder/SKILL.md`.
- Bind an active v2 feature without `Source backlog` before closeout as directed
  by `../wf-check/SKILL.md`; never create a duplicate or relabel a Done row.
- Move a completed item to Done only during a passing final check, with its slug
  reference and exact directory key.
