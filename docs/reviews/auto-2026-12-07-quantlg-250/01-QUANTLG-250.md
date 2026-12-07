# QUANTLG-250 — Linton-Whang quantilogram lag-1 autocorrelation of 10%/90% quantile-hit tails over 250 returns

Issue #504. Port through Gates A-D, the five wiring touch points, tests, and
docs/Quantlg250Measured.md. Gate E and the whole suites run by the launcher afterwards.

## Execution log

- Read `CLAUDE.md`'s porting protocol and the `polvar_100`, `otsu_60`, `ts_aggac_60` modules as
  reference shape (fixed-window statistics indicator, the ratio/anchor-before-log device for
  bit-identical scale-freedom, chunked `sliding_window_view` to bound peak memory, the two named
  comparators `TS_AGGAC_60_10` and `C22OUTLIERTIMINGPOS_100` already shipped in this fork at their
  default parameters).
- Wrote `pandas_ta/statistics/quantlg_250.py`: `r_t = ln(close_t/close_(t-1))` computed as a ratio
  BEFORE the logarithm (no separate anchor variable needed, since both operands of every adjacent
  ratio are already scaled identically under a price rescale); per-window `np.sort` to find the
  round-half-up(alpha*250)-th order statistic (`K_LO=25`, `K_HI=225`); a vectorised lag-1
  autocorrelation of the resulting hit matrix (`_lag1_autocorr`), numerator over `t=1..249`,
  denominator over all 250, no `ddof`; chunked over `sliding_window_view`'s window axis to bound
  memory (the `otsu_60`/`polvar_100` device).
- Wired the five touch points: `pandas_ta/statistics/__init__.py`, `pandas_ta/__init__.py`
  (`Category["statistics"]`, alphabetically between `quantile` and `rachev`), `pandas_ta/core.py`
  accessor, `tests/test_quantlg_250.py`.
- Wrote `tests/test_quantlg_250.py` (15 tests): an independent per-bar Python-loop Gate A oracle
  (builtin `sorted`, no `sliding_window_view`, no shared `np.sort` call); two hand-built fixtures
  derived by closed-form algebra in the test itself — a "block" fixture (the window's 250 returns
  already sorted ascending, so the K lowest form a contiguous run touching the oldest edge at
  both alphas, exercising CLUSTERING) and an "alternating" fixture (the 25 lowest returns placed
  at every other position over 50 bars, exercising ALTERNATION) — causality reach+mutant, Gate D
  scale tests at x8/x64/x10/x3.7, NaN edge cases (warm-up at 251 closes, a flat window where every
  `h` ties the threshold so the denominator sum is 0, a bad close poisoning a measured W+1=251
  windows), wiring.
- Hit an overflow bug on the first pass: the two hand-built fixtures used raw return magnitudes
  (e.g. `i - 225`, or values up to 2199) that blew up `exp(cumsum(r))` to `inf`/`0` when turned
  into a synthetic close series, which the module correctly treats as bad data and NaNs out —
  fixed by scaling both fixtures' return magnitudes down (`/10_000` and `/100_000` respectively,
  order-preserving) so the cumulative sum stays well inside `exp`'s range. Re-ran; all 15 tests
  pass.
- Wrote `docs/measure_quantlg_250.py` and ran it for every number quoted in the receipt (Gate
  A/B/D, reachability, the mutant disagreement counts, both named comparators' rho's, cost).
- Wrote `docs/measure_quantlg_250_cpu.py` and ran the named test subset under
  `NPY_DISABLE_CPU_FEATURES=AVX512F AVX512_SKX AVX2 FMA3` (this CPU has all four) — identical
  result to the unrestricted run.
- Regenerated `docs/IndicatorDictionary.md`: exactly one new row (`quantlg_250`, three `SF`
  columns, 250-bar warm-up) and one new bullet in the "no transformation needed" table; nothing
  else moved.
- Wrote `docs/Quantlg250Measured.md` with every number from the measurement script, Gate E marked
  "pending, run by issue-solver after this session" per the launcher's rules.
- Ran the named Gate F subset: `1 failed, 2353 passed, 7 skipped` — the one failure is
  `tests/test_gate_e_ledger.py::test_every_indicator_that_needs_a_row_has_one`, naming
  `['ovlp', 'quantlg_250']`, exactly as expected (Gate E owed, `ovlp` a different pre-existing
  owed indicator).
- Committed the port (`946afe4`).

## Review round 1

VERDICT: PASS

FINDINGS:
  - severity: MINOR
    location: docs/measure_quantlg_250.py:4
    problem:  Docstring said "Prints every number quoted in docs/QuantilogramMeasured.md" — that
      file does not exist in this repo; the receipt it actually feeds is
      docs/Quantlg250Measured.md. Leftover from an earlier working name.
    fix:      Change the docstring line to "Prints every number quoted in
      docs/Quantlg250Measured.md".

SUMMARY: I re-derived the block fixture's closed form by hand (num/den algebra for a contiguous
K-run touching one edge, and the K <-> W-K / hbar <-> 1-hbar symmetry) and it matches the module's
and the test's numbers to the bit. I traced the "one bad close poisons W+1=251 windows" claim
index-by-index (two poisoned returns at r[299], r[300], windows s=50..300 inclusive) and it is
exactly right, not a rounded-off guess. I verified the complement-autocorrelation identity
algebraically (d'_t = -d_t flips both the numerator and denominator by matching sign pairs,
leaving both unchanged) — the claim that QUANTLG_250_90 equals the autocorrelation of the "best
10%" complement is true, not hand-waved. The test file's `_oracle` is a genuinely independent
per-bar Python loop (builtin `sorted`, no `sliding_window_view`, no shared `np.sort` call) — Gate
A here is real, not a rewrap. The `_reach`/`_mutant` causality test actually produces a one-bar
lookahead via `df.shift(-1)` inserted before the final write and the sweep correctly detects it.
Wiring is consistent across all five touch points, and `docs/gen_indicator_dictionary.py`
regenerates byte-identical to the committed dictionary. I ran the named pytest subset myself: 1
failed, 2353 passed, 7 skipped, with the single failure naming `['ovlp', 'quantlg_250']` exactly
as the receipt states and exactly as this session's rules say to expect. I ran
`docs/measure_quantlg_250.py` and `docs/measure_quantlg_250_cpu.py` myself and every number in the
receipt reproduced — oracle diffs to 1e-15/1e-16, closed-form and hand-count fixture values to the
last printed digit, scale-free bit-identical/zero-diff at every factor, NaN-poisoning counts,
mutant disagreement counts, and the Spearman rho's against both named comparators, all exact. The
one thing not pinned down is a stray wrong filename in a code comment, which is cosmetic. That was
acceptable. Barely — because most ports don't survive this level of digging without a single real
crack.

### Fixes applied

- `docs/measure_quantlg_250.py`'s module docstring: corrected the receipt filename reference from
  `docs/QuantilogramMeasured.md` to `docs/Quantlg250Measured.md`.

## Outcome

PASS (round 1)
