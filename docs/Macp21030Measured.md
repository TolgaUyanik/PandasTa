# Moving Average Projected Crossover 2 (MACP2) — measured (`macp2_10_30`)

A. Solodukhin's projected-crossover price, as given in Perry Kaufman, *Trading Systems and
Methods* (5th ed., Wiley 2013), ch. 8, "Moving Average Projected Crossovers": how far
tomorrow's close would have to move, as a fraction of today's close, for the fast- and
slow-bar SMAs to be equal tomorrow. Kaufman's printed formula is garbled; the shipped
formula is derived fresh from his stated definition (see "The formula, as it was
implemented" below) and has the printed shape. fast=10 and slow=30 are the issue's choice
(#442), not Kaufman's; dividing by close is likewise the issue's scale-free form.

**Status: REVERTED 2026-11-30. Gate E STRUCK (max |ρ| 0.9758 against `PPO`, pooled and
per-frame); the one shipped column is also the only column, so nothing is left to ship.**
`macp2_10_30` is removed from `Category`, `pandas_ta/core.py`, `pandas_ta/trend/__init__.py`,
and the module (`pandas_ta/trend/macp2_10_30.py`) and its tests
(`tests/test_macp2_10_30.py`) are deleted. This file and the ledger row are the receipt.
Read either deleted file with `git show b7a93e6:<path>`, e.g. `git show
b7a93e6:pandas_ta/trend/macp2_10_30.py` and `git show b7a93e6:tests/test_macp2_10_30.py`.

Unlike the three prior measured reverts (`g191_055`, `dickson_ma`, `astoch_er`), the two
measurement scripts (`docs/measure_macp2_10_30.py`, `docs/measure_macp2_10_30_cpu.py`) are
**kept**, even though neither runs to completion today, confirmed by running both:
`docs/measure_macp2_10_30.py` imports the deleted module at its own top level (line 18)
and crashes with `ModuleNotFoundError` before `main()` is ever reached;
`docs/measure_macp2_10_30_cpu.py` has no such import, runs its own numpy CPU-dispatch
setup to completion, and only fails inside `pytest.main(...)`, with a collection error
("file or directory not found: tests/test_macp2_10_30.py") because that test file is
deleted too. They are kept anyway because the module's docstring carried the only other
copy of the derivation and is gone with the module, so the Gate A loop at
`docs/measure_macp2_10_30.py:47-51` (the independent, non-importing re-derivation of
`p_t`) is the one place in the tree that still states the formula as runnable Python,
even though the script around it does not run end to end. "The formula, as it was
implemented" below restates it in prose for a reader who does not want to read source.

Previously shipped (now removed): `pandas_ta/trend/macp2_10_30.py`, one column
`MACP2_<fast>_<slow>` (default `MACP2_10_30`), unbounded. Tests (now removed):
`tests/test_macp2_10_30.py` (13). Numbers below from `python docs/measure_macp2_10_30.py`,
run before the revert. Environment: numpy 1.26.4, pandas (this worktree's pinned version),
Python (this worktree's). Measured 2026-11-30.

## The formula, as it was implemented

    A_t = sum of the last fast-1 closes, bar t included
    B_t = sum of the last slow-1 closes, bar t included
    p_t = (fast * B_t - slow * A_t) / (slow - fast)
    MACP2_<fast>_<slow> = p_t / close_t - 1
    NaN before index slow - 2 (the first bar both A_t and B_t are full)

Derived by setting tomorrow's fast- and slow-bar SMAs equal: `(A_t + p) / fast = (B_t + p)
/ slow`, solved for `p`. Matches the issue's `p_t = (m * B_t - n * A_t) / (n - m)` with
`m = fast`, `n = slow`. Read the implementation and its derivation comment at `git show
b7a93e6:pandas_ta/trend/macp2_10_30.py`; the 13 pinned tests at `git show
b7a93e6:tests/test_macp2_10_30.py`.

## Design decisions not fixed by the issue

The issue fixes the formula and `fast=10, slow=30`; it does not fix whether `fast`/`slow`
stay adjustable kwargs. They are kept adjustable (default 10/30, like every other
length-style indicator in this fork) rather than hard-coded, so the column name is
`MACP2_<fast>_<slow>` and changes with the parameters ("Naming is API", CLAUDE.md).

## Gates

| Gate | Result | Evidence |
|---|---|---|
| A Correctness | pass | derivation cited against the issue's formula (see "The formula, as it was implemented" above; module deleted, read at `git show b7a93e6:pandas_ta/trend/macp2_10_30.py`); matches an independent loop (not importing the module) to 7.5e-15 max abs diff over 300 bars, same NaN mask; hand-computed 5-bar window (`fast=3, slow=5`) matches to 1e-9 |
| B Causality | pass | future-perturbation sweep, 15 offsets, 0 leaks on the real module; two look-ahead mutants (`a_t`, `b_t`, each `.shift(-1)`ed via `importlib`-read source + `exec`, never a hand copy) each proven live, then caught |
| C Reachability | pass (synthetic + real, from the Gate E run) | synthetic: 1,200-bar GBM walk (seed 11): 1,172 of 1,200 fired (warm-up 28 = slow − 2), all 1,172 non-zero, 543 positive / 629 negative, 1,172 distinct, range [−1.6238, 1.7110]. Real data, from this Gate E run: 396,357 of 398,849 pooled bars non-NaN over the 89 frames, 396,342 of those non-zero (15 bars at exactly 0.0). |
| D Scale-free | pass | ×8 / ×64 bit-identical with matching NaN masks (the formula is homogeneous degree 1 in `close`, then divided by `close`); ×10 / ×3.7 max \|abs diff\| 7.8e-15 (test asserts 1e-9 relative); `0 < 1,172 fires < 1,200` and `nunique > 1`, so a constant column cannot pass |
| E Attribution | **STRUCK** — removed | max \|ρ\| 0.9758074843911194 against `PPO` (manifest comparator set), n = 396,357; per-frame max median \|ρ\| 0.9755893244067437 against `PPO`, 89 frames, 100.0% of frames ≥ 0.90 |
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

Run by issue-solver (run `is442-macp2_10_30-e622bc70`, 89 frames, 687 comparators, pooled
bars 398,849, overlap n = 396,357; `meta.json`'s `pandas_ta_src_sha1`
f6e85891e1abe861cc9712bf6fd9cc0dcc801800). Ledger row
recorded 2026-11-30 via `python docs/gate_e_ledger.py record`:

| column | max \|ρ\| | against | n | per-frame max median \|ρ\| | verdict |
|---|---|---|---|---|---|
| `MACP2_10_30` | 0.9758074843911194 | `PPO` (manifest) | 396,357 | 0.9755893244067437 | STRUCK |

CLAUDE.md's bands: STRUCK if pooled \|ρ\| ≥ 0.90 or a top-5 comparator's per-frame median
≥ 0.90. Both hold here (0.9758 pooled, 0.9756 per-frame median, 100.0% of the 89 frames
≥ 0.90), so `MACP2_10_30` is STRUCK. It is also the port's only column, so nothing is left
to ship: reverted per the issue's "measured and reverted" closure.

## Gate F

Commands run this session, in this worktree, after the revert (the port's own test module
no longer exists, so it is dropped from the list):

```
python -m pytest -q tests/test_readme_counts.py tests/test_altport2_ports.py tests/test_wiring_accessors.py tests/test_ml_companions.py tests/test_gate_e_ledger.py tests/test_pine_coverage_csv.py tests/test_prose_counts_match_the_csvs.py
```

Whole suites: run by issue-solver in clean worktrees (see the PR body).
