# `hjorthcx_60` — measured

Issue #454 (HJORTHCX-60), ported 2026-12-02 on branch `issue-454-hjorthcx-60`.
Column: **`HJORTHCX_60`**, `pandas_ta/statistics/hjorthcx_60.py`.
**Status: Gates A–E measured, SHIP. This receipt is the record
(CLAUDE.md, "A measured revert is a success" — not needed here).**

Every Gate A–D number in this file is printed by
`python docs/measure_hjorthcx_60.py` (pandas 2.3.3 / numpy 1.26.4, Python
3.11) or by `python -m pytest tests/test_hjorthcx_60.py -q`. Nothing here was
typed from expectation; where a number is *not* measured — a derivation — the
line says so.

## What it is

    r[t]        = log(close[t] / close[t-1])
    w           = the trailing `length` r
    dw, ddw     = first and second differences of w
    v0,v1,v2    = population variance (ddof=0) of w, dw, ddw
    mobility(x) = sqrt(var(diff(x)) / var(x))
    HJORTHCX    = mobility(dw) / mobility(w) = sqrt(v2 * v0) / v1

NaN until 61 closes exist, or when `v0` or `v1` sits at or below this fork's
`4096 eps` variance floor (`8.27e-25`), the same floor `ts_ac1_60`,
`ts_aggac_60` and `ts_cid_ce_20` use for the same reason: the issue's own
rule ("NaN... when v0 = 0 or v1 = 0") is generalised from exact zero to
rounding-level zero, consistent with the rest of this fork's `statistics`
category. At the default `length = 60` the window is 60 log returns, so
**61 closes**, and the first value lands on bar 60.

## Source

The issue names Hjorth (1970), DOI 10.1016/0013-4694(70)90143-4, as
implemented in antropy's `hjorth_params` second output, and restates the
formula itself (`mobility(dw) / mobility(w)` with `mobility(x) =
sqrt(var(diff(x)) / var(x))`) rather than leaving it to be read out of
antropy's code.

⚠ **antropy is not installed in this worktree and web access is
unavailable.** So the attribution is an attribution, not an oracle: Gate A
below is against the issue's own line, which is itself a closed mathematical
definition (not a prose description needing interpretation), applied to a
60-log-return window instead of antropy's arbitrary array — the issue's own
departure from the library.

## Gate A — correctness

Source kind: **math** (the issue states a closed formula directly), the
weakest of the four source kinds in `docs/ImplementingAnIndicator.md` — the
issue's formula plays the role of the hand-worked "paper or book" fixture,
since antropy itself is not installed and web access is unavailable. This
matches this fork's own convention for the label (`docs/Lyapr100Measured.md`,
`docs/MfhurstDh100Measured.md`, `docs/Vcnt20Measured.md`) and the module's
own docstring (`pandas_ta/statistics/hjorthcx_60.py`: "Gate A is a
derivation, the weakest of the four source kinds").

**A1. The issue's own worked examples.**

| case | issue says | measured |
|---|---|---|
| white noise (iid log returns, 1,500 bars, sigma=0.01) | "about 1.22" | median **1.234822**, mean 1.233314, n=1,440 |
| pure sine, period 20 | "1" | median 0.999750, max\|value−1\| 3.44e-02 |
| pure sine, period 37 | "1" | median 0.992063, max\|value−1\| 2.11e-01 |
| pure sine, period 60 | "1" | median 0.999699, max\|value−1\| 3.51e-02 |
| pure sine, period 90 | "1" | median 0.967187, max\|value−1\| **1.779** |

Three of the four sine periods sit within 0.035 of 1 (median) with a tail
under 0.21; period 90 is a **beat** against the 60-bar window — the window-
by-window oracle (A2, built with no shared machinery) reproduces the same
spike to 1e-9, so this is a property of the ratio near a small `v1`, not a
module defect. `tests/test_hjorthcx_60.py::test_a_pure_sine_near_a_beat_period_has_a_measured_wide_tail`
pins it rather than hiding it.

**A2. Against an UNOPTIMISED, literal `mobility(dw)/mobility(w)`** (two
nested square roots, `sliding_window_view`, no pandas rolling, no shared
window machinery with the module):

| frame | n | max\|diff\| | bit-equal | Spearman | NaN masks agree |
|---|---|---|---|---|---|
| walk | 1,440 | 4.440892e-15 | 93/1,440 | 1.000000 | yes |
| tick-rounded | 1,440 | 5.995204e-15 | 75/1,440 | 1.000000 | yes |
| ar1 | 1,440 | 1.199041e-14 | 45/1,440 | 1.000000 | yes |
| white-noise | 1,440 | 3.330669e-15 | 156/1,440 | 1.000000 | yes |

**A3. Against a plain-Python `math.fsum` scalar loop**, log returns, no
numpy rolling: n = 280, max\|module − scalar loop\| = **1.776e-15** (walk,
340 bars).

**A4. The three-variance algebra, independently re-derived in
`fractions.Fraction`.** Logs of rationals are not themselves rational, so
the exact oracle in this section uses SIMPLE returns instead of log returns
— it checks the `sqrt(v2*v0)/v1` arithmetic, not the log-return column
itself: n = 40, max\|simple-return formula − exact rational\| = **2.442e-15**.

**A5. The derivation the issue states, checked against two nested square
roots** computed independently with pandas rolling (sharing only the three
variances with the module): n = 1,440, max\|diff\| = **4.441e-16** — the
module's single `sqrt(v2*v0)/v1` is the same number as
`sqrt(v2/v1)/sqrt(v1/v0)` to one rounding, as derived in the module
docstring.

## Gate B — causality

Future-perturbation sweep, 35 offsets (J = 100..1,460, step 40), three
frames (walk, tick-rounded, AR(1) with phi=0.5), five mutants
(`importlib`-read, `exec`'d in memory): the column written one bar ahead;
the return read one bar ahead; the first difference read one bar ahead; a
`center=True` on `v0`'s rolling variance; a `center=True` on `v1`'s.

| | walk | tick-rounded | ar1 |
|---|---|---|---|
| real module | 0/35 | 0/35 | 0/35 |
| write_shift | 35/35 | 35/35 | 35/35 |
| forward_return | 35/35 | 35/35 | 35/35 |
| forward_diff | 35/35 | 35/35 | 35/35 |
| centered_v0 | 35/35 | 35/35 | 35/35 |
| centered_v1 | 35/35 | 35/35 | 35/35 |

`offset=+2`/`-2` equal `base.shift(2)`/`base.shift(-2)` exactly (B2) — this
fork's standard parameter, not a property of the formula.

## Gate C — reachability (synthetic; real data is Gate E's run)

| frame | fires | distinct | non-zero | min | median | max |
|---|---|---|---|---|---|---|
| walk | 1,440/1,500 | 1,440 | 1,440 | 1.104015 | 1.212583 | 1.420913 |
| tick-rounded | 1,440/1,500 | 1,440 | 1,440 | 1.089951 | 1.201120 | 1.448821 |
| ar1 | 1,440/1,500 | 1,440 | 1,440 | 1.283001 | 1.567800 | 2.135044 |
| white-noise | 1,440/1,500 | 1,440 | 1,440 | 1.090918 | 1.234822 | 1.440293 |

Real data (Gate E's run, below): fires on 393,509 of 398,849 pooled bars
across 89 frames, all non-zero — exactly the 89 × 60 = 5,340-bar warm-up
removed and no further NaN (398,849 − 5,340 = 393,509).

## Gate D — scale-free

**D1. x8 / x64, bit-identical.** Every input is `log(a RATIO of two
closes)`, and `8a / 8b` is the same double as `a / b` — the rescale cancels
exactly before the log is taken: 1,440/1,440 bit-equal on each of walk,
tick-rounded, ar1, at both x8 and x64.

**D2. x10 / x3.7, tolerance.** NaN masks agree, Spearman 1.000000:

| frame | x | max\|diff\| |
|---|---|---|
| walk | 10.0 | 9.992007e-15 |
| walk | 3.7 | 9.103829e-15 |
| tick-rounded | 10.0 | 6.883383e-15 |
| tick-rounded | 3.7 | 6.217249e-15 |
| ar1 | 10.0 | 1.065814e-14 |
| ar1 | 3.7 | 1.132427e-14 |

**D3. Why `log(ratio)` and not a difference of logs.** At x8 on a walk,
`log(ratio)` returns are bit-equal on **1,499/1,499** bars; a
difference-of-logs spelling (`log(close) - log(close).shift(1)`) is
bit-equal on only **821/1,499**. The module spells the return as `log(a /
b)` for exactly this reason.

## Disclosure — rho against `TS_AC1_60` and `TS_AGGAC_60_10`

The issue: "Complexity is a function of the first two autocorrelations of a
stationary series, so also report rho against `TS_AC1_60` and
`TS_AGGAC_60_10`." Gate E's 687 comparators hold no pandas_ta port, so this
is measured here instead, on four frames:

| frame | n | vs TS_AC1_60 (Spearman) | n | vs TS_AGGAC_60_10 (Spearman) |
|---|---|---|---|---|
| walk | 1,440 | 0.879164 | 1,440 | 0.447147 |
| tick-rounded | 1,440 | 0.926924 | 1,440 | 0.125990 |
| ar1 | 1,440 | 0.901006 | 1,440 | 0.491937 |
| white-noise | 1,440 | 0.875611 | 1,440 | 0.299585 |

`TS_AC1_60`'s correlation (0.876–0.927) is high enough to be a real finding:
complexity is, as the issue says, a function of the first two
autocorrelations, and at this window length and formula the lag-1 term
dominates. `TS_AGGAC_60_10`'s is weaker and noisier (0.126–0.492). This
fork's real Gate E bands — DISCLOSE 0.76, DISCLOSE_GAP 0.80, STRUCK 0.90
(`CLAUDE.md`) — govern the 687 engine comparators in the Gate E section
below, not these two pandas_ta siblings, so no verdict follows here; stated
plainly, if those bands did apply to this pair, 0.876–0.927 would sit in
DISCLOSE_GAP-to-STRUCK territory. The issue asks only for disclosure, not a
redundancy veto, and a consumer of both `HJORTHCX_60` and `TS_AC1_60` should
expect them to agree on direction more often than not. Gate E's launcher run
(below) added the engine's 687 comparators; neither `TS_AC1_60` nor
`TS_AGGAC_60_10` is among them.

## Guards

**Variance floor** (Guard 1): `NOISE_ULPS=4096`, `NOISE_FLOOR=9.094947e-13`,
`VAR_FLOOR=8.271806e-25`. A flat 300-bar frame and a 1%-a-bar geometric
ladder (mathematically constant log returns, varying only at float rounding)
both fire on **0** bars; an unguarded spelling fires on 0 and 240 of them
respectively (the ladder's 240 are rounding alone).

**Cost on clean frames** (Guard 2): no extra NaN beyond warm-up on walk,
tick-rounded or ar1 — each fires on **1,440/1,440** of its post-warm-up bars.

**NaN rule on a bad close** (Guard 3): NaN, zero, negative, infinite and
subnormal (1e-310) closes each empty exactly the **61** windows that contain
them (bars 200..260 of a 400-bar walk with the bad value at 200) and move
nothing before bar 200.

**`MIN_LENGTH` and parameters** (Guard 4): `length` below 4 (`None`, 0, −5,
1, 2, 3, 0.5, 2.9) falls back to the default 60; `length=4` fires on 396/400
bars of a 400-bar walk and is not constant; `length=50.9` truncates to 50
(fires 350/400, same as `length=50`); `fillna=-9.0` fills exactly the 60
warm-up bars of a 200-bar frame.

## Cost

400,000-bar walk, three runs, `length` in (4, 20, 60, 250): low-to-mid tens
of ms (host-dependent wall-clock; 44–67 ms across repeat runs on this
machine) and a steady 38.4 MB peak at every length tested — three O(n)
rolling-variance passes (`v0`, `v1`, `v2`) and no allocation that grows with
`length`.

## Gate E

Measured 2026-12-02, launcher run `is454-hjorthcx_60-7316713a` (89 frames,
398,849 pooled bars, 687 comparators = 329 `compute_all` + 358 `ml_features`
manifest).

| column | max\|rho\| | against | n | per-frame max median\|rho\| | verdict |
|---|---|---|---|---|---|
| `HJORTHCX_60` | 0.2680 | `mad_pct` | 393,509 | 0.2728 | **SHIP** |

0.2680 < 0.76 (the SHIP line) by a wide margin — no comparator is close to a
disclosure band, let alone struck. Ledger row recorded with
`python docs/gate_e_ledger.py record <run dir> --measured 2026-12-02`.

## Gate F

Commands run in this worktree:

```
python -m pytest -q tests/test_hjorthcx_60.py tests/test_readme_counts.py tests/test_altport2_ports.py tests/test_wiring_accessors.py tests/test_ml_companions.py tests/test_gate_e_ledger.py tests/test_pine_coverage_csv.py tests/test_prose_counts_match_the_csvs.py
```

Result at the time this command was first run: 1 failed
(`test_every_indicator_that_needs_a_row_has_one`), 1,996 passed, 7 skipped.
That run predates the ledger row recorded in Gate E above; `docs/gate_e_ledger.csv`
now carries the `hjorthcx_60` row, so `test_every_indicator_that_needs_a_row_has_one`
passes at HEAD. Re-run after the ledger row landed: 2,004 passed, 7 skipped,
0 failed.

```
python docs/measure_hjorthcx_60_cpu.py
```

Result: 71 passed, with `NPY_DISABLE_CPU_FEATURES` set to this machine's
`AVX512F AVX512_SKX AVX2 FMA3` (this CPU has all four) — the numpy kernel set
a GitHub Actions runner without AVX-512 would use.

Whole suites: run by issue-solver in clean worktrees (see the PR body).
