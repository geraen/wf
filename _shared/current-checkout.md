# Light tasks in the current checkout

## Select and start

After Git preflight, read project Git policy and resolve the configured hub,
target, and existing task identity. An existing run keeps its recorded
workspace and phase. For new work, resolve the tracker item and validate its
dependencies and handoff when applicable. Classify the agreed scope under
[Modes](workflow-contract.md#modes) before registering or starting the tracker
item. Select the primary checkout for new light work, whether the source is a
GitHub Issue, a local row, or a standalone request. Use the isolated route for
full tasks, a project policy requiring isolation, or explicit user direction.

Before starting in the primary checkout, prove the caller is in the hub and
the configured target is checked out. Name the exact candidate files (including
planned additions/deletions) and the files that checks or policy rely on. If the
scope or safety of other changes as check inputs is uncertain, stop before
source edits or a tracker transition and report the blocker. Preserve unrelated
working and staged edits. A failed checkout gate never selects another checkout
or starts an isolated run automatically.

Use the installed `wf_workspace.py init --hub HUB --target TARGET` when the
registry has yet to be initialized. For a new current task use:

```text
start --hub HUB --target TARGET --task KEY --in-place --owner TOKEN
      --path FILE [--path FILE ...] [--context FILE ...]
```

Pass the existing `--issue-repository` and `--issue-number` for GitHub, or
`--backlog-id N` for a local row. A standalone request uses a unique
`L_<slug>` key and neither tracker argument, including if it is explicitly
isolated. Record the returned base, source,
paths, checkout and target in the standard TASKS/STATUS artifacts at
`HUB/.wf/artifacts/KEY/`. Apply the normal tracker start **after** the helper
has reserved the checkout and acquired task and integration ownership. Pass
`WF_OWNER_TOKEN` for issue mutations as usual. Standalone tasks do not create
or change a tracker item. Verify the live requirements and dependencies at
the same points as for isolated tracked tasks.

## Own and verify

Only one open current task may reserve the hub. This reservation also prevents
other WF integrations from changing the target during a manual handoff or a
paused run. Existing isolated implementations can work in their own checkouts.
Each mutating invocation uses its own token. For the exact existing run acquire
both resources with `current claim --hub HUB --task KEY --owner TOKEN` before
any edit, then validate recorded phase, tracker and source evidence. Do not
acquire these locks again in nested phases. Release both with `current release`
at normal handoffs. A crash follows existing lock recovery. A paused run retains
the checkout reservation until that run closes or the user explicitly directs
recovery. At a scope expansion or a full-mode trigger, stop and preserve edits.

Implement, run the project checks, and perform normal light review in this
checkout. Reviewers can use a frozen read-only capsule. Check the intended
candidate, policies and supporting context under the existing evidence contract.
Revalidate the baseline, source ownership, changed paths and context after each
handoff and immediately before local publication. If context or candidate
changes, require fresh affected checks and review. The archive, journals,
artifacts and GitHub overview are operational files outside the code candidate.

## Commit and close

At readiness check, use the normal gates including documentation impact,
security scanning and review coverage. Follow the integration skill's
recovery/publication rules in the hub:

1. Have check PREPARE the exact closeout journal. For a local row use the
   existing target-HEAD backlog projection and separate live compare-and-swap
   row transition. For GitHub or standalone, prepare artifact closeout without
   a local row projection. Never write a GitHub overview as part of the commit.
2. Use `current candidate --hub HUB --task KEY --owner TOKEN` to materialize the
   candidate tree in a temporary index at the registered base. For a local
   row pass `--backlog-file FILE` with the checked target projection. Bind the
   verify/review evidence to that exact tree, accounting for only the approved
   backlog transition under check. Record the checked tree and the existing
   integration journal evidence with the hub as both source and target and
   without a temporary source context.
3. Under both locks run `current publish` with the same arguments plus
   `--tree SHA --message MESSAGE`. It checks the tree, records the one result
   SHA, updates the target by compare-and-swap, and reconciles only the
   committed index entries. It does not copy over working files. On recovery
   run the same operation with the proved tree and the exact journal. If the
   target moved beyond the recorded base/result, the candidate or inputs
   changed, or the Git index is locked or changed on the affected paths, stop
   with the recorded state. Never delete an unknown Git lock or reconstruct
   absent evidence. If the candidate is empty, report the no-op and resolve
   the task explicitly rather than creating an empty commit.
4. Check FINALIZE owns archive/cleanup and, for a local row, the surgical
   live transition to Done. For an Issue or standalone, validate the result
   commit and local archive with that exact source identity, with no row step.
   Create the verified closeout confirmation under `archive-contract.md` and run
   `complete` with the exact SHA under both locks. For GitHub, record
   `awaiting-push` and retain the normal submit/remote completion boundary.
   Completion releases checkout ownership after the local closeout, including when
   awaiting-push recording needs a retry. Recover pending tracker operations
   from their journals without repeating the commit or allocating a checkout.

An in-place standalone run ends on local closeout. A later explicitly
authorized publish uses its exact archived result with the usual remote and
outgoing-commit checks and no tracker lifecycle operation.
