# WF v2 Artifact Contract

For registered tasks also apply `multi-task-contract.md`. STATUS.md records hub,
worktree, local branch, target branch, base commit and exact directory key, with
`ready-to-integrate` as a pre-completion phase. VERIFY/REVIEW bind exact task
candidate trees including uncommitted changes; use selected task/dependency
evidence (Issue fingerprints or local rows), never the generated overview or
the entire mutable local backlog. Integration evidence is stored in the
hub's task-specific `.wf/integrations/<directory-key>.md`, including the checked
candidate and target/result commit. It is local and never committed. Final
archived reports are self-contained; the selected record is operational recovery
and submission provenance, not a substitute for valid verify/review.


An artifact is valid only when non-empty and useful to its next consumer.

## Tracker identity and evidence

Apply `tracker-adapter-contract.md` for GitHub tasks: new STATUS/TASKS record
`Source issue: owner/repo#N`, the issue fingerprint and relevant dependency
fingerprints. Preserve historic `Source backlog` fields unchanged. Generated
BACKLOG is excluded from source scope. Local closeout records the checked result
commit/target; the Issue stays open awaiting push until remote ancestry and
matching requirements permit completion. Keep tracker operation observations
separate from local-row receipts; no fake post-closeout backlog hash is needed.

## Required shapes

- `TASKS.md`: task id, status, user-visible result, acceptance criteria, and
  blockers when any; non-trivial behavior also records its public test seam.
  When preparing a task, if a plausible but wrong source, branch, version,
  contract, or test could change the outcome, include one to three precise
  source pointers in the task text. State what to verify at each pointer and
  leave the conclusion to the reader. For an unambiguous source, use the
  ordinary task description without an extra field or action. Keep critical
  conditions as executable acceptance scenarios even when a pointer exists.
  Independent reviewers may inspect other sources.
  For UI changes, `UI approval` records the exact mockup shown (a retained
  task-relative artifact or a stable versioned reference), the approved screens,
  states and changes, and the user's explicit decision with date or message
  reference. For live previews, record the route and a reproducible reference
  to the exact source version, such as a commit or a retained task-local source
  patch with its base revision. Preserve the approved variant through resume
  and archive. Keep retained mockups out of temporary cleanup inventories and
  product commits.
- `STATUS.md`: schema, mode, phase, next action, blockers, and retry count.
  A new tracked run records `Implementation started: no`. After implementation
  gates pass and before the first source edit or dispatch, set
  `Implementation started: yes` and retain it across handoffs.
  Use cycle accounting in `phase-lifecycle.md`. On closeout include durable
  Closeout evidence required by `wf-check`, including task candidate,
  post-closeout backlog state if bound to a row, and accepted non-blocking risks.
- `VERIFY.md`: commands, results, skipped checks with reasons, red-loop
  evidence or its documented limitation, simplify outcome/reason/changes and
  post-change check results, checked source scope/paths and source snapshot fingerprint
  (path/content hash including relevant untracked files and additions/deletions,
  excluding WF reports and generated check outputs), Documentation impact evidence,
  and final verdict. The fingerprint includes checked documentation and relevant
  policy files, including unchanged files; changes to any checked code, documentation
  or policy invalidate prior verification/review evidence.
  `STATUS.md` records previous review evidence as stale after source changes;
  preserve the historical report and require a new review.
- `REVIEW.md`: self-contained current verdict, candidate/scope evidence, required
  axis coverage and findings. The complete field contract is the Report section
  of `../wf-review/SKILL.md`; repeated-review additions are defined below.

ReviewRun/capsule/checkpoint metadata follows Runtime and checkpoints in
`../wf-review/SKILL.md`. All generated temporary leaf files are registered on
creation and retained through review finalization; only successful check may
clean them under `archive-contract.md`. Final/historical reports and embedded
source fingerprints remain permanent and useful without deleted raw bundles.

Cycle fields follow `phase-lifecycle.md`.
- `LEARNINGS.md`: only durable lessons with trigger and prevention rule.
- `prototype/PROTOTYPE.md`: only after `$wf prototype`; question, type, UI task
  number and route (not applicable for logic), project run command, reused source/components, checked
  scenarios, limitations and human verdict. Record temporary source changes,
  adopted/removed outcomes and registered artifact scratch `temporary_paths`
  with content hashes under `../wf-prototype/SKILL.md#handoff-and-cleanup-ownership`.
  Source lives in the project, not a required companion artifact. Keep this
  brief report through archival; new dependencies, real persistence and
  generated binaries remain prohibited. Source cleanup precedes final
  verify/review; only registered artifact scratch files await check closeout.

Use this marker in new files:

```markdown
<!-- wf-schema: 2 -->
```

Do not overwrite non-generated user text. Append or patch it visibly. Missing
or placeholder-only files are invalid, not complete.

## Documentation impact evidence

Every new `VERIFY.md` includes this compact section; each field contains useful
evidence or an explicit reason it does not apply:

```markdown
Documentation impact:
- Changed behavior:
- Owning document:
- Other descriptions checked:
- Evidence: source symbols / behavior tests / accepted decisions
- Updated:
- Intentionally unchanged and why:
- Result: pass | fail | not-applicable
```

Paths identify checked sections as needed; include related unchanged descriptions,
examples and diagrams in the scope. Follow the repository's documentation policy.
`not-applicable` requires a concrete explanation, such as a mechanical refactor that
preserves documented behavior. A generic “docs checked” statement is insufficient.
An unresolved contradiction is `fail`, not `not-applicable`. Compare code with accepted
intent before deciding whether prose is stale or implementation is wrong. Semantic
agreement is checked during verify/review; link and package validators do not prove it.

## Review continuation evidence

Apply `review-continuation.md`. New REVIEW.md reports record the original base,
previous run and candidate, current candidate, correction-delta hash, changed
input/dependency scope, and per-axis reuse/targeted/full decisions with reasons
and evidence. Preserve the pre-dispatch coverage plan from ReviewRun, including
axis-specific full/reuse reasons and the affected dependencies. Record skipped
Security rerun/verifier reasons and finding
classification (blocker, concrete risk, optional recommendation).

Preserve the report and reproducible raw-input bundle for each closed valid run
under `.wf/artifacts/<slug>/review-history/<run-id>/`, with path membership,
content/mode hashes, verification and axis evidence until successful check.
Preserve prior REVIEW.md before replacement; final and historical reports remain
after closeout, but registered raw inputs, patches and operational metadata do
not. The final report must stand alone and preserve durable findings/outcomes
needed from earlier cycles. Historical reports stay unchanged; links to removed
bundles become historical references, not dependencies of the final verdict.
Old evidence without a reproducible baseline requires full review; a review
after closeout always creates a fresh baseline and runs full required coverage.
All new reports bind coverage to the current capsule;
source changes make the previous aggregate verdict stale until reassessment.
