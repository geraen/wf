---
name: wf-discovery
description: "Implement $wf discovery: clarify a substantial or ambiguous feature using existing context and only unanswered questions."
---

# WF v2 Discovery

Enter through `../_shared/phase-lifecycle.md` in each new context.

Read `../_shared/workflow-contract.md`, `../_shared/artifact-contract.md`,
`../_shared/security.md`, `../_shared/phase-lifecycle.md`,
`../_shared/context-boundary-contract.md`; apply Material choices and Vocabulary below.

Use discovery only for `full` work or genuine ambiguity. Read project
instructions, `docs/PROJECT_CONTEXT.md`, `docs/DECISIONS.md`, relevant code,
and existing artifacts before asking questions. Apply Material choices only to remaining decisions and Vocabulary when
terminology or a durable decision is affected.

Classify uncertainty first: inspect code or use `wf-research` for an unknown
fact; use `$wf prototype <slug>` for uncertain feasibility or experience; use
`wf-grilling` for a material human choice; and route a decision tree too large
for this feature or session to `$wf wayfinder <slug>`. For that transition,
keep the existing feature and research intact, record the unresolved scope and
the exact Wayfinder map path in `DISCOVERY.md`, and set `Phase: discovery`, a
Wayfinder blocker and `$wf wayfinder <slug>` as the next action in `STATUS.md`.
Record the existing directory key and source backlog ID, or explicit `none`
when no ID exists, as the pending map origin in `DISCOVERY.md` and `STATUS.md`;
validate the feature identity and safe map path first. Wayfinder records the
same origin when created. If identity is ambiguous, stop instead of creating a
second feature. For an origin without a backlog ID, apply the unique binding
procedure in `wf-check` at map completion, preserving the discovery phase. Do not plan or implement while the map is incomplete. Resume only
through the origin handoff in `../wf-wayfinder/SKILL.md`.

A prototype keeps `Phase: discovery`; record its question in `DISCOVERY.md`, set the next action
to `$wf prototype <slug>`, and do not plan until its human verdict is present.

If discovery exposes an unresolved material trade-off that meets the workflow
contract's decision gate, record the decision point as an open question in
`DISCOVERY.md`, keep `Phase: discovery`, set `STATUS.md` next action to
`$wf discussion <slug>`, and stop without choosing an alternative. After an
accepted feature `DECISION.md` resolves it, resume discovery and consume that
decision. Do not route obvious implementation choices to discussion.

Write a compact `DISCOVERY.md` with goal, non-goals, acceptance criteria,
decisions, risks, and open questions. Do not create project living files,
prompts, logs, API specs, or templates unless a concrete consumer needs one.
Never repeat valid discovery for an active v1 feature being migrated.
When all material questions are settled, record next action `$wf plan <slug>`
under the lifecycle table; do not skip planning or recreate accepted discovery.

## Material choices

Read project instructions, relevant code, `docs/PROJECT_CONTEXT.md`, and
`docs/DECISIONS.md` first. A material decision has two or more plausible
strategies whose choice materially changes requirements, scope, architecture,
UX, public contracts, risk, cost, or implementation direction. Test impact,
trade-off, authority, and reversibility: the first three decide whether to ask
the user; reversibility sets priority and whether a durable record is useful.

Build a minimal tree of only those decisions. Its frontier is every unsettled
decision whose prerequisites are settled. Ask the whole independent frontier
in one compact round, each with trade-offs and a recommendation when options
materially differ; defer dependent questions to a later round. Discard options
clearly worse under known constraints and group cosmetic variants under their
shared strategy.

Facts are recovered from the repository or `wf-research`; uncertain feasibility
or experience routes to `$wf prototype <slug>`. Product choices remain with the
user. Return only accepted decisions and open questions for `DISCOVERY.md`; do
not choose on the user's behalf or persist the working tree of questions.

## Vocabulary

Use `docs/PROJECT_CONTEXT.md` as the concise current vocabulary and
`docs/DECISIONS.md` for durable decisions. Challenge ambiguous or overloaded
terms with concrete scenarios. Reuse an accepted term when one exists; record a
new term or durable decision only when it changes future implementation or
review. Do not duplicate a decision in both files.
