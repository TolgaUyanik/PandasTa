# Task 01 — INCREN-100 (issue #498)

## Implementation log

Scaffolded with `python docs/new_indicator.py statistics incren_100_2_2`. Implemented the
indicator: increments `v_t = ln(close_(t+1)) - ln(close_t)` over a fixed 100-close window (99
increments), words `w_j = (v_j, v_(j+1))` (98 of them, delay 1), each word's own sample sd
(ddof=1) via the closed form `|a-b|/sqrt(2)`, element code `sign(v) * min(q, floor(|v|*q/s_j))`
with `s_j = 0` forcing every size to 0 (the defined symbol `(0,0)`, not NaN), Shannon entropy of
the 25 possible word symbols divided by `(m-1) = 1` (kept as a no-op for formula fidelity).
Wired all five touch points, wrote `tests/test_incren_100_2_2.py` (15 tests),
`docs/measure_incren_100_2_2.py`, `docs/measure_incren_100_2_2_cpu.py`, and
`docs/Incren10022Measured.md`. Regenerated `docs/IndicatorDictionary.md` (one new row, one
shortlist line). Ran the named Gate F subset and the CPU-feature-variant wrapper.

Fixed the scaffold's accessor signature (`core.py`): the scaffolded `incren_100_2_2(self,
length=None, ...)` carried a stray `length` keyword the module itself does not take (every
parameter is fixed by the issue, same defect the DISPEN-100 port's own round 1 log records
against its own scaffold) — corrected before the module was wired in.

Measured the causality mutant's required shift depth directly
(`docs/measure_incren_100_2_2.py`, "Mutant depth probe") rather than assuming the sibling's
two-bar depth would carry over: one bar ahead is caught at 23 of 29 future-perturbation offsets,
two bars at 27, three bars at all 29 — deeper than `dispen_100_2_6`'s two bars — so the shipped
test uses a three-bar shift.

Designed the Gate A hand-built fixture around an exact 49/49 word split (99 increments
alternating LOW/HIGH starting at index 0) rather than reusing `dispen_100_2_6`'s 50/49-style
fixture shape, because the word count here (98, even) splits evenly where `dispen_100_2_6`'s
window (99 returns, 99 vectors, odd) does not — giving the closed form exactly `ln(2)`, confirmed
by `python docs/measure_incren_100_2_2.py` printing `0.6931471805599453`.

Built the constant-return NaN-vs-zero fixture (`test_constant_return_window_is_exactly_zero_not_nan`)
on a power-of-two close ratio (`100.0 * 2.0 ** arange(105)`) rather than `exp(0.001 * t)`, so every
increment is the exact same float bit pattern (`log(2.0)` computed once, reused) and every word's
`s_j` is EXACTLY `0.0`, not a float hair above it — the issue's own rule that a word with `s_j = 0`
reads the defined symbol `(0, 0)`, in contrast to `dispen_100_2_6`'s window-relative sd, which
reads NaN on a flat window instead.

Ran `python -m pytest -q tests/test_incren_100_2_2.py tests/test_readme_counts.py
tests/test_altport2_ports.py tests/test_wiring_accessors.py tests/test_ml_companions.py
tests/test_gate_e_ledger.py tests/test_pine_coverage_csv.py tests/test_prose_counts_match_the_csvs.py`:
2287 passed, 1 failed, 7 skipped. The one failure,
`test_every_indicator_that_needs_a_row_has_one`, lists `['incren_100_2_2', 'ovlp']` — the owed
ledger row (Gate E pending the launcher) plus the pre-existing unrelated `ovlp` gap. Expected,
not a finding, per this session's rules. `python docs/measure_incren_100_2_2_cpu.py`
(`NPY_DISABLE_CPU_FEATURES="AVX512F AVX512_SKX AVX2 FMA3"`): 15 passed, matching the default-CPU
run.

Committed all nine touched/new paths as `9eb608a`.

## Review round 1 — PASS

```
VERDICT: PASS
FINDINGS: none
SUMMARY: This is a clean, correct port -- I re-derived the math by hand (the `s_j = |a-b|/sqrt(2)`
ddof=1 shortcut for a two-value sample sd is algebraically exact; the 49/49 word split in the
hand-built fixture and its `ln(2)` closed form both check out; the pattern-id bijection to 0..24
is exact; the write-back index arithmetic `out[N_INCREMENTS-1:...]` correctly lines up bar `t`
with a window reading only closes `t-99..t`), ran every command the task demanded instead of
trusting the receipt, and every number the receipt and test docstrings claim -- 2287 passed / 1
failed / 7 skipped with the one failure being exactly `['incren_100_2_2', 'ovlp']`, the
mutant-depth table (23/27/29 of 29), the Spearman rho figures, the `ln(2)` fixture value, the
bit-identical and exact-zero scale-free diffs, the CPU-variant 15-passed -- reproduced
bit-for-bit. Wiring is correct at all five touch points, the `Category` list stays sorted, the
`core.py` accessor signature matches the module exactly with no scaffold leftovers, and the
CPU-variant script is a verbatim template match to `dispen_100_2_6`'s with nothing else
diverging. The one subjective call the task asked me to make -- whether the `(m-1)=1` divisor is
dead weight -- I rule it's fine to keep: it's named, commented, and costs nothing. I went looking
hard for a defect given this repo's dominant historical failure mode (unmeasured claims) and
found none; every claim here was actually run, and the numbers match.
```

## Status: PASS (round 1)
