# WF Local Tracker Adapter Contract

For registered tasks the hub backlog and task-worktree TASKS.md are canonical,
as defined in `multi-task-contract.md`. Never mirror a stale worktree backlog
back onto the hub or let an external adapter bypass compare-and-swap ownership.


`docs/BACKLOG.md` and `.gwf/artifacts/<slug>/TASKS.md` remain the local source
of truth. An external tracker is optional and is not contacted by WF core.

An adapter may mirror a task id, title, blockers, status, and canonical local
artifact link. It must not invent state, replace local blockers, or make a
light task depend on a tracker, PR, or remote service.

Until a concrete adapter is approved, record external identifiers only as
references in the relevant task and continue to use local state.
