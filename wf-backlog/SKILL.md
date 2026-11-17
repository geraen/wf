---
name: wf-backlog
description: "Capture, show and edit tasks using the project tracker; refresh or migrate the local GitHub Issues overview."
---

# WF v2 Backlog

Enter through `../_shared/phase-lifecycle.md` in each new context.
Read `../_shared/tracker-adapter-contract.md`, `../_shared/backlog-format.md`
and `../_shared/consent-policy.md`.

Resolve the backend first. `$wf backlog` lists live tasks without writes.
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
