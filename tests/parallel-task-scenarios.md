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
| Locked installation would require new resolution, a lockfile change, or a global package | Preserve the declared dependency state and ask before taking that action |
| Read-only status command encounters a checkout without packages | Read status without installing dependencies |
| Verification worker invokes nested simplify/fix | Same worker performs bounded nested work, no spawn |
| Timed-out worker not confirmed terminated | Slot remains occupied; do not oversubscribe |
| Several separate user chats | No invented shared quota or global scheduler; runtime quota rejection uses fallback |

Backup acceptance: exclude every dot-prefixed component, preserve all other
file bytes/modes and symlink identities, compare copied path/hash manifests;
failed verification prevents edits. Hidden runtime history and Git metadata
cannot be restored from this deliberately limited backup.
