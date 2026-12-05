# ADNORM-100 — Anderson-Darling normality statistic of 100 log returns

Task text (verbatim, from the invocation): "ADNORM-100: port the indicator of issue #489
through Gates A-D, the wiring, the tests and docs/<Name>Measured.md, per the issue and the
rules in your system prompt (how far the last 100 daily log returns are from a normal
distribution, weighting the whole empirical CDF, so tails, skew and bimodality all raise it
(near 0 = normal-looking).). Gate E and the whole suites are run by the launcher afterwards."

## Execution log

- Scaffolded the five wiring touch points with `python docs/new_indicator.py statistics
  adnorm_100` (module, package export, `Category`, `core.py` accessor, test module stub).
- Found `scipy` is a dev-only dependency (`setup.py` `extras_require["dev"]`; `install_requires`
  is `["pandas", "numpy"]`), so the issue's `scipy.special.ndtr` cannot be imported by shipped
  code (same rule CLAUDE.md states for `talib`). Replaced it with `math.erf` applied elementwise
  via `np.frompyfunc`.
- Wrote `pandas_ta/statistics/adnorm_100.py`: log returns, sliding-window view chunked like
  `arch_lm.py`, sort + standardise + clip + weighted log-CDF sum + small-sample factor, per the
  issue's formula line by line.
- Wrote `tests/test_adnorm_100.py` (19 tests): correctness (independent Python loop,
  `scipy.stats.anderson`-derived oracle, one hand-built 4-point window), causality
  (future-perturbation + write-index mutant), scale-free (x8/x64 bit-identical, x10/x3.7
  tolerance), edge cases (warm-up, flat window, bad close span), non-negativity, wiring.
  - ASSUMPTION: first draft of the scipy oracle test compared `adnorm_100` directly against
    `scipy.stats.anderson(...).statistic` and failed by exactly the small-sample factor
    (`0.0375 * ref` at length 100). Read `inspect.getsource(scipy.stats.anderson)`: that
    function divides the CRITICAL VALUES by the factor rather than multiplying the statistic,
    unlike feets (and this issue). Fixed the test to multiply the oracle by the factor before
    comparing; this is not an ambiguity in the issue, it is scipy's documented internal
    convention, confirmed by reading its source in this environment.
  - ASSUMPTION: the hand-built four-point window test's first draft assumed the chosen returns
    were already standardised (mean 0, sample sd 1) "by construction" -- they were not (ddof=1
    sd of a symmetric ladder is not 1). Fixed by standardising explicitly in the test, matching
    the module.
- Ran `python docs/gen_indicator_dictionary.py docs/IndicatorDictionary.md`: diff is exactly one
  new row plus one new shortlist line, nothing else moved.
- Measured Gate A/C/D numbers and rho against the issue's three named comparators
  (`TS_KURT_60`, `OSAP_RETSKEW_21`, `TS_MEDSKEW_20`) with `docs/measure_adnorm_100.py`, all on
  synthetic data (no real price data in this repo).
- Ran the CPU-feature variant (`NPY_DISABLE_CPU_FEATURES=AVX512F AVX512_SKX AVX2 FMA3`) via
  `docs/measure_adnorm_100_cpu.py`: 19 passed.
- Wrote `docs/AdnormMeasured.md` with every number from these runs.
- Ran the full required subset: `python -m pytest -q tests/test_adnorm_100.py
  tests/test_readme_counts.py tests/test_altport2_ports.py tests/test_wiring_accessors.py
  tests/test_ml_companions.py tests/test_gate_e_ledger.py tests/test_pine_coverage_csv.py
  tests/test_prose_counts_match_the_csvs.py` -- 1 failed (the expected, owed Gate E ledger row),
  2095 passed, 7 skipped.
- Checked `README.md` and `tests/test_altport2_ports.py` for a per-category name list or pinned
  total: neither exists post-#331 (both retyped-count mechanisms were already removed), so
  neither file needed editing for this port.
- Committed: `pandas_ta/statistics/adnorm_100.py`, `pandas_ta/statistics/__init__.py`,
  `pandas_ta/__init__.py`, `pandas_ta/core.py`, `tests/test_adnorm_100.py`,
  `docs/IndicatorDictionary.md`, `docs/AdnormMeasured.md`, `docs/measure_adnorm_100.py`,
  `docs/measure_adnorm_100_cpu.py`.

## Review round 1

```
VERDICT: PASS
FINDINGS:
  - severity: NIT
    location: pandas_ta/statistics/adnorm_100.py:37
    problem:  CHUNK_CELLS = 1 << 16 with a comment that only says "see arch_lm.py" -- arch_lm.py uses 1 << 18. No bug (step = max(1, CHUNK_CELLS // N) stays correct for any N), but the unexplained delta leaves the next person guessing whether it's a deliberate tradeoff for AD's pricier per-row sort or copy-paste drift.
    fix:      Add one clause to the comment: "smaller than arch_lm's 1<<18 because this module's per-row cost is a sort, not a regression -- keeps peak chunk memory comparable."
SUMMARY: This is as clean a port as this reviewer has seen come through this pipeline. The index algebra for the two AD weights is correct and proven against scipy's actual installed source (I read _morestats.py myself -- the "same weight array, logsf reversed" identity scipy uses is algebraically the same split this module does with weights/rweights, confirmed, not merely plausible). The scipy-dev-only substitution of math.erf for scipy.special.ndtr is disclosed in three places (module docstring, public docstring, receipt) and is mathematically exact via Phi(x)=0.5(1+erf(x/sqrt2)), not hand-waved. Every number in docs/AdnormMeasured.md -- the Gate A/D diffs, the rho values, the Gate C range, the Gate F "1 failed, 2095 passed, 7 skipped" -- reproduced to the quoted precision when I re-ran the measure script and the exact named Gate F command myself; nothing in that file is a claim written before it was measured. NaN/sd=0/bad-close edge cases are correct by inspection and covered by tests that aren't vacuous (the mutant is genuinely non-causal and caught at every offset, the independent Python-loop oracle shares no code with the module). The diff touches nothing outside the allowed file list, and all five wiring points landed. The one open item -- the Gate E ledger row -- is owed by design and is correctly not a finding here. That was acceptable. Not barely -- actually acceptable.
```

### Fixes applied
- NIT (CHUNK_CELLS comment) -- expanded the comment to state the reason for the smaller chunk
  size relative to `arch_lm.py` (sort cost vs. regression cost). Not a gated fix (NIT does not
  REVISE), applied as free polish. Re-ran the full required test subset afterward: 1 failed
  (expected, owed ledger row), 2095 passed, 7 skipped -- unchanged.

## Outcome
PASS (round 1)
