---
name: wf-pr
description: "Implement $wf pr: create a focused pull request from the current WF task, asking for the target branch with main as the default."
---

# WF Pull Request Creation

Enter through `../_shared/phase-lifecycle.md` in each new context.

Read `../_shared/workflow-contract.md`, `../_shared/archive-contract.md`,
`../_shared/consent-policy.md`, `../_shared/security.md`, and
`../_shared/git-policy.md`.

`$wf pr [#<backlog-id>|<slug>]` creates a pull request for the identified task.
It does not merge the PR. The explicit command authorizes creating and pushing
its temporary PR branch after the target branch is chosen.

## Resolve scope

- Resolve a supplied backlog ID/slug against `docs/BACKLOG.md`. For a Done task,
  use a non-empty `Directory` other than `—` when present under the path
  contract, otherwise the standard numbered then legacy unprefixed directory key.
  Require the selected effective key in either lookup mode to be unique against
  all other Done rows’ explicit and possible historical keys before archive
  access. For v2 require archived `STATUS.md` to identify the selected backlog
  ID before using evidence; for legacy without an ID require unambiguous task
  identity under the path contract. Any mismatch, collision or invalid explicit
  key blocks instead of falling back. For a Done task,
  read only its exact archived `TASKS.md`, `STATUS.md`, `VERIFY.md`, and `REVIEW.md` as
  permitted by the archive contract; never enumerate `.gwf/archive/`.
- Without an identifier, use the current task only when its intended commit set
  and verification evidence are unambiguous. Otherwise ask for the task ID or
  slug and wait.
- Keep `.gwf/archive/**` and `.gwf/closeout/**` local and respect repository `.gitignore`. Do not
  introduce archive files into the PR even if a selected historical commit
  contains them; prepare the task changes without those paths. Never force-add
  ignored WF artifacts or remove local archive copies.
- Inspect `git status`, the current branch, remotes, and commit ancestry. Never
  include uncommitted changes, unrelated commits, `graphify-out/**`, or another
  user's work. Do not stash, reset, or rewrite the source branch.
- Select only commits that clearly belong to the task, corroborated by the task
  scope and changed paths. If a commit mixes task and unrelated work, or the
  intended set cannot be identified, stop and ask which commits to include.

For GitHub issue-bound runs use the tracker contract's exact repository/issue
identity and locally closed integration evidence rather than a Done overview
row. Do not include auto-closing keywords; completion still requires publication
of the checked result to the recorded target. Existing PR consent is unchanged.

## Choose target and prepare branch

- Ask which target branch the PR should use, offering `main` as the default.
  Wait for the user's selection before creating or pushing a branch. A target
  explicitly given in the command counts as the selection.
- Confirm the target branch exists on the configured remote and identify the
  repository and push remote using the same precedence as `wf-submit`.
- Build a separate `codex/<task-slug>` branch from the selected target and
  cherry-pick only the selected task commits in original order. Use a temporary
  worktree when needed to preserve the user's current checkout and dirty files.
  Never force-push. If the deterministic branch name already exists with
  different content, stop and report the collision.
- Run `git diff --check` and a likely-secret scan on the prepared branch before
  pushing. Do not stage or commit unrelated files.

## Create and report

- Check for an existing open PR with the same head and target; reuse/report it
  instead of creating a duplicate.
- Create the PR using the repository's connected GitHub tool when available.
  The body should state the user-visible change and cite only verification
  results present in the exact task reports or confirmed by GitHub checks.
- For a newly created PR, record `.gwf/pr-branches/<PR-number>.md` only when
  this invocation established before creation that the source branch did not
  exist locally or remotely and confirmed that it created both refs for this PR.
  If remote creation was not atomic or its outcome cannot establish creation,
  provenance is unproven. Record the repository host and identity, PR number and
  URL, source repository, branch name, creation head SHA, and creation evidence. Preserve any existing record; never invent
  provenance from a branch name or an existing PR. If creation cannot be proven,
  do not create the record and report that automatic branch cleanup is unavailable.
- Attach every newly created PR to the current Codex task. Report its URL,
  source/target branches, included commits, and any verification not rerun on the
  isolated branch.
- If push or PR creation fails, preserve the branch and report its state; do not
  delete or force-update it automatically.
