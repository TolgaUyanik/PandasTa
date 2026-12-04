# Signed run length vs. the 50-bar mean, in 45-bar units — measured (`siderun_50`)

William J. O'Neil, *How to Make Money in Stocks: A Winning System in Good Times and Bad* (4th ed.,
McGraw-Hill, 2009), ch. 11, "Breaking Support", item 5: after a long advance, sell consideration
when the stock closes below its 10-week moving average and lives below it for eight or nine
consecutive weeks. O'Neil states the rule on WEEKLY closes; issue #474 picks a 50-bar daily proxy
for the 10-week line, a 45-bar scale (his upper figure of nine weeks, counted in daily bars) and
signs the run — all three the issue-writer's choices, not O'Neil's. Existence, not evidence:
nothing here is tested for predictive value.

**Status: Gates A-D, E, wiring and tests cleared. Gate E verdict: DISCLOSE_GAP (not STRUCK) —
`SIDERUN_50` ships. Gate F: this repo's own test modules only (below); whole suites run by the
launcher.**

Shipped: `pandas_ta/trend/siderun_50.py`, one column `SIDERUN_50`, real-valued, scale-free. Takes
`close` and `offset` (int, default 0) plus the `fillna`/`fill_method` kwargs, same as the rest of
the category; no indicator-specific keyword (both `length=50` and `scale=45` are fixed by the
issue, not exposed). Tests: `tests/test_siderun_50.py` (15). Numbers: `python
docs/measure_siderun_50.py`. CPU-variant check: `python docs/measure_siderun_50_cpu.py`.
Environment: pandas 2.3.3, numpy 1.26.4, Python 3.11.2. Measured 2026-12-04.

## Gate A — the formula, read literally, and its equivalent form

The issue's own recursion:

```
s_t   = sign(close_t - SMA(close, 50)_t)
RUN_t = RUN_{t-1} + s_t   if s_t != 0 and s_t == sign(RUN_{t-1})
      = s_t               otherwise
SIDERUN_50_t = RUN_t / 45
```

By induction, `sign(RUN_{t-1})` always equals `s_{t-1}` exactly: RUN starts at `s` on the first
valid bar (so `sign(RUN) = s` there), and every later step either extends `RUN` by `s_t` while
`s_t` already equals `sign(RUN_{t-1})` (sign unchanged) or resets `RUN_t = s_t` outright (sign
becomes `s_t`); a zero `s_t` always sets `RUN_t = s_t = 0`. So the recursion collapses to a
same-sign streak count:

```
RUN_t = RUN_{t-1} + s_t   if s_t == s_{t-1} and s_t != 0
      = s_t               otherwise
```

The module computes this vectorised, not with the literal per-bar recursion: `boundary = s.ne(
s.shift(1))`, `group_id = boundary.cumsum()`, `streak = s.groupby(group_id).cumcount() + 1`,
`run = s * streak` (the multiply is 0 automatically when `s_t == 0`), `run = run.where(s.notna())`.

`tests/test_siderun_50.py::test_oracle_matches_the_module_on_a_clean_series` and
`test_oracle_matches_the_module_with_sign_flips_and_a_tie` check this against an INDEPENDENT
bar-by-bar Python-loop oracle (`_oracle` in the test module) that encodes the recursion literally,
with `sign(RUN_{t-1})`, not the module's `s_{t-1}`-equality shortcut — sharing no code with the
module's groupby/cumcount path. `test_mid_stream_nan_close_restarts_at_magnitude_one` checks the
same oracle against a frame with an injected NaN close. All three pass exactly
(`pd.testing.assert_series_equal`), not within a tolerance.

⚠ No external library or prototype exists for this formula (it is the issue's own construction
from O'Neil's prose, not a port of code), so Gate A here is necessarily a from-the-formula
derivation cross-checked by an independent re-implementation, not a read of someone else's source.

## NaN handling, precisely

`close.rolling(50).mean()` (default `min_periods=50`) already gives the issue's own words with no
extra code: "NaN until the SMA exists (bar index 49, the 50th bar)" is the initial warm-up; "a NaN
close gives NaN for that bar" extends the same rule to any later 50-bar window that holds a NaN
close, since `rolling(50).mean()` requires a FULL window of non-null closes to produce a value.
Measured directly (`python docs/measure_siderun_50.py`, "Mid-stream NaN close at bar 300"): a
single NaN close blanks EXACTLY 50 consecutive bars (every window containing it, bars 300-349),
and bar 350 — the first bar whose 50-bar window is clean again — restarts the run at magnitude
`1/45 = 0.022222...`, matching "the run restarts at the next valid bar as if RUN_(t-1) were 0"
regardless of which side of the mean it lands on.

## Gates

| Gate | Result | Evidence |
|---|---|---|
| A Correctness | pass — formula derivation, no library oracle available (see above) | `tests/test_siderun_50.py::test_oracle_matches_the_module_on_a_clean_series`, `test_oracle_matches_the_module_with_sign_flips_and_a_tie` (an independent per-bar recursion, including an exact tie `s = 0` and a sign flip), `test_mid_stream_nan_close_restarts_at_magnitude_one` — all three bar-for-bar exact matches against the module |
| B Causality | pass | `tests/test_siderun_50.py::test_real_module_never_reads_the_future` (28-offset deterministic sign-flip sweep, 0 leaks) and `test_mutant_is_caught` (an `exec`'d three-bars-ahead mutant of the real module source, caught at all 28 offsets — see "Mutant construction" below) |
| C Reachability | pass (synthetic) | 1,500-bar GBM walk, no drift (seed 1): 1,451 / 1,500 non-NaN, 512 positive, 939 negative, 0 exact ties, 277 distinct values, range [-4.4000, 1.7556]. 1,500-bar trending walk (positive drift, seed 1): 1,451 / 1,500 non-NaN, 903 positive, 548 negative, 192 distinct values — both signs fire on both frames. 0 exact ties (`close == SMA`) measured on the no-drift walk. Real-data reachability is the launcher's Gate E run |
| D Scale-free | pass | ×8 / ×64 bit-identical with matching NaN masks; ×10 / ×3.7 max \|diff\| exactly `0.0` (both well under the `1e-9` test tolerance) — `sign(close - SMA)` is invariant under any positive rescale in exact arithmetic (see the module source's SCALE-FREE argument), and 0 measured exact ties means no tie-boundary flip to round away |
| E Attribution | **DISCLOSE_GAP** (not STRUCK — ships, gap disclosed) | `SIDERUN_50`: max \|rho\| = 0.8851 vs `Dist_to_Cloud_pct` (manifest), n = 391,996; per-frame max median \|rho\| = 0.8828 vs the same comparator, 89 frames, 11.24% of frames at median \|rho\| ≥ 0.90. Run `is474-siderun_50-329b32bd`, 89 frames, 687 comparators (329 compute_all + 358 manifest), pandas 2.3.3 / numpy 1.26.4. Ledger: `docs/gate_e_ledger.csv`, measured 2026-12-04 |
| F Suites | this repo's own test modules only, this worktree | see below |

### Mutant construction

The real module reads only `s.shift(1)` (strictly backward) inside `boundary = s.ne(s.shift(1))`.
A first mutant attempt — reading `s.shift(-1)` in that one line instead, the same one-line
look-ahead construction `rd_lh_run`'s own docstring uses for its `high.shift(-1)` mutant — is a
genuine non-causal implementation, but it only ever changes ONE bar's boundary flag per
perturbation offset, and `SIDERUN_50` depends only on the SIGN of `close - SMA`: a random tail
splice has a real chance of landing on the SAME sign by coincidence (the SMA is still dominated by
49 unperturbed historical closes), hiding the leak. Measured: caught 18 of 28 offsets.

Two fixes were needed, both now in the shipped test: (1) shifting the FINAL write three bars
forward instead (the same construction `sampen_60`'s own mutant uses, for the analogous reason —
exposing 3 bars per offset instead of 1) raised this only to 19 of 28 with a random tail splice;
(2) replacing the random tail splice with a DETERMINISTIC perturbation that forces `close[j]` to
the opposite side of its own 50-bar mean (`_flip_sign_at` in the test module) — guaranteeing a real
sign flip at the perturbed bar rather than leaving it to chance — catches the three-bars-ahead
mutant at all 28 swept offsets. `test_real_module_never_reads_the_future` (0 of 28 leaks on the
REAL module) uses the same deterministic perturbation and is unaffected by any of this — it has
nothing to leak.

### Gate F

```
python -m pytest -q tests/test_siderun_50.py tests/test_readme_counts.py \
  tests/test_altport2_ports.py tests/test_wiring_accessors.py \
  tests/test_ml_companions.py tests/test_gate_e_ledger.py \
  tests/test_pine_coverage_csv.py tests/test_prose_counts_match_the_csvs.py
```
Result: 2075 passed, 1 failed, 7 skipped. The one failure is
`tests/test_gate_e_ledger.py::test_every_indicator_that_needs_a_row_has_one`: `siderun_50` is new
to `Category["trend"]` with no ledger row yet, and `GATE_E_PENDING_OK` is not set in this local
run (it is set on CI's PRs into `dev`), so the "Gate E owed" condition fails here instead of
skipping — expected per this port's rules, not a defect. The receipt session records the row after
the launcher's Gate E run.

```
python docs/measure_siderun_50_cpu.py
```
Sets `NPY_DISABLE_CPU_FEATURES="AVX512F AVX512_SKX AVX2 FMA3"` (this machine has all four) before
numpy's first import, then runs `tests/test_siderun_50.py`: 15 passed, matching the default-CPU
run.

Whole suites: run by issue-solver in clean worktrees (see the PR body).

## Cost

Per bar: one `rolling(50).mean()` pass, one `sign`, one `groupby().cumcount()` — all O(n) over the
whole series, no per-bar Python loop and no O(n²) step. `python docs/measure_siderun_50.py` runs
two 1,500-bar frames, 4 scale checks and one NaN-gap probe in well under a second on this machine.

## To close

Gates A-F cleared. Gate E verdict DISCLOSE_GAP (pooled max |rho| 0.8851 vs `Dist_to_Cloud_pct`,
under the 0.90 STRUCK line; per-frame max median 0.8828, also under 0.90) — `SIDERUN_50` ships with
the gap disclosed here, per the issue's Done-when and the `r3-perframe-0.90` bands in `CLAUDE.md`.
Ledger row recorded 2026-12-04.
