# WF Evidence Operations

Project execution still requires the lifecycle Git prerequisite. These low-level
read-only operations may inspect exported bundles or backups as data; plain-file
support does not authorize running WF on a project without Git.

## Snapshot and compare

Use `../scripts/wf_evidence.py` by its installed absolute path. The helper is
stdlib-only and read-only: stdout is JSON; redirect to a new task-owned file or
embed exactly one `wf-evidence` fenced JSON block in the owning Markdown report.
Input can be a JSON file or that single block. New VERIFY/REVIEW reports embed
their manifest once and reference it in prose; final reports remain self-contained.
Register temporary scope files and copied review inputs in temporary_paths;
the durable fingerprint embedded in the final report is not a cleanup target.

Commands (ROOT is the already-validated source context, not guessed from cwd):

```text
snapshot --root ROOT --scope SCOPE.json
compare --root ROOT --scope CURRENT-SCOPE.json --snapshot PREVIOUS-REPORT
check-state --journal JOURNAL --task KEY --owner TOKEN --roots ROOTS.json
```

Scope schema 1 is `{"schema":1,"candidate":["src/file"],"context":["docs/guide"]}`.
Supply explicit normalized root-relative paths; metacharacters are literal,
never expanded as globs. Reject duplicates, absolute paths, parent traversal
and symlink ancestors. A leaf symlink is hashed as its
target bytes without following it. List both paths of a rename and explicit
missing/deleted paths. Directory traversal is not implicit. Ignored untracked
inputs are refused before reading; tracked/staged ignored inputs remain checked.
Do not weaken this guard or copy local secrets to make a command succeed.

The snapshot has schema, root, entries and sha256. Entries are sorted by path;
each has path, role (candidate/context), type, and for present files mode and
sha256; symlinks also have target. Missing entries contain type missing only
beside path/role. Hash the canonical JSON payload `{schema:1,entries:[...]}`
with sorted keys, ensure_ascii=true, separators comma/colon, UTF-8, no trailing
newline. Root is provenance, excluded from the digest so identical bytes/modes
in different workspaces compare equal. Validate root/task/context identity
separately; a matching digest alone never authorizes cross-task reuse.

Compare requires a freshly constructed CURRENT-SCOPE, including newly relevant
paths and unchanged docs/policies. The agent traces relevance/direct dependencies;
the helper does not discover imports or judge completeness. Candidate contains
task changes only; unchanged supporting callers/callees belong to context.
Operational reports and generated check outputs are excluded from source scope;
review may pin VERIFY as a separate explicit context input. Results are unchanged
or changed with before/after entries and differing fields. Changed/blocked exits
2; success exits 0. Neither exit 0 nor unchanged proves semantic verification.

## Wayfinder index and hashes

For the existing GitHub layout (`Decision → Issues` and `Issue → Decisions`)
run the read-only evidence helper against the exact hub and map:

```
wayfinder-check --root HUB --map .wf/wayfinders/SLUG/MAP.md --backend github
wayfinder-check --root HUB --map .wf/wayfinders/SLUG/MAP.md --backend github --task issue:N
```

The first validates the complete bidirectional index and hashes all decision
records; the second also requires the exact selected association and hashes
only its decision records. Both check the full numbered file inventory, safe
paths and record readability. The returned `map_sha256` and `decisions` are
raw SHA-256 values, with decision paths relative to the map directory.
For an existing handoff add `--expected-map SHA` and one repeatable
`--expected-decision decisions/FILE.md=SHA` per recorded decision; missing
or differing paths/hashes block. Do not omit prior hash evidence for a resume.

A valid result proves only these mechanical checks, not scope, meaning of a
decision, origin identity, task state, dependency satisfaction or consent.
Read the exact map and relevant records for those judgments. A blocked result
must stop; do not retry it with a different backend or guessed identity.
An unsupported layout retains the existing full manual index/handoff checks
(no pass/permission from the helper); older missing/interrupted evidence is
not an excuse to bypass the original gates. No new map format is required.

## GitHub issue observations

For a GitHub backend, bind source snapshots to separate live issue and dependency
fingerprints under `tracker-adapter-contract.md`. The generated overview is not
a source context or local backlog observation. The helper below observes local
files/refs/rows only; the phase coordinator must re-fetch and compare recorded
issue observations before a remote recovery action. Matching local files alone
cannot prove that an Issue update or closure succeeded.

## Pending operation check

Use only after proving the exact journal's provenance, ownership and permitted
read scope. ROOTS.json is the independently resolved name-to-absolute-root map;
it must exactly match journal roots. No archive enumeration or additional archive
read is authorized: use only the exact reads permitted by archive-contract.

A pending-operation record is schema 1 with task, owner, operation, roots,
before and after. Each side has files, refs and backlog lists with the SAME
observation membership; at least one observation must distinguish before/after.

```json
{
  "schema": 1, "task": "T1_example", "owner": "invocation-token",
  "operation": "selected-row-transition", "roots": {"hub": "/bound/hub"},
  "before": {"files": [], "refs": [], "backlog": [
    {"root":"hub","path":"docs/BACKLOG.md","id":1,"section":"Open","row":"| 1 | in-progress | Example |"}
  ]},
  "after": {"files": [], "refs": [], "backlog": [
    {"root":"hub","path":"docs/BACKLOG.md","id":1,"section":"Done","row":"| 1 | Example | example |"}
  ]}
}
```

File observations are `{root,path,entry}` using snapshot entry fields without
path/role. Recovery can additionally observe directory type/mode/device/inode
without reading contents. Ref observations are `{root,ref,sha}` with a full local
refs/heads name and exact commit SHA (null for absence). Backlog observations
match one positive ID uniquely across Open/Done and preserve the exact raw row;
section/row null denotes absence. Unrelated row changes are not mismatches.
Observe code, reports, refs and selected row together when they belong to the
same pending operation. Mixed before/after or unknown bytes are conflict, never
permission to infer partial success. A result before/after only identifies the
known state; phase-specific journals still decide whether/how to resume.

Unknown schemas, missing proof and unsafe paths fail closed. Keep old reports
and journals unchanged; sufficient legacy evidence uses its original guarded
protocol. Do not reject an old valid record solely for lacking this new schema,
and never synthesize absent pre-write proof after the operation.
