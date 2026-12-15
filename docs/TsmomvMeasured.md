# Time-Series Momentum Vote — measured (`tsmomv`)

Issue #475. Equal-weighted vote of the sign of the 63-, 126- and 252-bar returns, after
the trend-following construction in Quantpedia's "Trend-Following in the Times of Crisis"
(2022-06-10) and "100-Years of Multi-Asset Trend-Following" (2022-05-27), attributed in
the issue from memory to the time-series momentum of Moskowitz, Ooi and Pedersen (Crossref
returned only the 2011 SSRN record, so no journal details are stated here). Only the sign
vote is taken from those posts; their weighting, risk parity and rebalancing are not built
here, nor is Alpha Architect's related 50/50 moving-average/return-sign mix ("Trend
Following: The Epitome of No Pain, No Gain"), which is a different vote. Existence, not
evidence: nothing here tests the vote's predictive value.

**Source kind: math** — the issue states the formula directly
(`s_h = sign(close_t / close_(t-h) - 1)`, `TSMOMV_t = (1/3) * (s_63 + s_126 + s_252)`), so
Gate A is against that formula, not a prototype. There is no independent library oracle to
diff against; Gate A is a hand-derived fixture plus an independently-written per-bar loop.

Shipped: `pandas_ta/momentum/tsmomv.py`, one column `TSMOMV_<length1>_<length2>_<length3>`
(default `TSMOMV_63_126_252`), a multiple of 1/3 in [-1, 1], scale-free. Tests:
`tests/test_tsmomv.py` (15). Numbers below: `python docs/measure_tsmomv.py`. Environment:
Python 3.11.2, pandas 2.3.3, numpy 1.26.4. Measured 2026-12-06.

> **Status: Gates A-E cleared. Gate E verdict: DISCLOSE_GAP (ships, not STRUCK).** Gate F
> this repo only (named modules); both repos' whole suites are run by the launcher in
> clean worktrees.

## Horizons, no-skip-month, equal weights, all-three-required are the issue's own choices

Per the issue body: horizons 63/126/252 bars as 3/6/12 trading months, no skipped month,
equal weights, and requiring all three horizons before any value, are the issue-writer's
choices, not re-derived from the Quantpedia posts (which this worktree cannot re-read; web
access is unavailable here). `sign(0) = 0` (a flat horizon scores 0, not NaN) is also the
issue's own explicit rule, matched by `numpy.sign(0.0) == 0.0`.

**ASSUMPTION:** the issue states "Parameters: horizons = 63, 126, 252" but does not say
whether a port must hard-code those three numbers. `length1`/`length2`/`length3` are kept
overridable (defaulting to 63/126/252), matching this repo's own convention for every
neighbouring math-sourced momentum port (`osap_intmom`, `osap_lrrev`, `osap_mrrev`, all of
which ship overridable lengths with the issue's values as defaults) rather than inventing a
one-off hard-coded exception. The shipped default behaviour and column name
(`TSMOMV_63_126_252`) are unaffected either way.

## Gates

| Gate | Result | Evidence |
|---|---|---|
| A Correctness | pass (weakest kind: hand fixture, no library oracle) | Hand-derived 10-bar example (`length1=1, length2=2, length3=3`, every term a plain shift): `close = [100, 105, 95, 100, 100, 120, 80, 100, 110, 90]` gives `[nan, nan, nan, 0.0, 0.0, 1.0, -1.0, 0.0, 1/3, -1/3]`, covering an exact zero-sign tie (idx3's `s3`), an all-up bar (idx5, vote 1.0) and an all-down bar (idx6, vote -1.0), and a bar where two of the three signs are known but the third is still NaN from insufficient history (idx2, vote stays NaN rather than averaging the two known signs) — derived by hand from the formula, not by running the module. Matches an independent per-bar loop (written from the formula, not copied from the module) at 4 spot-checked bars (300, 500, 700, 899) on a 900-bar synthetic geometric walk at the shipped defaults, to 9 decimal places: `t=300 module=-1.000000000 loop=-1.000000000`, `t=500 module=-0.333333333 loop=-0.333333333`, `t=700 module=-1.000000000 loop=-1.000000000`, `t=899 module=0.333333333 loop=0.333333333` |
| B Causality | pass | Future-perturbation sweep, 33 offsets (400..1200 step 25) past the 252-bar warm-up on a 1,600-bar walk: real module **0 of 33** leaks. A look-ahead mutant (`importlib` source read, all three `close.shift(length_i)` negated into `close.shift(-length_i)` — reading the horizon ahead instead of behind — `exec`'d in memory) is shown live (differs from the real module), then caught at **32 of 33** — not 33/33: the output is a sign vote quantized to seven values, so an unrelated future draw can coincidentally land on the same vote at one offset by chance, the way a continuous ratio (e.g. `osap_intmom`'s) essentially never does. Measured, not idealised to "every offset"; see `tests/test_tsmomv.py::test_mutant_is_caught`'s docstring |
| C Reachability | synthetic only (real-data reachability comes from Gate E's pooled count, not re-derived here) | 900-bar synthetic geometric walk (seed 17, σ=1.5%/bar), shipped defaults (`length1=63, length2=126, length3=252`): **648 of 900** bars non-NaN (72.00%) — exactly `n - 252`, i.e. only the combined 252-bar warm-up is excluded, no wider gap. Only **4 distinct values** observed among the 648 — `{-1, -1/3, 1/3, 1}` — not all seven possible (`{-1, -2/3, -1/3, 0, 1/3, 2/3, 1}`): no bar in this 900-bar continuous-float walk has an exactly flat 63-, 126- or 252-bar return, so no `sign = 0` term and no two-zero combination (`±2/3`) occurred on this frame, matching the issue's own prediction ("zeros appear only on exactly flat horizons, so in practice mostly ±1/3 and ±1"). Range [-1.0, 1.0], median -0.333333 |
| D Scale-free | pass — bit-identical (×8/×64), within tolerance (×10/×3.7), per CLAUDE.md's own Gate D split | A positive rescale cannot reverse a sign (IEEE-754 multiplication is correctly rounded and monotonic), so the column is scale-free; that rules out a sign flip, not a near-zero difference rounding to a tie differently under one scale than another, so this is NOT claimed as an unconditional bit-identical guarantee at every scale — only measured as such where it holds. ×8/×64 (exact power-of-two float multiply): **bit-identical, 0.0 max\|diff\|**. ×10/×3.7 (each operand rounded independently before the subtraction): also measured **bit-identical, 0.0 max\|diff\|** on this frame, asserted in the test at a 1e-9 tolerance rather than exact equality, matching CLAUDE.md's own ×10/×3.7 convention. NaN masks match at all four. `0 < 648 fires < 900` and 4 distinct values rule out a constant column |
| E Attribution | **DISCLOSE_GAP** (0.80 ≤ ρ < 0.90, per CLAUDE.md's bands — ships, not STRUCK) | Run `is475-tsmomv-729119a3`, `pandas_ta.momentum.tsmomv` against 89 ALTPORT-1 BIST frames, 687 comparators (329 `compute_all` + 358 `ml_features` manifest), pooled n=376,421 bars. Pooled max \|ρ\| **0.8574** vs `Range_Pos_252` (manifest). Per-frame max median \|ρ\| **0.8533** vs `Dist_to_SMA_200_pct` (89 frames, only 1.12% of frames ≥0.90 for that comparator; `Range_Pos_252` itself reaches 6.74% of frames ≥0.90, median 0.8523). Neither clears the STRUCK bar (pooled ≥0.90 or a top-5 comparator's per-frame median ≥0.90). 1 degenerate comparator dropped (`squeeze_SQZ_NO`, constant); 374,880 of 376,421 compared values non-zero. The issue's opening paragraph additionally asks: "Also report rho against `INTMOM_126_252`, `YTD_RET` and `MTD_RET`." The harness's exported `top25.csv` lists only its top 25 pooled comparators (all ≥0.636); none of these three names appear in it, `perframe.csv` (top-comparator detail only) or `degenerate.csv`, so this run's output files do not carry a measured ρ for any of the three — reporting a number for them here would be a guess, not a measurement. Not re-run against the full 687-comparator set to extract them: out of scope for this receipt session (no Gate E harness access) |
| F Suites | this repo only, named modules | see below |

## Gate F

Command run in the prior (porting) session, before the Gate E row existed:

    python -m pytest -q tests/test_tsmomv.py tests/test_readme_counts.py tests/test_altport2_ports.py tests/test_wiring_accessors.py tests/test_ml_companions.py tests/test_gate_e_ledger.py tests/test_pine_coverage_csv.py tests/test_prose_counts_match_the_csvs.py
    -> 1 failed, 2213 passed, 7 skipped
    (the 1 failure is tests/test_gate_e_ledger.py::test_every_indicator_that_needs_a_row_has_one:
    "no Gate E ledger row for ['ovlp', 'tsmomv']")

    python docs/measure_tsmomv_cpu.py
    (tests/test_tsmomv.py with NPY_DISABLE_CPU_FEATURES = AVX512F AVX512_SKX AVX2 FMA3,
    this machine's set, standing in for a GitHub Actions runner without AVX-512)
    -> 15 passed

Re-run in this receipt session, after recording the tsmomv Gate E ledger row:

    python -m pytest -q tests/test_tsmomv.py tests/test_readme_counts.py tests/test_altport2_ports.py tests/test_wiring_accessors.py tests/test_ml_companions.py tests/test_gate_e_ledger.py tests/test_pine_coverage_csv.py tests/test_prose_counts_match_the_csvs.py
    -> 1 failed, 2220 passed, 7 skipped
    (the remaining failure is the same test, now only "no Gate E ledger row for ['ovlp']" --
    tsmomv's row is present; ovlp is a different, already-merged port with its own Gate E
    measurement still owed on this tree, outside this issue's scope and not touched here)

Whole suites: run by issue-solver in clean worktrees (see the PR body).

## Wiring

`Category["momentum"]` carries `tsmomv`; `df.ta.tsmomv()` forwards `length1`/`length2`/
`length3`/`offset` under their own names (`tests/test_wiring_accessors.py`,
`tests/test_tsmomv.py::test_name_registration_and_accessor`). `docs/IndicatorDictionary.md`
(regenerated) tags `TSMOMV_63_126_252` as `SF`. No ML companion is called for by
`docs/MLCompanionContract.md`'s three shapes (bounded oscillator / price-scaled overlay /
event flag): the column is already a seven-level vote on [-1, 1] — the value itself is
already the "regime, named" that a bounded-oscillator companion would otherwise supply, the
same reasoning `seasons` (#439, a four-state cyclic code) used to skip a companion. The
contract does not mandate one for every indicator.

## To close

Gate E measured: DISCLOSE_GAP, pooled max \|ρ\| 0.8574 vs `Range_Pos_252`, per-frame max
median 0.8533 vs `Dist_to_SMA_200_pct` — below the STRUCK bar, so the column ships as-is
per the issue's "Done when". `docs/gate_e_ledger.csv` records the row
(`tsmomv:TSMOMV_63_126_252`, DISCLOSE_GAP, measured 2026-12-06). Closed by shipping, not by
reverting.
