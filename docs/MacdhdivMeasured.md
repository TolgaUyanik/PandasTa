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

**Status: Gates A-D cleared on synthetic/hand-built fixtures (this session). Gate C's
real-data counts and Gate E are OWED to the issue-solver's post-session run.** `macdhdiv`
is wired into `Category["momentum"]`, so a `df.ta.strategy()` sweep in the parent repo
picks it up once Gate E records its ledger row.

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
| A Correctness | pass (book formula, no reference oracle) | 9 hand-built `H`/Low/High fixtures fed directly into `_macdhdiv_core`, each pinning one condition in isolation: exact boundary values (gap=20, depth=0.5 exactly) firing both the main and strict flags; gap-too-small firing main only; depth-too-high firing main only; no-previous-run never firing; equal-low (P2==P1) never firing; a tied run-minimum never firing; the bearish mirror |
| B Causality | pass | `_macdhdiv_core` perturbed at the exact decidable bar (turning a confirmed uptick back into a decline) on a dense hand-built fixture built specifically because Elder's conjunction is too narrow for a plain random walk's events to reliably sit near a perturbation boundary (the same escape `tests/test_altport2_ports.py`'s `smc_sweep` test documents for a different sparse flag): real function 0 bars of look-ahead, mutant (outputs shifted one bar into the future) caught at every one of 23 confirmation bars. Separately, the real module measures 0 bars of look-ahead on a 600-bar real price walk |
| C Reachability | synthetic only, real data OWED | synthetic: 600-bar walk (seed 0), first valid bar 33, 567 of 600 non-NaN. Pooled over 8 x 3,000-bar walks (24,000 bars): MAIN bullish 252, bearish 213; STRICT (subset) bullish 72, bearish 46. `0 < fires < n` holds. **Real BIST counts owed to the Gate E run.** |
| D Scale-free | pass | x8/x64: `MACDHDIV_12_26_9` and `MACDHDIV_STRICT` exactly equal (NaN-aware), `MACDHDIV_DEPTH` max\|diff\| `0.000e+00`. x10/x3.7: both flag columns measured EXACTLY equal (not merely close) on these fixtures — not a general proof, see the caveat below — `MACDHDIV_DEPTH` max\|diff\| `1.454e-14` / `7.516e-14` (float64 noise floor). `0 < fires < n` holds (252+213 of 24,000 pooled bars) |
| E Attribution | **Gate E: pending, run by issue-solver after this session** | — |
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

Commands run, this session (Gate E owed, ledger row absent):

```
python -m pytest -q tests/test_macdhdiv.py tests/test_readme_counts.py tests/test_altport2_ports.py \
    tests/test_wiring_accessors.py tests/test_ml_companions.py tests/test_gate_e_ledger.py \
    tests/test_pine_coverage_csv.py tests/test_prose_counts_match_the_csvs.py
```
Result: 1 failed, 1832 passed, 7 skipped — the one failure being
`tests/test_gate_e_ledger.py::test_every_indicator_that_needs_a_row_has_one`, expected
until the ledger row exists (Gate E owed, per the rules this session ran under).

```
python docs/measure_macdhdiv_cpu.py
```
Runs `tests/test_macdhdiv.py` with `NPY_DISABLE_CPU_FEATURES="AVX512F AVX512_SKX AVX2 FMA3"`
(the set issue-solver re-runs port test modules under; this machine's dispatchable features
still enabled after that: `SSSE3, SSE41, POPCNT, SSE42, AVX, F16C, AVX512CD, AVX512_CLX,
AVX512_CNL, AVX512_ICL`). Result: 17 passed.

Whole suites: run by issue-solver in clean worktrees (see the PR body).

## Gate E

**Pending, run by issue-solver after this session.** `../Backtesting` is a sibling,
owner/launcher-only path this session never reads from or writes to.

## Not measured

- **Real-data Gate C counts.** Owed to the Gate E run.
- **Other seeds / walk parameters.** The proxy correlation numbers above (DEPTH against a
  handful of this package's own momentum columns, all near zero — a ratio of two `H`
  magnitudes carries little of the same information as a raw momentum level) are a single
  synthetic seed, not Gate E.
- **The main `MACDHDIV_12_26_9` / `MACDHDIV_STRICT` flags' correlation against the
  production comparator set.** Gate E's harness computes it; this session has no access to
  it.
