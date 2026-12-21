# Explicit run issue adoption scenarios

These scenarios exercise the coordinator's semantic routing, alongside the tracker unit tests.

| Input | Expected |
| --- | --- |
| Explicit `$wf run #N`, open unmanaged issue, no explicit blockers | Read raw issue and native blockers, derive title slug and `depends: []`, adopt with fingerprint, continue normal start without a question. Preserve the original body and labels. |
| Explicit run, body says it depends on issue #4 and native blocker is #5 in the bound repository | Adopt with `issue:4` and `issue:5`; normal dependency checks still gate start. A mere mention of #6 is not a dependency. |
| Repeat explicit run after successful adoption | Use existing valid metadata and normal resume checks; do not append another block or relabel by adoption. |
| Issue title or body changes before adoption, or issue changes during write | Stop on fingerprint or post-write check; do not start or overwrite the new change. Reconcile unknown outcomes before retry. |
| Native blockers change across adoption | Stop before start and report the drift; do not silently replace metadata. |
| Ambiguous dependency direction, cross-repository blocker, incomplete block or conflicting metadata | Stop before adoption; do not guess or replace metadata. |
| `$wf #N`, status, list, or implicit execution with unmanaged issue | Do not adopt or mutate the Issue. |
