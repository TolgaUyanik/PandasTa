# Elder auto-calibrated EMA envelope — measured (`elder_envelope`)

Issue #456 (ENVK-22). Where the close sits inside an empirically calibrated EMA envelope
(`ENVPOS_22_100`, about -1 to 1 inside the band), and how wide that envelope is as a fraction
of price (`ENVK_22_100`). Sources: Alexander Elder, *The New Trading for a Living* (Wiley 2014)
ch. 22 "Moving Averages" / ch. 41 "Autoenvelope"; *Come Into My Trading Room* (Wiley 2002)
ch. 6 "Channels". Neither book gives an algorithm: the excursion definition, the percentile
window, the EMA seeding and the position formula are the issue's own choices.

Shipped: `pandas_ta/overlap/elder_envelope.py`, two columns `ENVPOS_<length>_<window>` and
`ENVK_<length>_<window>` (default `_22_100`; `coverage` — default 0.95 — is a parameter but is
**not** part of the column name, matching the issue's stated output names literally). Tests:
`tests/test_elder_envelope.py` (13). Every number below is printed by
`python docs/measure_elder_envelope.py`, except the suite counts under Gate F, which are the
literal `pytest` summary lines. Environment: pandas 2.3.3, numpy 1.26.4, Python 3.11.2.
Measured 2026-12-02.

## Formula shipped

    E_t      = EMA(close, length), alpha = 2/(length+1), seeded at bar length-1
               (zero-based) with the simple mean of the first `length` closes;
               NaN before that (reused from `pandas_ta.overlap.ema`'s own
               `sma=True` default seeding, not reimplemented)
    dev_i    = max(abs(high_i/E_i - 1), abs(low_i/E_i - 1))
    ENVK_t   = the 0.95 quantile (linear interpolation) of dev_(t-99..t),
               bar t included; NaN until 100 dev values exist
    ENVPOS_t = (close_t - E_t) / (E_t * ENVK_t); NaN when ENVK_t = 0
               (ENVK itself keeps 0 in that case)

`dev` and `ENVK` do not read `close_t` at all — only `E_t` (built from closes
up to `t`) and `high_t`/`low_t`. This is why a bad `close_t` bar (measured
below) blanks `ENVPOS_t` but leaves `ENVK_t` unaffected.

## Gates

| gate | status |
|---|---|
| A Correctness | matched to an independent, hand-written plain-Python reference (`_ref_envelope` in the test module — its own EMA recursion, its own linear-interpolation percentile, no shared code with the module or with `pandas`'s `.rolling`/`numpy.percentile`) on a 30-bar frame with one NaN close at bar 13, at `length=3, window=5, coverage=0.5`: NaN masks identical, values within 1e-9. The reference's EMA recursion models pandas' real `ewm(adjust=False)` missing-value handling (hold-then-catch-up with weight `(1-alpha)**(gap+1)`, measured independently against `pandas.Series([1,2,3,nan,5,6]).ewm(span=3, adjust=False).mean()`), and the test asserts bars 18+ (past `bad_bar + window`) are genuinely finite — proving E recovers, not that the reference coincidentally matches only up to where both happen to end. Weakest Gate A kind (paper/book, no reference implementation to diff against) |
| B Causality | future-perturbation over 22 cuts (bars 150..675, step 25) on a 700-bar frame: real module leaks 0 bars at every cut. A mutant that back-dates both output columns by one bar (`importlib`-read source, `exec`'d in memory) is caught — leaks >= 1 bar — at every cut tried |
| C Reachability | **synthetic only** (700-bar GBM, seed 0): 580 finite bars per column (first valid bar 120 zero-based = bar 121 one-based, matching the issue's own statement). `ENVPOS`: 249 positive / 331 negative / 0 exact zero, 580 distinct values, range [-1.606878, 1.772558], 556 of 580 (95.9%) within [-1, 1] — consistent with, not a test of, the 95th-percentile calibration. `ENVK`: 580 finite, 74 distinct, range [0.042766, 0.075691], 0 exact zeros on this frame. A flat 200-bar price run (dev always 0) settles to `ENVK = 0.0` on all 80 post-warm-up bars, with `ENVPOS` NaN on those same 80 (0/0, which numpy resolves to NaN unaided). A second fixture (`high = low = E` exactly, `close` an independent random walk) drives the same `ENVK = 0.0` branch with `close != E` on every settled bar — confirmed a genuine `+/-inf` pre-guard — and `ENVPOS` is still NaN, proving the module's explicit `envpos[envk == 0] = nan` guard, not an inert 0/0 (real-data counts owed) |
| D Scale-free | x8, x64: max abs diff 0.0 on both columns (bit-identical). x10, x3.7: max abs diff 1.59e-14 (`ENVPOS`) / 4.44e-16 (`ENVK`), both far under the 1e-9 test bound. `0 < fires < n` holds for both columns (580 of 700) |
| E Attribution | **pending, run by issue-solver after this session.** The issue flags the specific risk: "If the position column is struck at Gate E for overlap with plain distance-from-EMA columns, ship the half-width alone." No proxy correlation was run in this repo (the private engine's comparator set — 329 manifest + 358 compute_all — is not reproducible here); Gate E decides which of the two columns, if either, ships |
| F Suites | this repo: `python -m pytest -q tests/test_elder_envelope.py tests/test_readme_counts.py tests/test_altport2_ports.py tests/test_wiring_accessors.py tests/test_ml_companions.py tests/test_gate_e_ledger.py tests/test_pine_coverage_csv.py tests/test_prose_counts_match_the_csvs.py` → `1 failed, 1946 passed, 7 skipped` — the one failure is `test_gate_e_ledger.py::test_every_indicator_that_needs_a_row_has_one`, expected until the ledger row is recorded (not a finding). Re-run identically under `NPY_DISABLE_CPU_FEATURES='AVX512F AVX512_SKX AVX2 FMA3'` (this CPU's full subset of that list, via `python docs/measure_elder_envelope_cpu.py`): same `1 failed, 1946 passed, 7 skipped`. Whole suites: run by issue-solver in clean worktrees (see the PR body) |

## Design decisions

| decision | why |
|---|---|
| reuse `pandas_ta.overlap.ema(close, length)` for `E_t` rather than reimplementing the seeding | the issue's seeding (simple mean of the first `length` closes, `alpha=2/(length+1)`) is exactly `ema`'s own `sma=True` default; importing it from its own module (`pandas_ta.overlap.ema`, not the package) follows CLAUDE.md's WIRING fix for self-import during package init |
| `dev` via `np.maximum`, not `max()`/`.combine` | `np.maximum` propagates NaN on either operand; a missing `high`/`low`, or an undefined `E` before the warm-up, must blank `dev`, not silently pick the other side |
| `ENVPOS` and `ENVK` both ship | the issue's fallback ("ship the half-width alone") is conditioned on Gate E striking `ENVPOS`, which has not run yet. Reverting a column now, before it is measured, is not what the issue asks for |
| column names encode only `length, window`, not `coverage` | matches the issue's stated output names (`ENVPOS_22_100`, `ENVK_22_100`) literally. A caller changing `coverage` gets the same column names at a different half-width — a deliberate deviation from this fork's usual "naming is API" convention, forced by the issue's explicit names |

## To close

1. Launcher runs Gate E (`gate_e_overlap.py`) against `pandas_ta.overlap.elder_envelope`.
2. A receipt session records the ledger row (`python docs/gate_e_ledger.py record ...`) and fills
   in the measured max |rho| per column here.
3. Apply CLAUDE.md's `r3-perframe-0.90` bands. If `ENVPOS` is STRUCK and `ENVK` is not, delete
   `ENVPOS_22_100` (module, export, test assertions referencing it) and keep `ENVK_22_100` — the
   issue's own fallback. If both are STRUCK, revert the whole port and keep this file as the
   receipt (a measured revert closes the issue as well as a ship).
4. Fill real-data Gate C counts from the same Gate E run.
