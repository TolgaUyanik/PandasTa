# Brutally Honest Review — vshk (issue #671)

**Date:** 2026-12-20
**Target:** `docs/IndicatorDictionary.md`, `pandas_ta/__init__.py`, `pandas_ta/core.py`, `pandas_ta/volatility/__init__.py` (diffs); `docs/VshkMeasured.md`, `docs/measure_vshk.py`, `pandas_ta/volatility/vshk.py`, `tests/test_vshk.py`
**Type:** code
**Verdict:** REVISE

Mode A, one fresh read-only reviewer subagent. Findings are the reviewer's own words. Nothing was fixed.

## Findings

### MAJOR

- **docs/VshkMeasured.md:48-58 ("Overlap screen, synthetic") and docs/measure_vshk.py:68** — The acceptance criteria require every number in the receipt to be reproducible by `docs/measure_vshk.py`. The script has only the sections env, A, B, C and D and prints no rho. The whole overlap section is therefore unbacked: 852 columns, 14 frames, 922 zero-change closes, 58 columns without a usable rho, J_DAMIANI 0.7647, WAVEPM 0.7450, RD_STD_RATIO 0.7025, and 0.9563 / 0.9336 for the rolling-std form. It also includes the two figures the issue explicitly asked for, `VOLVOL_20_14` 0.5188 and `SHOCKVR_60_30` 0.4326. The receipt admits the sweep script was a throw-away under `/tmp`, yet line 5 says "reproduce with `python docs/measure_vshk.py`" without excepting this section. Of these numbers I could confirm only the 475 registered names.
  - Fix: Add an `overlap` section to `docs/measure_vshk.py` with the seeded frame generator, per-frame Spearman and median. It must print at least the two requested rhos, the three top comparators and the two rolling-std variants. Paste its output into the receipt, and delete any number it does not print.
- **tests/test_vshk.py:179-183 (`test_a_flat_stretch_gives_nan_not_inf`)** — The test name is false and the issue's "NaN wherever the variance is 0" rule is untested. On this fixture all 100 bars of the flat stretch are defined and none is NaN, because earlier returns keep the variance positive. The only assertion is "no inf", which the module's final `replace([inf, -inf], nan)` guarantees anyway. I removed `& (sigma > 0)` from the module source in memory. This test and every other non-Gate-D test still passed (I did not run the Gate D tests on that mutant). The rule does matter. With the first 60 closes flat, the correct first value is at index 122, and the mutant gives 84.
  - Fix: Use a flat start, `close.iloc[:60] = close.iloc[0]`. Assert `vshk(close).first_valid_index() == 122` and that the result matches `_literal(close)` in mask and to 1e-10. Rename the test to say zero variance at the start is NaN. Drop the current mid-series case or rename it to "stays finite".

### MINOR / NIT

- **MINOR — pandas_ta/volatility/vshk.py:83-85, and the SCALE-FREE paragraph at lines 55-58** — The zero-variance guard is an exact `sigma > 0`, so rounding residue passes as volatility. For `close = 100 * 1.001**t` the true variance is 0, but the computed sigma (before annualising) is 6e-17 to 1.7e-16. The column then emits 316 defined values from -0.393 to 0.359, all noise. They are not scale-free either, since multiplying by 10 moves them by up to 0.395. The input is unrealistic for market data, hence MINOR, but the issue says NaN here.
  - Fix: Mask sigma below a relative rounding floor. For example, require the un-annualised std to exceed about `1e-12`, well above the 1e-16 residue and below any real return volatility. Add a constant-growth test asserting all NaN. Otherwise, disclose the limit in the NaN RULES paragraph and the receipt.
- **MINOR — tests/test_vshk.py:192-195 (`test_accessor_matches_the_function`)** — Only the default call is tested. I replaced the function `core.py` calls with one that discards `half_life`, `length` and `offset`, and the test still passed. That is the "keyword forwarded under the wrong name" failure CLAUDE.md warns about, and the parameter spy in `tests/test_wiring_accessors.py` covers only a fixed list without `vshk`. The shipped accessor is correct: `df.ta.vshk(half_life=5, length=20, offset=2)` matched the direct call.
  - Fix: Add `assert _same(df.ta.vshk(half_life=5, length=20, offset=2), vshk(close, 5, 20, 2))` and check that the name is `VSHK_5_20`.
- **MINOR — docs/VshkMeasured.md:53-56** — "Not equivalent to a shipped column at the 0.85 line" cites a threshold that is not one of CLAUDE.md's Gate E bands (0.76 / 0.80 / 0.90). It also skips the relevant reading: the top synthetic rho, 0.7647, is above the 0.76 SHIP line and would fall in DISCLOSE.
  - Fix: State the result against the repo's bands: "highest synthetic median 0.7647 is in the DISCLOSE band (0.76-0.80), below STRUCK 0.90; the real verdict is the owed Gate E". If 0.85 comes from the screening task, name that source.
- **MINOR — tests/test_vshk.py:154-159 (`test_gate_c_reachability_counts`)** — The name and docstring promise counts, but the test asserts only `> 0` for each tail. The documented 516 / 54 / 81 can drift without a failure.
  - Fix: Assert `len(out) == 516`, `(out > 1/3).sum() == 54` and `(out < -1/3).sum() == 81` on seed 0, or rename it to `test_both_tails_are_reachable` and drop "Counts".
- **NIT — tests/test_vshk.py:21-25** — The Gate D sentence has an unclosed parenthesis: "(values and NaN masks (516 of 516 identical); x10 and x3.7 ...".
  - Fix: Write "bit-identical in values and NaN masks (516 of 516); x10 and x3.7 agree under `np.allclose` with ...".

## Summary

The formula is right, but the paperwork and two tests are not. The module agrees with the literal loop at the defaults and at 5/20, 5.5/20 and 1/10. The first value lands at index 84, the NaN-gap rule holds, and the wiring is present and consistent. All 14 tests pass, and every Gate A-D number in the receipt matches the script's output. What sinks it is an overlap section resting on a deleted `/tmp` script, including the two correlations the issue asked for by name, and a test titled "gives NaN" on a fixture that yields no NaN while the zero-variance rule can be deleted unnoticed. The criteria about README counts and `CATEGORY_TOTAL` are obsolete: #331 removed those counts, so their absence is not a finding, and the README-count, ledger and impl-doc guard tests pass (2258 passed, 1 skipped). Not checked: the overlap figures themselves, the Macrosynergy quotation against the original post, the dictionary regeneration (it writes a file), real-data reachability, the full suite, the private repo's suite, and Gate E, which is owed.

## Note from the dispatching session (not a reviewer finding)

The reviewer accepted "475 registered names" because the package holds 475 names now that `vshk` is in it. The receipt's
sentence is still wrong: the sweep ran before the port, over 474 indicators and 843 shipped columns. Its printed
475 / 852 also counted a pseudo-entry of 9 diagnostic columns (retuned and unshipped forms). Correct this along with
the first MAJOR finding. The sweep script has not been deleted: it is at `/tmp/vshk671/m.py`, uncommitted.
