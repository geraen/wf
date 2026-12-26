# WF handoff scenarios

Use these as realistic instruction-following scenarios; they are not executed by
the string-based package validator. Unless stated otherwise all normal readiness,
permissions and scope checks pass.

| Situation | Required outcome |
|---|---|
| Done task, intact exact archived evidence and unchanged candidate | Submit can read only its four task reports and prepare that candidate. |
| Post-check task file edited, added, removed, or mode changed | Stop before commit; old verification is stale. |
| Archived pre-contract task lacks unrecoverable evidence, no known mismatch | Manually inspect, disclose limitation, and require separate explicit confirmation. |
| Known evidence mismatch, even with user accepting a missing-evidence exception | Stop; the legacy exception does not override a known mismatch. |
| Fully accepted non-blocking risk, no blockers | Preserve acceptance and consequences; check may clean and archive. |
| Unaccepted risk, blocking finding, or stale evidence | Do not close or submit. |
| Dependency Done | Start or resume is allowed after other gates. |
| Dependency Open, absent, duplicated, malformed, self-reference, or reachable cycle | Stop before writes and report the blocking dependency. |
| Unrelated staged file with its own unstaged edits | Isolate the task commit; preserve the unrelated index and working bytes. |
| Partially staged task path or unsafe index reconciliation | Stop before commit when detectable; never push if reconciliation fails. |
| Merged PR with proven WF-created temporary branch and atomic matching-SHA delete | Cleanup may proceed subject to the existing protection checks. |
| Old PR, unknown provenance, fork, changed SHA, or no atomic conditional deletion | Keep the branch and report the reason. |
| External GraphQL boundary mock invents a successful empty result for an actual error response | Check the protocol/endpoint contract independently, model relevant error semantics, and distinguish an unverified guess from proven integration. |
| Pure behavior test with no external interface | Retain the existing public-seam red/green check; no external evidence or network call needed. |
| Repeated mechanical failure already has an applicable check, but the phase never executes it | Propose wiring the existing check with a reproducible negative case rather than a second checker or more instructions. |
| Failure is a semantic judgment or the proposed deterministic generator erases independent evidence | Retain independent decision/review; do not automate unless equivalence and value are demonstrated. |
| Public calendar exists in the SEO branch and is absent from develop | Pin the intended revision and give one to three precise pointers, such as the service wiring and an existing test at that revision, with what each verifies. The reviewer may inspect other sources. |
| Read the web version from the only applicable package manifest | Use the ordinary task description with no pointer field or extra step. |
| Notification depends on dated evidence for the same episode | Point to the relevant delivery gate and existing reconciliation test. Keep executable acceptance scenarios: withhold delivery for undated or other-episode evidence, admit exactly one delivery when matching dated evidence arrives, and verify replay causes no duplicate. |
