# WF discovery and backlog transition scenarios

These scenarios guide instruction-following review; the validator does not execute them.

| Situation | Expected outcome |
|---|---|
| Existing in-progress feature becomes too broad | Preserve research and feature; record map origin, block discovery and route to exact Wayfinder. |
| Map resolves to existing item plus separately deliverable item | Reuse the origin; add only the separate item; index decisions; bootstrap hashes once. |
| Origin identity, scope or item mapping ambiguous | Stop, preserve all content and request the missing decision. |
| Map completion interrupted between backlog and status | Resume only from the explicit mapping, no duplicate rows, never assume missing data. |
| Map complete but origin handoff interrupted | Validate map, source identity and hashes; append missing bootstrap only once. |
| Existing feature has no Source backlog | Bind a single proven Open match or create one without duplication, retain directory; renew stale evidence. |
| Similar title alone or multiple plausible backlog matches | Stop without binding or creating a duplicate. |
| Nonstandard directory key | Preserve directory; carry explicit key through Done, submit and PR without archive scans. |
| Research is requested by discovery | Return evidence and uncertainty to discovery, which records next action; no public research command. |
| Worker unavailable or delegation prohibited | Implementation and discussion proceed sequentially with explicit single-agent label and unchanged consent gates. |
| Dependent slices: producer CLI accepts `--stage`, consumer plan uses `--phase` | Align actual interface and consumer acceptance criterion before accepting the full plan; do not start source edits with a known mismatch. |
| Independent slices or unchanged shared contract | Use ordinary planning; no additional contract fields, document or blocker. |
| Many consumers must transition a shared ID/DTO while old callers remain valid | Introduce the new contract alongside existing, migrate consumers by dependency and verify each stage; retire the old path only if authorized and no remaining use. Preserve required redirects. |
| The intermediate slices cannot safely be green | Keep dependent slices in the approved isolated integration target with final combined checks; no premature publication. |
| Simple atomic rename or local behavior-preserving refactor | Keep the existing short path; no speculative adapters or extra tasks. |
