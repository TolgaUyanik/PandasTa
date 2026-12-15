# tsv — measured

> **Status: Gates A-F measured and closed (issue [#460](https://github.com/TolgaUyanik/PandasTa/issues/460)).**
> Gate E STRUCK `TSVM_18`, which is removed; `TSVB_18` is DISCLOSE_GAP and ships. Gate F: this
> repo's named subset is green; the whole suites (both repos) are run by the launcher in clean
> worktrees.

`TSVB_18 = TSV_t / SUM(|diff_i| * volume_i, 18)` (bounded in [-1, 1]), where `TSV_t =
SUM(diff_i * volume_i, 18)` and `diff_i = close_i - close_(i-1)`. A plain rolling sum, no
smoothing. Module `pandas_ta/volume/tsv.py`, tests `tests/test_tsv.py`, branch
`issue-460-tsv-18`.

The issue also specified a second ratio, `TSVM_18 = TSV_t / (SUM(volume_i, 18) * close_t)` (the
volume-weighted mean one-bar change as a fraction of close). It was built, measured, and Gate E
STRUCK it (pooled |rho| 0.9358 against `PVT_Slope_norm`); it is removed from the module and its
tests, per the gate table in `CLAUDE.md`. Everything below that discusses `TSVM_18` is the
historical record of Gates A-D as measured before the removal.

## Source

Worden Brothers (TC2000), Time Segmented Volume, as the issue states. The math was read in
ta4j's `TimeSegmentedVolumeIndicator` (MIT licence); ta4j's source names no author, so the Worden
Brothers attribution is the one commonly given and is not confirmed from ta4j itself. ta4j's
javadoc prose says close minus open, but its code computes the close-to-close change — this port
follows the code, per the issue. ta4j fixes no default window; `n = 18`, and both scale-free
output forms (`TSVB`, `TSVM`) are the issue's choice, not ta4j's.

## Is it already shipped? (checked before porting)

**Not in pandas_ta.** A grep of `pandas_ta/volume/` for `close.diff()`, a diff-times-volume
product, or `signed_series` found no other module forming `(close_i - close_(i-1)) * volume_i`
as a rolling **sum**. The nearest shipped column is `efi` (Elder's Force Index,
`pandas_ta/volume/efi.py:19`), which forms the identical product `pv_diff = close.diff(drift) *
volume`, as the issue itself notes ("The fork's `efi` is an EMA of the same product; this is a
window sum instead, normalised"). `efi` feeds that product into an EMA with no normalising
denominator, so it is a price-and-volume-scaled level, not a ratio, and is not a function of
either `TSVB_18` or `TSVM_18`. No other shipped column divides this product by `SUM(|diff| *
volume)` or by `SUM(volume) * close`. Gate E (pending) will give the real-data comparator
numbers against the full 687-column pool.

## Gates

Environment (this session): Python 3.12, pandas (installed in this worktree), numpy with
AVX512F/AVX512_SKX/AVX2/FMA3 available. The synthetic fixture in `tests/test_tsv.py` and
`docs/measure_tsv.py`: 600 bars, `close` a geometric random walk (`seed=0`, `normal(0, 0.02)`
log-returns), `volume` rounded `lognormal(10.0, 0.6)` (`seed=1`), independent of `close`.

| Gate | Result |
|---|---|
| A | Checked against the issue's own formula (not a prototype): a hand-computed 4-bar sequence at `length=3` (`tests/test_tsv.py::test_hand_computed`), and an independent Python-loop reference using plain (non-nan-skipping) sums over the issue's exact window definition (`i = t-17..t`), matched to `rtol=1e-12` over the 600-bar fixture (`test_matches_an_independent_loop`). This is the formula/paper tier of `docs/ImplementingAnIndicator.md` step 4 (the weakest of the four): ta4j has no Python port to pin against, and the issue forbids validating against a running prototype. The 18-bar warm-up (NaN until 19 closes exist), a flat window (TSVB masked to NaN rather than 0/0), and `offset`/`fillna` (`test_offset_and_fillna`) are each covered directly. Before the Gate E removal, the same tier also covered TSVM's `close_t <= 0` / `SUM(volume) == 0` NaN cases and the pointwise-on-`close_t` gate; those tests were deleted with the column (see *Post Gate-E revert* below). |
| B | Causality by future-perturbation: rewriting both `close` and `volume` from bar `j` onward (×1.37) over 31 offsets never moves an output bar `< j` in the real module (`test_real_module_never_reads_the_future`, 0 of 31 hits). Two one-bar look-ahead mutants — `.shift(-1)` fed into the `TSV` sum or the `|diff| * volume` sum — are each shown to change the output from the real module, then each caught at 31 of 31 offsets (`test_mutant_is_caught`, parametrized). Before the Gate E removal a third mutant on the `volume` sum (TSVM's own denominator) was pinned the same way; it was deleted with `TSVM_18` (see *Post Gate-E revert*). A fourth scenario, one NaN close bar, is checked directly: it blanks diffs at its own index and the next, and every 18-bar window touching either — 19 bars in all on the synthetic fixture (`test_one_nan_bar_blanks_the_window_not_just_itself`) — never just the single bar. |
| C | Real-data reachability is owner-only (Gate E below gives it). On the synthetic fixture (600 bars, `length=18`): 582 non-NaN bars (600 − 18 warm-up) for both `TSVB_18` and `TSVM_18`, 582 of 582 distinct, `TSVB_18` in [-0.7711, 0.8610] (inside the `[-1, 1]` bound the ratio form guarantees), `TSVM_18` in [-0.01603, 0.01399] (measured via `docs/measure_tsv.py`). |
| D | Scale-free under `close` **and** `volume` scaled together by the same factor (the issue's stated invariant — the raw `TSV` sum alone is not scale-free, only the two ratios are): ×8 and ×64 are bit-identical for both columns; ×10 and ×3.7 differ by at most 5.15e-13 relative (measured; the committed test's tolerance bound is a looser 1e-9). NaN masks match in all four cases. Neither column is constant: 582 of 582 non-warm-up bars distinct in both (see C). |
| E | Run 2026-12-03, `../Backtesting` (89 frozen BIST frames, 687 comparators, outputs `gatee/is460-tsv-09ce642e`). `TSVB_18`: max \|rho\| 0.8824 against `PVT_Slope_norm` (manifest), n=396968, per-frame max median \|rho\| 0.8890 (89 frames) — **DISCLOSE_GAP**, ships. `TSVM_18`: max \|rho\| 0.9358 against `PVT_Slope_norm` (manifest), n=396968, per-frame max median \|rho\| 0.9367 (100% of 89 frames ≥ 0.90) — **STRUCK**, removed (not waived; no entry added to `ALLOWED_WAIVERS`). Recorded in `docs/gate_e_ledger.csv`. |
| F | See below — this repo's named subset only; both repos' whole suites are run by the launcher in clean worktrees. |

### Gate F (receipt session, 2026-12-03, named subset only)

After recording the Gate E ledger row and removing `TSVM_18`:

`python -m pytest -q tests/test_tsv.py tests/test_readme_counts.py tests/test_altport2_ports.py tests/test_wiring_accessors.py tests/test_ml_companions.py tests/test_gate_e_ledger.py tests/test_pine_coverage_csv.py tests/test_prose_counts_match_the_csvs.py`:
**1987 passed, 7 skipped.** All green, including
`tests/test_gate_e_ledger.py` (the ledger row now matches the shipped module).

`python docs/measure_tsv_cpu.py` (re-runs `tests/test_tsv.py` with `NPY_DISABLE_CPU_FEATURES`
set to this CPU's `AVX512F AVX512_SKX AVX2 FMA3`, matching a GitHub Actions runner with no
AVX-512): **16 passed** (19 before the `TSVM_18` removal dropped 3 TSVM-only tests), same
pass/fail outcome as the native run.

Whole suites: run by issue-solver in clean worktrees (see the PR body).

## Dictionary row provenance

Before the Gate E STRUCK removal, `docs/IndicatorDictionary.md` carried both columns:

```
| `tsv` | C/V | `length=None` | `TSVB_18` SF<br>`TSVM_18` SF | 18 | Which way volume-weighted price change has pushed over the last `length` bars: a bounded flow ratio and the volume-weighted mean one-bar change as a… |
```

After removing `TSVM_18` and regenerating with `python docs/gen_indicator_dictionary.py`, the
row is now:

```
| `tsv` | C/V | `length=None` | `TSVB_18` SF | 18 | Which way volume-weighted price change has pushed over the last `length` bars, as a bounded flow ratio. |
```

## Post Gate-E revert (this session, 2026-12-03)

`TSVM_18` removed from `pandas_ta/volume/tsv.py` (the `vol_sum`/`tsvm` computation, naming, and
its slot in the returned `DataFrame`) and from `tests/test_tsv.py` (the TSVM assertions in
`test_hand_computed` and `test_matches_an_independent_loop`; the three TSVM-only tests
`test_flat_window_gives_tsvb_nan_not_inf`'s TSVM assertion,
`test_tsvm_nan_on_nonpositive_close_or_zero_volume`, and
`test_tsvm_gate_is_pointwise_on_close_t_not_the_window` deleted outright; the wiring test's
expected column lists narrowed to `["TSVB_18"]` / `["TSVB_10"]`). `TSVB_18` and its tests are
unchanged. No wiring touch point outside the module and its own column list needed a change: `df.ta.tsv()`
in `core.py` and the `Category` entry in `pandas_ta/__init__.py` name no columns.
