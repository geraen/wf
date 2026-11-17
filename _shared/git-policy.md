# WF Git Policy

Registered tasks use `multi-task-contract.md` and `../wf-integrate/SKILL.md`.
Private local task branches are isolation workspaces. Read the actual project
and user policy: an explicit WF exception authorizes these local branches without
asking again, while final commits still go to the recorded target (develop when
specified). A blanket separate-branch prohibition without such an exception
remains a blocker requiring user direction; this skill cannot override it.
Never publish these branches automatically. An approved autonomous task or
direct integrate/run request authorizes its local squash commit and expected-HEAD
target update under `consent-policy.md`, never push. Preserve user index
and files. Hub-dirty exceptions are proved WF-owned backlog row edits and
unrelated unstaged generated output established under `wf-integrate/SKILL.md`;
exclude and preserve the latter, and reconcile backlog rows under the integration
journal without committing other tasks' rows.


## Safe defaults

- Use `git status --porcelain`, `git diff`, and `git diff --cached` freely.
- Do not use `git stash` as a baseline mechanism unless the user explicitly approves it.
- Do not discard, reset, or overwrite uncommitted user changes.
- Treat unknown dirty files as user work. For intended-working-tree scope,
  compare changed paths with the active task's declared paths: only a change
  that overlaps those paths blocks the task. Unrelated staged, tracked, and
  untracked changes do not block readiness and must never be included in its
  candidate or commit. Scan staged, tracked and non-ignored untracked files for
  likely secrets under `_shared/security.md`; never read ignored local secrets
  unless tracked or staged.

## GitHub overview and publication

Apply `tracker-adapter-contract.md`. A generated `docs/BACKLOG.md` is excluded
from code candidates, fingerprints and automatic task commits; preserve its
index/worktree state. Only an explicitly scoped migration may commit the initial
view and binding. Local editable backlog projections retain existing rules.
A published result may complete its Issue only after source/check evidence and
remote target ancestry are proved. Issue updates do not authorize project push.

## Baseline checks

Prefer comparing current checks against a known base branch or recorded previous check result. If no baseline is available, run current checks and mark baseline as unknown.

## Generated Graphify output

Exclude `graphify-out/**` and unrelated untracked files from WF
intended-working-tree scope checks. Report generated output separately, but do
not treat either as a feature blocker or stage it with the feature. Any
path-overlapping change or likely secret remains a blocker. Secret scans cover
all files in the security policy scope regardless of task scope.

## Local archives and ignore rules

Repository `.gitignore` rules take priority over WF artifact-staging instructions.
Keep `.gwf/archive/**` and `.gwf/closeout/**` local and exclude them from new
commits and PR changes. Closeout journals remain available for safe recovery.
Never force-add ignored WF artifacts. Ignore rules do not untrack existing files;
cleanup of previously committed archives needs separate explicit authorization
and must preserve local copies.

## Submit

Commit only intended files using the isolated-index and exact-tree checks in
`wf-submit/SKILL.md`; preserve unrelated staged and unstaged user changes. When
the user explicitly invokes `$wf submit`, push
the resulting commit to the same-named remote branch and set it as upstream;
that command is explicit confirmation for this normal push. Use the configured
push-remote precedence from `wf-submit`; if it is ambiguous, keep the commit
and report the blocker. For other actions, push only after explicit
confirmation or the standing WF package authorization below. Never use force
push unless the user explicitly asks for it and the risk is explained.

## WF package publication

The user grants standing authorization across chats for the WF package itself:
after explicitly agreed WF changes and successful applicable checks, commit only
those changes and push to `main` in `https://github.com/geraen/wf` without another
commit/push question. This also applies to the change recording this rule.
Verify the package repository, origin fetch/push destination and outgoing commits
before publication. Preserve unrelated staged/unstaged work and never publish
unrelated commits. Verify the remote main SHA after push and report the commit.
If checks fail, the destination differs, the remote diverges or unrelated work
would be published, preserve the work and report the blocker; do not force push
or rewrite history. This grants no consent for new changes, other projects,
PR creation or bypassing runtime permissions.
