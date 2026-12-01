# Rosenstein largest Lyapunov exponent of log returns -- measured (`lyapr_100`)

PandasTa issue **#449** (LYAPR-100). M. T. Rosenstein, J. J. Collins, C. J. De Luca,
"A practical method for calculating largest Lyapunov exponents from small data sets",
Physica D 65(1-2):117-134 (1993), cited by the nolds library's `lyap_r` (MIT) as its own
source. **This is not a call to `nolds`.** The issue's own words: nolds' defaults are
adaptive (the lag comes from the window's autocorrelation, the Theiler window from its
mean frequency) and its fit is a random RANSAC line, so a straight call would be neither
fixed-parameter nor deterministic. Every parameter here is fixed by the issue instead:
`emb_dim=4` (nolds default 10), `lag=1`, `min_tsep=5`, `trajectory_len=10` (nolds default
20), ordinary least squares. "Nothing here tests predictive value. Existence, not
evidence" -- the issue's own words.

Shipped: `pandas_ta/statistics/lyapr_100.py`, one column `LYAPR_{length}` (default
`LYAPR_100`), a signed, unbounded rate per bar. Tests: `tests/test_lyapr_100.py` (41).
Numbers: `python docs/measure_lyapr_100.py`. Environment: numpy 1.26.4, pandas 2.3.3,
Python 3.11 (this worktree). Measured 2026-12-01 (round 2: round 1 of
`/brutally-honest-review` found that every Gate A oracle comparison stayed inside the
module's own `CHUNK_BARS=256` chunk, so the second chunk-loop iteration had never been
checked against the independent oracle, only against the module itself on a different
input; a `length=100, n=500` case (401 windows, crossing the boundary) was added to both
`tests/test_lyapr_100.py` and this script, and re-measured below -- not patched by hand).

**Gate A source kind: "math" (the weakest of the four oracle kinds in
`docs/ImplementingAnIndicator.md`).** No Pine line, no TA-Lib C function, and no pinned
library call -- the issue explicitly rules out `nolds` as a reference, since its own
defaults diverge from the fixed parameters this column uses. The oracle is an
independent, unvectorized, nested-loop transcription of the issue's own formula
(`tests/test_lyapr_100.py::_oracle`), never imported by the shipped module.

## Gates

| Gate | Result | Evidence |
|---|---|---|
| A Correctness | pass (against the independent scalar oracle; no Pine/TA-Lib/library oracle exists for this formula -- see above) | 4 (length, n) combinations at seeds 1/2/3/7 (23/90, 30/150, 100/220, and 100/400 -- 301 windows, crossing the CHUNK_BARS=256 boundary): every NaN mask matches, max\|diff\| < 1e-9 (floating-point-order noise only; §A1 below shows this holds to 1e-16 on separate frames, including one past the chunk boundary) |
| B Causality | pass | `tests/test_lyapr_100.py`: 0 leaked offsets for the real module on 2 frames x 20 future-splice points; two mutants (`forward-return`: the log-return calculation shifted to read one bar ahead; `write-back-dated`: the final write index shifted earlier by one bar), each shown LIVE (own output differs from the real module) and then caught at a measured, strictly positive count of the same swept offsets |
| C Reachability | synthetic only (no real BIST data in this worktree) | §C1 below: 3 noise frames fire on 1,400 of 1,500 bars each, all strictly positive; a 4th, noise-free periodic frame fires 1,400 of 1,500, split 730 positive / 670 negative -- proving negative values are reachable at all, not just theoretically possible |
| D Scale-free | pass | x8/x64 bit-identical (max\|diff\| = 0.0, NaN masks matching) on both frames; x10/x3.7 within tolerance (max\|diff\| up to 1.2e-15, Spearman 1.000000) |
| E Attribution | pass -- SHIP | max\|rho\| 0.2869 vs `natr_Pctl`, n=389949, per-frame max median 0.2956 (see Gate E below) |
| F Suites | this repo only (parent repo run by the launcher) | see "Gate F" below |

## What `starts` actually is, and why it is 88, not 87

The issue writes "the 88 start vectors i = 0 .. M - K = 87" for the defaults (`M=97`
embedded vectors, `K=10`). Read as an exclusive count, `M - K` is 87; read as the
inclusive range `0..87`, it is 88 values. The issue's own sentence names BOTH the count
("88 start vectors") and the range ("i = 0 .. 87") in the same breath, so the range is
authoritative: `starts = M - K + 1 = 88`. The module implements `starts = m - TRAJ_LEN +
1` accordingly. A first draft used `m - TRAJ_LEN = 87` and was caught by hand-deriving the
inclusive range before any test was written, not by a failing test -- there is no
independent "should be 88" oracle beyond re-reading the sentence, so this is recorded here
rather than claimed as test-caught.

## A1. Gate A -- module vs. independent brute-force oracle

`python docs/measure_lyapr_100.py`, section A1 (a separate, longer brute-force check than
the one `tests/test_lyapr_100.py` runs per test):

```
length=  23 n=  90: compared=67 nan_mismatch=0 max|diff|=2.429e-16
length=  30 n= 160: compared=130 nan_mismatch=0 max|diff|=3.886e-16
length=  50 n= 200: compared=150 nan_mismatch=0 max|diff|=3.053e-16
length= 100 n= 260: compared=160 nan_mismatch=0 max|diff|=2.914e-16
length= 100 n= 500: compared=400 nan_mismatch=0 max|diff|=4.025e-16
```

Agreement is at the float64 rounding floor (1e-16 to 1e-15), not a tolerance band: the
vectorized, chunked, batched module and the scalar, nested-loop oracle are the same
arithmetic in a different order, nothing more. The last row (`n=500`, 401 windows) is the
one that actually exercises the module's chunk-loop SECOND iteration (`CHUNK_BARS=256`)
against the oracle -- every other row here, and every case in
`tests/test_lyapr_100.py::test_matches_the_independent_scalar_oracle`, stayed inside one
chunk until this case was added in round 2 (see the note above §0).

## C1. Gate C -- reachability on synthetic frames

No real BIST data lives in this worktree; this is a synthetic measurement, and the
launcher's Gate E run is the real-data check.

```
gaussian walk, n=1500, seed=5:              non-NaN=1400  positive=1400  negative=0    exactly_zero=0
tick-rounded walk, n=1500, seed=6:          non-NaN=1400  positive=1400  negative=0    exactly_zero=0
high-vol walk, n=1500, seed=7, sigma=0.03:  non-NaN=1400  positive=1400  negative=0    exactly_zero=0
clean sine, n=1500, no noise:               non-NaN=1400  positive=730   negative=670  exactly_zero=0
```

**Every fired bar is positive on all three noise frames.** This is a property of
Rosenstein's method applied to noise, not a sign bug in this port: the method assumes a
genuinely nearby embedded point lies on a nearby deterministic trajectory; on iid or
near-iid noise there is no such trajectory, so the "nearest neighbour" found by the
Euclidean search is just the least-far point in a sparse, structureless cloud, and
successive embedded distances from it tend to grow rather than shrink -- a well-known
false-positive-chaos artefact of nearest-neighbour divergence estimators on pure noise,
not something this port invented. The noise-free periodic frame is what demonstrates the
column CAN go negative at all (730 positive / 670 negative, roughly even): without any
noise obscuring the embedding, nearby points on the same cycle genuinely re-converge after
part of a period, giving the negative half. `tests/test_lyapr_100.py::
test_negative_values_are_reachable_on_a_clean_periodic_series` pins this.

⚠ **Read this column as "existence", exactly as the issue frames it.** A positive value
on a real return series does not, by itself, mean the market is chaotic in Rosenstein's
sense -- it is also what 100 bars of ordinary noise reads as. No calibration against a
known-chaotic or known-stable reference was attempted; none is owed by the issue, which
asks only for the formula to exist, be causal, be scale-free and fire on real data.

## D1. Gate D -- scale invariance

```
x8.0   NaN masks equal=True  max|diff|=0.000e+00
x64.0  NaN masks equal=True  max|diff|=0.000e+00
x10.0  NaN masks equal=True  max|diff|=1.207e-15  spearman=1.000000
x3.7   NaN masks equal=True  max|diff|=6.661e-16  spearman=1.000000
```

Every input is a log price ratio: `ln((k*a)/(k*b)) = ln(a/b)` exactly when `k` is an
exactly representable power of two, so every return, and everything downstream of it
(the embedding, the Euclidean distances, the OLS slope), is bit-identical. A
non-power-of-two rescale perturbs each return in its last bit; the measured effect on the
final slope is at the 1e-15 level here, far inside any reasonable tolerance.

## E0. Proxy correlation vs the two comparators the issue names (NOT Gate E)

The issue: "Also report rho against `TS_KURT_60` and `TS_PERMENT_20_3`." On a 3,000-bar
synthetic gaussian walk (seed 11), n = 2,900 after dropping warm-up:

```
rho(LYAPR_100, TS_KURT_60)       = -0.095195
rho(LYAPR_100, TS_PERMENT_20_3)  =  0.078561
```

Both are far from CLAUDE.md's revert band (pooled \|rho\| >= 0.90) and from its disclosure
band (0.76-0.90) -- this proxy reading leans toward no redundancy with either named
comparator, on a single synthetic frame. **This is explicitly not Gate E**: the full
Gate E sweep (687 comparators, the 89 frozen BIST frames) is the launcher's private-engine
run, recorded in `docs/gate_e_ledger.csv` once it happens.

## T1. Cost

```
n=3000 best-of-3 wall time: 1341.3 ms, 2900 non-NaN bars
```

O(M^2 * EMB_DIM) per bar (~37,636 flops at the default -- the issue's own "about 38k
flops, a 97 x 97 distance matrix"), batched in chunks of `CHUNK_BARS=256` bars so the
`(chunk, m, m, EMB_DIM)` difference array stays a bounded ~73 MB rather than growing with
the whole input. Linear in the number of bars: roughly 0.45 ms/bar on this machine, so a
400,000-bar frame (full BIST history) would take on the order of 3 minutes -- this was not
measured directly, since no such frame exists in this worktree.

## Gate E

Launcher's run, recorded in `docs/gate_e_ledger.csv` (`python docs/gate_e_ledger.py record
<run dir> --measured 2026-12-01`), outputs at
`gatee/is449-lyapr_100-906882ec/overlap_max.csv`:

| Column | max\|rho\| | Against | n | Per-frame max median\|rho\| | Verdict |
|---|---|---|---|---|---|
| `LYAPR_100` | 0.2869 | `natr_Pctl` (manifest) | 389,949 | 0.2956 (89 frames, 0.0% >= 0.90) | **SHIP** |

687 comparators (329 `compute_all` + 358 `ml_features` manifest), 89 frozen BIST frames.
Both pooled and per-frame readings are `SHIP` (CLAUDE.md bands: STRUCK >= 0.90 pooled or
top-5 per-frame median; DISCLOSE_GAP 0.80-0.90; DISCLOSE 0.76-0.80; SHIP < 0.76) -- well
clear of the disclosure band, let alone the revert one. `LYAPR_100` ships as-is.

## Gate F

Commands run in this worktree (never the whole suite -- the launcher runs that in clean
worktrees for both repos):

```
python -m pytest -q tests/test_lyapr_100.py tests/test_readme_counts.py \
    tests/test_altport2_ports.py tests/test_wiring_accessors.py \
    tests/test_ml_companions.py tests/test_gate_e_ledger.py \
    tests/test_pine_coverage_csv.py tests/test_prose_counts_match_the_csvs.py
```

Rerun after recording the Gate E ledger row (receipt session, 2026-12-01).

Result: **1864 passed, 7 skipped** -- `test_every_indicator_that_needs_a_row_has_one`
(the one failure before the ledger row existed) now passes. The 7 skips are the
pre-existing upstream correlation-suite skips (`data/SPY_D.csv` absent; unrelated to this
port). No failure names `lyapr_100` or anything this change touched.

Also run, separately, with numpy's `AVX512F AVX512_SKX AVX2 FMA3` dispatch disabled
(`python docs/measure_lyapr_100_cpu.py`, standing in for a GitHub runner without
AVX-512): **41 passed**, the module's whole test module, with those four features
confirmed off and `SSSE3, SSE41, POPCNT, SSE42, AVX, F16C, AVX512CD, AVX512_CLX,
AVX512_CNL, AVX512_ICL` still enabled (this machine has no plain AVX512F without the
newer subsets, so those four are the ones actually exercised by the port's
`np.log`/`np.sqrt`/sum arithmetic on a GitHub runner).

Whole suites: run by issue-solver in clean worktrees (see the PR body).

## Open items

Gate E ran, SHIP, ledger row recorded 2026-12-01 -- nothing left owed by this issue.
Real-data Gate C counts remain unmeasured: the private BIST cache that would produce them
is not available in this worktree, and the issue does not require them (Gate C's own
requirement, reachability, is already measured on synthetic data above).
