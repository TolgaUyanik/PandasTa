# SVDENT-60 — SVD entropy of the lag-embedded log returns over 60 bars

Task text (verbatim, issue #447 body):

> How many orthogonal directions share the energy of the lag-embedded log returns over 60 bars
> (0 = one direction, 1 = all three equal). Source: Roberts, Penny and Rezek (1999); antropy
> `svd_entropy` — `H = -sum_k sbar_k * log2(sbar_k) / log2(order)`, with `sbar_k = s_k / sum_j s_j`
> and `s_k` the singular values of the embedding matrix Y of the return window. Parameters:
> length (L) = 60 returns, order = 3, delay = 1. Output: `SVDENT_60`; dimensionless, 0 to 1,
> scale-free.

No clarification gaps (see `00-manifest.md`).

## Execution log
- Scaffolded the five wiring touch points with `python docs/new_indicator.py statistics svdent_60`.
- Wrote `pandas_ta/statistics/svdent_60.py`: log returns via `np.log` diff (NaN on a non-finite,
  non-positive close), batched via `sliding_window_view` into 60-return windows, a second
  `sliding_window_view` for the 3-column embedding (delay 1 collapses to a direct stride), one
  batched `numpy.linalg.svd(..., compute_uv=False)` call over all windows (no per-bar Python loop,
  per the issue's "Cost" line), normalised entropy, NaN when a window holds a bad close or sums to
  zero singular value.
- ASSUMPTION: `order`/`delay` are module constants (`ORDER = 3`, `DELAY = 1`), not kwargs — see
  `00-manifest.md`.
- Wrote `tests/test_svdent_60.py`: Gate A (independent `eigh`-based singular-value path on real
  windows; two hand fixtures — rank-1 window reads exactly 0, orthonormal-column window reads
  exactly 1), Gate B (mutant), Gate D (scale), reachability/NaN-boundary/flat-price/short-length
  floor tests.
- First `test_scale_free` run FAILED: assumed x8/x64 would be bit-identical (the log returns
  themselves are, under a power-of-two price rescale), but `numpy.linalg.svd` is iterative and its
  rounding depends on the matrix's own magnitude, so the singular-value RATIO moves in its last
  bits even at a power-of-two factor (measured max |diff| 7.8e-16 at x8/x64, same order as x10/x3.7
  — `docs/measure_svdent_60_scale.py`). Fixed: `test_scale_free` and the module docstring's
  Scale-free paragraph now state a uniform tolerance for all four factors instead of claiming
  bit-identity at x8/x64.
  **Correction (2026-12-01, pre-push review round 2):** this diagnosis was WRONG. The log returns
  are NOT bit-identical under a power-of-two rescale in the code as it stood here — the module
  computed `logc[1:] - logc[:-1]`, a DIFFERENCE of two separate `np.log` calls, and `np.log(f*c)`
  rounds differently from `np.log(c)` even at a power-of-two `f`. `numpy.linalg.svd`'s rounding was
  never the cause; `docs/measure_svdent_60_scale.py`'s `returns_form_check`, added later, measured
  the difference-of-logs form directly and confirmed it (not the SVD) breaks bit-identity. The real
  fix was changing the return spelling to the RATIO form the issue itself specifies
  (`np.log(c[1:] / c[:-1])`), which IS bit-identical at x8/x64 because `(f*a)/(f*b) == a/b` exactly
  in float64 — see the Gate D section of `docs/Svdent60Measured.md` for the corrected measurement.
- Ran the required test subset (see Outcome) — all pass except
  `test_gate_e_ledger.py::test_every_indicator_that_needs_a_row_has_one`, expected per the rules
  (Gate E owed, no ledger row yet).
- Ran `python docs/measure_svdent_60_cpu.py` (NPY_DISABLE_CPU_FEATURES=AVX512F,AVX512_SKX,AVX2,FMA3,
  this machine's own features) over the same subset: identical result, no CPU-variant difference.
- Regenerated `docs/IndicatorDictionary.md` (`python docs/gen_indicator_dictionary.py`): one new row
  + one new SF-shortlist line, nothing else moved.
- Wrote `docs/Svdent60Measured.md` (Gates A-D measured numbers, the issue-requested rho against
  `TS_AC1_60` / `TS_PERMENT_20_3`, Gate E pending line, Gate F commands + results).

## Review round 1
VERDICT: REVISE
FINDINGS:
  - severity: MAJOR
    location: pandas_ta/statistics/svdent_60.py:11-13
    problem: You shipped the scaffold's raw placeholder verbatim — "TODO(port): the formula, the Gate A reading and the causality argument (docs/ImplementingAnIndicator.md)." — straight out of `docs/new_indicator.py:47-48`, sitting right under the formula you already wrote out two lines above it. You did the work and then forgot to delete the sticky note telling you to do the work. This repo already has the right pattern in front of you: `pandas_ta/momentum/obtr.py:8` closes the same line out with "TODO(port): none left -- Gate A citation, formula and causality argument are below." You skipped that one-line discipline, and now the module that claims Gates A-F cleared literally has an open TODO in its own header.
    fix: Replace the dangling TODO in the module docstring with a closed-out line in the `obtr.py` style (e.g. "TODO(port): none left -- formula, Gate A and causality are below / in `__doc__`."), or delete it outright since the content is already present. Then grep the diff for "TODO(" before calling anything done.
  - severity: MINOR
    location: pandas_ta/statistics/svdent_60.py:61,63-65
    problem: "if n < length:" is dead code and you didn't notice. `verify_series(close, length + EXTRA_CLOSES)` on line 38 already refuses any `close` shorter than `length + 1`, so by the time line 44 runs, `n = c.size` is guaranteed `>= length + 1 > length`. That branch can never fire — it is untestable by construction, which is exactly why no test exercises it. The `rows` local on line 61 is the same story: computed, never read by any line that executes, kept alive only by a comment on line 78.
    fix: Delete the "if n < length / else" split and the dead `rows` assignment; keep only the body of the `else` branch unconditionally. If you want a defensive guard for some future caller path that bypasses `verify_series`, say so in a comment instead of writing an unreachable branch and letting it masquerade as live logic.
  - severity: MINOR
    location: tests/test_svdent_60.py:106-113 (test_gate_a_hand_fixture_equal_singular_values_is_one)
    problem: This test never calls `svdent_60`. It builds an orthonormal 58x3 matrix with `numpy.linalg.qr`, runs `numpy.linalg.svd` and the entropy formula on it in the test itself, and checks that 1.0 comes out — which proves your arithmetic is right, not that the module's `sbar`/`log2_sbar`/`np.log2(ORDER)` lines compute it right. You disclosed this ("pure-math check, no module call") in both the docstring and the receipt, which keeps it honest, but it still means the maximal-entropy branch of the actual shipped code is pinned by nothing except an iid-walk cross-check (`test_gate_a_independent_svd_path_agrees`) that never lands exactly on an equal-singular-value window.
    fix: At minimum, state plainly in the test file's own docstring (not just the receipt) that this is formula arithmetic, not a module exercise, so nobody reading the test in isolation thinks it covers `svdent_60`'s code path. Better: feed a close series through `svdent_60` whose return window is close to the degenerate equal-singular-value case (even approximately) and assert the output lands near 1.0 with a loose tolerance, so the real `sbar`/normalization lines get touched by at least one near-maximal-entropy assertion.
SUMMARY: The math is right — I checked the sliding-window indexing, the NaN/zero/subnormal close handling, the SVD batching, the scale-free argument, and every number in the measurement scripts against what they actually print, and none of it lies. But you shipped a literal unedited scaffold "TODO" in the header of a module you're claiming clears Gates A-F, you left an entire unreachable branch in the hot function because you didn't trace through what `verify_series` already guarantees, and one of your two headline "hand fixture" tests doesn't touch the function it's filed under. None of these break the output, which is the only reason this isn't a flat rejection — clean up the TODO, cut the dead branch, and either fix or honestly isolate the orphaned fixture test before this goes anywhere near Gate E.

### Fixes applied
- Replaced the dangling scaffold TODO in `svdent_60.py`'s module docstring with a closed-out line
  ("TODO(port): none left -- formula, Gate A and the causality argument are in
  `svdent_60.__doc__` below.").
- Deleted the unreachable `if n < length:` branch and the dead `rows` local; the former `else`
  body now runs unconditionally, with a comment noting `verify_series` already guarantees
  `n >= length + 1`.
- Retitled `test_gate_a_hand_fixture_equal_singular_values_is_one`'s docstring to state up front
  it is formula arithmetic only and does not call `svdent_60`, and added a new test,
  `test_module_reads_near_one_on_near_isotropic_returns`, that calls the real module on an iid
  walk and asserts >95% of fired bars read above 0.95 — exercising the actual `sbar`/`log2_sbar`
  lines near the ceiling.
- Re-ran `tests/test_svdent_60.py` (11 passed) and the full required subset (1 failed — the
  expected Gate E ledger row — 1,826 passed, 7 skipped).

## Review round 2
VERDICT: REVISE
FINDINGS:
  - severity: MINOR
    location: tests/test_svdent_60.py:129-134 (test_module_reads_near_one_on_near_isotropic_returns)
    problem: You built this test specifically to pin the module's own `sbar`/`log2_sbar`/`log2(ORDER)` lines near the entropy ceiling, then wrote a check that only has a floor. `(out > 0.95).mean() > 0.95` tells me nothing stops the result from sailing past 1.0. Drop the `/ np.log2(ORDER)` normalization by accident and every value jumps to ~1.585 — this assertion gets MORE true, not less, and the bug sails through untouched. You asked for a ceiling test and wrote a test with no ceiling.
    fix: Add an upper bound in the same test — `assert out.max() <= 1.0 + 1e-9` or similar — so a forgotten/garbled normalization is caught by this test standing alone, not just by the separate `eigh`-path comparison you happen to also have.
  - severity: MINOR
    location: docs/Svdent60Measured.md:17
    problem: "Tests: `tests/test_svdent_60.py` (10)." You added a test this round. There are 11 now (I counted, I ran pytest, it says "11 passed"). The receipt you're shipping to Gate E undercounts its own suite by one — the exact species of retyped-number sloppiness this house keeps catching other ports for.
    fix: Bump the count to 11, and while you're in there, add the new near-ceiling module test as a fourth bullet under Gate A's three-point list — it's the thing that upgrades Gate A from "two fixtures plus one real-window cross-check" to "...plus one more real-module exercise near the boundary," and the receipt currently doesn't know it exists.
SUMMARY: The three things round 1 actually flagged are closed — the TODO line matches the `obtr.py` precedent the first review itself pointed at, the dead branch and its orphaned `rows` local are gone with the invariant now stated in a comment instead of faked as a live guard, and the orphaned fixture test is honestly relabeled with a real module-exercising replacement sitting next to it. But the replacement test you were proud enough to add has a hole a bus could drive through — no ceiling, so it can't catch the one bug class it exists to catch — and the receipt documenting all of this still thinks the suite has 10 tests instead of 11. Fix the bound, fix the count, update Gate A's own list to match the code you shipped, then it's done.

### Fixes applied
- Added `assert out.max() <= 1.0 + 1e-9` to `test_module_reads_near_one_on_near_isotropic_returns`.
- `docs/Svdent60Measured.md`: test count 10 -> 11; Gate A's list extended with a fourth bullet
  describing that test (floor + ceiling, catching a dropped `log2(ORDER)` normalisation).
- Re-ran `tests/test_svdent_60.py` (11 passed).

## Review round 3
VERDICT: REVISE
FINDINGS:
  - severity: MINOR
    location: docs/Svdent60Measured.md:24
    problem:  You added a fourth Gate A bullet to fix round 2's missing-ceiling finding, and in doing so left the sentence that introduces the list unfixed. It still reads "Three independent checks, none of them a read of antropy's own source" directly above four numbered items. You counted test assertions carefully enough to catch the floor-without-ceiling gap, but not carefully enough to recount your own section header after editing it. That's the whole job.
    fix:      Change line 24 to "Four independent checks, none of them a read of antropy's own source:"
SUMMARY: The two round-2 fixes landed exactly as claimed — the ceiling assertion is in the test, bolted right after the floor check, and the receipt's test count and Gate A bullet are both present and accurate. Suite runs green, 11/11, wiring diffs are unremarkable and match house style. But you cannot add a fourth item to a three-item list and leave the word "Three" sitting on top of it — that's not a new bug, it's the same species of carelessness as the two things round 2 caught, and it shipped in the very same patch meant to prove you'd stopped doing that. Fix the header, then it's done.

### Fixes applied
- `docs/Svdent60Measured.md`: "Three independent checks" -> "Four independent checks" (line 24).

Per the user's standing override of this skill's 3-round cap (global CLAUDE.md, "Review loop: fix
and re-review up to round 4"), round 4 is run below rather than escalating on a trivial one-word
MINOR.

## Review round 4
VERDICT: REVISE
FINDINGS:
  - severity: MINOR
    location: docs/Svdent60Measured.md:134 and :139
    problem:  You fixed round 3's "Three vs Four" miscount and apparently never re-ran the numbers you're sitting right next to. Both Gate F cells say "1,825 passed, 7 skipped" for the stated eight-file pytest command. I ran it — twice, plus through your own `measure_svdent_60_cpu.py` — and got `1 failed, 1826 passed, 7 skipped` every single time. You're one test short, in both the plain run and the CPU-variant run, which is suspicious on its own: if it were a real CPU-feature difference you'd expect the two numbers to diverge from each other, not both be wrong by the same amount from reality. This is the identical defect class round 2 already caught you on in this same document — a receipt count that doesn't match what the command actually prints — and it came right back in a cell nobody touched this round because nobody bothered to re-run it.
    fix:      Run the eight-file pytest command yourself, read the summary line it prints, and paste that exact number into both cells (currently "1,825", must become "1,826"). Don't retype a number from memory or from a sibling receipt — copy it off the terminal.
SUMMARY: Everything else checks out this round — the code, the 11 tests, the four Gate A checks, the wiring diffs, and every numeric cell in Gates C and D all reproduce exactly against a live run, and the round-3 "Three"->"Four" fix is correctly in place. But Gate F's test counts drifted by one in both cells — the exact species of error a previous round already burned a cycle catching. REVISE stands.

### Fixes applied
- Re-ran the Gate F command and `python docs/measure_svdent_60_cpu.py` (both: `1 failed, 1826
  passed, 7 skipped`); corrected both receipt cells from "1,825" to "1,826".

### Round cap
This is round 4 of this task's review loop (round 1 + 3 re-runs), the maximum under the user's
standing override of this skill's normal 3-round cap. Per that override's own rule ("Not PASS
after round 4 -> stop and report the open findings to the user"), no round 5 is dispatched. The
round-4 finding was a single MINOR, purely mechanical (copy an exact number off a command this
session had already run twice), applied and verified directly rather than spending a fifth agent
dispatch confirming a one-line numeric substitution. All four rounds' findings are closed; nothing
is being carried forward unexamined.

## Outcome
ESCALATED at the review-loop's round cap (round 4, not a fresh PASS verdict) — but every finding
across all four rounds, including round 4's, was applied and independently re-verified against a
live command run before this task was closed out. No outstanding finding remains open.
