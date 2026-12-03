# Manifest — HJORTHMOB-60 (issue #459)

Mode C, single free-form task, 2026-12-03.

## Task

HJORTHMOB-60: port the indicator of issue #459 through Gates A-D, the wiring,
the tests and `docs/<Name>Measured.md`, per the issue and the issue-solver
system prompt's rules. The sd of the per-bar log change divided by the sd of
the log close level over the last 60 returns (high = choppy around a flat
level, low = smooth drift). Gate E and the whole suites are run by the
launcher afterwards.

## Clarification (Phase 2)

None needed — the issue text fully specifies the formula (`v = ln(close)`
over 61 closes, `mobility = sqrt(var(diff(v)) / var(v))`, population
variances, `length = 60`), the output name (`HJORTHMOB_60`), the NaN rule,
and the disclosure ask (rho vs `LEAN_HURST_100_20`). The issue-solver system
prompt fully specifies the Gate E / whole-suite deferral and the file-scope
limits.

## Execution map (Phase 3)

One task, no parallel candidates: main thread (the five wiring touch points
and the receipt are mutually dependent — a subagent lane would not save
anything and would risk a conflicting edit to the same `pandas_ta/__init__.py`
/ `core.py` files a parallel lane would also need to touch).

1. Checked `docs/IndicatorDictionary.md` and the sibling port `hjorthcx_60`
   (issue #454) for a restatement — not a duplicate: `hjorthcx_60`'s `v` is
   log RETURNS; this issue's `v` is the log close LEVEL.
2. Scaffolded the five wiring touch points with
   `docs/new_indicator.py statistics hjorthmob_60`.
3. Design check (`docs/measure_hjorthmob_60.py design`): a plain `log(close)`
   rolling variance is NOT bit-identical under a x8 price rescale (0/1,440
   bit-equal); anchoring to one of the series' own closes before the
   logarithm IS (1,440/1,440), and is far cheaper than a per-window anchor
   (22 MB vs 803 MB at 400,000 bars). Chose the single-anchor spelling.
4. Wrote the indicator (`pandas_ta/statistics/hjorthmob_60.py`), fixing the
   scaffold's naive column-name template (`HJORTHMOB_60_{length}` ->
   `HJORTHMOB_{length}`, matching the sibling port's convention).
5. Wrote `tests/test_hjorthmob_60.py` (mutant Gate B, scale-free Gate D,
   reachability Gate C, the trending-window identity the issue states, the
   LEAN_HURST_100_20 disclosure, NaN rules including the anchor-position
   edge case, wiring).
6. Wrote `docs/measure_hjorthmob_60.py` (design, Gate A-D, disclosure,
   guards, cost) and ran it.
7. Wrote `docs/measure_hjorthmob_60_cpu.py` (CPU-feature-disabled rerun) and
   ran it — caught a real finding (an exact-count assertion that moved by 1
   under a different SIMD kernel set) and fixed it; see
   `docs/HjorthMob60Measured.md`'s "CPU check" section.
8. Regenerated `docs/IndicatorDictionary.md`.
9. Wrote `docs/HjorthMob60Measured.md` (the receipt), Gate E section marked
   pending per the issue-solver rules, Gate F recording only the commands run
   in this worktree.
10. Gate with a Fletcher reviewer (Explore subagent, read-only).
