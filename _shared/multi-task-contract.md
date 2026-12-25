# Independent tasks in multiple chats

Read this contract before resolving a project, task or phase. It governs new
registered tasks; unregistered existing tasks retain the legacy workflow and
are never relocated automatically. All WF projects require a Git working tree
with an existing HEAD commit under `phase-lifecycle.md`. Run its read-only
project preflight before identity resolution; a non-Git directory is unsupported,
not a reason to fall back to legacy execution.

## Tracker branch

Resolve `tracker-adapter-contract.md` first. This contract's canonical backlog
rows, CAS writes, Done projections and backlog commit receipts apply to the
LOCAL backend. For GitHub use repository/issue identity and live issue
fingerprints; `docs/BACKLOG.md` is a generated view, never an integration input.
The hub still owns tracker binding, local archives and journals; the common Git
directory still owns registry and locks. A locally closed GitHub task can await
push while its Issue remains open; submit may resume publication for that exact
archived run. Legacy registered records remain in their old namespace.

## Canonical state and resolution

The **hub** is the explicitly initialized primary checkout, not whichever chat
last ran WF. It owns `docs/BACKLOG.md`, Wayfinder maps, local archive and closeout
journals. The common Git directory owns `wf/state.json`, exclusive resource locks
and task worktree bindings; these are local operational data, never staged.
Use `../scripts/wf_workspace.py` for initialization, start, resolution, locks and
backlog compare-and-swap. Invoke its `--help` for exact arguments. Initialize with
an explicit hub and target; reuse them thereafter. Resolve an initial target from
an explicit user instruction or repository policy; otherwise ask once. Never
assume a remote's default branch. No remote action is needed.

The helper requires POSIX file locking (macOS/Linux); unsupported platforms
report unavailability and retain sequential legacy behavior rather than pretending
to provide safe multi-chat ownership. This platform fallback still requires
a valid Git project; it never authorizes execution without Git.

Classify new tasks before selecting their workspace under the
[current checkout contract](current-checkout.md). A new light task in the
current checkout binds the hub and target branch. Full tasks and isolated light
tasks get a linked worktree and private local branch before source edits.
Before selection, read applicable user
and project Git policy. An explicit exception permitting WF local isolation
branches is sufficient authorization; do not ask again per task. Without an
exception, an explicit branch prohibition takes precedence: report the conflict
and wait for user direction rather than overriding it or silently sharing files.
Final integration uses the policy's target, never a temporary branch. Record its directory key, hub,
worktree, branch, target and base commit in STATUS.md. Artifacts live at
`<task-worktree>/.wf/artifacts/<directory-key>/`. The local registry points to
that exact directory; never scan other worktrees or archives to guess ownership.
`docs/BACKLOG.md` in task worktrees is a non-authoritative Git snapshot: do not
edit, stage, or use it for workflow routing. Read the hub backlog and exact hub
Wayfinder paths; retain the existing path validation and hashed handoff rules.
Other project documents remain task-local code/documentation inputs.

### Worktree root for new isolated tasks

The default path is `.git/wf/worktrees/<directory-key>`. To create new isolated
checkouts outside the hub, configure the hub's local Git setting `wf.worktreeRoot`
with an absolute path without symlinks or `..`. WF creates the checkout under
`<root>/<directory-key>/<hub-directory-name>`. For Codex Desktop run this in
the hub checkout before starting the task:

```sh
git config --local wf.worktreeRoot "$HOME/.codex/worktrees"
```

Use the resulting checkout path when attaching it to the Codex chat. Remove
the setting with `git config --local --unset wf.worktreeRoot` to restore the
default for future starts. Existing tasks resume at their saved paths after
either change. The hub, registry and locks stay in place.

### Auxiliary workspaces and scratch

Do not create an implementation, integration, or release worktree/clone in an
OS temporary directory if it can carry the only copy of edits, a local commit,
or a journaled candidate needed after interruption. Keep it under the task's
persistent workspace area and record its exact path in the owning task or
operation. This includes detached checkouts made directly with Git, not only
registered task worktrees. If the persistent root is unavailable, stop before
creating the checkout; do not fall back to `/tmp`, `/private/tmp`, or `TMPDIR`.

OS temporary space is only for reproducible, invocation-local scratch. Its
creator owns cleanup at exit, including ordinary failure. Never infer a
worktree is disposable from its path or age. Do not delete task worktrees as
part of scratch cleanup or force-remove a checkout that may carry unique work.

### Retirement of a closed isolated worktree

With explicit authorization for the exact closed task, run from the hub
`wf_workspace.py retire --hub HUB --task KEY --check` first; then omit `--check`
to retire it. The helper requires the retained archive, exact closed result
reachable from its recorded target, an unlocked/unowned/unqueued workspace and
a clean checkout including ignored/untracked files and index flags. It proves
source ancestry or exact replay onto the recorded squash result's parent.
A mismatch, unsupported case, uncommitted edit or unknown file means preserve
the checkout; never force, reset or blindly clean it. The operator must confirm
no external process is using it. A checked result is not deletion authorization.

Retirement records the source/result commits before ordinary Git removal.
The existing closed lifecycle, original binding, task branch, archive and
history are retained. A retired path is expected to be absent; a reappearing
path or missing unretired worktree is an error. If interrupted after recording
the prepared receipt, retry the exact command; it rechecks existing checkout
evidence or reconciles confirmed Git removal. Do not edit the registry manually.
Status stays read-only and never performs cleanup. This is a separate operation,
not implicit permission to delete worktrees on successful integration.

### Explicit integration target for isolated tasks

The registry's target is the default. An isolated GitHub or standalone task may
explicitly name an existing local integration branch via `start --target BRANCH`. Record this
branch in STATUS.md. Current-checkout tasks still require the default target.
The shared FIFO and ownership stay at the hub so tasks for different branches
cannot publish concurrently.

Before implementation, changing an existing isolated task's target requires
explicit user direction, its current binding, and the ordinary task lock.
Verify the tracker identity, unchanged handoff, and source base. Record the
intent in the task STATUS.md, then run
`wf_workspace.py retarget --hub HUB --task KEY --owner TOKEN --expected-target OLD --target NEW`.
The new branch must contain the recorded base. The helper preserves the task's
base, branch, worktree, and tracker identity. Update the existing STATUS.md target
from the returned binding and verify it. On an interrupted retarget, read the
binding and reconcile the recorded intent before proceeding. Never rewrite an
integration or closeout journal to change a target.

Resolve commands in the current worktree. An explicit key that belongs to a
different task is an error, not permission to switch silently. From the hub,
an explicit key may select its worktree for execution; if several tasks exist,
require a key for phase commands. Bare `$wf` shows all registered tasks read-only
with mode, phase, blockers and next command; it selects none and does not archive.
A supplied key or backlog ID must resolve uniquely. Never fall back to another
artifact when registry, identity, branch or worktree validation fails.

Integration has one explicit execution-context exception: the coordinator resolves
and owns the original task, but verify/review/check may use a journal-bound
combined-candidate worktree as source/check cwd. The context pins original
artifact root, temporary source root, task/token, target and candidate tree;
reports remain in the original artifact, and fingerprints name which source root
they cover. Validate repository/worktree identity and context on every phase.
Never register the temporary workspace as a task or permit a bare phase there.
See integrate step 8. Without that proved context reject unregistered worktrees.

Before starting, validate dependencies and all source handoffs under the router.
Only then reserve the workspace, create the artifact and start the selected tracker
item when applicable. Recheck the
selected row before each write. A dependency must be Done in the central backlog,
which for registered tasks means integrated and closed. Separate tasks may edit
the same paths in their isolated worktrees; this is distinct from disjoint-path
parallel subtasks inside ONE task under `parallel-policy.md`.

## Exclusive ownership and shared writes

Acquire a persistent `task-<directory-key>` resource lock with an invocation token
before any task mutation; read-only status needs no persistent task ownership. Hold it through delegated
workers and release it on normal exit, including a human decision, slot wait or
ready-to-integrate handoff. A second invocation cannot mutate the same task.
For current tasks the helper acquires both task and integration ownership
atomically; follow the current checkout contract for reservation and handoff.
A crashed invocation's lock remains: report owner and require explicit recovery;
never expire or steal locks merely because they look old. Registry/state and
backlog changes use helper-managed short exclusive control locks; read fresh
bytes under the lock and write by expected hash. No blind whole-file rewrites,
unbounded lock polling or read-then-unlocked writes. Status and backlog read open the
EXISTING control guard read-only and take a shared lock; they create no control
files and may run concurrently. Writers retain the exclusive lock and existing
ownership/CAS rules. A missing/unsafe guard is a control-state problem, not
permission to recreate it during a read. Guard acquisition waits at most five
seconds on OS contention only. Completion holds the exclusive guard through the
optional bounded CodeGraph hook so competing operations can report busy and retry;
the hook retains the guard if its invoking helper is interrupted. New integrations use the agent-serviced
[FIFO waiting procedure](../wf-integrate/SKILL.md#fifo-waiting), without holding
task ownership or worker slots while queued; only waiting requests expire,
never persistent ownership. Other contention ends safely after the bounded wait.
For runtime access errors use the Runtime access protocol in `consent-policy.md`.

All backlog writers (including backlog, Wayfinder, binding, migration and check)
use the canonical hub backlog and compare-and-swap; retry only after rereading
and semantically revalidating the requested operation. Preserve other rows and
user text. Before each lifecycle write record its selected row before/after,
whole-file pre-write hash and invocation token in the owning task STATUS.md
(or an exact operation journal for pre-task backlog work); record the returned
post-write hash afterwards. Integration uses this evidence to distinguish
WF-owned dirty lifecycle rows from unknown user edits. If the write completed
but its receipt is missing, verify exact expected bytes before recording the
observed result; never invent an absent pre-write authorization. No common inter-chat agent scheduler is introduced.

## Fingerprints and candidates

For registered tasks, store the exact canonical task row and relevant dependency
rows, schema and handoff hashes as workflow evidence. Do not hash the entire
mutable backlog as source evidence. Unrelated row edits do not stale a task;
changes to its own row, dependencies, source, checked docs/policies or handoff do.
If production behavior actually consumes the whole backlog, include that file
as a real source input and apply ordinary freshness rules instead.

Exclude the task-worktree backlog snapshot and WF operational artifacts from
source candidates. Bind verify/review to exact base plus task-owned candidate
bytes, modes, additions/deletions and relevant unchanged context. A plain
`base...HEAD` never proves coverage of uncommitted changes: materialize the
candidate in an isolated index/tree, record both tree and patch, and review that
exact result. No prerequisite commit is needed. Do not include another task's
code, registry, locks, local archives or journals.

## Readiness, integration and closeout

For a registered task `$wf check` before integration validates readiness only.
On pass set `Phase: ready-to-integrate`, keep Open/in-progress and all review
inputs, and suggest `$wf integrate <directory-key>`. It does not archive or clean
review files. An autonomous caller immediately invokes `$wf integrate`; a direct
manual check returns the suggestion, under
`phase-lifecycle.md#execution-intent-and-continuation`.

Local integration consent comes from the approved autonomous task or a direct
integrate/run request under `consent-policy.md`: preparation, one squash commit
and publication to the recorded local target. It never pushes, creates a PR, rebases a
published branch, or deletes a task branch/worktree. Follow
`../wf-integrate/SKILL.md`. Done, artifact cleanup and archival remain owned by
`$wf check`, called within the integration transaction only after the code is
integrated. Removing temporary prototype application source belongs to
implementation BEFORE final verify/review under
`../wf-prototype/SKILL.md#handoff-and-cleanup-ownership`; it is not closeout
artifact cleanup.
The hub owns the final archive and journals; the active reports stay task-local
until that move. Integration records source/target identities, exact code and
backlog candidates, checked context, evidence and resulting commit outside the
archive. An interrupted transaction blocks only further integration into that
target; other independent tasks can continue.

A whole-file hash is still required for a single compare-and-swap write, but
must not become a lasting task freshness dependency. After unrelated backlog
changes, re-read and prove only the selected row transition. The archive recovery
journal for registered tasks records the selected row before/after plus the
whole-file hash of each actual write; recovery can rebase that row transition on
new unrelated rows only when identity, intended change and final evidence are
proved. A same-row change or missing proof stops recovery. Legacy journal hash
rules are unchanged.

## Submission and compatibility

For integrated tasks, submit reads the exact permitted archived reports plus the
selected integration record; it never recreates their code commit. Require the
recorded commit to be an ancestor of the target and its tree to match integration
evidence. Check freshness against the recorded integrated candidate, not today's
entire target tree: later integrated tasks may legitimately change the same files.
A changed/reopened task requires fresh evidence and a new integration.

The local backlog may contain uncommitted lifecycle edits for OTHER tasks. Build
only the selected row's Done transition against target HEAD for its commit;
never commit the full live backlog. Preserve other live rows in the hub working
file. See integrate for the narrow, journaled reconciliation exception.

When submit is invoked on this task, operate on its recorded target, list all
outgoing commits to the same-named configured remote branch, and push only after
validating every outgoing commit is within the user's publication authorization.
Explicit task submit authorizes its WF-proven integrated commits; unknown or
unrelated unpublished commits require explicit approval of that exact list.
No outgoing commits is a read-only no-op for the local backend. On GitHub,
resume any pending Issue completion only after proving publication under the
tracker contract; never skip it merely because push already succeeded. Never force-push.
Existing non-registered tasks retain legacy check/submit/PR behavior. Starting
another task does not move their files or authorize migration; warn if a legacy
task still writes into the hub and block overlapping integration there.
