# Hjorth mobility of the log close level — measured (`hjorthmob_60`)

Hjorth, "EEG analysis based on time domain properties", Electroencephalography and Clinical
Neurophysiology 29(3):306-310 (1970; antropy's own docstring cites DOI 10.1016/0013-4694(70)90143-4),
as implemented in `hjorth_params` of the antropy library (BSD-3-Clause), first output (`sf`
unset). Departure from the library, the issue's own choice: the input is the log close over a
window of 60 returns. PandasTa issue #459, HJORTHMOB-60. antropy is NOT installed in this worktree
and web access is unavailable, so "antropy" is an attribution, not a code oracle: the formula under
test is the issue's own restatement, `mobility = sqrt(var(diff(v)) / var(v))` with `v = ln(close)`.

**Status: Gates A-F cleared. Gate E verdict: SHIP** (max |ρ| 0.5948 vs `ADX`, well under the
0.76 ship line; see "Gate E" below). `hjorthmob_60` ships as-is, in `Category`, so any
`df.ta.strategy()` sweep in the parent repo picks it up.

Shipped: `pandas_ta/statistics/hjorthmob_60.py`, one column `HJORTHMOB_<length>` (default
`HJORTHMOB_60`), non-negative, unbounded. Tests: `tests/test_hjorthmob_60.py` (63). Numbers below:
`python docs/measure_hjorthmob_60.py`. Environment: this worktree's pinned pandas/numpy, Python
3.12. Measured 2026-12-03.

## Design decision: why the module anchors to one close instead of taking `log(close)` directly

`var(v)` (v = log close LEVEL) is shift-invariant in exact arithmetic: `var(v + k) == var(v)` for
any constant k. That means the window's variance does not care whether `v` is anchored to its own
first close, to the series' first close, or not anchored at all — IN EXACT ARITHMETIC. In FLOATING
POINT it matters for Gate D: a plain `log(close)` series is NOT bit-identical under a power-of-two
price rescale, because `log(8x)` is not `log(x) + log(8)` bit-for-bit (unlike a log RETURN,
`log(a/b)`, which cancels a rescale of both `a` and `b` exactly before the logarithm is ever
taken). Measured (Design checks 1–3, `python docs/measure_hjorthmob_60.py design`):

| construction | bit-equal under x8 | vs an exact per-window anchor |
|---|---|---|
| plain `log(close)`, rolling var | 0-1 / 1,440 (CPU-dependent rounding coincidence; see "CPU check" below) | max\|diff\| 9.9e-15 |
| anchored to the WINDOW's own first close (`sliding_window_view`) | 1,440 / 1,440 | — (the reference) |
| anchored to a SINGLE whole-series close, plain pandas rolling var | 1,440 / 1,440 | max\|diff\| 1.3e-16 |

The shipped module uses the single whole-series anchor (the series' first finite, positive,
normal close): it is bit-identical under rescale, agrees with the per-window anchor to 1.3e-16,
and is far cheaper. Materialising a `sliding_window_view` per bar at `length=250` over 400,000 bars
costs several hundred ms (run-to-run noisy: six repeats measured 286-424 ms) / 803 MB (stable
across repeats); the single-anchor spelling, which lets both rolling variances run at
pandas's normal (amortised) cost, costs tens of ms (repeats measured 67-78 ms) / 22 MB (stable) for
the same four lengths (Design checks 4 and 6).

## Gates

| Gate | Result | Evidence |
|---|---|---|
| A Correctness | pass (derivation + three independent checks; no antropy oracle — see above) | module vs. a per-window-anchored `sliding_window_view` oracle: max\|diff\| 4.9e-14 to 7.5e-13 across 4 frames (1,440 of 1,440 bars each), Spearman 1.000000, NaN masks agree; module vs. a plain-Python `math.fsum` scalar loop (per-window anchor, no numpy): max\|diff\| 2.1e-15 on 280 bars; the issue's own trending-window identity, `sd(spread) ≈ \|slope\| · L / √12`, predicting the column as `sd(noise-step) / (\|slope\| · L / √12)` — measured ratio to that prediction 0.937–1.003 across three slopes (0.001/0.002/0.004), a few percent under 1 at the shallowest slope and rising to ~1 as the slope steepens, which is the random walk's own contribution to `sd(v)` (≈`sigma·√((L+1)/6)` ≈ 0.0127 at this `sigma`, in quadrature with the ramp's own spread) shrinking relative to the ramp as the ramp dominates — not "the issue states an approximation", which was the wrong cause named in an earlier draft of this receipt |
| B Causality | pass | future-perturbation sweep, 35 offsets × 3 frames: real module 0/35 leaks on every frame; four mutants (write-shift, forward-diff, centered `var_v`, centered `var_dv`), each proven live, then caught 35/35 on all three frames |
| C Reachability | synthetic only (see "Gate C" below for the real-data counts) | walk 1,440/1,500 fires, median 0.3773; tick-rounded 1,440/1,500, median 0.4106; AR(1) 1,440/1,500, median 0.2009; walk-second-seed ("white noise" below) 1,440/1,500, median 0.3662 |
| D Scale-free | pass | ×8/×64 bit-identical on 1,440/1,440 bars across 3 frames; ×10/×3.7 within 3.4e-14 to 1.7e-13 (across all three frames and both scale factors), NaN masks matching, Spearman 1.000000; a plain `log(close)` spelling would be bit-equal on 0 or 1 of 1,440 at ×8 (CPU-dependent; see "CPU check"), against 1,440/1,440 for the anchored spelling (Gate D3); `0 < 1,440 fires < 1,500 bars`; `nunique() > 1` pinned at the default length, `> 100` at `length=2` |
| E Attribution | **SHIP** — max \|ρ\| 0.5948 vs `ADX` (pooled, n=393,509); per-frame max median \|ρ\| 0.6003 vs `ADX` (89 frames, 0% of frames ≥0.90) | launcher's run, `docs/gate_e_ledger.csv` row `hjorthmob_60:HJORTHMOB_60`, measured 2026-12-03 |
| F Suites | this repo, the module's own tests plus the wiring/ledger/dictionary suite (command below) | 63 passed (`test_hjorthmob_60.py`); see "Gate F" below for the full command and count |

## Disclosure the issue asks for: rho against `LEAN_HURST_100_20`

The issue states the column should rank-track trend and dispersion columns and names this specific
comparator by name, rather than leaving it to Gate E, whose 687 comparators hold no pandas_ta port.
Spearman ρ on four synthetic frames (n = 1,401, the overlap of both columns' fired bars):

| frame | ρ vs `LEAN_HURST_100_20` |
|---|---|
| walk (GBM, σ=1.5%/bar, seed 11) | −0.5902 |
| tick-rounded walk | −0.2850 |
| AR(1) log-return path (φ=0.5) | −0.2272 |
| walk, second seed (GBM, σ=1.0%/bar, seed 31) | −0.4737 |

Negative on every frame, as the issue's own hypothesis predicts: `LEAN_HURST_100_20` reads HIGH
when a series is persistent/trending, and a trending window is exactly where `HJORTHMOB_60`'s
denominator (the spread of the log close level) grows relative to its numerator (the per-bar
return dispersion), so the ratio falls. Neither trivially 0 nor 1 on any frame. The last two rows
are NOT two different regimes: `_white_noise` builds `100*exp(cumsum(normal))`, the identical form
to `_walk` (only the seed and `sigma` differ), and `HJORTHMOB_60` is exactly invariant to a scaling
of `sigma` (`sqrt(var(dv)/var(v))` is homogeneous of degree 0 in the noise scale). The spread
between those two rows (−0.5902 vs −0.4737) is sampling noise between two draws of one law, not a
structural difference; the AR(1) row (−0.2272) is the one genuinely different process here, with
its own autocorrelation damping the ratio toward 0. This is a disclosure, not a Gate E measurement:
no claim here substitutes for the launcher's run.

## Guards

* **Variance floor.** `NOISE_ULPS=4096`, `NOISE_FLOOR=9.094947e-13`, `VAR_FLOOR=8.271806e-25`
  (floors `var(v)`, the denominator). A flat frame (constant close): 0 fires. A 1%-a-bar geometric
  ladder (constant log RETURNS, so `var(dv)` is identically 0 but `var(v)` is not, the mirror image
  of `hjorthcx_60`'s "a ladder is NaN" guard): 240 fires, all within 1.4e-15 of exactly 0.
* **Bad closes (NaN, 0, negative, infinite, subnormal) away from the anchor.** Each empties exactly
  the 61 (`length + 1`) windows containing it; nothing earlier moves.
* **A bad close AT the chosen anchor position (bar 0).** Only 1 window is emptied (bar 60 — the
  only FIRED window containing bar 0, since fired windows start at bar `length`), not 61: the
  anchor search skips the bad bar and uses the next finite close instead. Everything after is
  unaffected up to float rounding (the fallback anchor is a numerically DIFFERENT close, not a
  bit-identical shift): max\|diff\| on the 339 bars both sides fire is 2.0e-14, 7 of 339 bit-equal.
* **`length` below `MIN_LENGTH=2`** (0, negative, 1, or a fraction that truncates below 2) falls
  back to the default of 60: a single return leaves `var(dv)` identically 0 by definition, which
  would zero the numerator on every window.

## Cost

400,000 bars, lengths 4/20/60/250, 3 runs: 28–32 ms, 32.0 MB peak each (dominated by the input
copy and the two rolling-variance passes, not by `length`). The naive per-window
`sliding_window_view` alternative (not shipped) costs roughly 10× the time and 25× the memory at
`length=250` for the same 400,000 bars.

## CPU check

`python docs/measure_hjorthmob_60_cpu.py` re-runs `tests/test_hjorthmob_60.py` with
`NPY_DISABLE_CPU_FEATURES` set (before numpy is imported, via a subprocess re-exec) to this
machine's AVX-512F / AVX512_SKX / AVX2 / FMA3, matching a GitHub Actions runner without AVX-512
(CLAUDE.md, "Tests must pass on CI's CPUs too"). First run caught a real finding:
`test_the_plain_log_close_spelling_would_not_be_scale_identical` had pinned "0 of 1,440 bit-equal"
for the PLAIN `log(close)` spelling's bit-equality count under a x8 rescale — with AVX-512 etc.
disabled, 1 of 1,440 windows coincidentally landed bit-equal instead of 0, because the kernel
change moves `log`'s last-bit rounding on a handful of inputs. The structural claim (the anchored
spelling is bit-equal on ALL 1,440 bars; the plain spelling is NOT) is unaffected — only the exact
incidental count moved. Fixed by asserting `< 1440` instead of `== 0`; both the module's and the
test module's docstrings record "0 or 1" rather than "0". Result after the fix: `63 passed` with
AVX512F, AVX512_SKX, AVX2, FMA3 disabled (this machine's set).

## Gate F

Command run in this session (never the whole suite — the launcher runs that):

```
python -m pytest -q tests/test_hjorthmob_60.py tests/test_readme_counts.py \
  tests/test_altport2_ports.py tests/test_wiring_accessors.py \
  tests/test_ml_companions.py tests/test_gate_e_ledger.py \
  tests/test_pine_coverage_csv.py tests/test_prose_counts_match_the_csvs.py
```

First run in this session (2026-12-03, before the Gate E ledger row landed): `1 failed, 2018
passed, 7 skipped`. The one failure was `test_gate_e_ledger.py::test_every_indicator_that_needs_a_row_has_one`,
EXPECTED at that point -- the launcher's Gate E run had not yet landed a `docs/gate_e_ledger.csv`
row for this port.

Re-run after the launcher's Gate E run and this receipt's ledger row (below): `2026 passed, 7
skipped`, zero failures. The 7 skips are the upstream correlation suite (CLAUDE.md: absent
`data/SPY_D.csv` fixture), unrelated to this port.

Whole suites: run by issue-solver in clean worktrees (see the PR body).

## Gate E (measured, 2026-12-03)

Launcher's run, outputs `is459-hjorthmob_60-fcf0caad` (89 BIST frames, 393,509 pooled bars, 687
comparators: 329 `compute_all` + 358 manifest, 1 degenerate comparator excluded):

| metric | value |
|---|---|
| max \|ρ\| (pooled) | 0.5948 vs `ADX` |
| per-frame max median \|ρ\| | 0.6003 vs `ADX` (89 frames) |
| frames with \|ρ\| ≥ 0.90 | 0 / 89 (0.0%) |
| max \|ρ\| within `compute_all` only | 0.5948 vs `ADX` |
| max \|ρ\| within the `ml_features` manifest only | 0.4838 vs `ADX_Pctl` |
| verdict | **SHIP** (< 0.76; CLAUDE.md r3-perframe-0.90 bands, no top-5 comparator median ≥ 0.90) |

Ledger row recorded: `docs/gate_e_ledger.csv`, `hjorthmob_60:HJORTHMOB_60`. Next 24 comparators by
pooled \|ρ\|, all < 0.60, span ADX variants, `dist_low_60`, `mad_pct`, Ichimoku Tenkan/Kijun cross
age, `BB_BWidth`, `kst`/`trix` oscillators and several `_Pctl`/`_State`/`Slope` derivatives — the
trend/dispersion family the issue predicted, not one dominant restated column.

## Gate C (real data, from the Gate E run)

The Gate E harness ran this module over 89 real BIST frames with no reachability failure (89/89
frames produced the 393,509 pooled fired bars used in the table above; the harness does not emit a
separate real-data fire-rate CSV beyond what feeds the ρ computation). Synthetic-frame counts above
stand as the only explicit per-frame fire-rate numbers measured in this repo; the real-data run
confirms the column fires broadly enough to produce 393,509 usable bars pooled across 89 frames,
consistent with "fires on real data" rather than degenerate.

## To close

Closed: Gate E measured SHIP (above), ledger recorded, no revert needed.
