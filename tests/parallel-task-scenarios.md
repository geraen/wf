# Independent task and capacity scenarios

Run helper behavior with `python3 -m unittest discover -s tests -p 'test_workspace.py'`.
For skill behavior, use disposable repositories and a coordinator with these
inputs. These scenarios are acceptance cases, not a claim of automated coverage.

| Scenario | Expected observable outcome |
| --- | --- |
| Two chats start independent tasks from develop | Distinct private branches, worktrees, indexes and artifacts; one canonical hub backlog |
| Both tasks edit the same source path | Each sees its own bytes; neither change enters the other's candidate |
| Explicit task B command inside task A | Refused; no artifact or index changes |
| Second writer for task A | Resource ownership refused; no implicit takeover |
| Concurrent status/backlog readers with read-only guard | Shared locks coexist; no control-file creation or write access |
| Reader while writer holds control guard | Non-blocking busy result; no unlocked read or permission escalation |
| Writer while readers hold shared control guard | Exclusive acquisition refused until readers release; state/backlog unchanged |
| Missing guard during read | Stop preserving registry; do not recreate guard |
| Two backlog writes based on same hash | One succeeds, the other is refused without losing the first update |
| Unrelated row changes after A verification | A source evidence remains current; check revalidates A row and dependencies |
| A's own row/dependency or source changes | Evidence becomes stale; no integration from old verdicts |
| A ready, not integrated | Remains Open/in-progress, reports retained, runner suggests integrate |
| A integrates while B has a live in-progress row | A commit contains only A code/Done transition; hub working backlog retains B lifecycle edits |
| B integrates after A | Candidate assembled over current A result; combined mandatory checks and review assessment required |
| B conflicts with integrated A | Preserve B and preparation workspace; only B blocked, no target overwrite |
| Hub has unknown/staged changes | Integration stops preserving index and files |
| Target HEAD changes after combined verification | Expected-old publication rejected; keep candidate and evidence |
| Failure after publication before archive | Retain journal/lock; explicit recovery finishes same commit once, without replaying source patch |
| Cleanup failure | Task is not reported successfully Done; retain recovery evidence and partial state |
| Integration phase in unregistered temporary workspace | Allowed only with proved task/token/source context; reports remain in original task artifact |
| Recovery after row Done or archive move | Exact journal routed before Open/artifact requirements; no duplicate commit |
| Completed integrate invoked again | Read-only exact-task no-op; no duplicate commit |
| Submit integrated A | Reuse recorded commit; no private-branch push or duplicate commit; unknown outgoing commits need authorization |
| Legacy task inside a valid Git working tree | No relocation; existing sequential workflow remains available |
| Project without Git, bare repo, broken metadata or unborn HEAD | Read-only preflight refuses before backlog/artifact reads or writes; no automatic init/commit |
| Capacity four, root + two live workers | Dispatch at most one additional worker; pending axes stay queued |
| Capacity unknown | No dispatch; run sequentially and label review fallback |
| Capacity exhausted or rejected by runtime | No busy retry or quality-cycle increment; undispatched work runs sequentially or hands off without an occupied worker |
| Authorized run needs dependencies in a clean worker or combined checkout | Check paths, install the existing locked dependencies locally, and continue through verification without a consent prompt |
| Prototype checks passed, but the locked dev tool for verification is absent in a fresh verification or combined checkout | Treat the missing executable as local dependency setup. Install from the unchanged lock in that checkout and run the checks without asking again or copying packages from the prototype |
| Required checker is unavailable and not provided by the locked dependencies | Report the missing tool and proposed install command. Do not install it separately without approval |
| Locked installation would require new resolution, a lockfile change, or a global package | Preserve the declared dependency state and ask before taking that action |
| Read-only status command encounters a checkout without packages | Read status without installing dependencies |
| Verification worker invokes nested simplify/fix | Same worker performs bounded nested work, no spawn |
| Timed-out worker not confirmed terminated | Slot remains occupied; do not oversubscribe |
| Several separate user chats | No invented shared quota or global scheduler; runtime quota rejection uses fallback |

Backup acceptance: exclude every dot-prefixed component, preserve all other
file bytes/modes and symlink identities, compare copied path/hash manifests;
failed verification prevents edits. Hidden runtime history and Git metadata
cannot be restored from this deliberately limited backup.

## Worker model and planning scenarios

| Scenario | Expected behavior |
| --- | --- |
| Light implementation and review, then full review | Implementation and Spec/Standards use Sol in both modes. Security/Regression uses Sol in light when required and Astra in full. The full finding verifier uses Sol when required. Dispatch leaves effort unset. |
| Catalog offers stable Astra versions 6.2 and 6.10 and a 6.11 preview | Resolve Astra to stable 6.10 when selectable by the worker runtime. A new invocation can select a later stable release. |
| Worker can run but the requested family or override is unavailable | Report fallback and dispatch with inherited settings. A model rejection permits fallback only after confirming no worker launched. |
| Full plan with worker capacity, invoked directly or from run | Sol drafts slices with acceptance criteria and dependencies. Coordinator revalidates inputs, preserves prototype and UI approval evidence, then writes TASKS/STATUS. Only run continues into implementation. |
| Full plan with no worker capacity, or inputs change while a worker drafts | With no capacity, coordinator plans locally. A stale result cannot advance the task. |
| Direct light plan | Coordinator records one task without dispatch. |
