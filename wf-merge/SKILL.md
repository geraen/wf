---
name: wf-merge
description: "Implement $wf merge: validate an open pull request, merge using the repository's target-specific method, then safely remove its temporary source branch."
---

# WF Pull Request Merge

Enter through `../_shared/phase-lifecycle.md` in each new context.

Read `../_shared/workflow-contract.md`, `../_shared/consent-policy.md`,
`../_shared/security.md`, and `../_shared/git-policy.md`.

`$wf merge <PR-number|URL>` operates only on the identified PR. Its explicit
invocation authorizes the merge and cleanup described here; it does not authorize
merging a different PR or deleting protected branches.

## Preflight

- Resolve the PR in the current repository and fetch current metadata. Require
  state `open`, a known head and base, and `mergeable=true`.
- Fetch combined commit status/check runs for the exact current head SHA and
  review submissions. Read branch protection/rulesets when available to learn
  which checks and approvals are required. Proceed only when every required
  check and approval is satisfied; if required policy or status is unavailable
  or ambiguous, stop and report it.
- Select `squash` when the base branch is exactly `main`; use a regular `merge`
  for every other base. Pass the observed head SHA to the merge operation so a
  changed PR head cannot be merged accidentally.
- Do not merge a draft, closed, already merged, conflicted, or failing PR. Do not
  enable auto-merge or alter branch-protection settings.

## Merge and clean up

- Call the connected GitHub merge operation with the selected method. Confirm
  the PR reports `merged=true` before deleting any branch. If the merge fails,
  preserve all branches and report the reason.
- Never delete `main` or `develop`, locally or remotely, under any condition.
  Automatic cleanup requires the exact `.gwf/pr-branches/<PR-number>.md`
  provenance record created by `$wf pr`, matching the current repository host
  and identity, PR number and URL, source repository, and branch name. The record
  must establish that WF created this branch for this PR; its name alone is not
  evidence. Missing, inconsistent, or ambiguous provenance, a fork, or an absent
  branch means preserve it or report it absent. Never infer provenance from an
  existing PR or create a record retrospectively.
- After confirming `merged=true`, re-read the remote branch head immediately
  before deletion and require it to equal the merged PR head SHA. Delete only
  with an atomic expected-SHA condition; a prior read followed by an unconditional
  delete is not sufficient. If the remote head changed, the conditional delete
  fails, or the available tool cannot enforce that condition, preserve the branch
  and report why.
- For a matching local branch with the same proven provenance, inspect all
  worktrees and the exact branch tip. Remove a temporary worktree and local
  branch only when the worktree is clean, the branch tip equals the merged PR
  head SHA, and it is not the primary/current checkout. Recheck the local tip
  as part of a conditional deletion; if an atomic condition cannot be enforced,
  preserve the branch. A squash merge may require force deletion; it is allowed
  only after those checks and the confirmed merged state. Never force-remove a
  dirty worktree.
- If remote cleanup succeeds but local cleanup is unsafe or fails, keep the
  merged PR and report the local branch/worktree that remains. Do not retry with
  force or clean unrelated state.

Report the PR URL, merge method, merge commit SHA, and branch cleanup results.
