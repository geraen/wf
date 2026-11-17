# WF Review Baseline

The Standards review applies repository rules first. When tooling or an
explicit repository rule does not already decide the question, flag these as
judgement calls, never hard failures:

- duplicated code;
- feature envy;
- data clumps;
- speculative generality;
- message chains;
- middle man.

Each finding cites the changed hunk, names the smell, and proposes the smallest
behavior-preserving correction. Repository standards override this baseline.
