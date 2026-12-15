# RROVE-6 — Meyers Range Roving

Issue #458. How far today's high is above the low of n bars ago (and today's low above the
high of n bars ago), in ATR units scaled by n^a, as the highest value over the last n bars.
Source: Dennis Meyers, "Range Roving", Active Trader (March 2003), as Perry Kaufman presents
it in *Trading Systems and Methods* (5th ed., Wiley 2013) ch. 17. Formula and output names
(`RROVE_HR_6_0.75`, `RROVE_LR_6_0.75`) as given verbatim in the issue body. Gates A-D, wiring,
tests, docs/RroveMeasured.md. Gate E and the whole suites owed to the launcher per this task's
rules.

## Execution log
- Read `elder_envelope` (issue #456) and `atr`/`true_range` as the nearest in-repo precedent for
  shape and import conventions.
- Wrote `pandas_ta/volatility/rrove.py`: TR computed directly from the issue's formula
  (`max(high_t, close_(t-1)) - min(low_t, close_(t-1))` via `np.maximum`/`np.minimum`, NOT via
  `pandas_ta.volatility.true_range`) after discovering by measurement that `true_range`'s
  `non_zero_range` helper adds `np.finfo(float).eps` across the WHOLE series the instant any
  single high==low bar exists anywhere, which would make the issue's explicit `ATR_t == 0 -> NaN`
  case unreachable through that path.
- Wired all five touch points: `pandas_ta/volatility/__init__.py`, `pandas_ta/__init__.py`
  (`Category["volatility"]`, sorted placement between `roll_spread` and `rvi`), `pandas_ta/core.py`
  accessor (forwards `length`/`power`/`offset`), `tests/test_rrove.py`.
- Wrote `tests/test_rrove.py` (13 tests): independent plain-Python Gate A reference with a bad
  bar and a formula-derived poisoned-zone assertion; Gate B future-perturbation + an
  `importlib`/`exec` mutant that back-dates both outputs by one bar; exact warm-up boundary;
  flat-price ATR==0 -> NaN; a dedicated `length=1` test proving the `.mask(atr == 0)` guard
  overrides a genuine `+/-inf`, not an inert `0/0`; offset/fillna; Gate D scale-free (bit-identical
  x8/x64, tolerance x10/x3.7); non-constant/reachability; negative-value check (issue states both
  legs can be negative); bad-bar recovery with an exact formula-derived bound; too-short-frame;
  full wiring/accessor check.
- Wrote `docs/measure_rrove.py` and `docs/measure_rrove_cpu.py`; ran both, plus the required test
  subset, before writing any claim into `docs/RroveMeasured.md`.
- Regenerated `docs/IndicatorDictionary.md` (`python docs/gen_indicator_dictionary.py`) —
  confirms the generator's own live probe marks every `rrove` column `SF` (scale-free) and the
  first-valid index at 11, independently of the test suite.
- Ran `python -m pytest -q tests/test_rrove.py tests/test_readme_counts.py tests/test_altport2_ports.py tests/test_wiring_accessors.py tests/test_ml_companions.py tests/test_gate_e_ledger.py tests/test_pine_coverage_csv.py tests/test_prose_counts_match_the_csvs.py`
  -> `1954 passed, 7 skipped, 1 failed` (the one failure is the expected, out-of-scope Gate E
  ledger gap). Re-ran identically via `python docs/measure_rrove_cpu.py` under
  `NPY_DISABLE_CPU_FEATURES='AVX512F AVX512_SKX AVX2 FMA3'` (this CPU's full subset) -> same counts.
- Committed (`db5d26f`, "RROVE-6: port Meyers Range Roving as rrove (volatility). Refs #458").
- No ambiguity encountered requiring an ASSUMPTION — the issue body fully specified the formula,
  parameters, output names, and NaN rules.

## Review round 1

```
VERDICT: PASS
FINDINGS:
  (none — every claim in the brief was reproduced and checked line-by-line, no CRITICAL/MAJOR/MINOR/NIT found)
SUMMARY: I read `rrove.py` against the issue's formula bar-by-bar — TR uses `np.maximum`/`np.minimum` (true NaN-propagating, unlike `non_zero_range`'s hidden epsilon, which I confirmed in `pandas_ta/utils/_core.py` really does smear `sflt.epsilon` across the *whole* series the instant any single high==low bar exists anywhere), ATR is a plain `.rolling(length).mean()` with pandas' default `min_periods=length` so a NaN poisons the whole window as required, HR/LR read the single bar `n` back via `shift(length)` (not a rolling extreme), `n**power` is computed once and applied to both legs, and `.mask(atr == 0)` catches the genuine ±inf case rather than leaning on an accidental 0/0. I hand-traced the warm-up math (first NHR at zero-based bar `n`, first HRmax/LRmax at `2n-1`) and it lines up exactly with `FIRST_VALID = 11` used throughout the tests and measurement script. I ran `pytest -q tests/test_rrove.py -v` (13/13 green), re-derived the Gate A reference test's poisoned-zone arithmetic by hand and it matches `[bad, bad+2*length-1]` exactly, confirmed the Gate B mutant (`shift(-1)` on both outputs, inserted after the real offset/fillna logic) is a genuine look-ahead and is caught at every cut, and confirmed Gate D's scale-free test multiplies high/low/close together with correct bit-identical (x8/x64) and tolerance (x10/x3.7) assertions. I then ran `python docs/measure_rrove.py` and `docs/measure_rrove_cpu.py` myself — every number in `RroveMeasured.md` (first-valid index, distinct counts, min/max, negative-bar counts, scale diffs, Gate B cut count/leak, flat-price NaN counts) matched the printed output verbatim, and the full required test subset reproduced `1954 passed, 7 skipped, 1 failed` identically on both runs, with the sole failure being the expected, out-of-scope Gate E ledger gap. All five wiring touch points are present and correctly alphabetized, `core.py` forwards `power` under the right keyword, and the docstring attributes Meyers/Kaufman while explicitly separating the issue-writer's own choices (simple ATR, no session boundary) from the source material, satisfying the Gate A attribution rule. No scope creep — no extra columns, no thresholds, no flags, exactly the two outputs the issue names. That was acceptable. Barely.
```

### Fixes applied
- none needed (PASS, round 1)

## Outcome
PASS (round 1)
