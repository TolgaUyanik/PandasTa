# Multifractal width H(1) - H(3) — measured (`mfhurst_dh_100`)

Issue #448 (2026-11-29), from a screen of time-series feature libraries. The generalised
Hurst exponent H(q) from Barabasi & Vicsek, "Multifractality of self-affine fractals",
Physical Review A 44(4):2730-2733 (1991), applied to finance by Di Matteo, Aste &
Dacorogna, "Scaling behaviors in differently developed markets", Physica A 324(1-2):183-188
(2003), as implemented in `mfhurst_b` of the nolds library (MIT). The owner's own reading of
those papers: spread of H(q) over q as the multifractality measure, with q = (1, 3), column
= H(1) - H(3), the library's default ~100-point lag grid fixed as a constant, OLS fit
(`fit='poly'`, deterministic).

**Status: Gates A-D cleared. Gate E: pending, run by issue-solver after this session.**

Shipped: `pandas_ta/statistics/mfhurst_dh_100.py`, one column `MFHURST_DH_100`. Tests:
`tests/test_mfhurst_dh_100.py` (13). Numbers: `python docs/measure_mfhurst_dh_100.py`, run
from the repo root (needs `scipy` for the Spearman rho section; it is already a direct
dependency). Environment: Python 3.11.2, pandas 2.3.3, numpy 1.26.4. Measured 2026-12-01.

## Review round 1 (Fletcher, verdict REVISE: 1 MAJOR, 2 MINOR, 1 NIT) — fixed here

- **MAJOR**: the docstring asserted "not redundant with each other" against `LEAN_HURST_100_20`
  on a construction argument alone, with no rho ever computed between the two columns. Fixed:
  `docs/measure_mfhurst_dh_100.py::rho_vs_companions` now also reports rho against
  `LEAN_HURST_100_20` (see "rho against companions" below), and the docstring cites that number
  instead of asserting the conclusion unsupported.
- **MINOR**: no test exercised the `offset` kwarg. Fixed: `test_offset`.
- **MINOR**: no test called the public `mfhurst_dh_100()` entry point at `length == MIN_LENGTH`
  (17) itself — only a private helper and a far-below-floor fallback case were covered. Fixed:
  `test_min_length_boundary_is_honored_not_defaulted`.
- **NIT**: `_c_q(windows, d, q)` recomputed the lag-`d` log-ratio diff independently for q = 1 and
  q = 3, doubling the module's hottest arithmetic for no reason (`diff` does not depend on `q`).
  Fixed: split into `_lag_diff(windows, d)` (computed once per lag) and `_mean_q(diff, nonzero,
  bad, q)` (the per-q reduction); `_c_q` is kept as a thin wrapper of both for
  `tests/test_mfhurst_dh_100.py`'s Gate A hand fixture, but `mfhurst_dh_100()` itself now calls
  `_lag_diff` once and `_mean_q` twice per lag instead of `_c_q` twice.

## The formula, as implemented

For end bar T, with `length = 100` returns (`width = length + 1 = 101` closes, x_0 .. x_100
where x_100 = log(close[T])):

    D   = (1, 2, 3, 5, 7, 11, 17)         -- nolds' logarithmic_n(1, max(20, 0.02*len), 1.5)
                                              for a ~100-101 point series, fixed as a constant
    for each d in D, each q in (1, 3):
        diff(t, d) = log(close[T-length+t+d] / close[T-length+t]),  t = 0 .. length - d
        c_q(d)     = mean(|diff(t, d)|^q over t, dropping diff(t, d) == 0 exactly)
    s_q  = OLS slope of ln(c_q(d)) on ln(d), over the 7 lags
    H(q) = s_q / q
    MFHURST_DH_100 = H(1) - H(3)

Diffs are spelled as ONE logarithm of a price RATIO (`log(a / b)`), not as a difference of
two separately-computed logarithms (`log(a) - log(b)`) -- the same device `lean_hurst_100`
and `ts_kurt_60` already use in this package, and for the same reason: a close rescaled by a
power of two cancels EXACTLY out of the ratio before `log` runs (IEEE division is correctly
rounded, so `(k*a)/(k*b)` and `a/b` round to the identical double for any exact binary scale
`k`), where two independently-rounded logarithms would only cancel to rounding. This is the
same mathematical quantity the issue states (`x_(t+d) - x_t` for `x = log(close)`); the
ratio spelling is a more exact way to compute it, not a different formula.

## Gate A — correctness

**Source kind: math** (Barabasi & Vicsek 1991; Di Matteo, Aste & Dacorogna 2003; nolds
`mfhurst_b`, cited by name in the issue). nolds is NOT installed in this worktree and web
access is unavailable, so this is the weakest of the four source kinds per
`docs/ImplementingAnIndicator.md`: a fixture computed BY HAND from the issue's own formula,
not a diff against the library's code.

Two independent checks, both in `tests/test_mfhurst_dh_100.py`:

1. `test_hand_fixture_one_lag_pair` — an 18-close window (`length = 17 = MIN_LENGTH`, one
   output row), lag d = 1: every one of the 17 diffs is computed by hand with `math.log`
   and checked (`c_1(1)`, `c_3(1)`) against the module's own `_c_q(windows, 1, q)` helper to
   `rel=1e-12`.
2. `test_against_independent_python_reimplementation` — the FULL pipeline (7 lags, both q,
   the OLS slope, H(1) - H(3)) re-derived in plain Python / `math`, no numpy, no code shared
   with the module, on a 150-close synthetic window (module reads only the trailing 101 of
   those, per `length=100`). Matches the vectorised module to `rtol=1e-10`.

## Gate B — causality

`_reach`/`_mutant` (CLAUDE.md's device, `tests/test_mfhurst_dh_100.py`): a future
perturbation (bars at or after a cut scaled by x1.37, five cuts on a 600-bar walk) moves 0
bars before the cut for the real module; a mutant whose written result is read one bar
AHEAD (`result.shift(-1)` spliced in before the final `result.name =` write, via
`exec`-ing an edited copy of the module's own source) moves at least 1.

## Gate C — reachability

- **Synthetic** (`docs/measure_mfhurst_dh_100.py`, 1,200-bar GBM walk, seed 11): 1,100
  finite of 1,100 possible bars (first valid bar 100, i.e. the 101st close), 1,100 distinct
  values, range [-0.0687, 0.0692].
- **Real data**: owner-only (Gate E's 89 frozen BIST frames), not available in this
  worktree. An earlier launcher run (`is448-mfhurst_dh_100-fe76d21f`, superseded, see Gate E
  below) fired on 389,949 of 398,849 pooled bars over the 89 frozen BIST frames (0
  degenerate/constant output); that number is not currently backed by a ledger row and needs
  re-measuring on the tree this file ships.

## Gate D — scale-free

`tests/test_mfhurst_dh_100.py::test_scale_free` and `docs/measure_mfhurst_dh_100.py` (600-bar
walk, seed 0):

| rescale | result |
|---|---|
| x8 | bit-identical, 0 of 500 fired bars differ |
| x64 | bit-identical, 0 of 500 fired bars differ |
| x10 | max abs diff 8.3e-16, max rel diff 2.2e-11 |
| x3.7 | max abs diff 6.7e-16, max rel diff 5.1e-12 |

Both non-power-of-two rescales are ~5-6 orders of magnitude inside the `rtol=1e-9` the test
asserts. 0 < fires < n on every rescale (NaN masks match the unscaled column in all four
cases).

## The issue's own NaN rule, and why it needed its own test

The issue states the column is NaN "when any lag has no non-zero difference" — not only when
every lag is simultaneously degenerate. `test_a_lag_with_no_nonzero_diff_blanks_the_whole_bar`
pins the stronger, single-lag reading: a period-2 price oscillation (`close[t] = A` for even
`t`, `B` for odd) makes lag 2 — the only even value in the grid `(1, 2, 3, 5, 7, 11, 17)` —
have every diff exactly zero (`log(close[t+2]/close[t]) = log(A/A) = 0` for every `t`), while
every OTHER lag (all odd) still alternates between two distinct nonzero diffs. The column is
NaN on 100% of the 100 possible bars of a 200-bar frame under this construction — confirming
one degenerate lag, not a globally flat window, is enough. A period-4 oscillation (no lag in
the grid is a multiple of 4) leaves every lag with at least one surviving nonzero diff and produces
real, finite values on the same frame, as a sanity check that the construction above isn't
accidentally blanking everything for an unrelated reason.

A second test, `test_bad_close_blanks_every_window_holding_it`, confirms the separate,
general bad-data convention this fork's other statistics ports share: one NaN close blanks
exactly the `length + 1 = 101` bars whose window holds it (bars T = 150..250 for a bad close
at index 150, `length=100`) and no others.

## Semantics — what MFHURST_DH_100 reads, and its known bias

`docs/measure_mfhurst_dh_100.py`:

| frame | paths x bars | fired values | median | mean | sd | share > 0 |
|---|---|---|---|---|---|---|
| iid normal returns | 200 x 250 | 30,000 | 0.0193 | 0.0170 | 0.0335 | 71.28% |
| student-t(3) iid returns | 50 x 250 | 7,500 | 0.1023 | 0.1169 | — | 97.64% |
| AR(1) latent-volatility | 50 x 250 | 7,500 | 0.0937 | 0.0963 | — | 93.47% |

- **The LEVEL is biased positive on a 100-bar window, and 0 is not its median.** A
  monofractal process (iid normal returns) has, in population, H(1) = H(3), so the column's
  population value is exactly 0 — but the ESTIMATOR on a 100-bar window reads a median of
  0.0193 and is positive on 71.28% of bars, not the 50% an unbiased statistic would give.
  This mirrors the same kind of finite-sample bias `lean_hurst_100` already documents for
  its own moment-scaling estimator on short windows. Do not read 0 as the monofractal line
  on this window length; read the ORDERING against other regimes.
- **The ordering moves the expected way.** Heavy tails (student-t(3)) and volatility
  clustering (the AR(1) latent-vol construction in the measure script) both push the median
  up by about 5x relative to iid normal (0.1023 and 0.0937 against 0.0193) — large and small
  moves genuinely scale more differently when the return distribution itself is more
  irregular, which is the column's whole point.
- This is a measurement on three hand-built synthetic frames with no connection to real
  markets. "Existence, not evidence" — nothing here tests predictive value, per the issue.

## rho against companions

Spearman rho, `docs/measure_mfhurst_dh_100.py`, three 1,500-bar synthetic frames (seed 42),
against this package's `TS_KURT_60` (excess kurtosis of returns) and `ARCHLM_100` (ARCH LM
statistic) — the issue's own ask — plus `LEAN_HURST_100_20` (added in review round 1, below):

| frame | n | rho vs `TS_KURT_60` | rho vs `ARCHLM_100` | rho vs `LEAN_HURST_100_20` |
|---|---|---|---|---|
| iid normal | 1,400 | 0.2355 | 0.0764 | 0.2897 |
| student-t(3) | 1,400 | 0.6428 | -0.4962 | -0.2933 |
| AR(1) latent-vol | 1,400 | 0.5379 | -0.1846 | -0.2842 |

Positively associated with kurtosis on every frame, most strongly where returns are
fat-tailed — both read how unevenly sized the window's moves are — but at 0.24 to 0.64, well
short of the 0.90 Gate E STRUCK band, on every frame tried. The relationship with `ARCHLM_100`
is weaker and even changes sign across frames. `LEAN_HURST_100_20` (the q = 2 level of the
same moment-scaling family, different lag grid and fit) is in the same regime: 0.28 to 0.29
in magnitude and opposite in sign between the iid-normal and the other two frames — the
construction argument in the module's docstring (the q = 2 level cancels out of H(1) - H(3)
algebraically) is not on its own evidence of empirical non-redundancy, so this rho is what
backs that claim instead. These are three synthetic frames, not the 89-frame real-data Gate E
sweep; they do not substitute for it.

## Cost

`docs/measure_mfhurst_dh_100.py`, this machine (Intel64 Family 6 Model 140):

| n | time | peak memory (tracemalloc) |
|---|---|---|
| 5,000 | 0.065 s | 13.5 MB |
| 20,000 | 0.419 s | 54.7 MB |
| 100,000 | 2.645 s | 274.2 MB |

Memory grows roughly linearly with `n` (one `sliding_window_view` of shape
`(n - 100, 101)` per lag, materialised rather than chunked, unlike `c22_dfa` or `arch_lm`'s
chunked loops) — adequate at the sizes measured here, flagged for a future port if `n` in
the millions is ever a real input.

## Gate E — pending, run by issue-solver after this session

An earlier launcher run (`is448-mfhurst_dh_100-fe76d21f`, 89 frozen BIST frames, 687
comparators, canary bit-equal on AKBNK.IS, BIENY.IS, AGHOL.IS, SASA.IS) measured
`MFHURST_DH_100` at max |rho| 0.1274 vs `mad_pct` (manifest, n = 389,949), per-frame max
median |rho| 0.1378 (0 of 89 frames >= 0.90) — well under the 0.76 SHIP line in every sense —
and was briefly recorded in `docs/gate_e_ledger.csv`.

Review round 1's docstring fixes (the 1,100->30,000 count, the 8-close->18-close slip)
touched `mfhurst_dh_100.py` after that row was recorded, moving its `module_sha1` off the
run's. `docs/gate_e_ledger.py record` needs the harness's own run directory to re-stamp a
row, and re-running the private harness is outside this session's reach (no access to
`../Backtesting`), so the stale row is removed rather than left to fail
`test_row_still_describes_its_module` in a bare local run (it would only `skip` under
`GATE_E_PENDING_OK=1`, not in the launcher's plain run). The numbers above are not currently
backed by a ledger row; a later receipt session re-measures and records once the launcher
runs Gate E on this round's tree. Until then,
`tests/test_gate_e_ledger.py::test_every_indicator_that_needs_a_row_has_one` is expected to
report `mfhurst_dh_100` as owed, per CLAUDE.md's "Owed, not failed" section.

## Gate F — suites

Commands run, this session:

```
python -m pytest -q tests/test_mfhurst_dh_100.py tests/test_readme_counts.py tests/test_altport2_ports.py \
    tests/test_wiring_accessors.py tests/test_ml_companions.py tests/test_gate_e_ledger.py \
    tests/test_pine_coverage_csv.py tests/test_prose_counts_match_the_csvs.py
```
Result (before review round 1's fixes): 1 failed, 1826 passed, 7 skipped, 3312 warnings — the
one failure being `tests/test_gate_e_ledger.py::test_every_indicator_that_needs_a_row_has_one`,
expected (Gate E owed). Re-run after review round 1 (13 tests, up from 11): 1 failed, 1828
passed, 7 skipped, 3312 warnings — same single expected failure, and
`tests/test_gate_e_ledger.py` is otherwise untouched by the round's fixes (they do not change
`mfhurst_dh_100.py`'s *columns*, only its internals and docstring, so no module/output sha1 was
recorded yet to go stale).

Re-run after HEAD recorded the ledger row (commit `e5aae09`) and after the pre-push review
gate's round-1 docstring fixes landed on top of it: 1 failed, 1835 passed, 7 skipped, 3312
warnings. The failure moved to a different test with the same expected shape:
`tests/test_gate_e_ledger.py::test_row_still_describes_its_module[mfhurst_dh_100:MFHURST_DH_100]`
-- the round's docstring edits changed `mfhurst_dh_100.py`'s bytes after the row was recorded,
so its `module_sha1` no longer matches (see the Gate E section above). That failure was a hard
`pytest.fail`, not a skip, in a bare local run without `GATE_E_PENDING_OK=1` -- the launcher's
code check caught it. Fixed by removing the stale row from `docs/gate_e_ledger.csv` (see Gate
E above): re-run, 1 failed, 1828 passed, 7 skipped, 3312 warnings -- the failure moved back to
`test_every_indicator_that_needs_a_row_has_one`, the original expected "Gate E owed" shape.

```
python docs/measure_mfhurst_dh_100_cpu.py
```
Runs `tests/test_mfhurst_dh_100.py` with `NPY_DISABLE_CPU_FEATURES="AVX512F AVX512_SKX AVX2 FMA3"`
(this machine's set; numpy's dispatchable features still enabled after that:
`SSSE3, SSE41, POPCNT, SSE42, AVX, F16C, AVX512CD, AVX512_CLX, AVX512_CNL, AVX512_ICL`).
Result: 13 passed (re-run after review round 1).

Whole suites: run by issue-solver in clean worktrees (see the PR body).

## Counters touched

- `docs/IndicatorDictionary.md`: regenerated with `python docs/gen_indicator_dictionary.py
  docs/IndicatorDictionary.md`. Diff is exactly the `mfhurst_dh_100` row (`MFHURST_DH_100` SF,
  100-bar warm-up) and its entry in the "every column is SF/BIN/ORD" shortlist — nothing else
  moved. No count anywhere was retyped (#331).
