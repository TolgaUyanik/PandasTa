# Manifest — RACHEV-252 port (issue #472)

## Task

> RACHEV-252: port the indicator of issue #472 through Gates A-D, the wiring, the tests and
> `docs/<Name>Measured.md`, per the issue and the rules in the session system prompt (the
> average of the best alpha-fraction of returns divided by the size of the average of the
> worst beta-fraction, over a rolling window; above 1 = heavier right tail). Gate E and the
> whole suites are run by the launcher afterwards.

Single free-form task, taken as given (Mode C Phase 1 step 1).

## Clarifications (Phase 2)

No AskUserQuestion round was run — none needed; the issue + CLAUDE.md fully specify the
formula, parameters, NaN rules, and gate scope. One conservative reading is logged as an
ASSUMPTION rather than asked:

- **ASSUMPTION**: the issue's "Also report rho against `IEASYM_260_2.0`, `TS_Q05_60` and
  `TS_KURT_60`" is satisfied here as a disclosed SYNTHETIC proxy correlation (one GBM walk),
  not the real 89-frame Gate E run — the private harness (`gate_e_overlap.py`) is
  owner-only and unavailable in this worktree, and the session rules forbid running Gate E.
  The real figures land when the launcher's Gate E run is recorded. Smaller-scope reading:
  report what is measurable now, label it clearly as not-Gate-E, defer the rest.

## Execution map

Single task, overlapping/sequential file scope (one indicator's five wiring touch points +
tests + two docs scripts + one receipt) — main thread, in dependency order (scaffold →
implement → test → measure → docs → receipt). No parallel lane; nothing to isolate with a
worktree.

## Files touched

- `pandas_ta/statistics/rachev.py` (new)
- `pandas_ta/statistics/__init__.py` (one import line)
- `pandas_ta/__init__.py` (one `Category["statistics"]` line)
- `pandas_ta/core.py` (one `df.ta.rachev()` accessor)
- `tests/test_rachev.py` (new, 13 tests)
- `docs/IndicatorDictionary.md` (regenerated: 2 lines added)
- `docs/measure_rachev.py` (new)
- `docs/measure_rachev_cpu.py` (new)
- `docs/RachevMeasured.md` (new, the receipt)

## Verification run (before review)

```
python -m pytest -q tests/test_rachev.py tests/test_readme_counts.py tests/test_altport2_ports.py \
    tests/test_wiring_accessors.py tests/test_ml_companions.py tests/test_gate_e_ledger.py \
    tests/test_pine_coverage_csv.py tests/test_prose_counts_match_the_csvs.py
```
2056 passed, 1 failed, 7 skipped. The one failure,
`test_gate_e_ledger.py::test_every_indicator_that_needs_a_row_has_one`, is expected per the
session rules (Gate E row owed until the launcher runs it) — not a finding.

```
python docs/measure_rachev_cpu.py
```
13 passed with `AVX512F AVX512_SKX AVX2 FMA3` confirmed disabled.
