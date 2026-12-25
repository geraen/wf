# WF Test Seam Contract

For non-trivial behavior, record the highest practical public interface and the
observable behavior in the owning `TASKS.md` item before writing a test.

- A bug or feature slice needs one failing behavior test or red-capable command
  before implementation. Implement the minimum change, run the targeted check,
  and repeat by vertical slice. Record the command and result in `VERIFY.md`.
  Refactoring follows a green behavior change.
- Tests observe behavior through the declared seam; they do not mock private
  collaborators, assert implementation details, or recompute expected values.
- When mocking an external interface, ground the relevant response and error
  semantics in independent contract documentation/types, sanitized examples, or
  a contract test. Record the source or explicit unverified assumption with
  the test evidence; do not claim confirmed integration from a guessed mock.
  No live network call or new test dependency is required by this rule.
- A behavior-preserving refactor may reuse an existing green public-seam test.
- When a suitable seam or red loop is impossible, record the reason and the
  limitation in `VERIFY.md`; do not claim equivalent coverage.
