# Increment entropy of log closes — measured (`incren_100_2_2`)

Liu, Jiang, Xu and Xue's increment entropy ("Increment Entropy as a Measure of Complexity for
Time Series", Entropy 18(1): 22, 2016), as implemented in `entropy_increment` of the NeuroKit2
library (MIT; citation confirmed against Crossref), issue #498: code each word of consecutive
increments by sign and by a size class measured against the WORD'S OWN spread (not the window's,
unlike `dispen_100_2_6`), then take the Shannon entropy of the word frequencies, over a fixed
100-log-close window (99 increments, 98 words, `m = 2`, `q = 2`).

**Status: Gates A-F cleared, wired, SHIP. Gate F this repo's named subset only (whole suites run
by issue-solver in clean worktrees).**

Shipped: `pandas_ta/statistics/incren_100_2_2.py`, one column `INCREN_100_2_2`, dimensionless, in
nats, bounded `[0, ln(25)]`. Takes `close` and `offset` (int, default 0) plus the `fillna` kwarg,
same as the rest of the category; no indicator-specific keyword (every parameter — window
length, `m`, `q` — is fixed by the issue). Tests: `tests/test_incren_100_2_2.py` (15). Numbers:
`python docs/measure_incren_100_2_2.py`. CPU-variant check: `python
docs/measure_incren_100_2_2_cpu.py`. Environment: pandas 2.3.3, numpy 1.26.4, Python 3.11.2
(measured via `python docs/measure_incren_100_2_2.py`). Measured 2026-12-07.

## Departures from NeuroKit2 (the issue's own choices)

| | NeuroKit2 | `incren_100_2_2` |
|---|---|---|
| input | the raw series (price or any signal), arbitrary length | FIXED window of 100 log closes (99 increments) |
| `q` (size-class bound) | default 4 | 2 (fixed, not a keyword) — the issue's own reasoning: `q = 4` allows 81 words for only 98 observed, too sparse; `q = 2` allows 25 |
| divisor | `(m - 1)` | kept, `(m - 1) = 1` — a no-op at `m = 2`, carried for formula fidelity |
| normalisation | raw entropy in nats (library) | same — raw nats, NOT divided by `ln(25)` (contrast `dispen_100_2_6`, which IS normalised to [0, 1]) |
| `s_j = 0` (a word's two values equal) | "every size is 0" (the issue's restatement) | the defined symbol `(0, 0)`, not NaN |

⚠ Neither NeuroKit2 nor web access is available in this worktree, so Gate A is checked against
the issue's restated formula and the cited paper, not against a read of the library's own source
— the weakest of the four Gate A kinds (`docs/ImplementingAnIndicator.md`, step 4).

## Gates

| Gate | Result | Evidence |
|---|---|---|
| A Correctness | pass — a from-the-issue fixture, the **weakest of the four Gate A kinds** (no NeuroKit2 read, no prototype) | two independent re-derivations, neither sharing code with `_incren_rows`: (1) `tests/test_incren_100_2_2.py::test_hand_built_two_value_window_matches_the_closed_form` — a 99-increment alternating LOW/HIGH window whose 98 consecutive-pair words collapse to exactly two symbols in an EXACT 49/49 split (49/98 == 0.5 exactly), closed form `ln(2)`, matched at `abs=1e-9`; (2) `test_oracle_matches_the_module_over_several_bars` — a brute-force Python loop (no `sliding_window_view`, no vectorised helper, no shortcut for the per-word sd), matched bar-by-bar over 20 bars of a 350-bar frame at `abs=1e-9` |
| B Causality | pass | `tests/test_incren_100_2_2.py::test_real_module_never_reads_the_future` (29-offset future-perturbation sweep, 0 leaks) and `test_mutant_is_caught` (an `exec`'d three-bars-ahead mutant of the real module source, caught at all 29 offsets — see "Mutant depth" below) |
| C Reachability | pass (synthetic; real data is the launcher's Gate E run) | 1,500-bar GBM walk (seed 1): 1,401 / 1,500 non-NaN (first 99 bars are the warm-up), 1,159 distinct values, range [2.291412, 2.566563], median 2.448048. A tick-rounded walk (same seed, 0.05 tick): 1,401 / 1,500 non-NaN, 1,148 distinct values, range [2.280115, 2.554983], median 2.434901 |
| D Scale-free | pass | ×8 / ×64 bit-identical with matching NaN masks; ×10 / ×3.7 max \|diff\| exactly 0.0 (both < the 1e-9 test tolerance); `test_column_is_not_constant` pins >1 distinct value; `test_column_is_bounded_in_shannon_range` pins the [0, ln(25)] range on the same 1,500-bar frame |
| E Attribution | pass — SHIP | max \|ρ\| 0.1090 vs `variance` (`compute_all`, n=390038); per-frame max median \|ρ\| 0.1307 vs `mad` (89 frames, 0.0% ≥ 0.90) |
| F Suites | this repo, named subset only | see below |

### Mutant depth

Measured directly (`docs/measure_incren_100_2_2.py`, "Mutant depth probe"): a mutant reading
**one** bar ahead of the real write is caught at 23 of 29 future-perturbation offsets, **two**
bars ahead at 27 of 29, **three** bars ahead at all 29 — deeper than `dispen_100_2_6` (two bars
suffice there), since this column's per-word (not per-window) size class is less sensitive to a
single-bar back-date smearing through the window. The shipped test (`test_mutant_is_caught`)
uses the measured three-bar shift.

### Gate E

Run `is498-incren_100_2_2-03cae84b`, measured 2026-12-07, recorded in `docs/gate_e_ledger.csv`.
89 frozen BIST frames, 390,038 pooled non-NaN bars (one comparator, `ROLLING_HIGH_250`, drops to
376,599), 687 comparators (329 `compute_all` + 358 manifest), 1 degenerate comparator excluded.
Pooled max \|ρ\| **0.10902** against `variance` (`compute_all`); per-frame max median \|ρ\|
**0.13068** against `mad`, 0.0% of frames ≥ 0.90. Verdict **SHIP** (`r3-perframe-0.90`: well under
the 0.76 ship line on both the pooled and per-frame readings). `top25.csv` is dominated by
volatility/range measures (`variance`, `mad`, `stdev`, `LINREG_DEV`, `CHANNEL_WIDTH`, `ATR`, ...),
none above 0.11 — consistent with a word-pattern entropy, not a volatility proxy.

`DISPEN_100_2_6` is not in the 687-comparator ladder (same `ladders` stamp hash as its own Gate E
run, `a1575177...`; it is a pandas_ta sibling, not one of the engine's `compute_all`/manifest
columns), so this run does not directly measure INCREN against it. The issue's condition "keep
one of DISPEN and INCREN if Gate E shows they track each other" could therefore not be
evaluated by Gate E at all. The synthetic reading below (ρ = 0.0018, one 1,500-bar GBM frame) is
a weak supplementary data point, not that evaluation: the removal condition was never met, so
both ship.

The issue's own request — report ρ against `TS_BINENT_20_5`, `C22ENTROPYPAIRS_100` and
`TS_PERMENT_20_3` — is addressed below as a direct report (not Gate E itself, since none of the
three are in the comparator ladder either).

### Gate F

```
python -m pytest -q tests/test_incren_100_2_2.py tests/test_readme_counts.py \
  tests/test_altport2_ports.py tests/test_wiring_accessors.py \
  tests/test_ml_companions.py tests/test_gate_e_ledger.py \
  tests/test_pine_coverage_csv.py tests/test_prose_counts_match_the_csvs.py
```
Result (re-measured 2026-12-07, after the Gate E ledger row was recorded): 2294 passed, 1
failed, 7 skipped (7 more passed than the pre-ledger-row run, 2287: adding the row adds 7 new
parametrized `test_gate_e_ledger.py` cases for `incren_100_2_2`). The one failure is
`tests/test_gate_e_ledger.py::test_every_indicator_that_needs_a_row_has_one`, listing `['ovlp']`
only: `incren_100_2_2` already has its row (see Gate E above), and `ovlp` is a pre-existing
unrelated gap already flagged by prior sessions. Expected, not a finding, per this session's
rules.

```
python docs/measure_incren_100_2_2_cpu.py
```
Sets `NPY_DISABLE_CPU_FEATURES="AVX512F AVX512_SKX AVX2 FMA3"` (this machine has all four) before
numpy's first import, then runs `tests/test_incren_100_2_2.py`: 15 passed, matching the
default-CPU run.

Whole suites: run by issue-solver in clean worktrees (see the PR body).

## Correlation against `TS_BINENT_20_5`, `C22ENTROPYPAIRS_100` and `TS_PERMENT_20_3` (the issue's
own ask), and against `DISPEN_100_2_6` (the sibling)

Not Gate E — a direct report the issue text requests. Spearman ρ of `INCREN_100_2_2` on one
1,500-bar synthetic GBM walk (seed 1), pooled over the 1,401 non-NaN bars:

| comparator | ρ |
|---|---|
| `TS_BINENT_20_5` | −0.0995 |
| `C22ENTROPYPAIRS_100` | −0.0768 |
| `TS_PERMENT_20_3` | −0.0105 |
| `DISPEN_100_2_6` (sibling) | 0.0018 |

All four are essentially uncorrelated with `INCREN_100_2_2` on this one synthetic frame — in
particular, `DISPEN_100_2_6` and `INCREN_100_2_2` do not track each other here, despite both
being pattern entropies of sign/size-coded return pairs: `DISPEN_100_2_6`'s class is relative to
the WHOLE window's spread while `INCREN_100_2_2`'s is relative to each WORD's own two-value
spread. Nothing here is Gate E and nothing here is evidence of predictive value — existence, not
evidence, per the issue. Gate E ran (`is498-incren_100_2_2-03cae84b`) but could not evaluate the
issue's "keep one of DISPEN and INCREN if Gate E shows they track each other" condition directly,
since `DISPEN_100_2_6` sits outside the 687-comparator ladder; the max |ρ| over the 687 real
comparators is 0.10902 (see Gate E above), showing no tracking with anything in the ladder, and
this one-frame synthetic ρ = 0.0018 against `DISPEN_100_2_6` is a weak supplementary reading, not
a settlement of the issue's condition. Both ship because that removal condition was never met.

## Bounds, precisely

`INCREN_100_2_2` is a Shannon entropy over 25 outcomes (5 element codes `-2..2` squared, `m = 2`)
and is NOT divided by its own maximum — contrast `dispen_100_2_6`, whose normalisation makes it
land in [0, 1]. So `INCREN_100_2_2` is bounded in `[0, ln(25)]` ~= `[0, 3.2189]` by construction:
0 when every one of the window's 98 words is identical (including the degenerate case where every
increment in the window is equal, since then every word's own `s_j = 0` and every symbol is the
defined `(0, 0)` — verified exactly, not merely approximately, by
`test_constant_return_window_is_exactly_zero_not_nan`, which uses a power-of-two close ratio so
every increment is the SAME float bit pattern), `ln(25)` when all 25 words are exactly equally
likely. Measured on the 1,500-bar GBM walk above, the column never leaves [2.291412, 2.566563] —
sitting in the upper two-thirds of the full range, since 98 consecutive-pair words of a
continuous, roughly-gaussian-ish increment window tend to spread across many of the 25 symbols
rather than collapse onto a handful. `test_column_is_bounded_in_shannon_range` pins the
`[0, ln(25)]` bound itself, not this frame's narrower observed range.

## Cost

Per bar: one elementwise sign/floor pass over the window's 98 consecutive-pair words (the
per-word sample sd uses the closed form `|a - b| / sqrt(2)`, not a stacked `.std()` call) and a
fixed 25-pattern tally — O(L) per bar, L = 100, vectorised over a sliding window view, no per-bar
or per-word Python loop. Not independently profiled against a target budget here; `python
docs/measure_incren_100_2_2.py` runs 2 × 1,500-bar frames plus 4 scale checks plus a 29-offset
mutant-depth probe (run 5 times: 1 real + 4 mutant depths) plus 4 correlations plus 2 hand-built
fixtures in under 1s on this machine, which is the only timing measured — comparable to
`dispen_100_2_6`'s own O(L) cost, since both avoid the O(L^2) pairwise-distance pass
`sampen_60`/`disten_100_2` need.

## To close

Gates A-F cleared. SHIP: `INCREN_100_2_2` ships as built, no column removed, no waiver needed. The
indicator stays wired into `Category["statistics"]`, the `core.py` accessor and
`docs/IndicatorDictionary.md`. `docs/gate_e_ledger.csv` carries its row (run
`is498-incren_100_2_2-03cae84b`, measured 2026-12-07). This closes issue #498 as a ship.
