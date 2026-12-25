---
name: wf-backlog
description: "Capture, show, edit and pause tracker tasks; refresh or migrate the GitHub Issues overview."
---

# WF v2 Backlog

Enter through `../_shared/phase-lifecycle.md` in each new context.
Read `../_shared/tracker-adapter-contract.md`, `../_shared/backlog-format.md`
and `../_shared/consent-policy.md`.

Resolve the backend first. `$wf backlog` uses tracker `list --overview` to list
live tasks without writes and shows «На паузе» with `$wf #N` for paused rows or
Issues. For mutations or exact run identity use a fresh `get`, not the overview.
`$wf backlog refresh` explicitly refreshes the GitHub overview;
`$wf backlog migrate` performs only the user-approved migration after source
snapshot, active-task and duplicate checks. This is separate from v1 artifact
migration. Use the installed `../scripts/wf_tracker.py` with the bound hub.

Search for duplicates and an existing implementation before adding an item.
GitHub creation/editing uses tracker operations with explicit scope, expected
fingerprints and stable operation IDs; preserve human text and labels. Refresh
the view after success and report refresh failure separately, never recreate
the successful task. Local projects retain guarded one-row Markdown changes.
Use `$wf #<id>` to start an Open task; do not perform feature planning here or
create intermediate local issue files.

## Pause a started task

For `$wf backlog pause #N` resolve the exact existing run by tracker identity.
Use the shared [pause gate](../_shared/phase-lifecycle.md#task-pause) and acquire
the run's ownership. An active owner in another invocation blocks the request.
For a legacy local run use the exact hub artifact and acquire its task resource
without registering or relocating it. Pass the invocation's `WF_OWNER_TOKEN`.

- GitHub: read the live fingerprint and call tracker
  `pause --number N --expected SHA --task KEY`. Refresh after a canonical change.
- Local: first read the canonical backlog and its SHA with the workspace helper.
  Call tracker `prepare-stage --number N --expected SHA --task KEY --stage paused`.
  If `before` equals `after`, report the existing pause. Otherwise record the
  selected row receipt per the multi-task contract and pass the returned `text`
  as UTF-8 to workspace `backlog write --expected SHA --input FILE`. Recheck the
  selected row before retrying a stale write.

Report «На паузе» with `$wf #N` as the next command for both backends. Keep the
stored phase and next action. Release invocation ownership on handoff.
