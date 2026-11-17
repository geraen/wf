# WF Context Boundary Contract

Use `multi-task-contract.md` for task/worktree identity and `agent-budget.md` for
dispatch. A context handoff carries the bound roots and candidate identity; it
never transfers a live ownership lock implicitly or grants a worker dispatch.


Choose a context action only at a phase boundary: continue, clear, hand off,
compact, or delegate.

- Continue when the next phase needs the current context and it remains clear.
- Clear when none of the current context is needed.
- Hand off only across a new harness, directory, collaborator, or mid-phase
  fork. Reference primary artifacts instead of duplicating them and redact
  secrets.
- Compact at a natural phase boundary when context pressure is high.
- Delegate only a bounded task with no unresolved ownership conflict.

Record a handoff or delegation pointer in `STATUS.md` when it changes the next
action. Never use a context boundary to skip a consent gate.
