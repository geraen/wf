---
name: wf-submit
description: "Implement $wf submit: prepare a local change for commit and push it to the same-named branch on the configured remote."
---

# WF v2 Submit

Enter through `../_shared/phase-lifecycle.md` in each new context.

Read `../_shared/workflow-contract.md`, `../_shared/archive-contract.md`,
`../_shared/consent-policy.md`, `../_shared/security.md`, and
`../_shared/git-policy.md`.

## GitHub publication completion

Apply `../_shared/tracker-adapter-contract.md#integration-and-publication`.
For an issue-bound run, resolve the exact locally closed integration record and
archived reports instead of requiring a Done overview row. Validate issue
identity, requirements fingerprint, candidate/verification/review and target
ancestry before publication; preserve existing outgoing-commit consent rules.
After a successful push or proof of earlier publication, including a retry
with no outgoing commits or an already completed selected Issue, run
`wf_tracker.py --project <hub> reconcile --target <published-branch> --number N --expected <integration-fingerprint>`.
For a standalone submission in a GitHub tracker project omit both issue arguments.
Use this step on both registered and legacy submission paths. Never run it after
a failed push. Report each blocked Issue and any overview error separately
from the proved publication. Retry reconciliation without another commit or push.
Never use the default branch as a substitute or add issue-closing keywords.
The Done-row and local backlog lifecycle rules below apply only to local or
historic legacy task records; they do not prohibit completing a GitHub Issue.

## Registered integrated task

Resolve the exact archived reports and selected integration record under
`../_shared/multi-task-contract.md`. For a local backlog item resolve its Done
row in the hub. For a standalone task use its exact registered key and local
closeout evidence. This is the only
additional exact integration-record read; never enumerate journals or archives.
Require completed closeout, matching task identity and immutable result commit,
valid verify/review and integration evidence, and result-commit ancestry in the
recorded target. Compare code evidence against that result tree, not later task
changes. A partial integration/closeout blocks submit.

Do not create another code or backlog commit. From the hub publish the recorded
target to its same-named configured remote branch using the push rules below.
Before push list every outgoing commit; require task/WF provenance or explicit
user authorization of unrelated commits. Explicit submit authorizes normal push
of the proven task integration, not unknown intervening user work. No remote or
ambiguous remote retains the local result and reports the blocker. With no outgoing
commits, local trackers need no writes. GitHub trackers still reconcile the
published target after proof. Never publish the private task branch. Recheck
local/remote tips before push; a changed tip stops without force or retry.
Return after this registered path; the isolated-index commit procedure below is
for legacy tasks only.

## Legacy task submission

Resolve the selected task from its Done backlog row and existing directory key.
A non-empty `Directory` value other than `—` is authoritative; require it to
be unique against every Done row’s explicit and possible historical keys under
the path contract and do not fall
back if invalid. Empty, absent or `—` uses historical lookup. For an explicit
key or historical lookup, check the selected effective key against every other
row’s explicit and possible historical keys before archive access. For v2
require archived `STATUS.md` to identify the selected backlog ID before using
evidence; legacy reports without an ID need unambiguous task identity under
the path contract. Mismatch, collision or missing identity blocks. Otherwise use the standard numbered
then legacy unprefixed key.
The active artifact must be absent and the exact archive destination must exist.
Read only that task's archived `TASKS.md`, `STATUS.md`, `VERIFY.md`, and
`REVIEW.md`; never enumerate the archive or read other archived tasks. Require a
passing closeout, valid verification and review, and explicit recorded acceptance
of every non-blocking risk. Unaccepted, blocking, incomplete, or stale evidence
blocks submission. Scan staged, tracked and non-ignored untracked files under
the security policy; do not read ignored local secrets unless tracked or staged. Prepare the commit message and summary from these exact reports.

When complete Closeout evidence exists, compare the intended candidate with
`STATUS.md` Closeout evidence: its recorded
base commit, exact task-scoped path membership, contents, file types and modes,
including additions, deletions, symlinks and binaries, and the post-closeout
`docs/BACKLOG.md` hash. Compare the post-transition backlog entry to the
commit candidate in place of its pre-closeout entry; compare all other entries
unchanged. Recompute checked source and supporting context
scope and its per-path manifest from Closeout evidence, including relevant policies
and unchanged documents. For the backlog only, compare the recorded post-closeout
hash against the exact permitted row transition rather than the pre-closeout hash; use `REVIEW.md` to check the recorded candidate and verdict. Compare
the exact tree to be committed, not just the current working files. Any known
mismatch, unexpectedly missing task path, changed context, or unidentifiable
commit scope stops submission; a path recorded as deleted must remain absent; do not treat old verification as current. Do not modify the
archived reports. A new or reopened task must establish fresh evidence.

For a legacy closed task only, if required closeout data was never recorded and
cannot be reconstructed, manually inspect the exact proposed commit, explain the
missing evidence and its risks, and request separate explicit confirmation for
that commit before proceeding. Record the SHA-256 of the exact manually reviewed
candidate tree and all context available; recheck that same tree hash immediately
before commit and before push. Do not pretend absent evidence was compared.
Never use this exception for a known mismatch,
unaccepted risk, missing task identity, or an unsafe commit scope. Record the
confirmation and unverified limitation in the submission report outside the
archive, or in the conversation when there is no report; do not claim the
commit passed the old verification.

Build the candidate using an isolated temporary Git index based on the current
HEAD; stage only task-owned paths and the already-completed backlog update into
that index. Verify its exact tree, changed path set, content and modes against
Closeout evidence before committing, or against the manually reviewed tree hash
in the legacy exception. Never include unrelated user changes or
`graphify-out/**`; never stage `.wf/archive/**` or `.wf/closeout/**` or bypass ignore rules. Preserve
the user's real index and working tree. If task paths have staged user changes,
partial overlaps, unmerged entries, or an exact candidate cannot be isolated,
stop before committing without changing the real index. Detect concurrent index
or HEAD changes and stop rather than overwrite user work.

After a successful commit, reconcile only the committed task paths in the real
index to the new HEAD, without changing unrelated index entries or working-tree
contents. If this reconciliation cannot be safely completed, preserve the
commit, report the exact state and do not push; never reset or stash the whole
index. Verify that the created commit contains exactly the intended candidate
and that unrelated index entries remain unchanged before any push. Respect
repository `.gitignore` rules; previously tracked archive cleanup is separate.
`$wf submit` does not change the local backlog or archive lifecycle. Apply GitHub
publication completion above after verified publication.

When the user explicitly invokes `$wf submit`, create the commit and then push
the current local branch to the remote branch with the same name, regardless
of the upstream's current branch name. Use the configured push remote in this
order: `branch.<name>.pushRemote`, `remote.pushDefault`, then
`branch.<name>.remote`; if none is configured, use the only remote when exactly
one exists. If there is no remote or multiple remotes remain ambiguous, keep
the commit and report the blocker. Do not submit from detached `HEAD`.

Push with the explicit refspec `HEAD:refs/heads/<current-branch-name>` and
`--set-upstream`, so a feature branch tracking `origin/develop` is pushed to
`origin/<feature-branch>` and then tracks that matching branch. This invocation
authorizes that normal push; do not ask again. If the push is rejected, keep the
commit and report the blocker without force-pushing. Do not assume GitHub or
GitLab, and do not create a remote PR/MR without separate explicit confirmation.
Never force-push without explicit confirmation.
