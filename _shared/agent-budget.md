# Bounded agent capacity

This contract applies to every WF stage and internal perspective/pass, in both
modes. Task/worktree count is not agent count. An idle or paused task owns no
worker slot. Never hardcode six or any other runtime capacity.

At invocation start use the runtime's advertised total capacity and live-agent
inventory when available. Count the coordinator and ALL active descendant
workers, including other branches of the same agent tree. Free capacity is
`max(0, total - active)`. In this session total is four, but this example is not
a default for other sessions. Unknown capacity means no worker dispatch: use
sequential fallback. A worktree is not evidence of a live agent.

Only the root invocation coordinator dispatches workers and tracks reservations
before issuing a dispatch. Workers return bounded stage results; they must not
spawn workers, even when the stage skill normally requests delegation. Execute
nested simplify/diagnose/review steps inside that worker. Release reservations
only after a terminal result or confirmed termination; an outstanding timeout
still occupies its slot until the runtime confirms it ended. Never dispatch a
coordinator worker that will wait for more agents.

Dispatch at most the available number. Queue remaining independent work in the
invocation's task/pass list; record the pending stage and reason in STATUS.md,
not as a product dependency blocker. Run queued work when a dispatched worker
ends, or do it sequentially if isolation is unavailable. No busy-polling or
unbounded dispatch retries. A capacity rejection is not a failed implementation
attempt or quality iteration: stop dispatching and use fallback for undispatched
work. Already dispatched passes still must reach terminal states.

For plan/research/prototype/verify/fix/implement/discussion use their existing
single-agent fallback, with a user-visible explanation. For review, run remaining
passes sequentially, record `single-agent fallback` and actual coverage per axis;
do not claim independent review, invent worker identities, or convert missing
coverage into pass. Keep review capsules, barriers, checkpoints, timeouts and
five-cycle bounds unchanged. If another worker is already reviewing, do not
expose its findings before the current pass has produced its own result.

Separate user-created chats can have different runtime quotas. Do not infer a
global slot count or promise cross-chat scheduling. Per-task filesystem ownership
still prevents simultaneous writers. A runtime quota rejection triggers the
same fallback; this version introduces no global agent dispatcher.

## Worker models

Select the family from the task's recorded mode and the worker's assigned role.
Use this table for direct phase calls and autonomous runs whenever they dispatch
a worker.

| Worker role | Light | Full |
| --- | --- | --- |
| Implementation task | Sol | Sol |
| Discussion delivery | — | Sol |
| Discussion architecture or risk | — | Astra |
| Research, plan, verify or fix | — | Sol |
| Prototype | — | Sol |
| Prototype assignment limited to visual evaluation | — | Terra |
| Review Spec or Standards | Sol | Sol |
| Review Security/Regression, including a rerun | Sol | Astra |
| Review finding verifier | — | Sol |

A dash does not introduce a worker for that mode. A nested operation or a reused
fix/verify worker keeps its existing model.

Resolve each family on first use in the invocation from the current models
advertised as selectable by the worker runtime. For OpenAI, match stable model
IDs of the form `gpt-<numeric version>-<family>` and compare version components
numerically, treating omitted trailing components as zero. Use the newest
matching ID and retain it for the invocation while it remains available. Use
an explicit model override authorized by the user when provided. Pass the
resolved ID through the runtime's supported model override, using its fresh
context option when required. Leave reasoning effort and service tier unset.

If the runtime cannot list or apply a supported family override, report that
and dispatch with the runtime's inherited settings. A model-specific rejection
may fall back once only if the runtime confirms no worker was started. Worker
capacity and phase retry rules still apply. Record the resolved model where the
phase records worker results, using `unknown` if it cannot be verified.
