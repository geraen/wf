# Shadow check for new review reports

Use this check when finalizing a new `REVIEW.md`, including non-passing reports.
The normal review barrier, verdict, continuation, check readiness and verifier
scheduling remain authoritative. Keep historical reports as written.

Add a `review_shadow` object to the existing ReviewRun JSON manifest. Record
identity, mode, the capsule's candidate diff SHA-256 and canonical snapshot
SHA-256, and the required axes and their actions from the preflight plan.
Finalize the object from independently recorded axis results, evidence,
verifier results, accepted risks and the normal final verdict. Never derive
the expected ledger from `REVIEW.md`.

In `REVIEW.md` write exactly one `wf-review` fenced JSON block with the shape
below. Use the same field names in `review_shadow`. Keep the canonical snapshot
in the separate `wf-evidence` block and retain the existing prose and evidence.

```wf-review
{
  "schema": 1,
  "run_id": "example",
  "epoch": 1,
  "mode": "light",
  "input_sha256": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
  "diff_sha256": "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb",
  "verdict": "pass",
  "truncated": false,
  "coverage": {
    "spec": {"action": "full", "status": "complete", "evidence": "Spec evidence in this report"},
    "standards": {"action": "full", "status": "complete", "evidence": "Standards evidence in this report"}
  },
  "findings": {},
  "accepted_risks": [],
  "verifier": null
}
```

- Use `spec`, `standards` and `security_regression` for the required axes from
  preflight. The full mode requires all three. Coverage actions are `full`,
  `targeted` and `reuse`. Set the status to `complete` for valid current
  coverage, including valid reuse. For other outcomes use `missing`,
  `incomplete`, `timeout`, `idle_timeout`, `parse_failed`, `unknown`, `failed`,
  `invalidated` or `truncated`. Include a reference to durable evidence, or
  `null` for non-complete coverage without evidence. Additional Security reruns
  keep their evidence in the existing report and ledger records.
- Key `findings` by stable IDs, using `{ "class": "optional", "state": "confirmed" }`
  for an example recommendation. Classes are `blocker`, `risk` and `optional`.
  Use the existing finding lifecycle states. In full mode include the actual
  deduplicated verifier input set, including recommendations and closure
  evidence. Keep previous findings outside that run in the prose/history.
  Use `accepted_risks` for the active risk IDs with recorded user acceptance.
- Use `null` for a skipped verifier, or an object with `status` from the same
  coverage status set and `results` keyed by finding ID. Values are `confirmed`,
  `rejected` or `unresolved`. Use `{}` for results if the verifier produced none.

After the ordinary source freshness check and report generation, run the helper
by its installed absolute path with the paths to these two existing artifacts.

```sh
python3 /installed/wf/scripts/wf_review_shadow.py --report REVIEW.md --run REVIEW_RUN.json
```

The helper prints JSON including `status` (`valid` or `invalid`), `elapsed_ms`
and an `error` for invalid results. It exits 0 for `valid` and 2 for `invalid`.
Record the returned diagnostic and elapsed time in a short note in `REVIEW.md`
outside the JSON blocks. If the input evidence cannot be assembled from the
existing records or the helper cannot return a diagnostic, record `unavailable`
with its reason. Preserve the original report and normal verdict in either case.
The shadow result is never a gate, a retry trigger, or a reason to queue or skip
a reviewer. It checks consistency with the saved ledger. The existing source
comparison, scope assessment and semantic review still supply their own evidence.
