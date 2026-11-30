# On-Balance True Range — measured (`obtr`)

Thomas Bierovic's On-Balance True Range, as given by Perry Kaufman, *Trading Systems and
Methods* (5th ed., Wiley 2013), ch. 20: OBV's accumulation rule with true range in place
of volume, compared to its own 9-bar EMA signal line, and divided by ATR(14) -- the issue
writer's scale-free choice, not the book's own column. Issue #440 (2026-11-29), owner's
parameters `signal=9, atr_length=14`.

**Status: Gates A-F cleared. Gate E measured 2026-11-30: `OBTR_9_14` max |rho| 0.8601
against `pgo`, band DISCLOSE_GAP (below the 0.90 STRUCK line) -- shipped, disclosed, not
reverted.** `obtr` is wired into `Category["momentum"]` and the ledger row is recorded, so
`df.ta.strategy()` sweeps in the parent repo pick it up.

Shipped: `pandas_ta/momentum/obtr.py`, one column `OBTR_9_14`. Tests: `tests/test_obtr.py`
(10). Numbers: `python docs/measure_obtr_proxy.py`. Environment: Python 3.11.2, pandas
2.3.3, numpy 1.26.4. Measured 2026-11-30.

## The formula, as implemented

    TR_t = max(high_t, close_(t-1)) - min(low_t, close_(t-1))     (Wilder's true range;
                                                                    the fork's `true_range`)
    sign_t = +1 if close_t > close_(t-1); -1 if close_t < close_(t-1); 0 otherwise
    contrib_t = sign_t * TR_t
    contrib_1 = 0                      (the seed override: the FIRST bar with a previous
                                         close has no OBTR_(t-1) to add onto yet)
    OBTR_t = cumsum(contrib)_t         (bar 0 stays NaN: no previous close at all)

    OBTR_SIGNAL = EMA(OBTR, 9)         (the fork's `ema`)
    ATR = ATR(high, low, close, 14)    (the fork's `atr`, default smoothing "rma",
                                         which the fork's own docstring notes is NOT
                                         Wilder's smoothing -- the issue asks for "its
                                         default smoothing", i.e. this one)

    OBTR_9_14 = (OBTR - OBTR_SIGNAL) / ATR,  masked to NaN where ATR_t = 0

`sign_t = 0` on an unchanged close already leaves `contrib_t = 0`, so the vectorized
`sign * TR` / `cumsum` form and the issue's three-way if/elif/else are the same
recursion; this is checked directly by Gate A below, independently of the vectorized
device.

## Gates

| Gate | Result | Evidence |
|---|---|---|
| A Correctness | pass (book formula; no reference implementation exists to diff against -- the weakest of the four source kinds, per `docs/ImplementingAnIndicator.md`) | `test_against_a_hand_fixture`: an independent bar-by-bar Python LOOP over the issue's own pseudocode (not this module's vectorized `sign * true_range` / `cumsum`), assembled into the same final ratio with the fork's `ema`/`atr` helpers, matches the module to `rtol=1e-9` on a 40-bar synthetic walk (seed 5) |
| B Causality | pass | `_reach` (perturb only bars >= cut, by x1.37, on high/low/close together) measures **0** bars of look-ahead for the real module and >= 1 for a mutant whose output is shifted one bar into the future, on a 600-bar walk (seed 0) |
| C Reachability | pass, real data via the Gate E run | synthetic: 600-bar walk (seed 0), first valid bar 14, 586 of 600 bars non-NaN, 0 exact zeros. Real (Gate E `is440-obtr-bfc135dc`, 89 BIST frames, pooled 398,849 bars): 397,603 non-NaN, 397,603 non-zero (0 exact zeros), `0 < fires < n` holds |
| D Scale-free | pass | x8 / x64: bit-identical, max \|diff\| `0.000e+00`. x10 / x3.7: max abs diff `1.754e-14` / `1.726e-14` (float64 noise floor, well inside the `rtol=1e-9` the test asserts). `0 < 586 < 600` fires |
| E Attribution | DISCLOSE_GAP -- max \|rho\| 0.8601 vs `pgo`, below the 0.90 STRUCK line | see below |
| F Suites | this repo only (parent repo is issue-solver's / launcher's) | see below |

## A measured correction while building the Gate D/ATR=0 test

The issue specifies the output is NaN at `ATR_t = 0`, and the module masks on
`atr_val == 0` for that case. Building a fixture to exercise it (a 60-bar walk followed
by a long dead-flat tail, so true range collapses to 0) found that an exact `ATR_t = 0`
**does not arise on this fork**: `non_zero_range` (`pandas_ta/utils/_core.py`) adds
`sys.float_info.epsilon` to the WHOLE `true_range` series the instant any bar has
`high == low` -- the same fork-wide fact `tvstop`'s docstring already records ("An
exactly-zero ATR does NOT arise in this fork"). Measured here on a 2000-bar dead-flat
tail: ATR floors at the float64 epsilon scale (`2.2204460492503175e-16` on this CPU),
never `0.0`.

⚠ **The residual at that floor is CPU/kernel-sensitive and is NOT pinned to a number.**
The output there is the ratio of two quantities both sitting at the epsilon floor, and
which summation order pandas's `ewm` kernel takes changes which tiny residual survives.
Measured on this CPU: a finite `0.0`. Re-measured with `NPY_DISABLE_CPU_FEATURES=AVX512F
AVX512_SKX AVX2 FMA3` (`docs/measure_obtr_cpu.py`, standing in for a GitHub runner
without AVX-512): a finite `2.0` -- a different residual, same order of magnitude, never
`inf` or `NaN` in either run. `test_atr_floors_near_epsilon_not_exact_zero_and_the_output_stays_finite`
pins only the structural fact both runs share (finite, not NaN, not inf, small), not the
exact value -- the CPU-variant trap CLAUDE.md names. A second test,
`test_mask_on_an_injected_zero_atr_is_finite_not_inf`, replays the module's exact
`(line - signal) / atr` then `.mask(atr == 0)` formula with a literal zero injected, to
prove the mask line is live code and not merely unreachable dead code.

## Gate F

Commands run, prior session (Gate E still owed):

```
python -m pytest -q tests/test_obtr.py tests/test_readme_counts.py tests/test_altport2_ports.py \
    tests/test_wiring_accessors.py tests/test_ml_companions.py tests/test_gate_e_ledger.py \
    tests/test_pine_coverage_csv.py tests/test_prose_counts_match_the_csvs.py
```
Result: 1 failed, 1813 passed, 7 skipped -- the one failure being
`tests/test_gate_e_ledger.py::test_every_indicator_that_needs_a_row_has_one`, expected
until the ledger row exists (Gate E owed, per the rules that session ran under).

Same command, this receipt session, after the Gate E ledger row was recorded:

```
python -m pytest -q tests/test_obtr.py tests/test_readme_counts.py tests/test_altport2_ports.py \
    tests/test_wiring_accessors.py tests/test_ml_companions.py tests/test_gate_e_ledger.py \
    tests/test_pine_coverage_csv.py tests/test_prose_counts_match_the_csvs.py
```
Result: 1821 passed, 7 skipped -- the ledger test is green now that the row exists.

```
python docs/measure_obtr_cpu.py
```
Runs `tests/test_obtr.py` with `NPY_DISABLE_CPU_FEATURES="AVX512F AVX512_SKX AVX2 FMA3"`
(this machine's set; numpy's dispatchable features still enabled after that:
`SSSE3, SSE41, POPCNT, SSE42, AVX, F16C, AVX512CD, AVX512_CLX, AVX512_CNL, AVX512_ICL`).
Result: 10 passed. (This run is also what caught the CPU-sensitive residual noted
above -- the test was tightened from an exact-value assertion to the structural one
before this run went green.)

Whole suites: run by issue-solver in clean worktrees (see the PR body).

## Gate E — measured 2026-11-30

Run `is440-obtr-bfc135dc`: 89-frame BIST universe, 687 comparators (329 `compute_all` +
358 `ml_features` manifest), pooled 398,849 comparable bars, canary bit-equal on
AKBNK.IS/BIENY.IS/AGHOL.IS/SASA.IS, pandas 2.3.3 / numpy 1.26.4.

| column | max \|rho\| (pooled) | against | n | per-frame max median \|rho\| | frames | verdict |
|---|---|---|---|---|---|---|
| `OBTR_9_14` | 0.8601 | `pgo` | 397,603 | 0.8591 | 89 (1/89 frames with per-frame \|rho\| >= 0.90) | DISCLOSE_GAP |

CLAUDE.md's `r3-perframe-0.90` band: STRUCK needs pooled \|rho\| >= 0.90 OR a top-5
comparator's per-frame median >= 0.90. Neither holds here (0.8601 and 0.8591 both under
0.90), so the next band down applies: DISCLOSE_GAP, 0.80 <= rho < 0.90. Ledger recorded
(`python docs/gate_e_ledger.py record /home/tolga/.issue-solver/runs/20261130-141632-440/gatee/is440-obtr-bfc135dc --measured 2026-11-30`).

**Decision: ship, disclosed, not reverted.** `OBTR_9_14` tracks `pgo` (Pretty Good
Oscillator) at up to 0.86 on real BIST data -- both are range/true-range-based momentum
oscillators normalized by a volatility measure over a similar-length window, so a high
correlation is expected rather than a sign of a coding error. It stays under the 0.90
STRUCK line, so the column ships under the DISCLOSE_GAP band rather than being removed.

## Proxy correlation (NOT Gate E, superseded by the real run above)

Spearman rho on one synthetic GBM walk (sigma = 0.02, seed 1, 1,200 bars, 1,186
comparable bars), against a few already-shipped columns:

| comparator | rho vs `OBTR_9_14` |
|---|---|
| `MOM_10` | 0.7622 |
| `ROC_10` | 0.7886 |
| `CCI_14` | 0.9261 |
| `WILLR_14` | 0.9113 |
| `ADX_14` | -0.0614 |

⚠ `CCI_14` and `WILLR_14` read high on this ONE synthetic walk -- high enough that, if
Gate E's real-data run lands in the same range, `CCI_14`/`WILLR_14` are the comparators
most likely to put `OBTR_9_14` in CLAUDE.md's DISCLOSE or STRUCK bands, not SHIP. This is
a single-seed proxy, not a prediction: Gate E runs on 89 real BIST frames against 687
comparators and decides the verdict. Flagging it here so the owner's run is not a
surprise, not asserting an outcome this session cannot measure.

## Review

A Fletcher review (`docs/reviews/auto-2026-11-30-obtr-9/`) returned PASS with two MINOR
findings, both applied before this commit (neither changed any number above -- re-run
and confirmed identical):

1. `sign = close.diff().apply(...)` mapped a NaN `diff` (a gap in `close` alone, e.g. a
   missing print, while `high`/`low` are present) into the "unchanged" bucket instead of
   propagating NaN. Fixed: `sign = diff.where(diff.isna(), np.sign(diff))`.
2. The top-of-function `verify_series` calls had no length floor, so input shorter than
   `max(signal, atr_length)` would raise an unhandled `TypeError` inside `ema`/`atr`
   instead of the clean `None` the rest of the fork returns for under-length input.
   Fixed: `verify_series(high, min_length)` etc., `min_length = max(signal, atr_length)`.

## Not measured

- **Other seeds / other walk parameters.** The proxy correlation table above is one
  synthetic seed; superseded by the real Gate E run, kept only as the pre-registered
  caution it was.
- **Comparators outside the 687-column Gate E set.** Not every indicator in the fork is
  in `compute_all` or the `ml_features` manifest.
