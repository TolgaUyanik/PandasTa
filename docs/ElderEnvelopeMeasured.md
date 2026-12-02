# Elder auto-calibrated EMA envelope — measured (`elder_envelope`)

Issue #456 (ENVK-22). How wide an empirically calibrated EMA envelope is, as a fraction of
price (`ENVK_22_100`). Sources: Alexander Elder, *The New Trading for a Living* (Wiley 2014)
ch. 22 "Moving Averages" / ch. 41 "Autoenvelope"; *Come Into My Trading Room* (Wiley 2002)
ch. 6 "Channels". Neither book gives an algorithm: the excursion definition, the percentile
window and the EMA seeding are the issue's own choices.

**Status: SHIP `ENVK_22_100` alone.** The companion position column, `ENVPOS_22_100` (where
the close sits inside the band), was built, wired and Gate-E-measured in round 1 of this
issue, then removed in this receipt session per the issue's own fallback ("If the position
column is struck at Gate E for overlap with plain distance-from-EMA columns, ship the
half-width alone") — see "Gate E" below.

Shipped: `pandas_ta/overlap/elder_envelope.py`, one column `ENVK_<length>_<window>` (default
`_22_100`; `coverage` — default 0.95 — is a parameter but is **not** part of the column name,
matching the issue's stated output name literally). Tests: `tests/test_elder_envelope.py` (12,
down from 13 — the ENVPOS-specific "0/0 vs genuine inf" guard test no longer applies to a
module with no division). Every number below is printed by `python docs/measure_elder_envelope.py`,
except the Gate E numbers (from the launcher's run, `meta.json`/`overlap_max.csv`) and the
suite counts under Gate F, which are the literal `pytest` summary lines. Environment: pandas
2.3.3, numpy 1.26.4, Python 3.11.2. Measured 2026-12-02.

## Formula shipped

    E_t    = EMA(close, length), alpha = 2/(length+1), seeded at bar length-1
             (zero-based) with the simple mean of the first `length` closes;
             NaN before that (reused from `pandas_ta.overlap.ema`'s own
             `sma=True` default seeding, not reimplemented)
    dev_i  = max(abs(high_i/E_i - 1), abs(low_i/E_i - 1))
    ENVK_t = the 0.95 quantile (linear interpolation) of dev_(t-99..t),
             bar t included; NaN until 100 dev values exist

`dev` and `ENVK` do not read `close_t` at all — only `E_t` (built from closes up to `t`,
carried forward through a missing close via `ema`'s own `ewm` semantics) and `high_t`/`low_t`.
A bad `close_t` bar therefore leaves `ENVK` completely unaffected (measured below) — the
formula `ENVPOS_t = (close_t - E_t) / (E_t * ENVK_t)` that *did* read `close_t` directly is
exactly the column that was removed.

## Gates

| gate | status |
|---|---|
| A Correctness | matched to an independent, hand-written plain-Python reference (`_ref_envk` in the test module — its own EMA recursion, its own linear-interpolation percentile, no shared code with the module or with `pandas`'s `.rolling`/`numpy.percentile`) on a 30-bar frame with one NaN close at bar 13, at `length=3, window=5, coverage=0.5`: NaN mask identical, values within 1e-9. The reference's EMA recursion models pandas' real `ewm(adjust=False)` missing-value handling (hold-then-catch-up with weight `(1-alpha)**(gap+1)`, measured independently against `pandas.Series([1,2,3,nan,5,6]).ewm(span=3, adjust=False).mean()`), and the test asserts bars 18+ (past `bad_bar + window`) are genuinely finite — proving E recovers, not that the reference coincidentally matches only up to where both happen to end. Weakest Gate A kind (paper/book, no reference implementation to diff against) |
| B Causality | future-perturbation over 22 cuts (bars 150..675, step 25) on a 700-bar frame: real module leaks 0 bars at every cut. A mutant that back-dates the output by one bar (`importlib`-read source, `exec`'d in memory) is caught — leaks >= 1 bar — at every cut tried |
| C Reachability | **synthetic**: 580 finite bars (first valid bar 120 zero-based = bar 121 one-based, matching the issue's own statement), 74 distinct values, range [0.042766, 0.075691], 0 exact zeros on this frame. A flat 200-bar price run (dev always 0) settles to `ENVK = 0.0` on all 80 post-warm-up bars. **Real data** (the Gate E run, `n` = pooled bars with both legs non-NaN): 388,169 non-NaN and 388,169 non-zero of 398,849 pooled bars (89 BIST frames) |
| D Scale-free | x8, x64: max abs diff 0.0 (bit-identical). x10, x3.7: max abs diff 4.44e-16, far under the 1e-9 test bound. `0 < fires < n` holds (580 of 700 synthetic; 388,169 of 398,849 real) |
| E Attribution | Round-1 run `is456-elder_envelope-977c4c4a` (both columns still present, 89 BIST frames, 687 comparators = 329 `compute_all` + 358 `ml_features` manifest): `ENVPOS_22_100` pooled max \|rho\| **0.9747** vs `cmo`, per-frame max median \|rho\| **0.9754** vs the same comparator, **100% of 89 frames** >= 0.90 → **STRUCK** (`r3-perframe-0.90`: either leg >= 0.90 strikes); `ENVK_22_100` pooled max \|rho\| **0.6750** vs `natr`, per-frame max median \|rho\| **0.6460** vs the same comparator, 0% of 89 frames >= 0.90 → **SHIP**. Per the issue's own fallback, `ENVPOS_22_100` was removed and `ENVK_22_100` ships alone. This receipt session's launcher re-ran Gate E on the code at HEAD (`ENVPOS` already gone): run `is456-elder_envelope-c284112f`, same frame/comparator set, `ENVK_22_100` unchanged at pooled max \|rho\| **0.6750** vs `natr`, per-frame max median **0.6460** vs `natr`, 0% of 89 frames >= 0.90 → **SHIP**. Ledger row recorded against this run: `python docs/gate_e_ledger.py record <run dir> --measured 2026-12-02` (ENVPOS carries no waiver — it is deleted, not shipped-with-disclosure) |
| F Suites | this repo: `python -m pytest -q tests/test_elder_envelope.py tests/test_readme_counts.py tests/test_altport2_ports.py tests/test_wiring_accessors.py tests/test_ml_companions.py tests/test_gate_e_ledger.py tests/test_pine_coverage_csv.py tests/test_prose_counts_match_the_csvs.py` → `1953 passed, 7 skipped`. Re-run identically under `NPY_DISABLE_CPU_FEATURES='AVX512F AVX512_SKX AVX2 FMA3'` (this CPU's full subset of that list, via `python docs/measure_elder_envelope_cpu.py`): same `1953 passed, 7 skipped`. Whole suites: run by issue-solver in clean worktrees (see the PR body) |

## Design decisions

| decision | why |
|---|---|
| reuse `pandas_ta.overlap.ema(close, length)` for `E_t` rather than reimplementing the seeding | the issue's seeding (simple mean of the first `length` closes, `alpha=2/(length+1)`) is exactly `ema`'s own `sma=True` default; importing it from its own module (`pandas_ta.overlap.ema`, not the package) follows CLAUDE.md's WIRING fix for self-import during package init |
| `dev` via `np.maximum`, not `max()`/`.combine` | `np.maximum` propagates NaN on either operand; a missing `high`/`low`, or an undefined `E` before the warm-up, must blank `dev`, not silently pick the other side |
| `ENVPOS_22_100` removed, `ENVK_22_100` ships alone | Gate E measured `ENVPOS` STRUCK (pooled \|rho\| 0.9747, per-frame 0.9754, 100% of 89 frames >= 0.90, against `cmo` — not even the "plain distance-from-EMA" columns the issue specifically flagged, but the duplication the issue anticipated regardless). `ENVK` is clear of the line (0.6750 pooled, 0% of frames >= 0.90) and ships. The function now returns a `pd.Series` (one column), not a `pd.DataFrame` |
| column name encodes only `length, window`, not `coverage` | matches the issue's stated output name (`ENVK_22_100`) literally. A caller changing `coverage` gets the same column name at a different half-width — a deliberate deviation from this fork's usual "naming is API" convention, forced by the issue's explicit name |
| ledger row recorded against the receipt-session run, not hand-resynced | removing `ENVPOS` changed the file's bytes but not `ENVK`'s own code path (the `dev`/`envk = dev.rolling(...).quantile(...)` lines are untouched); `docs/measure_elder_envelope_ledger_sha.py` had confirmed `ENVK_22_100`'s output fingerprint on the ledger's fixed frame was unchanged (`480;36.38020782031744;2.844224145184014;12579.382399223105`) before the launcher's fresh run `is456-elder_envelope-c284112f` arrived and reconfirmed the same number directly, so the ledger row now carries that run's `pandas_ta_src_sha1` rather than a hand-updated one |

## Done

Shipped through Gates A–F. `ENVPOS_22_100` built, measured, STRUCK, and removed; `ENVK_22_100`
ships. This file is the receipt for both.
