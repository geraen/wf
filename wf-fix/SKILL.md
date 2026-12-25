---
name: wf-fix
description: "Implement $wf fix: diagnose and fix a bug at its root cause with a regression check and durable lesson only when justified."
---

# WF v2 Fix

Enter through `../_shared/phase-lifecycle.md` in each new context.

For an active `full` feature, apply the full-mode stage delegation rule and
bounded correction exception in `../_shared/workflow-contract.md`, including
direct invocations. An eligible fix worker may also perform verify; this is
not independent verification and does not replace independent review.

Read `../_shared/workflow-contract.md`, `../_shared/patch-learning-contract.md`,
`../_shared/artifact-contract.md`, `../_shared/security.md`, and
`../_shared/consent-policy.md`, `../_shared/test-seam-contract.md`, and
the Diagnosis section below.

Apply Diagnosis below before forming a fix hypothesis. Inspect
every caller of the affected shared path and fix the evidenced shared cause,
not each symptom. Add one public-seam regression check for non-trivial logic;
if impossible, document why and use the strongest available verification without
claiming equivalent coverage. If cause or meaningful verification remains
unestablished, stop and report the limitation rather than guess.

Create `FIX_PLAN.md` only when the fix cannot safely fit one session. Record a
lesson only for a repeated class of failure, a security/data-loss risk, or a
workflow-level prevention rule.

For a bounded correction authorized to continue into verify, return the fix
result and regression evidence to the coordinator first. After it records
eligibility and the verify transition, continue under `../wf-verify/SKILL.md`
in the same worker/context; do not create a child worker or change phase state
yourself. A failed verification still routes through fix/diagnose and the
existing quality limit; it is not an internal uncounted retry loop.

## Diagnosis

Read `../_shared/test-seam-contract.md` and redact secrets. First attempt one
fast, deterministic, agent-runnable command that exercises the reported symptom
and can go red. If available, run and minimize it, then rank falsifiable
hypotheses and run discriminating probes. Hand the minimized loop and evidence
to the fix. When minimization changes the reproducer, retain the original
scenario and also run it after the regression check passes; reuse the same
result if the checks are identical. An original symptom that still reproduces
is a failed fix. Record the outcome or concrete limitation in VERIFY.md. For performance bugs capture a baseline before edits and compare
under comparable inputs and conditions; without one, do not claim measured
improvement. If temporary diagnostic instrumentation is necessary, use a
distinct task-specific marker and verify removal of only its own inserts and
scratch files before final verification, preserving existing cleanup ownership.

If no suitable loop can be built, record attempts and the limitation in the
existing active `TASKS.md` (and carry it to `VERIFY.md` when written). Form only
explicitly tentative, falsifiable hypotheses and run safe discriminating probes;
never present an unconfirmed hypothesis as root cause. If the evidence cannot
establish the cause or a meaningful way to verify a fix, stop and report the
limitation rather than guess or claim equivalent regression coverage.
