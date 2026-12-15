# Task 01 — corrdim-100

## Implementation summary

Ported the Grassberger-Procaccia correlation dimension indicator (issue #450, CORRDIM-100)
into `pandas_ta/statistics/corrdim_100.py`:

- `r_t = ln(close_t / close_(t-1))`, window of 100 returns (101 closes), `sd = std(w, ddof=1)`.
- Delay embedding `y_i = [w_i, w_(i+1), w_(i+2), w_(i+3)]`, `n = 97` vectors (`emb_dim=4`,
  `lag=1` — encoded as contiguity, not a separate variable).
- 55 radii `r_k = 0.1·sd·1.03^k`, `k = 0..54`.
- `C(r_k) = 2·(ordered-pair count ≤ r_k) / (n·(n-1))`, radii with `C = 0` dropped, OLS slope
  of `ln C(r)` on `ln r`, NaN if fewer than 2 radii survive.
- No tunable keyword beyond `offset`/`**kwargs` — every parameter is fixed by the issue, so
  the column name is the fixed literal `CORRDIM_100`. Logged as an ASSUMPTION in
  `00-manifest.md`.
- Bars processed in chunks of 200 (`CHUNK`) to bound the O(n²·m) pairwise-distance memory,
  per the issue's own cost note.

Wiring: `pandas_ta/statistics/__init__.py` (import), `pandas_ta/__init__.py`
(`Category["statistics"]`), `pandas_ta/core.py` (accessor in the `# Statistics` section).

Tests: `tests/test_corrdim_100.py` — causality (future-perturbation sweep + `importlib`/`exec`
mutant), scale-free (×8/×64 bit-identical, ×10/×3.7 tolerance), reachability floor,
flat-window NaN, too-short-input `None`, and the issue's qualitative noise-vs-structure claim.

Measurement scripts: `docs/measure_corrdim_100.py` (Gate C/D numbers, proxy ρ against
`TS_KURT_60` / `TS_PERMENT_20_3`), `docs/measure_corrdim_100_cpu.py` (CPU-variant check —
subprocess-based wrapper since `NPY_DISABLE_CPU_FEATURES` must be set before numpy's first
import).

Receipt: `docs/Corrdim100Measured.md` — Gates A/B/D cleared, Gate C synthetic-only (owed),
Gate E marked PENDING (launcher-only), Gate F records only the commands run here.

⚠ Frozen as of this 2026-12-01 Mode C run: Gate C's real-data counts and Gate E's SHIP
verdict (0.1693 vs `Pct_Up_Days_63`) were recorded afterward, in commits
`acff0e7`/`e2df2b9` — see `docs/Corrdim100Measured.md` for current state.

Verification commands run this session:
```
python -m pytest -q tests/test_corrdim_100.py tests/test_readme_counts.py \
  tests/test_altport2_ports.py tests/test_wiring_accessors.py \
  tests/test_ml_companions.py tests/test_gate_e_ledger.py \
  tests/test_pine_coverage_csv.py tests/test_prose_counts_match_the_csvs.py
```
→ 1 failed (expected: `test_every_indicator_that_needs_a_row_has_one`, no ledger row yet),
1828 passed, 7 skipped.
```
python docs/measure_corrdim_100_cpu.py
```
→ `NPY_DISABLE_CPU_FEATURES="AVX512F AVX512_SKX AVX2 FMA3"` (all four present on this CPU),
13/13 passed under the restricted build.

## Review round 1

```
VERDICT: REVISE
FINDINGS:
  - severity: MAJOR
    location: pandas_ta/statistics/corrdim_100.py:37 and :163; docs/Corrdim100Measured.md:100-101
    problem:  `CHUNK = 200` in the code, but the module's own Cost docstring says "Bars are processed in chunks of 100 (`CHUNK`)" and the receipt repeats the same wrong number ("The module batches bars in chunks of 100 for the distance step"). You named the variable in your own prose and then quoted the wrong value for it -- twice, in two different files that are supposed to be the audit trail. That is exactly the "count claim not re-derivable from the diff" failure mode this review exists to catch, and nobody checking your work against the source would land on 100.
    fix:      Change both occurrences to "chunks of 200" (or drop the number and just say "`CHUNK`"), so the docstring and the receipt match the actual constant on line 37.
  - severity: MINOR
    location: tests/test_corrdim_100.py:9
    problem:  The module docstring claims causality is swept "over 31 offsets," but `OFFSETS = range(150, 580, 15)` is 29 values, and `docs/Corrdim100Measured.md` correctly says "29-offset" in the Gate B row. One of your own two numbers is wrong, and it's the one in the file whose whole job is to state what's pinned.
    fix:      Change line 9 to "over 29 offsets" to match `len(OFFSETS)` and the receipt.
  - severity: NIT
    location: pandas_ta/statistics/corrdim_100.py:23
    problem:  `N_PAIRS` is computed at import time and never read by any runtime code -- only cited in comments on lines 35, 52, 53.
    fix:      Either use `N_PAIRS` in an assertion (e.g. `assert dist.shape[1] == N_PAIRS`) or drop it and inline the comment's number, so there's no dead module-level constant sitting next to the ones that matter.
SUMMARY: The arithmetic is right and I checked all of it by hand and by running it -- the radius grid, the 2x/n(n-1) conversion, the OLS orientation, the causality mutant, the scale-free claim, every number in the receipt reproduces exactly against `docs/measure_corrdim_100.py` and the pinned pytest run (1 failed as expected, 1828 passed, 7 skipped, 13/13 in the port's own module). Wiring is clean across all five touch points. But you shipped a docstring and a receipt that both lie about your own `CHUNK` constant, and a test-file comment that can't count its own `range()`. Fix the CHUNK number in both files and the offset count, then it's acceptable. Barely.
```

## Fixes applied (round 1 → round 2)

1. `pandas_ta/statistics/corrdim_100.py`: "chunks of 100" → "chunks of 200" in the Cost
   docstring.
2. `docs/Corrdim100Measured.md`: "batches bars in chunks of 100" → "chunks of 200" in the
   Cost section.
3. `tests/test_corrdim_100.py`: module docstring "over 31 offsets" → "over 29 offsets".
4. (NIT) `pandas_ta/statistics/corrdim_100.py`, `_corrdim_slopes`: added
   `assert dist.shape[1] == N_PAIRS` so the constant is read, not just quoted in comments.

Re-ran `python -m pytest -q tests/test_corrdim_100.py` after the edits: 13 passed.

## Review round 2

```
VERDICT: PASS
FINDINGS:
SUMMARY: The three claimed textual fixes are real and verified by hand-arithmetic, not just trusted: CHUNK=200 now agrees everywhere it's quoted, 29 offsets is the actual range() length and matches the docstring, and the N_PAIRS assert is wired into `_corrdim_slopes` without being able to fire on the correct path. The Gate A formula lines are untouched. No second stale-number instance surfaced after re-reading all three files end to end, and the test suite passes 13/13. The N_PAIRS assert is a tautology dressed up as a guard -- if you wanted it to mean anything you'd assert something it could actually fail, like `dist.shape == (windows.shape[0], N_PAIRS)` checked against an independently computed pair count -- but that's a style gripe, not grounds to send this back twice for the same NIT.
```

## Status: PASS (round 2 of max 3)

## Pre-push gate, round 2 of 3 (separate from the rounds above — a later session's review)

A fresh pre-push gate reviewer (not this file's round 1/2) ran against HEAD `e2df2b9` and
returned REVISE with one MAJOR (Gate A has no evidence) and six MINOR/NIT findings.

Fixed:
- **MAJOR** — added two Gate A tests to `tests/test_corrdim_100.py`:
  `test_hand_built_trend_window_matches_closed_form` (a 100-return arithmetic window whose
  pairwise embedded-vector distances have the closed form `2·d·|i−j|`, matched to the
  module at `abs=1e-9`) and `test_oracle_matches_the_module_over_several_bars` (a
  brute-force double-loop oracle, matched bar-by-bar over 23 bars at `abs=1e-12`). Neither
  shares code with `_corrdim_slopes`. Rewrote the Gate A row and added a "Scale-free,
  precisely" section in `docs/Corrdim100Measured.md`.
- **MINOR** — `tests/test_corrdim_100.py` module docstring: added a Gate A bullet.
- **MINOR** — `docs/Corrdim100Measured.md`/the three `docs/reviews/auto-2026-12-01-
  corrdim-100/*.md` files: added dated notes marking the Gate C/E ASSUMPTIONs as frozen at
  the 2026-12-01 Mode C run, since current state is in `Corrdim100Measured.md`.
- **MINOR** — `docs/Corrdim100Measured.md`: replaced the three `≈0` cells with the actual
  printed value `-0.0000` and a one-clause explanation (OLS over 55 near-collinear points
  on a near-pure-noise window can land a hair either side of flat).
- **NIT** — `tests/test_corrdim_100.py`: dropped the unused `import sys`.

Declined, with reasons recorded in `docs/Corrdim100Measured.md` ("Why some round-2
findings are not fixed here"):
- **MINOR** (nolds-worked-examples parenthetical), **MINOR** (session-local/`macp2_10_30`
  docstring notes), **MINOR** (scale-free mechanism wording), **NIT** (tautological
  `assert dist.shape[1] == N_PAIRS`) — all four ask for edits inside
  `pandas_ta/statistics/corrdim_100.py`. Tried first, then reverted: editing that file
  changes its sha1, and the already-recorded Gate E ledger row
  (`docs/gate_e_ledger.csv`, run `is450-corrdim_100-4df159bd`) pins `module_sha1` against
  the exact committed bytes — `tests/test_gate_e_ledger.py::
  test_row_still_describes_its_module` failed hard (not "owed") on the edited file,
  confirmed by running it locally. Reverted via
  `git restore --source=HEAD --staged --worktree pandas_ta/statistics/corrdim_100.py`.
  Two of the three MINOR findings' substance is relocated into
  `docs/Corrdim100Measured.md` (the nolds fact, the scale-free mechanism split); the third
  (session-local worktree notes / `macp2_10_30` digression) is simply left in place, not
  relocated — neither is a correctness claim worth restating in the receipt. All four,
  including the NIT, are left for whichever receipt session next re-runs Gate E on this
  column and can edit the module and re-record the row together.
  - **MINOR** (`offset`/`fillna` missing from the Args block) — same constraint; the
    missing text is instead stated in `docs/Corrdim100Measured.md`'s opening paragraph.

Verification:
```
python -m pytest -q tests/test_corrdim_100.py tests/test_readme_counts.py \
  tests/test_altport2_ports.py tests/test_wiring_accessors.py \
  tests/test_ml_companions.py tests/test_gate_e_ledger.py \
  tests/test_pine_coverage_csv.py tests/test_prose_counts_match_the_csvs.py
```
→ 1838 passed, 7 skipped (was 1836 passed before this round's two new tests).
```
python docs/measure_corrdim_100_cpu.py
```
→ 15/15 passed under `NPY_DISABLE_CPU_FEATURES="AVX512F AVX512_SKX AVX2 FMA3"`.
