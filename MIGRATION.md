# Move project workflow data to .wf

New projects use `.wf/`. For an existing project that used the previous
artifact root, finish active WF tasks and resolve unfinished operations
before switching the package version.

1. Check the project hub and any linked worktrees for the previous hidden
   artifact root. Identify it by its WF data, such as `artifacts/`,
   `archive/`, `wayfinders/` or `operations/`. Make a backup before moving it.
2. In each checkout that has workflow data to move, check for an existing
   `.wf` directory, file or symlink. If the destination exists, stop and
   reconcile the contents manually before proceeding.
3. Rename the previous root to `.wf` in the same checkout. Keep its subtree
   structure and archived reports intact.
4. Update project Git exclusions to cover `.wf/`. Update paths in live
   project records, such as backlog map links, when they point into the old
   root. If a project keeps reusable v2 templates, update their header to
   `<!-- wf-schema: 2 -->`.
5. Run `$wf` in the hub and check that it reports the expected project
   status before starting another task.
