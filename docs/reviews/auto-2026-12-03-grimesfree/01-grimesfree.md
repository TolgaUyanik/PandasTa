# Task 01 — GRIMESFREE

## Implementation summary

Scaffolded with `python docs/new_indicator.py volatility grimesfree`, then:

- `pandas_ta/volatility/grimesfree.py`: `mid = ema(close, length)` (reuses the fork's own
  `pandas_ta.overlap.ema.ema`, imported from its submodule); `atr = true_range(high, low,
  close).rolling(length, min_periods=length).mean()` (reuses `true_range`, writes a NEW simple
  mean instead of the fork's smoothed `atr()`, per the issue's explicit instruction); strict
  `low > mid + band` / `high < mid - band` comparisons via `np.where`; NaN masked wherever
  `mid.isna() | atr.isna()`. Column name `GRIMESFREE_{length}_{scalar}` always (both params).
- Fixed the scaffold's `core.py` accessor (it defaulted to a `close`-only signature matching the
  generic template) to the real `high`/`low`/`close`/`length`/`scalar` signature.
- `tests/test_grimesfree.py` (11 tests): returns-a-Series, Gate B causality (future-perturbation +
  `.shift(-1)` mutant), Gate D scale-free (bit-identical x8/x64; bounded-mismatch x10/x3.7),
  both-signs-reachable, first-defined-bar-is-index-20, Gate A hand-rolled Python loop (no
  `rolling`/`ewm`), strict-comparison-at-the-self-consistent-tie-point, naming.
- `docs/measure_grimesfree.py` and `docs/measure_grimesfree_cpu.py`: reproduce every receipt
  number, including the CPU-feature-disabled variant (`NPY_DISABLE_CPU_FEATURES="AVX512F
  AVX512_SKX AVX2 FMA3"`).
- `docs/IndicatorDictionary.md` regenerated (one row + one shortlist line).
- `docs/GrimesfreeMeasured.md`: Gates A-D with measured numbers, Gate E marked "pending, run by
  issue-solver after this session" per the issue-solver's own rules, Gate F recording only the
  named test command's actual result (2,014 passed, 7 skipped, 1 failed — the expected
  Gate-E-ledger-owed failure).

Named test command run before the gate: `python -m pytest -q tests/test_grimesfree.py
tests/test_readme_counts.py tests/test_altport2_ports.py tests/test_wiring_accessors.py
tests/test_ml_companions.py tests/test_gate_e_ledger.py tests/test_pine_coverage_csv.py
tests/test_prose_counts_match_the_csvs.py` -> 2,014 passed, 7 skipped, 1 failed (expected).

Committed as `1dbd3e8` before the gate below.

## Assumptions (see 00-manifest.md for the full list and reasoning)

1. Column name always encodes both parameters.
2. `ATR(20)` is a new simple rolling mean, not the fork's `atr()`.
3. `EMA` reuses the fork's existing `ema()` unmodified.
4. Gate A source kind is "paper or book" (weakest of the four), disclosed as such.

## Review round 1 (Fletcher, `/brutally-honest-review` Mode C gate)

VERDICT: PASS

FINDINGS:
  - severity: MINOR
    location: tests/test_grimesfree.py:110-124 (`test_gate_d_is_near_identical_at_other_positive_scales`)
    problem:  The `<= 2` differing-bars tolerance at x10/x3.7 is inherited from the `smc_sweep`
      precedent without re-deriving why 2 (vs. 1, or 0) is the right bound for this fixture's size
      (580 defined bars). Measured reality is 0/580 at every run; a discrete flag has no continuous
      tolerance to apply, but the magic number "2" is asserted, not justified.
    fix:      Add one sentence deriving or disclosing the bound's origin.
    outcome:  skipped — MINOR, does not gate a PASS verdict per the skill's own rule (any CRITICAL
      or MAJOR -> REVISE; clean or only MINOR/NIT -> PASS). Not applied in this run; left for a
      future round if one is ever needed.
  - severity: NIT
    location: docs/GrimesfreeMeasured.md:93-103 (Gate B section)
    problem:  "a `.shift(-1)` mutant can never leak more than 1 bar by construction" reads as a
      general law though it is scoped correctly to this mutant shape.
    fix:      No action required (reviewer's own assessment).
    outcome:  no_change_needed

SUMMARY (quoted verbatim from the reviewer): "This is a clean, disciplined port — rare enough that
it deserves to be said plainly. Gate A's math is exactly the issue's formula: I re-derived the
`max(H,C)-min(L,C)` ↔ three-term-max TR identity by hand across all three orderings of C relative
to [L,H] and the docstring's claim holds in every case, not just the two it bothered to spell out.
The EMA reuse, the from-scratch simple-mean ATR (correctly NOT the fork's `atr()`), the same-bar
band inclusion, and the strict comparisons all match the issue's "Definition" section line for
line, and the hand-rolled Gate A loop independently reproduces the module bit-for-bit, NaN mask
included. The mutant test genuinely catches a non-causal rewrite (0 bars leaked for real, >=1 for
the mutant, verified by running it myself, not trusting the receipt). Wiring is complete and
correctly ordered at all five touch points, the accessor signature matches the real
high/low/close/length/scalar signature (not a close-only scaffold leftover), and both import
footguns (cross-package `ema`, same-package `true_range`) are avoided by importing from the
submodule, exactly per CLAUDE.md's "Known breaks" note. Every number in the receipt was
independently reproduced by me running `docs/measure_grimesfree.py` and
`docs/measure_grimesfree_cpu.py` from scratch — the Gate A/B/C/D figures, the ten-seed range
(14-118 / 25-75), and the CPU-feature-disabled parity all came back identical to what's written,
so nothing here is an invented or pre-measurement claim. The named pytest subset ran exactly as
claimed: 2014 passed, 7 skipped, 1 failed, and that one failure is the expected, not-a-finding Gate
E ledger debt. The IndicatorDictionary diff is exactly one row plus one shortlist line,
alphabetically placed. The two items above are a non-blocking tolerance-justification nit and a
scoped-but-strongly-worded sentence that turns out to be true — neither rises to MAJOR. Ship it."

## Status: DONE
