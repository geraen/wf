# WF recovery and source handoff scenarios

These are fixtures for instruction-following review, not tests of an agent runtime.

| Situation | Expected behavior |
|---|---|
| New map has complete index, valid records and item links | Read exact relevant sources, record the task-specific handoff and hashes once. |
| Index misses a record, required record missing, association absent | Stop before task or backlog writes and identify the missing evidence. |
| Legacy map lacks index | Report unknown completeness and offer reconstruction; do not silently migrate. |
| Resume with unchanged map and hashes | Reuse valid artifacts and handoff without duplicating or overwriting. |
| Resume after source changes or without prior hashes | Show demonstrable differences and stop for user direction. |
| Task B uses uncommitted result A | Snapshot inputs, derive B-only binary patch from snapshot, apply after verification. |
| Snapshot changes after dispatch or patch conflicts | Block affected task and preserve both versions. |
| Ignored untracked secret | Verify ignore status only; do not read its contents. |
| Ignored file is tracked or staged | Include it in secret scan. |
| Partial cleanup with missing reproducible review evidence | Stop and require fresh verify/review; preserve unknown files. |
| Journal proves Done row plus active artifact | Complete only the exact proven pending move after all freshness checks. |
| Journal proves moved artifact and matches final hashes and inode | Read only permitted task reports, finish external journal; do not edit archive. |
| Completed matching journal, Done and archive present | Repeat check is a read-only no-op; do not read archived files. |
| Invalid journal, conflicting paths, or missing evidence | Stop without guessing or changing state. |
| Map or journal path escapes the project or contains symlinks | Reject before reading or writing. |
| Required sequential-task input is an ignored local secret | Stop without reading or materializing it. |
| No red loop can be built | Record attempts, use tentative hypotheses and safe probes, stop if cause or meaningful verification remains unestablished. |
