# vdu — measured

> **Status: Gates A-D measured on this branch. Gate E measured 2026-12-05: SHIP (max |ρ| 0.6638 <
> 0.76). Gate F: this port's test modules + the wiring/dictionary/ledger tests green; the whole
> suites run by the launcher in clean worktrees.**

`VDU_5_50 = min(volume, last 5 bars) / mean(volume, last 50 bars)`. Both windows end at, and
include, the current bar. 1 means the quietest recent bar was an ordinary one; values well below 1
mean a volume dry-up. The value is NaN where the average is ≤ 0. Module
`pandas_ta/volume/vdu.py`, tests `tests/test_vdu.py`, issue [#476](https://github.com/TolgaUyanik/PandasTa/issues/476).

## Source

William J. O'Neil, *How to Make Money in Stocks: A Winning System in Good Times and Bad*, 4th ed.
(McGraw-Hill, 2009), ch. 2, section "Look for Volume Dry-Ups Near the Lows of a Price Pattern":
nearly all proper bases show a dramatic drying up of volume for one or two weeks along the low of
the base and in the handle. The book gives no number for "dramatic" and names no window length.
Source kind: math/book — the weakest of the four Gate A kinds
(`docs/ImplementingAnIndicator.md`): there is no formula to check line-by-line, only a qualitative
claim. The 5-bar short window (one week), the 50-bar long window, and the ratio form are this
port's choices, as the issue states, mirroring the shipped `maxvol_adv` (peak instead of trough).
Nothing here tests predictive value — existence, not evidence.

## Is it already shipped?

A grep for rolling mins of raw volume over a short window divided by a longer rolling mean found
none. The nearest shipped column is `maxvol_adv` (`MAXVOLADV_14_50`), the mirror image: a rolling
**max** of volume over a *different* short window (14, not 5) divided by the same-shaped 50-bar
mean. `pvo` and `tod_profile`'s internal `volume / SMA20(volume)` gating input are smooth
EMA/SMA ratios with no rolling extremum, so neither restates this column. Not inspected further;
Gate E (below, measured 2026-12-05) settles it on real data, and the synthetic sanity figure
against `MAXVOLADV_14_50` the issue asks for by name is in that section too.

## Gates

Environment for Gates A, B and D (this session): Python 3.12 (exact patch not probed), pandas and
numpy pinned per `setup.py`/CI. The synthetic numbers below come from `tests/test_vdu.py` and
`docs/measure_vdu.py`: 1,200 bars of rounded lognormal(10, 0.6) volume, seed 11.

| Gate | Result |
|---|---|
| A | No formula exists to check line-by-line (book source, qualitative). The port was checked against the issue's stated definition: a hand-computed 5-bar sequence (`test_hand_computed`), an independent loop (`test_matches_an_independent_loop`, rtol 1e-12), `short > long` (`test_short_longer_than_long`), the 49-bar warm-up, a NaN volume bar blanking its own output and the next `max(short, long) - 1` bars (49 at the defaults, 79 at `short=80` — both measured in `test_edge_cases`), a volume-0 bar read as 0 rather than filtered (`test_zero_volume_bar_gives_zero_not_nan`), and a zero/negative average giving NaN rather than inf (`test_zero_or_negative_average_is_nan_not_inf`). `offset` and `fillna` are covered too. |
| B | Future perturbation at 31 offsets. Because this column reads a MIN, a future that only grows (`maxvol_adv`'s x1000, built for its MAX) can leave a window's minimum unchanged, so the real module's "no leak" claim and the quiet-window mutant's "always caught" claim both need a future that can shrink the rewritten bars: the two futures used are an independent random walk and x0.001 (driving the rewrite toward zero). Measured: the real module leaks at 0 of 31 offsets. Two one-bar look-ahead mutants (`volume.shift(-1)` feeding the quiet-window min, and the same feeding the average) are each shown to change the output, then caught at 31 of 31 offsets. |
| C | No real data available in this session (the harness is owner-only). Floor only (`test_produces_values_and_is_not_constant`-equivalent in `test_vdu.py`): synthetic 1,200-bar walk gives 1,151 non-NaN bars (1,200 − 49 warm-up) and 1,151 distinct values, so the column is not constant on data it can reach. |
| D | The column reads no price, so a price rescaling cannot reach it (not separately tested; argument only). Volume rescaling, measured on the seed-11 walk (`docs/measure_vdu.py`): x8 and x64 are bit-identical; x10 and x3.7 differ by at most 2.2e-16 and 4.2e-16 relative (max \|Δ\|/\|base\|, measured 2.2186513138445373e-16 and 4.220615930004734e-16), NaN masks matching in all four. `0 < fires < n` floor: 1,151 of 1,151 non-NaN bars are distinct (same run as Gate C), range 0.12821 to 1.27302. Re-measured with numpy's AVX512F/AVX512_SKX/AVX2/FMA3 kernels disabled (`docs/measure_vdu_cpu_values.py`, matching the GitHub-runner CPU profile `NPY_DISABLE_CPU_FEATURES="AVX512F AVX512_SKX AVX2 FMA3"`): identical to the bit, same NaN count, nunique and bounds. |
| E | **Measured 2026-12-05** (`../Backtesting` harness, run by issue-solver; outputs `gatee/is476-vdu-25487876`, recorded in `docs/gate_e_ledger.csv`). `VDU_5_50` pooled max \|ρ\| **0.6638** against `pvo_PVO_12_26_9` (`compute_all`, n=394,488); per-frame median \|ρ\| against that same comparator **0.6849** over 89 frames, 0.0% of frames ≥0.90. The run's top-5 per-frame table (`perframe.csv`): four `pvo_*` columns plus `Volume_Pctl`, per-frame median \|ρ\| 0.6849 down to 0.4210. That same table's single-frame max \|ρ\| is **0.8302** (against `pvo_PVO_12_26_9`, 4.49% / 4 of 89 frames ≥0.80) — the `r3-perframe-0.90` band reads the ≥0.90 column, not this one, so it does not move the verdict. One manifest comparator was excluded as degenerate on this run: `squeeze_SQZ_NO` (`degenerate.csv`, constant). Band `r3-perframe-0.90`: pooled and per-frame both well under the 0.76 SHIP ceiling → **SHIP**. `MAXVOLADV_14_50` appears in neither `top25.csv` (floor there ≈0.3117) nor `perframe.csv` for this run; the run's comparator list is not reproduced in the outputs, so this is not a bound on its ρ — the figure was not measured on real data by this run. The issue's "also report rho against `MAXVOLADV_14_50`" is answered on the synthetic walk instead, as a sanity figure, not a substitute for the real run above: on the seed-11 1,200-bar walk, 1,151 bars where both `VDU_5_50` and `MAXVOLADV_14_50` are defined, Spearman rho = **-0.02645309214419723** (`python docs/measure_vdu.py`). |
| F | This port's own test module and the wiring/dictionary/ledger/prose-count tests pass (below). `tests/test_gate_e_ledger.py::test_every_indicator_that_needs_a_row_has_one` still fails, now for `['ovlp']` only — `vdu`'s Gate E row is recorded (below), `ovlp` is pre-existing and untouched by this port (`git status --short` this session shows only `docs/VduMeasured.md` and `docs/gate_e_ledger.csv` changed). Whole suites: run by issue-solver in clean worktrees (see the PR body). |

### Gate E ledger (recorded this session)

```
python docs/gate_e_ledger.py record <run dir> --measured 2026-12-05
```
`vdu:VDU_5_50 SHIP 0.6638 vs pvo_PVO_12_26_9 -> docs/gate_e_ledger.csv`

### Gate F (re-measured this session, after the Gate E record)

Command:
```
python -m pytest -q tests/test_vdu.py tests/test_readme_counts.py tests/test_altport2_ports.py tests/test_wiring_accessors.py tests/test_ml_companions.py tests/test_gate_e_ledger.py tests/test_pine_coverage_csv.py tests/test_prose_counts_match_the_csvs.py
```
Result: **1 failed, 2090 passed, 7 skipped.** The one failure is
`test_gate_e_ledger.py::test_every_indicator_that_needs_a_row_has_one`, now for `['ovlp']` only —
pre-existing, untouched by this port. `vdu`'s row is in the ledger, so it no longer appears in the
missing set. Expected, not a finding.

A review pass (round 1) flagged `pandas_ta/volume/vdu.py`'s docstring as stating the NaN footprint
of a gap bar as "(49 bars in all at the defaults)" where the true total is 50 (own bar + 49
following, matching `tests/test_vdu.py:102` and the sibling `maxvol_adv.py:59`). Tried fixing it
and reverted: any byte change to `pandas_ta/volume/vdu.py` moves its sha1, and
`test_gate_e_ledger.py::test_row_still_describes_its_module[vdu:VDU_5_50]` then fails outright
(not a skip, `GATE_E_PENDING_OK` unset locally) because the already-recorded row
(`is476-vdu-25487876`, measured 2026-12-05) describes a module that no longer matches on disk. The
fix is correct but not safe to take here without a fresh Gate E run this session cannot perform;
left as a known wording slip in the docstring for a later round that re-measures Gate E anyway.

`tests/test_vdu.py` alone, under CPU features matching a GitHub runner without AVX-512
(`NPY_DISABLE_CPU_FEATURES="AVX512F AVX512_SKX AVX2 FMA3"`, set before numpy import via
`docs/measure_vdu_cpu.py`): **15 passed.** Same as with the full local CPU feature set.

Whole suites: run by issue-solver in clean worktrees (see the PR body).

## Dictionary row provenance

`docs/IndicatorDictionary.md` regenerated with `python docs/gen_indicator_dictionary.py
docs/IndicatorDictionary.md` (this session's environment). The diff adds exactly one dictionary
row and one shortlist line (`git diff docs/IndicatorDictionary.md`):

```
| `vdu` | V | `short=None`, `long=None` | `VDU_5_50` SF | 49 | The quietest single-bar volume of the last `short` bars, divided by the average volume of the last `long` bars. 1 means the quietest recent bar was… |
```
