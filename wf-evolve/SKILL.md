---
name: wf-evolve
description: "Implement $wf evolve: audit and propose minimal evidence-backed improvements to WF skills."
---

# WF v2 Evolve

Read `../_shared/workflow-contract.md`, `../_shared/consent-policy.md`,
`../_shared/patch-learning-contract.md`, and `../scripts/validate_wf.py`.

For a public `$wf evolve` invocation, the router checks the invoking project's
Git prerequisite first. Direct, explicitly authorized package maintenance uses
this procedure without creating a project in the installed skills directory.

1. From the WF package root, run `python3 scripts/validate_wf.py .` first.
2. Collect lessons from active artifacts’ `LEARNINGS.md` files, patches from `.gwf/patches/`, broken-contract evidence, prior `.gwf/evolutions/`, and user-reported pain. Never enumerate or read `.gwf/archive/` unless the user explicitly asks.
3. Propose the smallest patch with problem, evidence, risk, and validation.
4. Require explicit approval before changing skills.
5. Record approved changes in `.gwf/evolutions/` and rerun the validator.
6. For the WF package in `geraen/wf`, after all applicable checks pass, apply
   the standing commit/push authorization in
   `../_shared/git-policy.md#wf-package-publication`; do not ask again.

Do not add infrastructure, vendor another skill package, or run GEPA without a
separate explicit request and approval.
