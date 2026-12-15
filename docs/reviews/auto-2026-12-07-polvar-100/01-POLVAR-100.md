# POLVAR-100 — Wessel POLVAR share of 4-step runs of calm or large moves in 100 bars

Issue #503. Port through Gates A-D, the five wiring touch points, tests, and
docs/Polvar100Measured.md. Gate E and the whole suites run by the launcher afterwards.

## Execution log

- Read `CLAUDE.md`'s porting protocol and the `mpdisc_250`, `otsu_60` modules as reference shape
  (fixed-window statistics indicator, the ratio-anchor-before-log device for bit-identical
  scale-freedom, chunked `sliding_window_view` to bound peak memory).
- Wrote `pandas_ta/statistics/polvar_100.py`: per-window log-return steps via the window's own
  first close as anchor, sample sd (ddof=1) threshold, a boolean run-start matrix built by
  `sliding_window_view(code, D, axis=1)`, and `_greedy_counts` — a loop over each window's own
  run-start candidates only (not every position), proven equivalent to the issue's own
  position-by-position greedy scan since the real scan only ever increments by 1 between
  candidates without ever matching.
- Wired the five touch points: `pandas_ta/statistics/__init__.py`, `pandas_ta/__init__.py`
  (`Category["statistics"]`), `pandas_ta/core.py` accessor, `tests/test_polvar_100.py`.
- Wrote `tests/test_polvar_100.py` (15 tests): independent-loop Gate A oracle, a hand-built
  fixture (8 steps of magnitude 5.0 then 91 of 0.0) whose threshold, code string and match counts
  are derived in the test itself and specifically exercise the greedy jump crossing a symbol
  boundary, causality reach+mutant, Gate D scale tests at x8/x64/x10/x3.7, NaN edge cases
  (warm-up, flat window, bad close poisoning exactly `W=100` windows), wiring.
- Wrote `docs/measure_polvar_100.py` and ran it for every number quoted in the receipt (Gate A/B/D,
  reachability, the mutant disagreement count, the issue's named comparator's rho, cost).
- Wrote `docs/measure_polvar_100_cpu.py` and ran the named test subset under
  `NPY_DISABLE_CPU_FEATURES=AVX512F AVX512_SKX AVX2 FMA3` (this CPU has all four) — identical
  result to the unrestricted run.
- Regenerated `docs/IndicatorDictionary.md`: exactly one new row (`polvar_100`, two `SF` columns,
  99-bar warm-up) and one new bullet in the "no transformation needed" table; nothing else moved.
- Wrote `docs/Polvar100Measured.md` with every number from the measurement script, Gate E marked
  "pending, run by issue-solver after this session" per the launcher's rules.
- ASSUMPTION: the real column names are the issue's own "Output:" line, `POLVAR_100_LO` /
  `POLVAR_100_HI`, not the launcher command's parenthetical shorthand `POLVAR_LO`/`POLVAR_HI` —
  this fork's own precedent (`MPDISC_250_10`'s round-1 review fix) treats the issue's "Output:"
  line as canonical over a looser shorthand elsewhere. No other ambiguity needed a conservative
  reading: the issue fully specifies the formula, window, NaN rules and scan algorithm.

## Review round 1

VERDICT: PASS

FINDINGS:
(none)

SUMMARY: I re-derived the sigma for the hand-built fixture by hand, re-ran `_greedy_counts`
against the issue's position-by-position scan logic, re-ran every pytest module named in the
launcher's command, and re-executed both `docs/measure_polvar_100.py` and
`docs/measure_polvar_100_cpu.py` from scratch — every single number in
`docs/Polvar100Measured.md` (the 300-bar oracle match, the 22/99 and 2/99 fixture counts, the
0/3-frame causality leak, the 115/23 mutant disagreement, the bit-identical x8/x64 and 0.0-diff
x10/x3.7 scale-free rows, the 1,401/1,500 fires with their distinct/min/median/max, the
exact-100-bar poisoning loss, the rho = 0.0643/-0.0827 against `C22STRETCHDEC_100`, the 1
failed/2339 passed/7 skipped Gate F count, and the AVX feature list) reproduced bit-for-bit. The
column names are the issue's real `POLVAR_100_LO`/`POLVAR_100_HI`, not the command's shorthand;
the ratio-anchor log device correctly cancels to `r_t = x_t - x_(t-1)`; the chunking index
alignment `abs_idx = (W-1)+start+arange(end-start)` is exactly right; the sigma==0 NaN rule is
actually implemented via `valid = isfinite(sigma) & (sigma > 0.0)`, not merely asserted; the Gate
A oracle in the test file is a genuinely independent per-bar Python loop with no
`sliding_window_view` or `_greedy_counts` reuse; wiring (`__init__.py`, `core.py`, `Category`) and
the `IndicatorDictionary.md` row regenerate identically on a live re-run. This is as clean a port
as this review format is built to pass — don't get used to it.

### Fixes applied

None needed.

## Outcome

PASS (round 1)
