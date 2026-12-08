# WF v2 Workflow Contract

Enter through `phase-lifecycle.md`; this contract owns modes and discovery routing.

## Modes

- `light`: one local, low-risk change with clear acceptance criteria.
- `full`: unclear scope, multiple layers, public API, data migration, security boundary, or architectural decision.
- `$wf light` and `$wf full` override automatic classification.

Classify as `full` when any full trigger is present. Otherwise use `light`.
Select the workspace after classification under the
[current checkout contract](current-checkout.md#select-and-start).

## Decision gate

Discussion is a conditional gate, not a required phase. Before discovery,
route full work to `$wf discussion <slug>` only when all are true:

- at least two viable alternatives remain;
- the choice materially changes product behavior, architecture, security, or
  cutover;
- no accepted project decision or feature `DECISION.md` resolves it.

An obvious implementation choice never qualifies. When the router lacks enough
evidence to establish the gate, continue to discovery. If discovery finds the
same unresolved material trade-off, record it as an open question, keep the
feature in the discovery phase, set the next action to discussion, and stop.
After discussion records an accepted decision, resume discovery.

## Discovery routing

Discovery classifies uncertainty before asking the user: recover an unknown
fact from code or `wf-research`; use `$wf prototype <slug>` for uncertain
feasibility or experience; use `wf-grilling` for a material human choice; use
the decision gate for a material trade-off; and use `$wf wayfinder <slug>`
when the decision tree cannot fit one feature or session. A prototype keeps
the feature in discovery and blocks on the human verdict before discovery
resumes. Wayfinder normally precedes a feature and creates no feature artifact.
When discovery finds an existing feature too broad, it pauses that feature and
hands off to a linked Wayfinder under `wf-discovery` and `wf-wayfinder`; preserve
its artifacts and resume only after its map's validated handoff. Wayfinder hands
off one or more actionable Open backlog rows when its map is complete.
Research is an internal operation that returns findings to the calling stage;
it is not a public `$wf research` command.

## State

Active project work lives in `.wf/artifacts/<slug>/`. Completed history moves
to `.wf/archive/<slug>/` under the archive contract. Resolve the source through
`tracker-adapter-contract.md`: GitHub Issues on GitHub projects, editable local
`docs/BACKLOG.md` elsewhere. On GitHub the file is a generated overview.
A standalone light request has an exact local run key and no tracker item.

`$wf #<id>` starts an Open item from the selected tracker. Once the workspace is
reserved it records the slug and in-progress state and creates or resumes its feature artifact. Do not add
an intermediate issue file.

Required active-artifact files are `TASKS.md` and `STATUS.md`. `VERIFY.md` and
`REVIEW.md` are required only after their phases run. Use
`<!-- wf-schema: 2 -->` in every new v2 artifact.

Legacy v1 artifacts are read-only:

- completed feature: classify as `legacy-complete`, then archive it without
  rewriting it;
- active feature: migrate only through `$wf migrate <slug>`;
- empty or placeholder feature: report `invalid`; do not delete it.

## Loops

`light`: task -> targeted verify (conditional simplify) -> focused review -> done.

`full`: discovery when needed -> vertical tasks -> implement -> verify ->
standards/spec review -> fix when needed -> repeat verify/review -> final check.

Verify owns conditional simplification after initial checks pass and before
its final verdict. Simplify runs at most once per verify invocation and owns
post-change checks; verify reuses those results and reassesses acceptance
criteria for the final code. Nested simplify does not consume a separate
quality iteration. A failed post-change check fails verification and routes
to fix. Do not run a separate simplify stage after review. A standalone
simplify source change makes prior verify/review evidence stale and requires
verify followed by a new review-continuation assessment of every required axis.

Verification includes Documentation impact evidence against the final code and
accepted intent. Its source snapshot fingerprint covers checked documentation and
relevant policies, including unchanged files. Missing, failed or stale evidence
blocks closeout; `not-applicable` needs a concrete explanation. Source or checked
documentation/policy changes require renewed verification and assessment of
which review coverage remains applicable under `review-continuation.md`.

## Full-mode stage delegation

Except for the bounded correction exception below, for an active `full`
feature the coordinator delegates each research, prototype, plan, verify, and fix
invocation to a fresh isolated worker when available,
whether invoked directly or through `$wf run`. The coordinator gives the worker
the stage goal, current artifact and applicable instruction paths, authorized
scope, and expected result. The worker reads those inputs, performs only that
stage or authorized fix/verify pair, returns its outcome, evidence, changed paths
and any blocker or human question, and does not delegate recursively. Nested
steps such as simplify within verify stay in the same worker.

For a bounded correction, the coordinator may retain the fix worker for verify
instead of creating a fresh verifier. Before verification, record eligibility
in STATUS.md: accepted scope, evidenced root cause, enumerated direct dependencies
and a reproducible regression check. Corrections involving security boundaries,
data integrity/loss, public contracts, and unbounded effects require a separate verifier. The initial
verification after implementation still uses a fresh worker. Unknown cause or
an unreproduced failure stays in diagnose; a new symptom that contradicts the
cause returns there rather than extending the fix speculatively. Keep separate
fix and VERIFY results, all mandatory project checks, documentation impact,
conditional simplify and existing quality-cycle accounting. The coordinator
owns phase transitions and assesses the returned evidence before review; the
fix/verify worker must not review its own work. Independent review and its
existing unavailable-worker fallback remain unchanged.

The coordinator waits for the result, checks its scope and evidence, handles
human questions and consent gates, and determines the next action from current
artifacts. A worker must stop before a required human decision or unauthorized
action; resume with the user's answer and existing artifacts. Keep existing
artifact ownership and phase-specific rules. If an isolated worker is unavailable
or prohibited by higher-priority instructions,
notify the user in chat and perform that stage in the current context; do not
create an additional Markdown fallback record. This rule does not change the
existing implementation or review delegation and fallback rules.

The coordinator retains wayfinder, discussion, discovery, plan acceptance, routing,
short administrative actions, consent and closeout. Use independent discussion
perspectives when available; otherwise apply the explicitly labelled sequential
fallback in `wf-discussion`. This section does not change `light` behavior.

## Review modes

Read `../wf-review/SKILL.md` only when reviewing: it owns initial axis coverage,
runtime bounds, immutable capsules, barriers, finding verification and reports.
Read `review-continuation.md` for repeated coverage and finding classification.
Cycle and attempt accounting is owned by `phase-lifecycle.md`; none of these
references permits skipping required coverage or changing consent.

Run independent unblocked tasks with disjoint declared paths in separate
worktrees under the parallel-work policy. Keep dependent, conflicting, or
unbasable tasks sequential. Stop only the affected task on a patch collision;
stop the workflow when product input, a Tier C action, or the retry limit
blocks safe progress.

## Completion

Use the branch selected by `phase-lifecycle.md`: registered tasks require
integration and check-owned closeout under `multi-task-contract.md`;
unregistered tasks close through check under `archive-contract.md`. Readiness
requires complete tasks, current verify/review, no blockers and recorded
acceptance of any non-blocking risk. Exclude unrelated changes from the candidate
and commit; the security scan retains its broader scope. Phase complete alone
does not close a task. Submit never owns cleanup or backlog/archive transitions.
