# Task 01 — DISPEN-100 (issue #493)

## Implementation log

Scaffolded with `python docs/new_indicator.py statistics dispen_100_2_6`. Implemented the
indicator (mean/sd of 100 log returns, normal-CDF classes via a `math.erf`-based `_ndtr` since
`scipy` is dev-only here, floor class rule, Shannon entropy of the 36 consecutive-pair patterns
normalised by `ln(36)`), wired all five touch points, wrote `tests/test_dispen_100_2_6.py` (15
tests), `docs/measure_dispen_100_2_6.py`, `docs/measure_dispen_100_2_6_cpu.py`, and
`docs/Dispen10026Measured.md`. Regenerated `docs/IndicatorDictionary.md`. Ran the named Gate F
subset and the CPU-feature-variant wrapper (see `00-manifest.md` for both results).

Fixed the scaffold's accessor signature (`core.py`): the scaffolded `dispen_100_2_6(self,
length=None, ...)` carried a stray `length` keyword the module itself does not take (every
parameter is fixed by the issue), so it was corrected before the module was wired in.

Measured the causality mutant's required shift depth directly (`docs/measure_dispen_100_2_6.py`,
"Mutant depth probe") rather than assuming a one-bar shift would do: a one-bar-ahead mutant is
only caught at 27 of 29 future-perturbation offsets, two bars at all 29, so the shipped test
uses a two-bar shift.

## Review round 1 — REVISE

```
VERDICT: REVISE
FINDINGS:
  - severity: CRITICAL
    location: repo root (git status / git log, branch issue-493-dispen-100)
    problem:  Nothing is committed. The entire DISPEN-100 port sat as untracked/unstaged
      working-tree changes; branch HEAD still pointed at the prior TSMOMV-3 commit.
    fix:      git add the ten touched/new paths, then git commit with a message following the
      repo's convention; verify `git status --short` is clean afterward.
SUMMARY: The math, the docstring, the Gate A/B/D test suite, the scipy-avoidance, and the
receipt document are all built correctly and line up with the issue's formula down to the
class-rule edge cases, the ln(36) normalisation, and the NaN rules — on paper this is solid
work. But it was never committed. Stage and commit it before this goes anywhere near a launcher
or a fresh reviewer.
```

Fix applied: `git add` on the ten touched/new paths, then `git commit` (commit `ae76db6`,
"DISPEN-100: port Rostaghi and Azami's dispersion entropy..."). Verified `git status --short`
clean before re-dispatching.

## Review round 2 — PASS

```
VERDICT: PASS
FINDINGS: (none)
SUMMARY: Round 1's CRITICAL is actually fixed -- HEAD is ae76db6, working tree is clean. [full
re-derivation of the class rule, pattern-id bijection, ln(36) normalisation, NaN propagation,
causality, the hand-built Gate A fixture's algebra, the mutant's genuineness and depth
measurement, scale-free invariance, wiring, and the Gate F subset result (2221 passed, 1 failed
expected, 7 skipped) -- see the full transcript in the session; condensed here per the report
template]. No dead code, no stray imports, no test that would pass trivially on a wrong
implementation. Clean port, clean commit, clean verification trail.
```

## Status: PASS (round 2)
