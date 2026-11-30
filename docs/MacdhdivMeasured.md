# MACD-Histogram Divergence — measured (`macdhdiv`)

Alexander Elder's classic MACD-Histogram divergence: a causal bullish/bearish flag, the
depth of the second extreme relative to the first, and a strict variant that adds Kerry
Lovvorn's 20-40 bar spacing and half-depth filters (credited to his research in the 2014
text). Source: *The New Trading for a Living* (Wiley 2014), ch. 23 "Moving Average
Convergence-Divergence"; *Come Into My Trading Room* (Wiley 2002), ch. 6, "MACD-Histogram"
and "The Strongest Signal". Issue #443 (2026-11-29), owner's parameters `fast=12, slow=26,
signal=9, min_gap=20, max_gap=40, max_depth=0.5`. The books describe the pattern by eye;
the operational pairing by negative/positive runs, the strict inequalities, the one-bar
uptick confirmation, and shipping three columns (no bars-since-signal column) are the
issue writer's own stated choices, not restated book text.

**Status: Gates A-F cleared. All three columns SHIP (Gate E, below, run by the
issue-solver 2026-11-30, ledger row recorded).** `macdhdiv` is wired into
`Category["momentum"]`, so a `df.ta.strategy()` sweep in the parent repo picks it up.

Shipped: `pandas_ta/momentum/macdhdiv.py`, three columns `MACDHDIV_12_26_9` (+1/-1/0),
`MACDHDIV_DEPTH` (ratio, NaN off a signal bar), `MACDHDIV_STRICT` (+1/-1/0, subset of the
main column). Tests: `tests/test_macdhdiv.py` (17). Numbers:
`python docs/measure_macdhdiv_proxy.py`. CPU-variant re-run:
`python docs/measure_macdhdiv_cpu.py`. Environment: Python 3.11.2, pandas 2.3.3, numpy
1.26.4. Measured 2026-11-30.

## The formula, as implemented

`H_t` is this fork's own `macd(fast=12, slow=26, signal=9)` histogram column (selected by
position, `macd_df.iloc[:, 1]`, since `macd()` swaps `fast`/`slow` when `slow < fast` and
its column suffix can then differ from the arguments passed in).

A NEGATIVE run is a maximal stretch of bars with `H < 0` (`H == 0` belongs to no run); a
POSITIVE run is the mirror. A run's DEPTH is its lowest `H` (highest for a positive run);
its PRICE EXTREME is its lowest Low (highest High for a positive run) — over the whole run
for a run that has CLOSED, and up to and including bar `t` for the run open at the
confirmation bar `t` (the issue's own wording).

    Bullish signal at bar t (the confirmation bar):
        H_(t-1) < 0                                    (in a negative run)
        H_(t-1) < H_(t-2)
        H_t > H_(t-1)                                   (the uptick)
        H_(t-1) strictly below every earlier H of its own run (its running minimum so far)
        a previous (closed) negative run exists, with depth B1, price extreme P1, and B1's bar index
        |H_(t-1)| < |B1|                                 (shallower bottom)
        P2 < P1  strictly, P2 = current run's lowest Low up to and including bar t
    Bearish signal: the exact mirror on positive runs, Highs, and P2 > P1.

    MACDHDIV_12_26_9 = +1 / -1 on a signal bar, else 0 (0, not NaN, once H is warmed up).
    MACDHDIV_DEPTH = |H_(t-1)| / |B1| on a signal bar, NaN elsewhere.
    MACDHDIV_STRICT = the same sign where ALSO (bar-of-B2 - bar-of-B1) is in
        [min_gap, max_gap] = [20, 40] AND MACDHDIV_DEPTH <= max_depth = 0.5; else 0.

"Bars between the two bottoms" is read as a plain bar-index difference between the two
extreme bars (the issue writer's own choice, matching the convention this package's own
`rsi_divergence` already uses for its `min_lookback`/`max_lookback` window).

The whole recursion is isolated into a private helper, `_macdhdiv_core(h_v, low_v, high_v,
min_gap, max_gap, max_depth)`, operating on plain numpy arrays, specifically so the test
suite can drive it with hand-built `H` sequences — nobody can derive a real MACD-Histogram
value by hand, the weakest of the four Gate A source kinds (`docs/ImplementingAnIndicator.md`).
`macdhdiv()` itself is a thin wrapper: validate params, call this fork's `macd()`, convert
to numpy, call `_macdhdiv_core`, wrap the three arrays back into named Series.

## Gates

| Gate | Result | Evidence |
|---|---|---|
| A Correctness | pass (book formula, no reference oracle) | 7 hand-built `H`/Low/High fixtures fed directly into `_macdhdiv_core`, each pinning one condition in isolation: exact boundary values (gap=20, depth=0.5 exactly) firing both the main and strict flags; gap-too-small firing main only; depth-too-high firing main only; no-previous-run never firing; equal-low (P2==P1) never firing; a tied run-minimum never firing; the bearish mirror |
| B Causality | pass | `_macdhdiv_core` perturbed at the exact decidable bar (turning a confirmed uptick back into a decline) on a dense hand-built fixture built specifically because Elder's conjunction is too narrow for a plain random walk's events to reliably sit near a perturbation boundary (the same escape `tests/test_altport2_ports.py`'s `smc_sweep` test documents for a different sparse flag): real function 0 bars of look-ahead, mutant (outputs shifted one bar into the future) caught at every one of 23 confirmation bars. Separately, the real module measures 0 bars of look-ahead on a synthetic 600-bar walk |
| C Reachability | pass, synthetic + real | synthetic: 600-bar walk (seed 0), first valid bar 33, 567 of 600 non-NaN. Pooled over 8 x 3,000-bar walks (24,000 bars): MAIN bullish 252, bearish 213; STRICT (subset) bullish 72, bearish 46. `0 < fires < n` holds. **Real BIST (Gate E run, 89 frames, 398,849 pooled bars, 395,912 non-NaN): `MACDHDIV_12_26_9` fires 6,417 times (non-zero); `MACDHDIV_DEPTH` is non-NaN on exactly those 6,417 signal bars, all non-zero; `MACDHDIV_STRICT` fires 1,604 times (subset of the 6,417, as the formula requires).** |
| D Scale-free | pass | x8/x64: `MACDHDIV_12_26_9` and `MACDHDIV_STRICT` exactly equal (NaN-aware), `MACDHDIV_DEPTH` max\|diff\| `0.000e+00`. x10/x3.7: both flag columns measured EXACTLY equal (not merely close) on these fixtures — not a general proof, see the caveat below — `MACDHDIV_DEPTH` max\|diff\| `1.454e-14` / `7.516e-14` (float64 noise floor). `0 < fires < n` holds (252+213 of 24,000 pooled bars) |
| E Attribution | **pass — SHIP on all three columns** (below) | max pooled \|rho\| 0.1608 / 0.5663 / 0.0805, all under the 0.76 SHIP line |
| F Suites | this repo only (parent repo is issue-solver's/launcher's) | see below |

## The scale-free caveat (why x10/x3.7 is "measured equal", not "proven equal")

Every comparison in `macdhdiv` is a sign test or a ratio of two `H` magnitudes / two prices
on the SAME instrument, so the price scale cancels in exact arithmetic: scaling
High/Low/Close by a positive constant `k` scales every EMA (linear) and hence `H` by `k`
too, changing no sign, no run boundary, no "new minimum" flag and no `P2 </> P1` ordering.
Under a POWER-OF-TWO `k` (8, 64) this is bit-identical (an exponent shift introduces no
rounding). Under an ARBITRARY `k` (10, 3.7), floating rounding inside the EMA recursion
means `H(k*close)` is only *close* to `k*H(close)`, not bit-equal — in principle a bar
whose `H` sits within rounding noise of a sign boundary could classify into a different
run under a different `k`. This fork's `macd_area_divergence` documents and tests the
identical risk for its own flag columns, and measures exact equality on its fixture too;
`macdhdiv` measures the same here (0 of 567 non-NaN bars differ at x10 or x3.7, on the
600-bar seed-0 walk) — a measurement on this fixture, not a mathematical guarantee for
every possible input.

## Gate F

Commands run, prior session (Gate E owed, ledger row absent):

```
python -m pytest -q tests/test_macdhdiv.py tests/test_readme_counts.py tests/test_altport2_ports.py \
    tests/test_wiring_accessors.py tests/test_ml_companions.py tests/test_gate_e_ledger.py \
    tests/test_pine_coverage_csv.py tests/test_prose_counts_match_the_csvs.py
```
Result then: 1 failed, 1832 passed, 7 skipped — the one failure being
`tests/test_gate_e_ledger.py::test_every_indicator_that_needs_a_row_has_one`, expected
until the ledger row existed.

Commands run, this (receipt) session, after the Gate E row was recorded:

```
python -m pytest -q tests/test_macdhdiv.py tests/test_readme_counts.py tests/test_altport2_ports.py \
    tests/test_wiring_accessors.py tests/test_ml_companions.py tests/test_gate_e_ledger.py \
    tests/test_pine_coverage_csv.py tests/test_prose_counts_match_the_csvs.py
```
Result: 1852 passed, 7 skipped, 0 failed — the ledger test now passes with the row in place.

```
python docs/measure_macdhdiv_cpu.py
```
Runs `tests/test_macdhdiv.py` with `NPY_DISABLE_CPU_FEATURES="AVX512F AVX512_SKX AVX2 FMA3"`
(the set issue-solver re-runs port test modules under; this machine's dispatchable features
still enabled after that: `SSSE3, SSE41, POPCNT, SSE42, AVX, F16C, AVX512CD, AVX512_CLX,
AVX512_CNL, AVX512_ICL`). Result: 17 passed.

Whole suites: run by issue-solver in clean worktrees (see the PR body).

## Gate E

Run by the issue-solver 2026-11-30 (`gate_e_overlap.py`), 89 frozen ALTPORT-1 BIST frames,
687 comparators (329 `compute_all` + 358 `ml_features` manifest), `r3-perframe-0.90` bands.
Ledger row recorded: `python docs/gate_e_ledger.py record <run dir> --measured 2026-11-30`.

| Column | max \|rho\| | against | n | per-frame max median \|rho\| | verdict |
|---|---|---|---|---|---|
| `MACDHDIV_12_26_9` | 0.1608 | `BB_Ev_Lost_Upper` (manifest) | 395,912 | 0.1553 (vs `WAVETREND`, 89 frames) | SHIP |
| `MACDHDIV_DEPTH` | 0.5663 | `MACD_Cross_Age` (manifest) | 6,417 | 0.5761 (vs `MACD_Cross_Age`, 25 frames) | SHIP |
| `MACDHDIV_STRICT` | 0.0805 | `WAVETREND` (compute_all) | 395,912 | 0.0800 (vs `WAVETREND`, 88 frames) | SHIP |

All three well under the 0.76 SHIP line (no column near DISCLOSE 0.76-0.80, DISCLOSE_GAP
0.80-0.90, or STRUCK >= 0.90 pooled / per-frame-median). 0% of frames hit >= 0.90 per-frame
median on any column. `MACDHDIV_DEPTH`'s highest correlation (0.57, against `MACD_Cross_Age`,
a distance-since-cross column) is expected — both read the same MACD histogram's recent
shape — but stays far short of redundant. All three columns ship as committed; no revert.

## Not measured

- **Other seeds / walk parameters beyond Gate E.** The proxy correlation numbers in
  `measure_macdhdiv_proxy.py` (DEPTH against a handful of this package's own momentum
  columns, all near zero) are a single synthetic seed, informal, superseded by Gate E above
  for any question Gate E answers.

## Review round 1 (pre-push gate) — findings deferred, not fixed

Two of round 1's findings touch `pandas_ta/momentum/macdhdiv.py` itself: the NIT asking the
column name to apply `macd()`'s own fast/slow swap, and the MINOR asking the module docstring
to say "NaN before `h_v`'s first valid bar" instead of "NaN while `h_v` is NaN". Both were left
unfixed on purpose: the three `docs/gate_e_ledger.csv` rows this port recorded on 2026-11-30
pin `pandas_ta/momentum/macdhdiv.py`'s exact byte content (`module_sha1`,
`05012357d644f889c5f1cd3b0279c9459f2eba12`); editing the module — even a docstring-only
change — moves that hash and fails `tests/test_gate_e_ledger.py::test_row_still_describes_its_
module` outside `GATE_E_PENDING_OK` (measured: both edits applied and reverted in this session,
confirming the failure). Fixing either needs a fresh Gate E run and a re-recorded ledger row,
which this session cannot do (Gate E runs only in the launcher's environment). Every other
round 1 finding is fixed above, including the test-only half of the tied-run-minimum MINOR
(`assert sig[5] == 1.0` etc. added to `test_a_tied_run_minimum_is_not_a_new_strict_minimum`,
which does not touch the module and so was not Gate-E-blocked).
