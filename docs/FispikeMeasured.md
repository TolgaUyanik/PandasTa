# Force Index Spike — measured (`fispike`)

Issue #452 (FISPIKE-44), from a screen of trading books (2026-11-29). **Source:** Alexander
Elder, *Come Into My Trading Room* (Wiley 2002), ch. 6, "Force Index" and "Force Index — Two-Day
EMA", and *The New Trading for a Living* (Wiley 2014), ch. 30 "Force Index", rule 5 — a book, the
weakest of Gate A's four source kinds (`docs/ImplementingAnIndicator.md` step 4): there is no
line-numbered original to diff against, and the two books disagree with each other on the spike
threshold (8x/4x "for the past two months" in 2002, 5x in 2014), so the issue ships only the
ratio, no flag, no threshold.

**What it measures:** Elder's Force Index (`(close - close[1]) * volume`), 2-bar EMA'd, divided
by the mean of its own same-sign values over the last 44 bars — a spike reads as a multiple of
the indicator's own recent same-direction moves. "Normal height" (mean of same-sign values),
"two months" (44 bars) and the EMA seed (mean of its first two inputs) are the issue-writer's own
choices, stated as such in the issue body; no page of either book is cited for them.

**Status:** Gates A-E measured below. Gate E: DISCLOSE_GAP (pooled max |ρ| 0.8770 against
`Dist_to_FWMA_pct_Pctl`) — below the 0.90 STRUCK line, ships with disclosure. Whole-suite run is
owed to the launcher, per the issue-solver's own rules (it must not run the whole suite).

| module | category | column | range |
|---|---|---|---|
| `pandas_ta/volume/fispike.py` | volume | `FISPIKE_2_44` | signed, continuous; measured −6.686888..5.275087 on a 1,200-bar synthetic frame below; NaN for the first `ema_length + window` bars (45 at the defaults — the 46th bar, 1-indexed, is the first to fire); exactly 0 wherever `F2_t == 0` (e.g. every bar once volume is uniformly 0) |

Tests: `tests/test_fispike.py` (15 tests). Numbers: `python docs/measure_fispike.py`. CPU-feature
variant: `python docs/measure_fispike_cpu.py` (`AVX512F AVX512_SKX AVX2 FMA3` disabled — this
machine's set, matching the GitHub runner the launcher re-checks against). Environment: Python
3.11.2, pandas 2.3.3, numpy 1.26.4. Measured 2026-12-02.

## Decisions

1. **The EMA is a plain recursion, not `pandas.Series.ewm`.** `ewm(adjust=False)` carries the
   last good value through a NaN input instead of propagating NaN — measured directly
   (`s.ewm(alpha=0.5, adjust=False).mean()` on `[1.0, nan, 3.0, 4.0]` returns `[1.0, 1.0,
   2.333333, 3.166667]`, not NaN at index 1). The issue's own rule ("a NaN close or volume inside
   the window gives NaN") needs F2 itself to go NaN and stay NaN once poisoned, so the module
   computes `F2_t = alpha*FI_t + (1-alpha)*F2_{t-1}` with an explicit Python loop: a NaN `FI_t` or
   a NaN `F2_{t-1}` makes `F2_t` NaN, with no reseed. This is also how the window rule falls out
   for free — once a bar's F2 is NaN, every later 44-bar window containing it is NaN too, with no
   separate branch to write.
2. **`ema_length` and `window` are parameters, not hard-coded**, defaulting to the issue's own 2
   and 44 — same convention as every other parametrised port in this fork. The column name
   carries both: `FISPIKE_{ema_length}_{window}`, `FISPIKE_2_44` at defaults.
3. **The same-sign window aggregates are maintained incrementally**, not via
   `pandas.rolling`: a `collections.deque` of the last `window` F2 values with running
   `sum_pos`/`cnt_pos`/`sum_neg`/`cnt_neg`/`nan_cnt`, updated by one add and (once full) one
   evict per bar. `pandas.Series.rolling(...).sum()` skips NaN silently by default, which would
   have hidden the "NaN inside window -> NaN" rule exactly the way `ewm` hides it for the EMA
   itself; the explicit `nan_cnt` counter avoids that without a second masking pass.
4. **Zero F2 reads exactly 0**, per the issue's own `zero = 0` line — checked by float equality,
   not a tolerance, because the issue states it that way and the only case it is exercised on
   (uniformly zero volume) hits exact 0.0 rather than a near-zero float.

## Gate A — correctness

The issue's own formula, read bar-by-bar in the module's docstring:

```
FI_t      = (close_t - close_{t-1}) * volume_t
F2        = EMA(FI, ema_length), alpha = 2/(ema_length+1), seeded with mean(FI's first
            ema_length values)
FISPIKE_t = F2_t / mean(F2_s > 0 over the last `window` bars)   if F2_t > 0
          = F2_t / mean(|F2_s| for F2_s < 0 over the same window) if F2_t < 0
          = 0                                                    if F2_t == 0
```

A hand-derived fixture, worked out on paper by fraction arithmetic before the module ran
(`tests/test_fispike.py::test_hand_computed_fixture`): 7 bars, constant volume 1000,
`ema_length=2, window=3`. `FI = [nan, 2000, -1000, 2000, 1000, -2000, 3000]`; the EMA seed
`F2_2 = mean(2000, -1000) = 500`, then `F2_3 = 1500`, `F2_4 = 3500/3`, `F2_5 = -8500/9`,
`F2_6 = 45500/27` by the recursion. `FISPIKE_4 = (3500/3)/(9500/9) = 21/19`; `FISPIKE_5`'s window
has exactly one negative value (itself), so the ratio is exactly `-1`; `FISPIKE_6 =
(45500/27)/(38500/27) = 13/11`. Measured against the module (`python docs/measure_fispike.py`):

```
bar 4: module=1.1052631578947367 hand=1.105263157894737  diff=2.220e-16
bar 5: module=-1.0               hand=-1.0                diff=0.000e+00
bar 6: module=1.1818181818181817 hand=1.1818181818181819  diff=2.220e-16
```

Cross-checked against an independent per-bar Python loop built straight from the formula above
(plain `for` loops, not `numpy`/`pandas` vectorised ops, and not read from the module) on a
592-bar synthetic close/volume pair at the real defaults (`ema_length=2, window=44`): NaN masks
identical, 547 co-finite bars, **max |diff| 1.776e-14** — floating-point noise between two
differently-ordered implementations of the same recursion, not a disagreement.

## Gate B — causality

- **The real module never reads the future, swept, not spot-checked.** A 1,200-bar synthetic
  close+volume pair (seed 4/5) spliced against an independent seed (99/98) at `cut`: bars `< cut`
  come only from the base pair in both runs, so if the module reads no later bar than `T` its
  output on `[0, cut)` cannot move. Measured over **45 swept cuts** (60, 85, ..., 1160; `python
  docs/measure_fispike.py`): **real module leaked at 0 of 45**.
- **The mutant** — one line of the real module's source (`x = fi[t]` inside the EMA recursion)
  replaced with `x = fi[t + 1] if t + 1 < n else np.nan`, loaded via `importlib` + `exec`, never a
  hand-written copy — **is live** (differs from the real module on the unperturbed frame) **and
  leaked at all 45 of the same 45 swept cuts**, since a one-bar-ahead EMA input moves essentially
  every downstream bar through the recursion (`tests/test_fispike.py::test_mutant_is_caught`).

## Gate C — reachability

Synthetic only; real-data counts are owed to the launcher's Gate E run.

- **1,200-bar frame (seed 4 close / seed 5 volume), defaults:** 1,155 of 1,200 bars fire (the
  45-bar warm-up — `ema_length(2) + window(44) - 1` leading NaNs, matching the issue's own "NaN
  until 44 F2 values exist (46 bars)": the 46th bar, 0-indexed bar 45, is the first to fire);
  values range **−6.686888 to 5.275087** across **1,155 distinct values** (every finite bar is
  distinct on this frame); **579 positive, 576 negative, 0 exactly zero** (a GBM-style random
  walk essentially never produces an exact-0 Force Index).
- **Exact-zero is exercised by construction**, not observed on the random frame above: a
  100-bar frame with uniformly 0 volume makes every `FI_t` (and hence every `F2_t`) exactly 0.0,
  so every bar from the 45-bar warm-up on reads exactly 0.0
  (`tests/test_fispike.py::test_zero_volume_reads_exactly_zero`).

## Gate D — scale-free

- **Bit-identical under a power-of-two rescale (x8/x64) of EITHER input, tolerance under any
  other (x10/x3.7) of either input.** The whole pipeline — `FI = diff(close) * volume`, the EMA
  recursion (`+`, `-`, `*` by the fixed scalar `alpha`), the running window sums, and the final
  division — is built entirely from IEEE-754 `+`/`-`/`*`/`/`. Scaling `close` or `volume` by an
  exact power-of-two `k` scales `FI`, and therefore `F2` and the window sums, by that same exact
  `k` with no rounding at any step (power-of-two multiplication is an exact exponent shift), and
  the final ratio of two operands both scaled by the identical `k` is bit-identical to the
  unscaled ratio — division cancels an identical exact scale factor exactly in IEEE-754. A
  non-power-of-two `k` introduces ordinary floating-point rounding at each step, so that stays a
  tiny-tolerance claim.
- **Measured on the 1,200-bar seed-4/5 frame** (`python docs/measure_fispike.py`):

  | scaled input | k | result |
  |---|---|---|
  | close | 8 | bit-identical |
  | close | 64 | bit-identical |
  | volume | 8 | bit-identical |
  | volume | 64 | bit-identical |
  | close | 10 | NaN masks equal, max\|diff\| 4.929e-14 |
  | close | 3.7 | NaN masks equal, max\|diff\| 2.931e-14 |
  | volume | 10 | NaN masks equal, max\|diff\| 1.821e-14 |
  | volume | 3.7 | NaN masks equal, max\|diff\| 1.510e-14 |

  `tests/test_fispike.py` pins the same four factors on each input with a 1e-9 tolerance bound
  (comfortably above the ~1e-14 measured here, since CI's CPU-feature set rounds differently in
  the last bits — see CPU-variant run below) plus the `0 < fires < n` reachability counts above,
  so a constant column cannot pass.

## Gate E — attribution

Measured 2026-12-02 by the launcher (`gate_e_overlap.py run --module pandas_ta.volume.fispike
--name fispike`), 89 frozen BIST frames, 687 comparators (329 `compute_all` + 358 `ml_features`
manifest), pooled n 392,441 (394,844 non-NaN/non-zero bars before the comparator-side mask).
Outputs: `is452-fispike-fb04fa2c`.

| column | max \|ρ\| | against | n | per-frame max median \|ρ\| | verdict |
|---|---|---|---|---|---|
| `FISPIKE_2_44` | 0.8770 | `Dist_to_FWMA_pct_Pctl` (manifest) | 392,441 | 0.8777 | DISCLOSE_GAP |

Band (`r3-perframe-0.90`, CLAUDE.md Gate E row): 0.80 ≤ ρ < 0.90 is DISCLOSE_GAP — below the
0.90 STRUCK line, so `FISPIKE_2_44` ships, disclosed: it overlaps substantially (pooled and
per-frame) with `Dist_to_FWMA_pct_Pctl`, a distance-to-moving-average-style column already in the
manifest, which makes sense — both are, in different units, "how far has this moved from its own
recent typical scale", one in price-distance terms, one in Force-Index terms. Not redundant
enough to STRUCK (pooled ρ 0.8770 and per-frame median 0.8777 both sit under 0.90), but close
enough that a miner should not expect it to add independent signal beyond that comparator.
Ledger row recorded: `python docs/gate_e_ledger.py record <run dir> --measured 2026-12-02`
(`docs/gate_e_ledger.csv`).

## Gate F — suites

This repo only; both repos' whole suites are run by the launcher in clean worktrees (see the PR
body), not here.

Commands run this session:

```
python -m pytest -q tests/test_fispike.py tests/test_readme_counts.py tests/test_altport2_ports.py tests/test_wiring_accessors.py tests/test_ml_companions.py tests/test_gate_e_ledger.py tests/test_pine_coverage_csv.py tests/test_prose_counts_match_the_csvs.py
```

Result: 1,924 passed, 7 skipped, 1 failed — the single failure is
`test_gate_e_ledger.py::test_every_indicator_that_needs_a_row_has_one`, with message `no Gate E
ledger row for ['fispike']`, exactly the expected-until-the-launcher's-run failure named above.

CPU-feature variant (`python docs/measure_fispike_cpu.py`, `NPY_DISABLE_CPU_FEATURES=AVX512F
AVX512_SKX AVX2 FMA3` — this machine's own dispatchable set, matching what the launcher disables
to stand in for a GitHub runner without AVX-512): `tests/test_fispike.py` — 15 passed, 0 failed.

Whole suites: run by issue-solver in clean worktrees (see the PR body).

## To close

Gates A-E measured, ledger row recorded. Only the launcher's whole-suite runs (both repos, clean
worktrees) remain.
