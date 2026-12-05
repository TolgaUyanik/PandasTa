# Batch task execution manifest — ATTEN-100

Run folder: `docs/reviews/auto-2026-12-05-atten-100/`

## Phase 1 — Select

One task (free-form, from the issue-solver harness invocation):

| id | scope | source |
|---|---|---|
| ATTEN-100 | Port issue #490 (Attention Entropy of swing-interval spacings over 100 log closes) through Gates A–D, wiring, tests and `docs/AttenMeasured.md`, per the issue body and the session's system-prompt rules (Gate E deferred to the launcher, no whole-suite run). | issue #490 body + session system prompt |

## Phase 2 — Clarify

No gaps found: the issue body states the full formula (extrema rule, flat-top midpoint
convention, all four spacing sets, the NaN rules, the no-look-ahead requirement and the
vectorisation hints), the fixed parameter (`length=100`, no other free parameter), the required
rho comparators (`TFZEROCROSS_20`, `TS_PEAKS_20_2`, `ENTLZ_20`), and the done condition. The
system prompt fixes Gate E/F handling (owed to the launcher) and the allowed file list. No
AskUserQuestion round was needed.

ASSUMPTION (conservative reading, smaller scope): "no free parameter" is read the same way this
fork already reads it for `adnorm_100`, `lyapr_100` and every other `_NNN`-suffixed statistics
port — the window length itself stays an overridable argument (defaulting to the issue's 100),
and "no free parameter" means no OTHER internal constant is tunable. The alternative (hard-coding
`length` with no override at all) would break this fork's own `length`/`offset`/`fillna`
three-call-style convention for no benefit the issue asks for, so the narrower reading (no override
at all) was rejected as a bigger behavioural change, not a smaller one.

## Phase 3 — Plan execution

Single task, main-thread (needs the full session's judgment to read and implement the issue's
math and the repo's porting conventions — not parallelisable, no overlapping-scope concern since
nothing else touches these files concurrently).

## Execution log

Implemented on the main thread:
- `pandas_ta/statistics/atten_100.py` — the indicator (Gates A–D in the module docstring).
- `pandas_ta/statistics/__init__.py`, `pandas_ta/__init__.py` (`Category`), `pandas_ta/core.py` —
  the three remaining wiring touch points.
- `tests/test_atten_100.py` — 19 tests (independent-loop oracle, `scipy.signal.find_peaks`
  cross-check, hand-built flat-top window, causality incl. a mutant, scale-free incl. a
  non-rescale monotone transform, edge cases, wiring).
- `docs/measure_atten_100.py`, `docs/measure_atten_100_cpu.py` — the measurement scripts.
- `docs/AttenMeasured.md` — the receipt (Gate E marked pending per the session's rules).
- `docs/IndicatorDictionary.md` — regenerated via `python docs/gen_indicator_dictionary.py`.

Verification run:

    python -m pytest -q tests/test_atten_100.py tests/test_readme_counts.py \
        tests/test_altport2_ports.py tests/test_wiring_accessors.py \
        tests/test_ml_companions.py tests/test_gate_e_ledger.py \
        tests/test_pine_coverage_csv.py tests/test_prose_counts_match_the_csvs.py

Result: 1 failed (`test_every_indicator_that_needs_a_row_has_one`, expected — the Gate E row is
owed), 2103 passed, 7 skipped. `python docs/measure_atten_100_cpu.py` (numpy AVX-512/AVX2/FMA3
disabled): 19 passed.

## Gate

See `01-atten-100.md` for the Fletcher reviewer's verdict and rounds.
