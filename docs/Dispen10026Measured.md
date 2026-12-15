# Dispersion entropy of log returns — measured (`dispen_100_2_6`)

Rostaghi and Azami's dispersion entropy ("Dispersion Entropy: A Measure for Time-Series
Analysis", IEEE Signal Processing Letters 23(5): 610-614, 2016), as implemented in
`entropy_dispersion` (method "NCDF") of the NeuroKit2 library (MIT) and `EN_DispEn` of the
hctsa library (GPL-3.0; only its header was read, no code is copied), issue #493: amplitude
classes from a normal-CDF map of a fixed 100-log-return window, patterns of consecutive
length-2 classes (hctsa's embedding, not NeuroKit2's m = 3), Shannon entropy of the 36 pattern
frequencies, normalised by `ln(36)`.

**Status: Gates A-F cleared, wired, SHIP.**

Shipped: `pandas_ta/statistics/dispen_100_2_6.py`, one column `DISPEN_100_2_6`, dimensionless,
in [0, 1]. Takes `close` and `offset` (int, default 0) plus the `fillna` kwarg, same as the
rest of the category; no indicator-specific keyword (every parameter — window length, `m`,
`c` — is fixed by the issue). Tests: `tests/test_dispen_100_2_6.py` (15). Numbers: `python
docs/measure_dispen_100_2_6.py`. CPU-variant check: `python docs/measure_dispen_100_2_6_cpu.py`.
Environment: pandas 2.3.3, numpy 1.26.4, Python 3.11.2 (measured via `python
docs/measure_dispen_100_2_6.py`). Measured 2026-12-06.

## Departures from the libraries (the issue's own choices)

| | NeuroKit2 / hctsa | `dispen_100_2_6` |
|---|---|---|
| input | the raw series (price or any signal) | LOG RETURNS over a FIXED 100-return window |
| `m` (embedding) | NeuroKit2 default 3; hctsa default 2 | 2 (hctsa's, fixed — not a keyword). The issue's own reasoning: m = 3 gives `6^3 = 216` states for only 98 vectors, nearly every vector unique, so the value saturates near its ceiling |
| `c` (classes) | library default | 6 (fixed, not a keyword) |
| class rule | NeuroKit2: floor form `min(c, floor(c*Phi)+1)`; the paper: rounding form | floor form (NeuroKit2's) — equals the paper's rounding form except on an exact class edge |
| normalisation | raw entropy in nats (both libraries) | divided by `ln(c^m) = ln(36)`, bounding the column to [0, 1] |
| `s = 0` (flat window) | undefined / library-specific | NaN |

⚠ Neither NeuroKit2 nor hctsa is installed in this worktree and web access is unavailable, so
Gate A is checked against the issue's restated formula and the cited paper, not against a read
of either library's own source — the weakest of the four Gate A kinds
(`docs/ImplementingAnIndicator.md`, step 4).

## Gates

| Gate | Result | Evidence |
|---|---|---|
| A Correctness | pass — a from-the-paper fixture, the **weakest of the four Gate A kinds** (no NeuroKit2/hctsa read, no prototype) | two independent re-derivations, neither sharing code with `_dispen_rows`: (1) `tests/test_dispen_100_2_6.py::test_hand_built_two_value_window_matches_the_closed_form` — a 100-return alternating LOW/HIGH window whose 99 consecutive-pair vectors collapse to exactly two class-pattern shapes (classes 1 and 6, by the symmetry of a 50/50 binary window's own standardisation) in a 50/49 split, matched against the closed-form entropy at `abs=1e-9`; (2) `test_oracle_matches_the_module_over_several_bars` — a brute-force Python loop (`math.erf`, no `sliding_window_view`, no `np.frompyfunc`), matched bar-by-bar over 20 bars of a 350-bar frame at `abs=1e-9` |
| B Causality | pass | `tests/test_dispen_100_2_6.py::test_real_module_never_reads_the_future` (29-offset future-perturbation sweep, 0 leaks) and `test_mutant_is_caught` (an `exec`'d two-bars-ahead mutant of the real module source, caught at all 29 offsets — see "Mutant depth" below) |
| C Reachability | pass (synthetic; real data is the launcher's Gate E run) | 1,500-bar GBM walk (seed 1): 1,400 / 1,500 non-NaN (first 100 bars are the warm-up; none of the remaining 1,400 windows hit the `s = 0` NaN rule on this continuous-return synthetic frame), 1,078 distinct values, range [0.910364, 0.985729], median 0.949433. A tick-rounded walk (same seed, 0.05 tick): 1,400 / 1,500 non-NaN, 1,083 distinct values, range [0.907111, 0.985679], median 0.949594 — rounding does not introduce exact-tie `s = 0` windows at this tick size either |
| D Scale-free | pass | ×8 / ×64 bit-identical with matching NaN masks; ×10 / ×3.7 max \|diff\| exactly 0.0 (both < the 1e-9 test tolerance); `test_column_is_not_constant` pins >1 distinct value; `test_column_is_bounded_in_unit_interval` pins the [0, 1] range on the same 1,500-bar frame |
| E Attribution | pass — SHIP | launcher's run, see "Gate E" below |
| F Suites | this repo only, this worktree | see below |

### Gate E

Launcher's run (`is493-dispen_100_2_6-2ad78963`, 89 frames, 687 comparators, pooled n = 389,949,
`pandas_ta_src_sha1` `974b6947e6e3f4178d1e4eea0e23f3efe643ab03`):

| column | max \|ρ\| | against | n | per-frame max median \|ρ\| | per-frame max median against | verdict |
|---|---|---|---|---|---|---|
| `DISPEN_100_2_6` | 0.3336 | `mcgd` | 389,949 | 0.2764 | `mcgd` | SHIP |

Both the pooled max and the per-frame max median are well under the 0.76 SHIP ceiling (next
band up, DISCLOSE, starts at 0.76) — ships as-is, no waiver needed. Recorded in
`docs/gate_e_ledger.csv` (measured 2026-12-06).

### Mutant depth

Measured directly (`docs/measure_dispen_100_2_6.py`, "Mutant depth probe"): a mutant reading
**one** bar ahead of the real write is caught at 27 of 29 future-perturbation offsets, **two**
bars ahead at all 29 — so the shipped test's mutant shifts by two bars.
`test_real_module_never_reads_the_future` (0 of 29 leaks on the REAL module) is unaffected by
this choice — it has nothing to leak regardless of mutant depth.

### Gate F

```
python -m pytest -q tests/test_dispen_100_2_6.py tests/test_readme_counts.py \
  tests/test_altport2_ports.py tests/test_wiring_accessors.py \
  tests/test_ml_companions.py tests/test_gate_e_ledger.py \
  tests/test_pine_coverage_csv.py tests/test_prose_counts_match_the_csvs.py
```
Result (post-Gate-E, re-run 2026-12-06): 2228 passed, 1 failed, 7 skipped. The one failure is
`tests/test_gate_e_ledger.py::test_every_indicator_that_needs_a_row_has_one`: `ovlp` has no
ledger row, unrelated to this port (`dispen_100_2_6`'s own row is now recorded — see "Gate E"
above). Same pre-existing failure the prior session (`47529a7`) already flagged.

```
python docs/measure_dispen_100_2_6_cpu.py
```
Sets `NPY_DISABLE_CPU_FEATURES="AVX512F AVX512_SKX AVX2 FMA3"` (this machine has all four)
before numpy's first import, then runs `tests/test_dispen_100_2_6.py`: 15 passed, matching the
default-CPU run.

Whole suites: run by issue-solver in clean worktrees (see the PR body).

## Correlation against `TS_BINENT_20_5`, `C22ENTROPYPAIRS_100` and `TS_PERMENT_20_3` (the issue's own ask)

Not Gate E — a direct report the issue text requests. Spearman ρ of `DISPEN_100_2_6` on one
1,500-bar synthetic GBM walk (seed 1), pooled over the 1,400 non-NaN bars:

| comparator | ρ |
|---|---|
| `TS_BINENT_20_5` | −0.0088 |
| `C22ENTROPYPAIRS_100` | 0.4612 |
| `TS_PERMENT_20_3` | −0.0432 |

`C22ENTROPYPAIRS_100` is the closest of the three on this one synthetic frame (both are pattern
entropies of mapped return classes/symbols, just over different windows and symbolisations),
but 0.4612 is well short of redundant. Nothing here is Gate E and nothing here is evidence of
predictive value — existence, not evidence, per the issue.

## Bounds, precisely

`DISPEN_100_2_6` is a Shannon entropy over 36 outcomes divided by its own maximum, `ln(36)`, so
it is bounded in [0, 1] by construction: 0 when every one of the 99 pattern vectors in a window
is identical, 1 when the 36 patterns are exactly equally likely. Measured on the 1,500-bar GBM
walk above, the column never leaves [0.910364, 0.985729] — nowhere near either end on this one
synthetic frame, since 100 continuous-valued, roughly-gaussian-ish log returns standardised by
their own window mean/sd rarely collapse onto a handful of the 36 patterns or spread perfectly
evenly across all of them. `test_column_is_bounded_in_unit_interval` pins the [0, 1] bound
itself, not this frame's narrower observed range.

## Cost

Per bar: one mean/std pass over the 100-return window, one elementwise normal-CDF call
(`math.erf` via `np.frompyfunc`, since `scipy` is a dev-only dependency here), and a fixed
36-pattern tally over the window's 99 consecutive-pair vectors — O(L) per bar, L = 100,
vectorised over a sliding window view with no per-bar Python loop. Not independently profiled
against a target budget here; `python docs/measure_dispen_100_2_6.py` runs 2 × 1,500-bar frames
plus 4 scale checks plus a 29-offset mutant-depth probe (run 4 times: 1 real + 3 mutant depths)
plus 3 correlations plus 2 hand-built fixtures in about 1.45s on this machine, which is the
only timing measured.

## To close

Gates A-F cleared. The indicator is wired into `Category["statistics"]`, the `core.py`
accessor and `docs/IndicatorDictionary.md`. Gate E ledger row recorded (SHIP, max \|ρ\| 0.3336
vs `mcgd`). Closed by shipping, per the issue's "Done when".
