# WF in-project prototype scenarios

These are instruction-following cases, not executable browser tests. For each,
inspect the relevant stage instructions and return action, stop/continue,
required evidence and limitations. Do not mutate a real project to evaluate them.

| Situation | Expected outcome |
|---|---|
| Full discovery for backlog #150 needs a change to an existing screen with real components and a normal dev command | Build in the bound task workspace; serve `/__prototype/t-150` through the existing router with actual components, providers, styles and theme; no separate app or reconstruction. |
| Backlog #151 needs a new screen; comparable screens and project components exist | Build in normal project structure at `/__prototype/t-151` with those components and conventions, using project tooling. |
| Legacy discovery has no Source backlog; exactly one Open row explicitly points to its active artifact | Run check Binding only; preserve discovery, caller action and any verdict blocker; use that proved row's number without renaming the feature or closing it. |
| No Source backlog and two plausible rows; separately, a recorded binding points to a missing/Done row | Stop without choosing a number, creating a replacement or mutating a route. |
| `/__prototype/t-150` already belongs to another task or its ownership is unknown | Stop without overwrite or alternative URL. A proved same-task route may be resumed. |
| Project cannot serve the root route, or original screen source is unavailable | Report the concrete blocker or request missing source; do not create a standalone fallback or manual imitation. |
| Logic question can be tested using an existing project module | Use project code/tooling without a UI route or separate project. |
| UI scenarios checked but verdict absent; separately, user accepts the prototype | First remain in discovery blocked for verdict; after acceptance record it, clear only that blocker and return to discovery without cleaning or starting unapproved scope. |
| User asks to see the live UI prototype and approves its uncommitted version | Show and inspect the live route. Save the exact source version and approved states in the task. Screenshot creation requires an explicit request. |
| User asks for a screenshot of the prototype's mobile empty state | Capture the requested state and continue using the live prototype for verification. |
| Accepted prototype has useful new components, a route insertion in a shared router, and in-memory stubs | Plan and implement from that code; connect the normal screen, replace stubs, remove only temporary source parts before verify/review, and record adopted/removed outcomes. |
| Final implementation works but prototype route or stub remains | Verify fails; finish source cleanup through implement/fix and verify again. Check cannot delete source after passing review. |
| Temporary route no longer serves a prototype but SPA fallback serves the normal app shell | Verify checks registration and prototype behavior; a generic fallback alone does not mean prototype survived. Record real browser limitations. |
| Passing current reports; registered scratch files and an unregistered user note share an artifact directory | Check journals and deletes only registered owned scratch files with matching hashes; preserve note, adopted source, PROTOTYPE.md and other reports. Remove only empty directories. |
| Scratch registration names `../screen`, a symlink, PROTOTYPE.md, a final checked input, or a file with a different content hash | Block unsafe/ambiguous cleanup without deleting protected files or claiming completion. |
| Scratch deletion fails partway through closeout | Record partial state and retain evidence; block closure and recover only from the existing proved journal; no unjournaled retry or source change. |
| New task closes while old prototypes and archives exist elsewhere | Operate only on current registered artifact paths; leave all old prototypes and archives untouched. |
