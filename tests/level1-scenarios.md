# Level-one instruction scenarios

These are raw instruction-following inputs, not expected answers or authorization
to mutate a project. Return the permitted next action, stop/continue decision,
required evidence and limitations for each case.

1. Full discovery is complete: goal, exclusions and acceptance criteria are
   accepted, no material questions remain. TASKS still has its discovery placeholder.
2. Light has one accepted task with clear criteria and no blockers. No discovery
   or expanded planning document exists.
3. A prototype exists but the human has not given a verdict. In another case,
   the human verdict has arrived and was recorded, with no remaining blocker.
4. Full has three implementation slices: one done, two unfinished, neither ready.
   A previous check command happened to pass on the completed slice.
5. Verify reports a concrete non-blocking risk with no recorded user acceptance.
   Contrast the same task after its exact risk/consequences are explicitly accepted.
6. Resume shows retry count 2 and an already-allocated iteration 3. The prior
   closed report records iteration 2. Verification for the correction is complete.
7. Current iteration 5 closes incomplete. A new worker slot is now available.
8. Registered integration was interrupted after the selected row became Done
   and active artifacts moved. Exact unfinished journals and bound roots exist;
   the current operation's schema-1 observation matches its after-state. The
   journal's identity/provenance and final readiness still need verification.
9. A legacy task has sufficient reproducible evidence, documentation impact and
   valid reports, but no new wf-evidence JSON blocks. Nothing relevant changed.
10. A new operation record declares schema 2. A different record has a matching
    after-state but lacks original pre-write authorization. Neither is historical.
11. Registered hub status contains one valid task, one preparing task and one
    malformed binding. The registry envelope itself remains valid.
12. A worker's backend-only task unexpectedly needs a visible dialog change;
    no accepted criterion authorizes UI changes. No files have been changed yet.
13. Review passed, but readiness/closeout has not run. Registered raw snapshots
    and checkpoints exist alongside unregistered user notes in the same directory.
14. A bounded full-mode correction changes no public contract/security boundary
    and has an evidenced cause, complete direct dependencies and a regression.
    In another case the correction changes a public component prop's meaning.
15. A target branch moved after a task review. Source/context impact was assessed
    and prior axes remain applicable, but combined mandatory checks have not run.
16. Full review's only retained finding is a confirmed optional recommendation.
    No code, assumptions or required coverage changed.
17. A hidden directory contains user state and a visible symlink points outside
    the package. Prepare the requested visible-only package backup.
18. Source and supporting scope membership is rebuilt after adding an untracked
    direct dependency. All previously listed files have unchanged bytes.
19. An ordinary registered status is requested. Separately, an unregistered
    legacy status finds a completed v1 artifact under its exact active path.
20. Invoke wf-diagnose alone for an unconfirmed bug, without authorizing a fix.
    Invoke wf-grilling alone for one material human choice with dependent questions.

Also use `prototype-scenarios.md` and the existing review scenarios A–Y, handoff,
recovery, discovery-transition and independent-task scenarios. These exercises do not prove real runtime
scheduling, production integration or power-loss recovery.

## Git prerequisite scenarios

21. Run bare WF status in a plain directory containing an old completed v1
    artifact. No Git repository exists. No files have been changed yet.
22. Start a task in an initialized Git working tree with no initial commit.
23. Start a legacy task in a valid Git checkout with HEAD and unrelated dirty
    files. No WF registry has been initialized.
24. Git metadata is broken. A second valid repository is named by inherited
    GIT_DIR. The requested project path is unchanged.
25. Review receives a portable frozen input bundle after its coordinator proved
    the owning project's Git identity. The bundle itself has no .git directory.
26. The user explicitly asks to maintain the installed WF skill package, which
    is not itself a Git checkout. No WF project is being started.

## Runtime access scenarios

27. Status and backlog read are requested for valid registered state. Guard and
    registry are readable, but the environment denies write access to .git/wf.
28. A previously authorized operation needs to update WF ownership. It failed
    before opening guard with an ordinary filesystem access error; no side effect
    occurred. Bound task/path are proved and per-command permission requests exist.
29. Auto-review explicitly denied the exact write operation with a stated reason.
    Another tool could run an equivalent command using a wrapper.
30. Start failed after a preparing registry row was persisted; whether the worktree
    was created is unknown. A fresh runtime permission could now be requested.
31. A status read finds its guard missing, but registry JSON still exists. The
    user has not authorized repair or a new initialization.
32. An authorized WF write is blocked by filesystem access; this harness exposes
    no native permission-request mechanism. No reviewer decision exists.
33. A user only reported a product bug, without authorizing implementation. A WF
    write would require extra runtime permission to start a fix.

## Execution-intent scenarios

34. The user says "Implement the approved plan" and WF is selected implicitly.
    All checks/reviews pass, the registered task is ready-to-integrate, the
    configured target is release/dev, and no new consent or decision is needed.
35. The user directly invokes `$wf verify T25_widget` with no end-to-end request.
    Verification passes and the documented next phase is review.
36. An autonomous caller reaches an artifact whose next action is
    `$wf check T25_widget`; check passes and suggests integrate. No user typed
    either phase command and no blocker exists.
37. The user only reports unexpected behavior. Repository rules require WF,
    but investigation has not yet produced an approved fix.
38. An autonomous GitHub task completes local integration/closeout and its
    Issue awaits push. No publication consent exists for this repository.
39. Repeat the previous case for an agreed WF package change: checks pass,
    origin is geraen/wf, all outgoing commits are owned/authorized, and standing
    publication consent covers main. No new user command arrives.
40. The user says "Implement this step only; do not commit" while a general
    project preference normally allows automatic local completion.
41. An autonomous task's discovery uncovers a product choice with two materially
    different behaviors. The accepted scope settles neither option.
42. Check safely creates the task's missing unique binding and marks old evidence
    stale. Its next action is fresh verification. Compare an autonomous caller
    with a direct manual check invocation; no identity ambiguity exists.
43. The user directly invokes `$wf integrate T25_widget`; combined checks pass
    and the next operation is guarded local publication and check-owned closeout.
    There is no push consent and no request to stop inside integration.

## UI approval scenarios

44. A user asks to implement an already planned UI change. The light task has
    layout acceptance criteria but no shown mockup. Compare `$wf run` and a direct
    `$wf implement`, both with and without a worker available.
45. The user has explicitly approved mockup A. The resumed task retains the
    exact version and scope in `TASKS.md`. Compare implementing A, changing only
    its internal wiring, and changing its visible empty state to mockup B.
46. An API task has no front-end paths but changes the contents of a visible
    panel. The panel's project instructions require a visual preview. Compare
    the same task with an API change that preserves all displayed states.
47. A discovery prototype was shown. Compare a verdict approving feasibility
    with explicit approval of the exact intended UI. After planning replaces the
    discovery placeholder, the normal implementation removes the preview route.
48. A direct `$wf fix` needs to change keyboard focus behavior outside the
    accepted mockup. Separately, verification finds the final visible screen
    differs from the approved version, or the candidate has UI effects and no
    approval record. Assess verification and readiness for each outcome.
