# Moving Average Projected Crossover 2 (MACP2) — measured (`macp2_10_30`)

A. Solodukhin's projected-crossover price, as given in Perry Kaufman, *Trading Systems and
Methods* (5th ed., Wiley 2013), ch. 8, "Moving Average Projected Crossovers": how far
tomorrow's close would have to move, as a fraction of today's close, for the fast- and
slow-bar SMAs to be equal tomorrow. Kaufman's printed formula is garbled; the shipped
formula is derived fresh from his stated definition (see the module docstring) and has the
printed shape. fast=10 and slow=30 are the issue's choice (#442), not Kaufman's; dividing
by close is likewise the issue's scale-free form.

**Status: Gates A, B, D cleared; Gate C synthetic only (real-data counts owed); Gate E
PENDING, run by issue-solver after this session.** `macp2_10_30` is in `Category`, so any
`df.ta.strategy()` sweep in the parent repo picks it up.

Shipped: `pandas_ta/trend/macp2_10_30.py`, one column `MACP2_<fast>_<slow>` (default
`MACP2_10_30`), unbounded. Tests: `tests/test_macp2_10_30.py` (13). Numbers:
`python docs/measure_macp2_10_30.py`. Environment: numpy 1.26.4, pandas (this worktree's
pinned version), Python (this worktree's). Measured 2026-11-30.

## Design decisions not fixed by the issue

The issue fixes the formula and `fast=10, slow=30`; it does not fix whether `fast`/`slow`
stay adjustable kwargs. They are kept adjustable (default 10/30, like every other
length-style indicator in this fork) rather than hard-coded, so the column name is
`MACP2_<fast>_<slow>` and changes with the parameters ("Naming is API", CLAUDE.md).

## Gates

| Gate | Result | Evidence |
|---|---|---|
| A Correctness | pass | derivation in the module docstring, cited against the issue's formula; matches an independent loop (not importing the module) to 7.5e-15 max abs diff over 300 bars, same NaN mask; hand-computed 5-bar window (`fast=3, slow=5`) matches to 1e-9 |
| B Causality | pass | future-perturbation sweep, 15 offsets, 0 leaks on the real module; two look-ahead mutants (`a_t`, `b_t`, each `.shift(-1)`ed via `importlib`-read source + `exec`, never a hand copy) each proven live, then caught |
| C Reachability | synthetic only | 1,200-bar GBM walk (seed 11): 1,172 of 1,200 fired (warm-up 28 = slow − 2), all 1,172 non-zero, 543 positive / 629 negative, 1,172 distinct, range [−1.6238, 1.7110]. **Real-data counts owed.** |
| D Scale-free | pass | ×8 / ×64 bit-identical with matching NaN masks (the formula is homogeneous degree 1 in `close`, then divided by `close`); ×10 / ×3.7 max \|abs diff\| 7.8e-15 (test asserts 1e-9 relative); `0 < 1,172 fires < 1,200` and `nunique > 1`, so a constant column cannot pass |
| E Attribution | **PENDING**, run by issue-solver after this session | — |
| F Suites | this repo, listed modules only (below) | — |

## Proxy overlap (NOT Gate E)

Spearman ρ of `MACP2_10_30` on one synthetic GBM walk (σ = 0.02, seed 1), n = 2,962:

| comparator | ρ |
|---|---|
| `SMA_10` | −0.0590 |
| `SMA_30` | 0.0694 |
| `ROC_10` | −0.6052 |
| `SLOPE_10` | −0.5938 |
| `RSI_14` | −0.8066 |
| `CMO_14` | −0.8066 |

CLAUDE.md's Gate E bands (`r3-perframe-0.90`, for reference — this is a proxy, not Gate E):
STRUCK ≥ 0.90, DISCLOSE_GAP 0.80–0.90, DISCLOSE 0.76–0.80, SHIP < 0.76. The 0.8066 proxy
maximum (against `RSI_14`/`CMO_14`, tied) sits just inside the DISCLOSE_GAP band on this one
synthetic walk; Gate E's real 89-frame, 687-comparator run decides. `RSI_14` and `CMO_14`
read the identical ρ here because both are monotone functions of the same up/down-move
ratio over the same 14-bar window on this walk — not verified to hold in general.

## Gate E

Pending, run by issue-solver after this session (per the task's rules override of
CLAUDE.md's gate table: Gate E needs the private Backtesting harness, which this worktree
cannot reach). No ledger row exists yet for `macp2_10_30`; `tests/test_gate_e_ledger.py`
fails on it until the row is recorded, which is expected, not a finding.

## Gate F

Commands run, this session, in this worktree:

```
python -m pytest -q tests/test_macp2_10_30.py tests/test_readme_counts.py tests/test_altport2_ports.py tests/test_wiring_accessors.py tests/test_ml_companions.py tests/test_gate_e_ledger.py tests/test_pine_coverage_csv.py tests/test_prose_counts_match_the_csvs.py
```
→ all passed except `tests/test_gate_e_ledger.py::test_every_indicator_that_needs_a_row_has_one`,
which fails for `macp2_10_30` as expected (no ledger row yet; see Gate E above).

```
python docs/measure_macp2_10_30_cpu.py
```
→ `tests/test_macp2_10_30.py`, 13 of 13 passed, with `NPY_DISABLE_CPU_FEATURES=AVX512F
AVX512_SKX AVX2 FMA3` and those four confirmed disabled (features still enabled on this
machine: SSSE3, SSE41, POPCNT, SSE42, AVX, F16C, AVX512CD, AVX512_CLX, AVX512_CNL,
AVX512_ICL).

Whole suites: run by issue-solver in clean worktrees (see the PR body).

## To close

1. In the parent repo, run `gate_e_overlap.py build --rebuild` then
   `run --module pandas_ta.trend.macp2_10_30 --name macp2_10_30`, then
   `docs/gate_e_ledger.py record <run dir> --measured YYYY-MM-DD` to add the ledger row.
2. Fill Gate C from the real BIST frames instead of the synthetic walk above.
3. Apply CLAUDE.md's Gate E thresholds to the real ρ. On a STRUCK verdict, revert: delete
   the module, export, `Category` entry, accessor and tests, and keep this file as the
   receipt.
4. Run both repos' whole suites.
