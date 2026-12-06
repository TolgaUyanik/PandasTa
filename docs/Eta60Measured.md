# Von Neumann's ratio on 60 log closes — measured (`eta_60`)

How jumpy the last 60 log closes are step to step compared with how widely they spread around
their own mean (near 0 = smooth drift, larger = choppy). From a screen of astronomy light-curve
feature libraries (2026-11-30), applied here to prices. PandasTa issue #495.

**Status: Gates A–F measured. Gate E's re-run on the current (post-round-4, anchored) module,
`is495-eta_60-fb43a2e2`, SHIPs at max|rho| 0.5991 vs `ADX` (see 'Gate E' below) and is recorded in
`docs/gate_e_ledger.csv`. Gate F: this repo's named test modules only (below); both repos' whole
suites run by the launcher.**

Shipped: `pandas_ta/statistics/eta_60.py`, one column `ETA_{length}` (default
`ETA_60`), dimensionless, always >= 0 (enforced with `clip(lower=0.0)` on both rolling results,
added round 1; division order fixed round 2 to avoid a `0.0/0.0` on every flat window; round 4
anchored the log-close to the series' first good close for bit-identical scale-freedom at x8/x64
-- see 'Gate E' and 'Gate D'). Tests: `tests/test_eta_60.py` (11). Numbers:
`python docs/measure_eta_60.py` and `python docs/measure_eta_60_cpu.py`. Environment: Python
3.11, pandas 2.3.3, numpy 1.26.4. Measured 2026-12-06.

## Formula

    x       = ln(close), the window's `length` values (length = 60 by default)
    numerator   = (1/(length-1)) * sum over the length-1 one-bar diffs of (x[i] - x[i-1])^2
    denominator = sample variance (ddof=1) of the length x values
    ETA         = numerator / denominator

Source: von Neumann, J. (1941), "Distribution of the Ratio of the Mean Square Successive
Difference to the Variance", Annals of Mathematical Statistics 12(4): 367-395 (metadata confirmed
in Crossref). Read as `Eta` by feets (MIT, github.com/quatrope/feets, `ext_eta.py`), whose
docstring gives the formula and cites Kim et al. (2014), "The EPOCH Project: I. Periodic Variable
Stars in the EROS-2 LMC Database", Astronomy & Astrophysics 566: A43 (Crossref); FATS (Nun et al.
2015, arXiv:1506.00010) lists the same feature and credits von Neumann. **Neither feets nor FATS is
installed in this worktree and web access is unavailable**, so this module is built from the
formula restated in the issue body directly (von Neumann's own ratio, as the issue states it), and
is not a read of either library's source — their existence and licence are cited per the issue
("Library code... existence, not evidence"), nothing more.

Departures from feets' `Eta`, all the issue-writer's choice: a FIXED 60-close window; the input is
the LOG CLOSE (the level), not a return — on returns the ratio is `2*(1-rho1)` and duplicates
`TS_AC1_60`; a window whose variance is exactly zero gives NaN (no tolerance band); feets' optional
output transforms (its `Eta_e` family) are not applied.

## Gate A — correctness

Source kind "math": no Pine line, no TA-Lib C function, no library call this worktree can read.

| check | result |
|---|---|
| hand fixture, `close = [100, 101, 99, 103, 98]`, `length=5` — `x = ln(close)`, numerator = mean of the 4 squared one-bar diffs, denominator = `var(x, ddof=1)` | numerator 0.001136031851757027, denominator 0.00036618886690817804, hand-computed eta **3.1023112781904625**; module output (round 4, anchored) **3.1023112781904656** (relative difference 1.0e-15, inside float64 rounding of two different but algebraically equal summation orders) |

`python docs/measure_eta_60.py` section C reproduces both numbers; `tests/test_eta_60.py::test_gate_a_hand_fixture`
pins the same fixture with `rtol=1e-9`, computed independently of the module's own `pandas.Series.rolling`
spelling (a plain `numpy.diff`/`numpy.var` calculation in the test itself).

## Gate B — causality

Future-perturbation sweep (`_reach`, splice `close.iloc[cut:] *= 1.37` at `cut` = 100, 125, ... and
look for any moved bar before `cut`): **0 of 3 frames leak** (a 600-bar walk, a tick-rounded walk,
an AR(1) path at phi=0.5 — `python docs/measure_eta_60.py` section D).

Mutant: the module's source is read with `inspect.getsource`, its final `eta.name = f"ETA_{length}"`
write is preceded by `eta = eta.shift(-1)`, and the edited source is `exec`'d in memory (never a
hand copy) — a real one-bar-ahead implementation. Measured, it disagrees with the real module on
**542 of 600 bars** on the same 600-bar walk (not pinned in the test itself: a "moved bars" count,
which this fork's CPU-variant rule says not to pin exactly — `tests/test_eta_60.py` asserts only
`>= 1`).

## Gate C — reachability (synthetic, plus real-data counts from the round-3 Gate E run)

No real-data frame is available in this worktree (the BIST cache lives in the private repo), so
this section is the floor test plus four synthetic 1,500-bar frames, `python docs/measure_eta_60.py`
section F. Real data: round 3's Gate E run (`is495-eta_60-85f9d1c1`, pre-round-4 module, numbers
below unaffected by the round-4 anchor change since it is an identity on real arithmetic) read
`non_nan` 393,598 of 398,849 pooled bars across the 89 frozen BIST frames — short by exactly
89 * 59, the warm-up and nothing else, so every post-warm-up bar on every frame fired
(`overlap_max.csv`, carried in the removed ledger row; see 'Gate E' for why that row is gone).

| frame | fires | min | median | max |
|---|---|---|---|---|
| GBM walk (sigma=2%/bar) | 1,441 / 1,500 | 0.012710 | 0.131619 | 0.727302 |
| tick-rounded walk | 1,441 / 1,500 | 0.012703 | 0.131559 | 0.727242 |
| AR(1), phi=+0.8 (persistent) | 1,441 / 1,500 | 0.004187 | 0.018879 | 0.114953 |
| AR(1), phi=-0.8 (anti-persistent) | 1,441 / 1,500 | 0.083208 | 0.931491 | 2.412882 |

All four fire on every bar once the 60-close window is full (1,500 - 59 = 1,441) and all take more
than one value (the floor test, `tests/test_eta_60.py::test_produces_values_and_is_not_constant`).
The phi=+0.8 (smooth, persistent) frame reads near 0 and the phi=-0.8 (choppy, anti-persistent)
frame reads well above 2, matching the issue's own reading of the scale ("near 0 = smooth drift,
larger = choppy" and "about 2 for uncorrelated levels").

NaN rules, each exact and pinned by `tests/test_eta_60.py`:
* first fired bar is `length - 1` = 59 (`test_first_fired_bar_is_length_minus_one`).
* a perfectly flat 120-bar window: 0 of 120 bars fire (`test_flat_window_is_nan`) — the issue's
  own "variance is zero" rule, with no epsilon floor.
* one bad close (NaN, +inf, 0, or a negative value) at bar 70 of a 120-bar frame empties every
  window from bar 70 through the end of the frame (`test_nan_infinite_zero_negative_close_in_window_is_nan`).
* on a clean 600-bar walk, planting one negative close at bar 300 drops fired bars from 541 to 481
  — a loss of exactly **60** (`length`), the number of windows that bad close sits in
  (`test_one_bad_close_empties_exactly_length_windows`, measured in
  `python docs/measure_eta_60.py` section F).

## Gate D — scale-free, bit-identical at x8/x64, measured tolerance at x10/x3.7

**Round 4 fix.** Round 3 computed `x = ln(close)` directly, which cancels a price rescale only in
REAL arithmetic (`ln(k*c) = ln(k) + ln(c)`), not bit-for-bit in float64, because `ln`'s own
rounding error depends on its argument. `pandas_ta/statistics/hjorthmob_60.py` (shipped #459,
same category, the same dispersion-of-diff-over-dispersion-of-level construction) already solves
this with a single whole-series anchor before the log; round 4 ports that device here:
`x = ln(close / anchor)`, `anchor` = the series' own first finite, positive close. `var(x + k) ==
var(x)` for any constant `k` in real arithmetic, so this changes no window's numerator or
denominator, but `(k*close) / (k*anchor)` now cancels the rescale exactly BEFORE the log is taken,
so a power-of-two rescale is bit-identical. Measured on a 1,500-bar walk and a tick-rounded frame
(`python docs/measure_eta_60.py` section E):

| frame | factor | NaN masks match | bit-identical | max\|diff\| |
|---|---|---|---|---|
| walk | x8 | yes | **yes** | 0.0 |
| walk | x64 | yes | **yes** | 0.0 |
| walk | x10 | yes | — (tolerance only) | 1.1648459974367142e-12 |
| walk | x3.7 | yes | — (tolerance only) | 8.963940700823514e-13 |
| tick-rounded | x8 | yes | **yes** | 0.0 |
| tick-rounded | x64 | yes | **yes** | 0.0 |
| tick-rounded | x10 | yes | — (tolerance only) | 6.23945339839338e-14 |
| tick-rounded | x3.7 | yes | — (tolerance only) | 1.2101430968414206e-14 |

x10/x3.7 are not exact powers of two over the anchor division and still carry ~1e-12 floating-point
noise, far inside `rtol=1e-9` — `tests/test_eta_60.py::test_scale_free` asserts bit-equal
(`pd.testing.assert_series_equal`) at x8/x64 and `rtol=1e-9` at x10/x3.7 on a separate 600-bar
walk, with NaN masks matching exactly at all four factors. `0 < fires < n` and more than one
distinct value are the same reachability numbers as Gate C above.

## Rho against the issue's four named comparators (NOT Gate E)

The issue asks to "also report rho against `TTR_SNR_20`, `LEAN_HURST_100_20`, `TFAUTOCORR1E_60`
and `TS_AC1_60`." All four are in-repo PandasTa columns (not engine features), so this is measured
directly here rather than deferred to the private Gate E harness. One 3,000-bar synthetic GBM walk
(seed 0, sigma=2%/bar), `python docs/measure_eta_60.py` section H (`TTR_SNR_20`'s high/low were
built as `close * 1.002` / `close * 0.998`, since no real OHLC is available in this worktree):

| comparator | Spearman rho | n |
|---|---|---|
| `TTR_SNR_20` | -0.2526 | 2,941 |
| `LEAN_HURST_100_20` | -0.2759 | 2,901 |
| `TFAUTOCORR1E_60` | -0.7519 | 2,941 |
| `TS_AC1_60` | -0.3427 | 2,940 |

Max\|rho\| observed here is 0.7519 against `TFAUTOCORR1E_60` — both read the same underlying
quantity, how quickly a trailing window of log-price values decorrelates/diverges from a straight
line, so a sizeable overlap is expected; it is still under CLAUDE.md's 0.76 ship line on this one
synthetic walk, but close enough that it is flagged rather than waved past. This is a sanity check
on the issue's own request, measured on ONE synthetic frame, not Gate E and not a ship/revert
signal: Gate E's real decision is the launcher's run against the full 687-comparator production
set on the 89 frozen BIST frames, which may read differently on real price data.

### rho against `HJORTHMOB_60` (not asked for by the issue — flagged, not a comparator above)

`HJORTHMOB_60` (shipped 2026-12-03, after this issue was opened 2026-11-30 and before this port's
first commit) computes `sqrt(var_0(diff v) / var_0(v))` over a 61 log-close window;
`ETA_60` computes `mean(diff x squared) / var_1(x)` over 60. Up to a square root, the `ddof`
convention and a window-length-off-by-one, and `mean(dv**2) = var_pop(dv) + mean(dv)**2` where
`mean(dv)` is small at BIST-like volatility, these are close to the same quantity. Measured on the
same 3,000-bar walk as the table above, `python docs/measure_eta_60.py` section H:

| comparator | Spearman rho | n |
|---|---|---|
| `HJORTHMOB_60` | **0.9977** | 2,940 |

This is far above every other comparator here and above CLAUDE.md's 0.90 strike band. Gate E's own
687-comparator set is frozen against `stamp_data 1be6495e…`, predates `hjorthmob_60`, and never
sees this pair — so Gate E's SHIP verdict says nothing about this overlap. **Flagged for the owner
as a likely keep-one decision between `ETA_60` and `HJORTHMOB_60`**, not resolved here: the issue
could not have named a column that did not exist yet, and this measurement is outside Gate
A-F's own CRITICAL/MAJOR bands, but it belongs in front of the owner before any release PR into
`main`.

## Cost

400,000-bar synthetic walk, default `length=60`: 30.5 ms, peak 20.8 MB (tracemalloc), 399,941 of
400,000 bars fire (`python docs/measure_eta_60.py` section I). Two `pandas.Series.rolling` passes
(the level variance and the mean squared one-bar difference), each internally O(1) per bar; no
per-window Python loop and no allocation that scales with `length`.

## CPU variant (CI runner without AVX-512)

`python docs/measure_eta_60_cpu.py` sets `NPY_DISABLE_CPU_FEATURES=AVX512F AVX512_SKX AVX2 FMA3`
before numpy is imported, confirms the four features are off (`dispatchable features still
enabled: ['SSSE3', 'SSE41', 'POPCNT', 'SSE42', 'AVX', 'F16C', 'AVX512CD', 'AVX512_CLX',
'AVX512_CNL', 'AVX512_ICL']`), and runs `tests/test_eta_60.py` in that process (round 4, re-run
after the anchor change): **11 passed**. `test_scale_free` now asserts bit-equal at x8/x64 (not
just `rtol=1e-9`, unlike round 3) and this CPU variant still passes bit-equal, because the anchor
device cancels the rescale before any SIMD-width-dependent `log` call runs; x10/x3.7 stay at
`rtol=1e-9`, which already accounts for a different CPU's last-bit log/variance rounding.

## Gates

| Gate | Result | Evidence |
|---|---|---|
| A Correctness | pass (math source kind) | hand fixture, eta = 3.1023112781904625 (hand) vs 3.1023112781904656 (module, round 4) |
| B Causality | pass | 0/3 frames leak; write-index mutant caught (542/600 bars on a 600-bar walk) |
| C Reachability | pass (synthetic + real-data counts from the round-3 Gate E run) | 1,441/1,500 fires on four synthetic frames; 393,598/398,849 real bars (89 frames, warm-up only short); NaN rules exact |
| D Scale-free | pass, bit-identical at x8/x64 (round-4 anchor fix), measured tolerance at x10/x3.7 | 0 bars differ at x8/x64; max\|diff\| ~1.2e-12 at x10/x3.7, well inside `rtol=1e-9` |
| E Attribution | pass (SHIP) | run `is495-eta_60-fb43a2e2`, max\|rho\| 0.5991 vs `ADX`, n 393,598; per-frame max median 0.6076 vs `ADX`, 89 frames, 0.0% >= 0.90 |
| F Suites | this repo's named modules only (below) | — |

## Gate E

The launcher ran Gate E (run `is495-eta_60-64859308`, module `pandas_ta.statistics.eta_60`,
103 seconds, not timed out) and reported it failed, with no further numeric detail (verdict,
rho, comparator) surfaced to this fix-round session -- this worktree has no access to
`../Backtesting` to read the run's own output, per the rules given to this session.

Before changing any code, this session re-audited the module for a reproducible defect:
* a sweep of `pandas.Series.rolling(60).var(ddof=1)` over nine price levels (1 to 1e8) and five
  sigmas (1e-7 to 1e-3), plus large-n (5,000-bar) and extreme-price-level walks, found no negative
  variance on this machine's pandas 2.3.3 -- the online rolling accumulator stayed well-behaved in
  every case tried;
* dtype sweep (`float64`, `float32`, pandas-nullable `Float64` with a `pd.NA`, nullable `Int64`,
  and a `DatetimeIndex`) found no exception;
* the module's own edge-value tests (NaN/inf/0/negative close, flat windows, dtype/offset/fillna
  paths) all pass, as they did before this round.

No reproducible crash or STRUCK-level correlation could be confirmed from this worktree. The one
concrete, platform-dependent risk this audit surfaced -- `rolling.var`/`rolling.mean` accumulate
ONLINE, so a near-flat window could in principle round to a tiny NEGATIVE value on a numpy/CPU
dispatch path this machine does not take, turning a positive numerator divided by a negative
near-zero denominator into a spurious large NEGATIVE `ETA` (violating the column's own ">= 0"
claim) -- is now closed defensively: both rolling results are `clip(lower=0.0)`'d before the
division, so such a residue collapses to the same NaN as an exact zero-variance window instead of
surfacing as a bad value (`pandas_ta/statistics/eta_60.py`, `tests/test_eta_60.py::test_rolling_results_are_clipped_non_negative`
pins the source-level guard). This is a defensive floor on a mathematical invariant this fork
already polices the same way in `ts_ac1_60`, not a fix for an observed bad value -- stated as such,
not as a confirmed root cause, because this session could not confirm one.

File deletion is not available to this fix-round session (`git rm` without `--cached` is denied),
so a measured revert -- removing the module, its wiring and its tests, per CLAUDE.md's "a gate
says it should not ship" rule -- could not be executed even if the (unseen) Gate E verdict called
for it. The module, wiring and tests are left in place, hardened as above, Gates A-D unchanged
(re-measured below), and the owed ledger row is unchanged (still owed -- no verdict is available to
record). Pending, run by issue-solver after this session, with the detail this round could not see.

### Round 2

The launcher ran Gate E again after round 1's commit and reported failure again, with the same
lack of detail (no run id, verdict, rho or comparator surfaced to this session). Re-reading the
division line rather than re-running the same synthetic sweeps found a concrete, previously-missed
defect: `eta = (numerator / denominator).where(denominator != 0.0)` computes the division BEFORE
masking it. On a perfectly flat window every one of the window's one-bar diffs is exactly 0.0, so
`numerator` (their mean) is also exactly 0.0 -- the same bar where `denominator` is exactly 0.0 by
the issue's own rule. That is a literal `0.0 / 0.0` at the numpy level, which raises
`RuntimeWarning: invalid value encountered in true_divide` the instant it runs, regardless of the
`.where()` mask applied a moment later -- standard, well-documented numpy `true_divide` ufunc
behaviour (warns on `invalid value encountered` for 0/0 and `divide by zero encountered` for x/0
by default), not something this worktree needed to provoke to confirm. pytest's default config
here does not escalate warnings to failures, which is exactly why this module's own 10-test suite
passed clean every round despite the old line hitting `0.0/0.0` on every flat-window test case.

This matters for Gate E specifically because the private Gate E harness may run under a
numpy/warnings configuration that turns `RuntimeWarning` into an exception (this worktree's
default pytest config does not, by design of this audit's own control test above) -- in which
case any frame with a flat 60-bar window would crash the module's call, which a harness could
legitimately report as "failed" with no numeric verdict to surface, matching what both rounds'
findings looked like. **Measured in round 3 (below): the 89 frozen BIST frames contain zero such
windows** -- `non_nan` is short of `pooled_bars` by exactly 89 * 59, the warm-up and nothing else
-- so this fix, while correct and free, was not in fact exercised by the data rounds 1-2 failed
on; it is kept as a defensive invariant, not as the confirmed root cause.

Fixed by masking the zero-denominator entries to NaN BEFORE dividing
(`denominator.where(denominator != 0.0)`), so the division is `NaN / x` or `x / NaN` for every
previously-0.0/0.0 case -- numpy propagates NaN silently with no warning -- for the identical NaN
result (confirmed: `tests/test_eta_60.py::test_flat_window_is_nan` still passes, and the new
`test_flat_window_divides_with_no_runtime_warning` wraps the flat-window call in
`warnings.simplefilter("error", RuntimeWarning)` and passes). This is a measured root-cause
candidate, not a confirmed one -- this worktree still cannot see the actual Gate E run's verdict or
exception, so whether this was in fact the cause of both rounds' failures remains unconfirmed until
a session with visibility into the launcher's run output says so.

### Round 3 — measured verdict (receipt session)

The launcher's third Gate E run (`is495-eta_60-85f9d1c1`, module `pandas_ta.statistics.eta_60`)
completed and surfaced numbers to this session (`meta.json` + `overlap_max.csv` under the
launcher's run folder, `gatee/is495-eta_60-85f9d1c1`):

| metric | value |
|---|---|
| max\|rho\| (pooled) | 0.599095740619665, against `ADX` (`compute_all`) |
| n (pooled) | 393,598 |
| per-frame max median \|rho\| | 0.6075969509133817, against `ADX`, across 89 frames |
| % of frames at \|rho\| >= 0.90 | 0.0% |
| max\|rho\| vs `compute_all` only | 0.599095740619665 (`ADX`, n 393,598) |
| max\|rho\| vs the `ml_features` manifest only | 0.4900769577143902 (`ADX_Pctl`, n 391,195) |
| n_comparators | 687 (329 `compute_all` + 358 manifest) |
| n_degenerate | 1 |
| verdict | **SHIP** (`verdict_pooled_only` also SHIP) |

Both the pooled max and the per-frame max median sit under CLAUDE.md's bands (STRUCK at pooled
>= 0.90 or a top-5 per-frame median >= 0.90; DISCLOSE_GAP 0.80–0.90; DISCLOSE 0.76–0.80; SHIP
< 0.76) — ETA_60 ships as-is, no column removal, no waiver. `ADX` leads both the pooled and
per-frame comparisons, which is plausible on BIST data: both read trend persistence/choppiness
over a trailing window, but 0.60 is well short of redundancy.

This closes the "unseen verdict" gap left by rounds 1–2: the flat-window `0.0/0.0` divide-order fix
made in round 2 did not need to be a confirmed root cause of those earlier reported failures for
this port to ship — this round's run is clean on the current code (post round-2 fix) with a SHIP
verdict on its own terms, independent of whatever caused rounds 1–2 to fail without detail.

### Round 4 — pre-push review fix, ledger row removed, Gate E owed again

A pre-push review of round 3's receipt (HEAD `0ebd66416a11`) found Gate D did not actually hold
bit-identity at x8/x64 as this repo's rule requires, and that the receipt argued for the gap
rather than closing it, when `hjorthmob_60` (shipped between round 1 and this review) had already
solved the identical problem with a one-line whole-series anchor. Round 4 ports that anchor into
`eta_60.py` (see Gate D above): `x = ln(close / anchor)` instead of `x = ln(close)`. This is the
same quantity in real arithmetic (`var(x + k) == var(x)`), so Gates A-C's measured numbers are
unaffected to measurement precision (the Gate A hand-fixture output moved from
3.1023112781904563 to 3.1023112781904656, both equal to the hand value 3.1023112781904625 to
~1e-15 relative error), but it changes the module's bytes, hence `module_sha1`.

The round-3 ledger row (`eta_60,...,is495-eta_60-85f9d1c1,2026-12-06`) was measured against the
PRE-round-4 module and no longer describes the code it is supposed to certify —
`tests/test_gate_e_ledger.py::test_row_still_describes_its_module` would fail it the moment this
tree is checked (a stale row is not a lesser problem than a missing one). The row has been
**removed** from `docs/gate_e_ledger.csv` rather than left to fail that check; this restores the
expected, documented failure mode, `test_every_indicator_that_needs_a_row_has_one` (Gate E owed),
which is what a brand-new indicator shows before its first Gate E run. Gate E must be re-run by
the launcher on the current code and a new row recorded by a later receipt session.

### Round 5 — measured verdict (receipt session, post-round-4 anchored module)

The launcher's Gate E run on the current code (`is495-eta_60-fb43a2e2`, `module`
`pandas_ta.statistics.eta_60`, `pandas_ta_src_sha1 585407b61c6…`, canary AKBNK.IS/BIENY.IS/AGHOL.IS/SASA.IS
bit-equal, 89 frames, 398,849 pooled bars, 687 comparators) completed and surfaced numbers via
`overlap_max.csv` + `meta.json`:

| metric | value |
|---|---|
| max\|rho\| (pooled) | 0.5990957406523979, against `ADX` (`compute_all`) |
| n (pooled) | 393,598 |
| per-frame max median \|rho\| | 0.6075969509133817, against `ADX`, across 89 frames |
| % of frames at \|rho\| >= 0.90 | 0.0% |
| max\|rho\| vs `compute_all` only | 0.5990957406523979 (`ADX`, n 393,598) |
| max\|rho\| vs the `ml_features` manifest only | 0.49007695775869753 (`ADX_Pctl`, n 391,195) |
| n_comparators | 687 (329 `compute_all` + 358 manifest) |
| n_degenerate | 1 |
| verdict | **SHIP** (`verdict_pooled_only` also SHIP) |

Both the pooled max and the per-frame max median sit under CLAUDE.md's bands (STRUCK at pooled
>= 0.90 or a top-5 per-frame median >= 0.90; DISCLOSE_GAP 0.80–0.90; DISCLOSE 0.76–0.80; SHIP
< 0.76) — `ETA_60` ships as-is on the anchored (round-4) module, no column removal, no waiver.
These numbers are numerically identical to round 3's (0.5990957406523979 vs round 3's
0.599095740619665, matching to measurement precision — the anchor change is an identity in real
arithmetic, as Gate D's own analysis predicted), confirming round 4's edit changed the module's
bytes without changing what Gate E measures. Recorded in `docs/gate_e_ledger.csv`:
`python docs/gate_e_ledger.py record <run dir> --measured 2026-12-06`.

## Gate F

Command run (per the launcher's instruction, never the whole suite):

    python -m pytest -q tests/test_eta_60.py tests/test_readme_counts.py \
        tests/test_altport2_ports.py tests/test_wiring_accessors.py \
        tests/test_ml_companions.py tests/test_gate_e_ledger.py \
        tests/test_pine_coverage_csv.py tests/test_prose_counts_match_the_csvs.py

Result (round 4, after the anchor fix and removing the stale ledger row): 1 failed, 2249 passed,
7 skipped. The one failure is
`tests/test_gate_e_ledger.py::test_every_indicator_that_needs_a_row_has_one`, naming
**`['eta_60', 'ovlp']`** — `eta_60` owed because round 4 removed its stale row (see 'Gate E'
round 4 above), `ovlp` an unrelated, pre-existing owed row this port did not touch. Both are
expected, not a finding.

`python docs/measure_eta_60_cpu.py` (the CPU-feature variant of the same module, round 4): 11
passed, 0 failed.

`docs/gen_indicator_dictionary.py` was re-run to add `eta_60`'s row (live-probed, not hand-typed):
it reports a 59-bar warm-up and `SF` (scale-free), matching Gate D above.

Whole suites: run by issue-solver in clean worktrees (see the PR body).

## To close

Gates A-F are all measured; `ETA_60` SHIPs as-is (no column removal, no waiver). Remaining:

1. The owner decides the `ETA_60` / `HJORTHMOB_60` overlap (rho 0.9977, see 'Rho against
   HJORTHMOB_60' above) before any release PR into `main` — Gate E's comparator set cannot see it.
2. Both repos' whole suites in clean worktrees (the launcher).
3. Regenerate `docs/indicators/eta_60.md` with `docs/gen_indicator_pages.py` (owner-only, reads the
   parent repo).
