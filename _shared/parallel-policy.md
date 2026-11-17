# Parallel Work Policy

This policy schedules subtasks inside one feature, integrating into THAT
feature's worktree. Independent features in different chats instead follow
`multi-task-contract.md`; they may have overlapping paths. Both use
`agent-budget.md` and never require nested worker dispatch.


Run work in parallel only when tasks have no blockers, are independent of
unfinished tasks, and their declared files do not overlap. Give every parallel
task its own linked worktree, created from the same recorded base commit. Use
that mode only when the base contains the task's required inputs and the
task-owned paths are clean; otherwise run the affected task after its inputs
are integrated. A worker edits only its declared paths, runs its targeted
check there, and returns a binary patch, changed-path list, base commit, and
check evidence. It must not commit or edit shared WF artifacts.

The coordinator verifies the patch paths against the task declaration and
uses `git apply --check` before applying it to the integration checkout. A
collision blocks only that task; do not overwrite either version. Keep a
blocked worktree for inspection. Remove a task worktree only after its patch
is integrated and its result is recorded. The coordinator updates shared
artifacts sequentially. Unrelated changes in the integration checkout do not
block task work or readiness checks; task-scope and secret-scan rules remain
in force.

## Sequential task with uncommitted inputs

After prerequisite work is integrated, record the task's allowed paths and the
exact task-relevant input snapshot: base commit and normalized path membership,
file types, modes, bytes or symlink targets, additions and deletions. Include
uncommitted prerequisite results and required task-path state; do not include
unrelated user changes. Apply `_shared/security.md` before reading, copying or
hashing inputs: never read or materialize ignored local secrets unless tracked
or staged. Do not follow symlinks into excluded inputs or outside task scope. If
a required input cannot be included under this rule, stop and report it; do not
copy it to a worker, temporary index or Git object store. If a required dirty path's ownership or contents cannot
be safely established, stop that task without overwriting it.

Materialize the snapshot in a separate task workspace, preserving additions,
deletions, modes and symlinks, and verify its path/content manifest before work.
For a Git workspace, an isolated temporary index may record the snapshot as a Git
tree without creating a commit or modifying the user's index. The worker edits
only declared task paths and returns the snapshot identity, its own exact
changed paths, and a binary patch from that snapshot to its result, plus checks.
Never diff the worker result against the old commit alone: that would include
prerequisite changes. If the baseline, exact patch, or path ownership cannot be
established, stop without integration.

Before applying, recheck that all relevant integration inputs and task paths
still match the handed-off snapshot; check patch paths and run `git apply --check`.
If a relevant path drifted or the patch conflicts, block only that task, retain
its workspace and evidence, and preserve both versions. Apply only the verified
patch; never reset, stash, force-add ignored files, or make a prerequisite commit.
Remove the task workspace only after integration and outcome recording.
