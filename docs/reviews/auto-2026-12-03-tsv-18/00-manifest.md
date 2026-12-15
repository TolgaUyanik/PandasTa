# Manifest — TSV-18 (issue #460)

Mode C, single free-form task, 2026-12-03.

## Task

TSV-18: port the indicator of issue #460 through Gates A-D, the wiring, the
tests and `docs/<Name>Measured.md`, per the issue and the issue-solver
system prompt's rules. Which way volume-weighted price change has pushed
over the last 18 bars: a bounded flow ratio, and the volume-weighted mean
one-bar change as a fraction of close. Gate E and the whole suites are run
by the launcher afterwards.

## Clarification (Phase 2)

None asked (AskUserQuestion unavailable in this headless session; conservative
reading taken and logged here instead, per the issue-solver system prompt).
The issue text fully specifies the formula (`diff_i = close_i - close_(i-1)`,
`TSV_t = SUM(diff_i * volume_i, 18)`, `TSVB_18 = TSV_t / SUM(|diff_i| *
volume_i, 18)`, `TSVM_18 = TSV_t / (SUM(volume_i, 18) * close_t)`), the NaN
rules, and `n = 18`. The only judgment call: the two outputs are shipped as
one `DataFrame`-returning function `tsv(close, volume, length=18)` with
columns `TSVB_18`/`TSVM_18` — the same shape as `kvo` and `maxvol_adv` — the
conservative (smallest-surface) reading of "ship two columns from one
formula", rather than two separate indicator modules (which would also be
over the 3-new-module budget once another port's modules are counted).

## Execution map (Phase 3)

One task, no parallel candidates: main thread (the five wiring touch points
and the receipt are mutually dependent — a subagent lane would not save
anything and would risk a conflicting edit to the same `pandas_ta/__init__.py`
/ `core.py` files a parallel lane would also need to touch).

1. Checked `docs/IndicatorDictionary.md` and grepped `pandas_ta/volume/` for
   `close.diff()` / diff-times-volume products — not a duplicate. The nearest
   shipped column, `efi` (Elder's Force Index), forms the identical product
   `close.diff(drift) * volume` but feeds it into an EMA with no normalising
   denominator (a price-and-volume-scaled level, not a ratio), matching the
   issue's own note that `efi` is "an EMA of the same product".
2. Scaffolded the five wiring touch points with
   `docs/new_indicator.py volume tsv`.
3. Wrote the indicator (`pandas_ta/volume/tsv.py`): `diff = close.diff()`;
   `signed = diff * volume`; three `rolling(length, min_periods=length).sum()`
   calls (`tsv_raw`, `abs_sum`, `vol_sum`). Setting `min_periods` equal to the
   window size is the mechanism that makes a single NaN close or volume
   anywhere in the window blank the whole window's sum — pandas counts only
   non-NaN values toward `min_periods`, so one missing value drops the count
   below the window size and the sum returns NaN instead of silently summing
   the rest. Returns a two-column `DataFrame` (`TSVB_18`, `TSVM_18`), same
   shape as `kvo`/`maxvol_adv`.
4. Wrote `tests/test_tsv.py`: a hand-computed 4-bar check, an independent
   Python-loop reference (plain, non-NaN-skipping sums, so a single NaN
   propagates exactly the way the module's `min_periods` trick is meant to),
   the 18-bar warm-up, the one-NaN-bar window-blanking case, the flat-window
   NaN-not-inf case, the `close_t <= 0` / `SUM(volume) == 0` NaN cases, a
   short-frame `None` return, future-perturbation causality (31 offsets, 0
   leaks) with three one-bar look-ahead mutants each caught at 31/31,
   scale-free under close AND volume scaled together (bit-identical x8/x64,
   tolerance x10/x3.7, the issue's stated invariant — not a close-only scale),
   non-constant columns, and the accessor/`Category` wiring.
5. Wrote `docs/measure_tsv.py` (the receipt's C/D numbers: reach, scale
   tolerance, distinct values, min/max) and ran it.
6. Wrote `docs/measure_tsv_cpu.py` (CPU-feature-disabled rerun, this CPU's
   AVX512F/AVX512_SKX/AVX2/FMA3) and ran it — 19 passed, same as native.
7. Regenerated `docs/IndicatorDictionary.md` — diff adds only the `tsv` row
   and its one shortlist line.
8. Wrote `docs/TsvMeasured.md` (the receipt), Gate E marked
   "pending, run by issue-solver after this session", Gate F recording only
   the named-subset commands run in this worktree. No ledger row added (that
   is a later receipt session's job, after the launcher's Gate E run).
9. Gate 1 — Fletcher reviewer (Explore subagent, read-only): REVISE. One
   MAJOR (`offset`/`fillna` implemented but untested, unlike the reference
   port `maxvol_adv`), one MINOR (the `close_t <= 0` NaN test didn't
   distinguish "gate on the current bar" from "gate on any close in the
   window" — its one negative close sat at the current bar for every row it
   affected), one NIT (Gate A's tier, the weakest of the four per
   `docs/ImplementingAnIndicator.md`, wasn't named in the receipt).
10. Applied all three fixes: added `test_offset_and_fillna` and
    `test_tsvm_gate_is_pointwise_on_close_t_not_the_window` (negative close
    strictly inside the window, not at the current bar); named the Gate A
    tier in `docs/TsvMeasured.md`; re-ran the named subset and the CPU
    wrapper, updating the Gate F counts (1982 passed, up from 1980; 19 CPU
    passes, up from 17).
11. Gate 2 — re-dispatched Fletcher reviewer: PASS, no findings.
