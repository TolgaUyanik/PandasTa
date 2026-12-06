# `bocpd` — measured

Issue #455 (BOCPD), ported 2026-12-06 on branch `issue-455-bocpd`.
Columns: **`BOCPD_P5`**, **`BOCPD_RL`**, `pandas_ta/statistics/bocpd.py`.
**Status: Gates A–F through. Both columns SHIP.**

Every number here is printed by `python docs/measure_bocpd.py` (pandas 2.3.3 / numpy 1.26.4) or
by `python -m pytest tests/test_bocpd.py -q`. Nothing in this file was typed from expectation;
where a number is *not* measured, the line says so.

## What it is

    x_t      = ln(close_t / close_(t-1))                      a non-finite x_t resets the filter
    w_l      = log posterior weight of run length l, l = 0..K (K <= MAX_RUN = 252)
    f_l(x)   = Student-t predictive of run l (nu = 2*a_l, location m_l,
               s2 = b_l*(k_l+1)/(a_l*k_l))
    w_0'     = logsumexp_l(w_l + log f_l(x) + logH)            new run 0, prior parameters
    w_(l+1)' = (w_l + log f_l(x)) + logS                       grown run, NIG-updated parameters
    BOCPD_P5 = clip(SUM_{l=0..5} exp(w_l), 0, 1)
    BOCPD_RL = argmax_l(w_l) / MAX_RUN                         ties to the smaller l

How likely a regime change just happened in the log-return series (the posterior mass on the six
most recent run lengths, 0..5), and how long the current regime has probably lasted (the MAP run
length, scaled to `[0, 1]` by the truncation `MAX_RUN = 252`).

Fixed by the issue, not exposed as call parameters (no column name carries them): hazard `h =
1/100`, `MAX_RUN = 252`, recent window `= 5`, minimum observations `= 20`, prior `mu0=0,
kappa0=1e-4, alpha0=2, beta0=1e-4` (also the initial, single-run state before the first return).

## Source, and what is and is not ported

Adams, R. P. and MacKay, D. J. C. (2007), *"Bayesian Online Changepoint Detection"*
(arXiv:0710.3742) — the run-length posterior recursion, the constant-hazard model and the
Normal-Inverse-Gamma / Student-t predictive — as read in ta4j (MIT licence):
`OnlineChangePointForecastStateIndicator`'s javadoc names the same Adams-MacKay recursion. ta4j
reports several further outputs; issue #455 takes exactly two, in scale-free form, and explicitly
drops the raw run-0 mass ("with a constant hazard it is always about `h`, which is why ta4j sums
a window instead" — this port's `BOCPD_P5` *is* that window-sum) and does not ask for the
mean/variance at the MAP run length.

⚠ ta4j's own Java source was not read in this session (web access is unavailable); the formula
under test is the one issue #455 states directly, in closed, line-by-line form. Source kind is
**math** (docs/ImplementingAnIndicator.md step 4's weakest and last-resort case, as the issue
itself states: "Source kind: math"): no Pine line, no TA-Lib function, no upstream package to
subprocess-diff against. Gate A below is a hand-derived exact closed form plus an independent
re-implementation in plain Python scalars and lists.

`scipy.special.gammaln`/`logsumexp` are not used: `scipy` is a dev-only dependency in this fork
(`setup.py`), so the module implements its own Lanczos log-gamma (the published `g=7, n=9`
coefficients, re-derived from the formula, not copied from scipy's source — the same posture this
fork already takes on `adnorm_100`'s normal CDF) and its own stable logsumexp.

## Gate A — correctness

**A1. An exact closed form after the FIRST valid observation.** Before any return there is
exactly one run (`l=0`, `logw=0.0` bit-exact — the initial state). After the first update the
posterior has exactly two entries: new run 0 (`pw_0 + logH`) and grown run 1 (`pw_0 + logS`),
where `pw_0 = 0.0 + logpdf_0(x) = logpdf_0(x)` for ANY finite `x`. The normalising logsumexp
factors as `pw_0 + logsumexp([logH, logS])`, and `exp(logH) + exp(logS) = h + (1-h) = 1` exactly,
so `pw_0` cancels out of the *normalised* weights regardless of what `x` is — the posterior after
the first observation is `[logH, logS]` to within floating round-off, independent of `x`.
Measured via the module's own `_bocpd_step` helper for five very different finite `x` values:

| x | logw[0] − LOG_HAZARD | logw[1] − LOG_SURVIVAL |
|---|---|---|
| 0.0 | 0.000e+00 | −1.561e-17 |
| 0.0137 | −8.882e-16 | −1.561e-17 |
| −0.025 | 0.000e+00 | −1.561e-17 |
| 5.0 | −8.882e-16 | 3.175e-16 |
| −5.0 | −8.882e-16 | 3.175e-16 |

Every one within `9e-16` of the predicted `[LOG_HAZARD, LOG_SURVIVAL]`, confirming the derivation
rather than merely asserting it.

**A2. Against an independent re-implementation in plain Python scalars and lists** (its own
`math.lgamma`-based Student-t logpdf, its own logsumexp, none of the module's numpy), 1,500-bar
walk:

| column | n | max \|diff\| | within tolerance | NaN masks |
|---|---|---|---|---|
| `BOCPD_P5` | 1,480 | 1.754152e-14 | yes (< 1e-9) | equal |
| `BOCPD_RL` | 1,480 | 0.000000e+00 | yes (bit-exact) | equal |

`BOCPD_RL` is bit-exact because it is a discrete `argmax`-index ratio — both implementations pick
the same run length as most likely on every one of the 1,480 fired bars, so there is no float
rounding left to disagree on.

## Gate B — causality, by mutant

Future-perturbation sweep over **26 J values** (J = 100..1350 step 50) on a 1,500-bar walk: every
bar from J onward re-scaled by an independent random factor, asserting nothing strictly before J
moves in either column. **Three** mutants — none of them a rolling `center=True`, because `bocpd`
is a plain sequential loop over bars (as the issue itself allows: "a plain loop over bars... is
fine"), not a vectorised rolling call, so the look-ahead shapes are different from this fork's
other ports:

| | real module | `df.shift(-1)` before `return` | `prev_c` reads TOMORROW's close | output written to `t - 1` |
|---|---|---|---|---|
| leaks | **0/26** | **26/26** | **26/26** | **26/26** |

The second mutant mirrors the exact bug *class* this fork already guards against on
`rough_vol_120`'s own close-pair guard (a non-finite-close direction flip), now applied to this
module's own guard. The third is new to this fork: a back-dating bug specific to a **sequential
loop with carried state** (writing this bar's computed output into the *previous* bar's slot)
rather than to a rolling window's `center=True` — `bocpd` is this fork's first per-bar-state port,
so this is a mutant shape worth having on record. All three are `inspect`-read from the module
source and `exec`'d in memory, never hand-copied.

A `_reach`-based sweep independently confirms all four fire the same way (real module reach `0`,
all three mutants reach `>= 1`), via `tests/test_bocpd.py::test_no_look_ahead_and_all_three_mutants_are_caught`.

## Gate C — reachability

Synthetic, 1,500-bar walk (no BIST frames in this worktree; real-data counts are Gate E's job):

* columns: `BOCPD_P5`, `BOCPD_RL`
* first valid index: **bar 20 for BOTH columns** (the 21st close) — matches `MIN_OBS = 20`
  exactly, measured rather than assumed
* fired bars: `BOCPD_P5` 1,480/1,500, **1,480 distinct values** (continuous); `BOCPD_RL`
  1,480/1,500, **249 distinct values** (necessarily discrete — its own `argmax / 252`)
* observed range: `BOCPD_P5` in `[0.010287, 0.740510]`; `BOCPD_RL` in `[0.000000, 1.000000]` — the
  MAP run length does reach the `MAX_RUN = 252` truncation ceiling on this walk and stays pinned
  there once the posterior concentrates on the oldest surviving run, which is itself a measured
  fact about this walk, not an assumption about the formula.

`0 < fires < n` and non-constant for both columns, with room.

## Gate D — scale-free

1,500-bar walk, 1,480 fired bars:

| rescale | column | NaN masks | bit-identical | max \|diff\| |
|---|---|---|---|---|
| ×8 | `BOCPD_P5` | equal | **1480/1480** | 0.0 |
| ×8 | `BOCPD_RL` | equal | **1480/1480** | 0.0 |
| ×64 | `BOCPD_P5` | equal | **1480/1480** | 0.0 |
| ×64 | `BOCPD_RL` | equal | **1480/1480** | 0.0 |
| ×10 | `BOCPD_P5` | equal | — | 3.497203e-15 |
| ×10 | `BOCPD_RL` | equal | **1480/1480** | 0.0 |
| ×3.7 | `BOCPD_P5` | equal | — | 2.997602e-15 |
| ×3.7 | `BOCPD_RL` | equal | **1480/1480** | 0.0 |

×8/×64 are bit-identical because `x_t` is built from a price RATIO (`c / prev_c`); an exact
power-of-two rescale cancels exactly inside that division before the Student-t predictive is even
evaluated, and both outputs inherit it. `BOCPD_RL` stays bit-identical even at ×10/×3.7 because it
is a discrete `argmax` index — the tiny last-bit differences in the log-weights from the rescale
are far too small to change which run length is largest.

## Warm-up and the reset rule, including an asymmetric bug-catching case

Issue #455: *"A non-finite x_t (NaN, or a non-positive close) resets the filter: the state
returns to the initial one... and the 20-observation warm-up starts again."* Measured on a
1,000-bar walk with one bad close injected at bar 500 (no spontaneous resets on the clean
baseline over this range):

| bad close at bar 500 | moved-before | NaN bars in [500, 521) | first bar resumed |
|---|---|---|---|
| NaN | 0 | 21 (bars 500..520) | 521 |
| zero | 0 | 21 (bars 500..520) | 521 |
| negative | 0 | 21 (bars 500..520) | 521 |
| infinite | 0 | 21 (bars 500..520) | 521 |
| subnormal (1e-310) | 0 | **20 (bars 501..520)** | **521** |

(The subnormal row resumes at 521 like the rest: `docs/measure_bocpd.py` scans for
`first_resumed` from the end of the actual NaN run rather than from bar 500 itself, since bar 500
is not NaN in that one case — see the asymmetry below.)

For NaN/zero/negative/infinite, `close[500]` itself fails the close-level guard, so BOTH `r_500`
(reads it as the later price) and `r_501` (reads it as the earlier price) are invalid — two
resets back to back, so warm-up only truly starts at `r_502`, reaching 20 at bar 521.

The **subnormal** case is different, and was specifically checked for because it is the asymmetry
this fork already hit once before on `rough_vol_120`: a subnormal close is finite and positive, so
`r_500` (subnormal / a normal previous close) is *itself a finite, if extreme, return* — not a
reset. Measured directly: `BOCPD_P5` at bar 500 is **not NaN**, and its value is **> 0.999**
(printed exactly: `0.9999999999999982`) — an enormous standardised residual correctly collapses
the posterior onto "a change just happened," which is precisely the semantics `BOCPD_P5` is for.
It is `r_501` (a normal close divided by the subnormal one) that overflows to `+-inf`, so the
single reset lands one bar LATER than the other four cases — only 20 NaN bars (501..520) — but
resumes at the *same* bar, 521, as the others. Pinned by
`tests/test_bocpd.py::test_a_subnormal_close_is_a_different_asymmetric_case`.

## Gate E — attribution

Run by the launcher (private Backtesting repo's `gate_e_overlap.py`, 89 frozen BIST frames,
687-comparator set), recorded here from
`{runs}/20261206-040759-455/gatee/is455-bocpd-dc22281a/overlap_max.csv` and `meta.json`:

| column | max \|ρ\| | against | n | per-frame max median \|ρ\| | per-frame max median against | verdict |
|---|---|---|---|---|---|---|
| `BOCPD_P5` | 0.2294 | `THERMO_pct` (manifest) | 397,069 | 0.2226 | `thermo_THERMOl_20_2_0.5` | **SHIP** |
| `BOCPD_RL` | 0.1770 | `ZIGZAG` (compute_all) | 33,594 | 0.1936 | `ZIGZAG` | **SHIP** |

Both well under the SHIP line (`< 0.76`). 89 frames, 398,849 pooled bars (`meta.json`'s
`pooled_bars`), 397,069 of them overlapping for `BOCPD_P5` (`BOCPD_RL`'s own `n` is 33,594
because `ZIGZAG` itself is sparse — only that many bars have a non-NaN `ZIGZAG` to compare
against). Ledger recorded 2026-12-06 via `python docs/gate_e_ledger.py record`.

### Conditional bound on the issue's three named comparators (`CUSUM_100`, `LEVELSHIFTIDX_100`, `KPSS_100`)

Neither name appears in `top25.csv` (the 25 strongest of the 687 comparators per column), so each
of the three is weaker than `top25.csv`'s own weakest-listed entry for that column — not a
measured ρ, a conditional bound from the artifacts the launcher produced:

| column | bound on \|ρ\| | from |
|---|---|---|
| `BOCPD_P5` | < 0.1130 | `top25.csv`'s weakest row, `VOL_SPIKE_2X_BULL` 0.1130 (compute_all) |
| `BOCPD_RL` | < 0.1663 | `top25.csv`'s weakest row, `FIB_S2` 0.1663 (compute_all) |

(Looser, per-set context from `overlap_max.csv`: `max_abs_rho_compute_all` 0.1502 / 0.1770,
`max_abs_rho_manifest` 0.2294 / 0.1278 — which set the launcher's comparator sweep actually puts
`CUSUM_100`/`LEVELSHIFTIDX_100`/`KPSS_100` in is not recorded in any artifact in this worktree, so
this is context, not a claim about either of them.)

**NOT Gate E** — `cusum`, `level_shift_idx` and `kpss` all ship in this fork, so the actual ρ is
measured directly here on three synthetic 1,500-bar GBM walks (`python docs/measure_bocpd.py`,
`comparator_rho()`), not deferred:

| comparator | BOCPD_P5 seed 1 | seed 2 | seed 3 | BOCPD_RL seed 1 | seed 2 | seed 3 |
|---|---|---|---|---|---|---|
| `CUSUM_100` | 0.0821 | 0.0323 | 0.0503 | 0.1071 | −0.0568 | −0.1814 |
| `LEVELSHIFTIDX_100` | 0.0815 | 0.0754 | −0.0229 | 0.1570 | −0.0310 | −0.1541 |
| `KPSS_100` | −0.1434 | −0.0184 | −0.1315 | −0.1986 | −0.0386 | −0.1287 |

(n=1,400 for `CUSUM_100`, 1,401 for `LEVELSHIFTIDX_100`/`KPSS_100` on each seed — `cusum`'s
`length+1`-bar window costs one more leading NaN.) All eighteen values are far under 0.76; the
synthetic walk is not the 89 BIST frames, so this corroborates the conditional bound above rather
than replacing it.

## Gate F — suites

Porting session, 2026-12-06, before the Gate E row existed (`GATE_E_PENDING_OK` unset, so the
owed row failed rather than skipped):

    python -m pytest -q tests/test_bocpd.py tests/test_readme_counts.py \
        tests/test_altport2_ports.py tests/test_wiring_accessors.py tests/test_ml_companions.py \
        tests/test_gate_e_ledger.py tests/test_pine_coverage_csv.py \
        tests/test_prose_counts_match_the_csvs.py

→ **1 failed, 2201 passed, 7 skipped.** The one failure is
`test_gate_e_ledger.py::test_every_indicator_that_needs_a_row_has_one`, reporting
`['bocpd', 'ovlp']`: `ovlp` was already owed before this branch (per `rough_vol_120`'s receipt),
and `bocpd` is the row this port owes — expected at this point, not a regression.

Receipt session, 2026-12-06, after the launcher's Gate E run and `python docs/gate_e_ledger.py
record` (same command):

→ **1 failed, 2201 passed, 7 skipped.** The one failure is the same test, now reporting only
`['ovlp']` — `bocpd`'s row is recorded (both columns SHIP, see Gate E above) and no longer
missing; `ovlp` is unrelated to this port (pre-existing, per `rough_vol_120`'s receipt) and is not
in this session's remit to fix.

Review-fix session, 2026-12-06, same command plus `tests/test_public_hygiene.py` (the absolute-path
finding below):

    python -m pytest -q tests/test_bocpd.py tests/test_readme_counts.py \
        tests/test_altport2_ports.py tests/test_wiring_accessors.py tests/test_ml_companions.py \
        tests/test_gate_e_ledger.py tests/test_pine_coverage_csv.py \
        tests/test_prose_counts_match_the_csvs.py tests/test_public_hygiene.py

→ **1 failed, 2215 passed, 7 skipped.** Same single expected failure (`['ovlp']`);
`test_public_hygiene.py::test_no_absolute_local_paths_in_tracked_text` passes now that the Gate E
section uses `{runs}` instead of this session's absolute `/home/` path.

CPU-feature variant (`AVX512F AVX512_SKX AVX2 FMA3` disabled, standing in for a GitHub runner
without AVX-512; measured still-enabled set: `SSSE3, SSE41, POPCNT, SSE42, AVX, F16C, AVX512CD,
AVX512_CLX, AVX512_CNL, AVX512_ICL`):

    python docs/measure_bocpd_cpu.py

→ **19 passed** (the whole of `tests/test_bocpd.py`).

Whole suites: run by issue-solver in clean worktrees (see the PR body).

## Wiring

| # | touch point | state |
|---|---|---|
| 1 | `pandas_ta/statistics/bocpd.py` | added |
| 2 | `pandas_ta/statistics/__init__.py` | exported |
| 3 | `Category["statistics"]` in `pandas_ta/__init__.py` | registered |
| 4 | `pandas_ta/core.py` | `df.ta.bocpd(offset)` |
| 5 | `tests/test_bocpd.py` | 19 tests, three Gate B mutant tests (none a rolling `center=True` — a sequential loop has different look-ahead shapes), a Gate D scale test and a real-tie regression test among them |

Counters, re-read from the package by `docs/measure_bocpd.py`'s wiring section rather than
incremented by hand: `Category` total **458**, `statistics` **106** (both already include this
port — the prior counts are not retyped, per #331). `docs/IndicatorDictionary.md` regenerated:
`bocpd` row added (both columns tagged `SF`, warm-up 20), and added to the "every column is
SF/BIN/ORD — no transformation needed" list. No ML companion: both outputs are already
scale-free and dimensionless (RSI precedent, `docs/MLCompanionContract.md`).

Gate E ledger: **recorded** 2026-12-06, both columns SHIP (see Gate E above).

## Recommendation

**Gates A–F through; both columns SHIP** (max |ρ| 0.2294 `BOCPD_P5` vs `THERMO_pct`, 0.1770
`BOCPD_RL` vs `ZIGZAG`, both well under the 0.76 line). Supporting measurements from this
porting session:

* the formula matches the issue's own closed-form statement exactly (the first-observation
  posterior is `[logH, logS]` to within `9e-16`, independent of the observed return) and an
  independent scalar-Python-and-lists re-implementation (max |diff| 1.75e-14 on `BOCPD_P5`,
  bit-exact on `BOCPD_RL`, 1,480 bars);
* causal (0/26 leaks on a 1,500-bar sweep; three independently-live mutants, including a new
  sequential-loop-specific back-dating shape, each caught 26/26);
* exactly scale-free at ×8/×64 (1,480/1,480 bit-identical on both columns) and tolerance-close at
  ×10/×3.7;
* the reset rule was checked against an asymmetric edge case (a subnormal close) and caught the
  same one-sided-overflow pattern this fork already hit on `rough_vol_120` — the module handles it
  correctly (a 20- vs 21-bar NaN run, both resuming at the same bar), now pinned as a regression
  test rather than discovered again later.

Gate E ran against the 89 frozen BIST frames: both columns SHIP (see Gate E above, including the
conditional bound and the synthetic measurement against `CUSUM_100` / `LEVELSHIFTIDX_100` /
`KPSS_100` specifically).
