# MEDBRP-60 -- port share of 60 log closes close to the window median

Issue #500, task text as resolved in `00-manifest.md`. Scope: `pandas_ta/statistics/medbrp_60.py`,
its wiring (`pandas_ta/__init__.py`, `pandas_ta/core.py`, `pandas_ta/statistics/__init__.py`),
`tests/test_medbrp_60.py`, `docs/measure_medbrp_60.py`, `docs/measure_medbrp_60_cpu.py`,
`docs/MedBrp60Measured.md`, `docs/IndicatorDictionary.md` (regenerated).

## Execution log

- Read the LEVCORR-250 port (commit dd597ea) as the in-repo template for shape, module structure,
  test structure, measurement scripts and the Measured.md format.
- Wrote `medbrp_60.py`: `x = ln(close)` over a 60-close `sliding_window_view`, `m = np.median`,
  `h = 0.10 * (max - min)`, `count = (|windows - m| < h).sum(axis=1) / 60`. NaN propagation for a
  bad close relies on `np.median`/`.max()`/`.min()` all propagating a NaN anywhere in the window
  to the whole reduction (verified, not just asserted).
- Wired the five touch points: module, `statistics/__init__.py` export, `Category` list in
  `pandas_ta/__init__.py`, `core.py` accessor, `tests/test_medbrp_60.py`.
- Wrote `tests/test_medbrp_60.py`: an independent Python-loop oracle (Gate A), a future-
  perturbation sweep plus a write-index mutant (Gate B), x8/x64/x10/x3.7 scale tests (Gate D), a
  hand-built straight-line ladder giving an EXACT 0.2 (not just "about"), NaN-until-60, flat-window
  and bad-close edge cases, and a wiring test. 16/16 passed on first write, and again under
  `NPY_DISABLE_CPU_FEATURES = 'AVX512F AVX512_SKX AVX2 FMA3'`.
- Wrote `docs/measure_medbrp_60.py` / `_cpu.py`, ran both, transcribed every printed number into
  `docs/MedBrp60Measured.md` rather than estimating any of them.
- Ran the named Gate F subset: 1 failed (`test_every_indicator_that_needs_a_row_has_one`, naming
  `['medbrp_60', 'ovlp']` -- both Gate-E-owed, expected), 2304 passed, 7 skipped.
- Regenerated `docs/IndicatorDictionary.md`; the new `medbrp_60` row reads `SF`, lookback `59`, as
  expected for a scale-free column with no parameters.
- Committed as `a439ec3`.
- ASSUMPTION: none needed -- the issue body gives the exact formula, window, `f`, output name, and
  NaN rules, so there was no genuine ambiguity to resolve conservatively.

## Review round 1

VERDICT: PASS

FINDINGS:
  - severity: NIT
    location: pandas_ta/statistics/medbrp_60.py:55
    problem:  `valid = np.isfinite(m) & (h > 0.0)` carries a dead clause. `m`, `hi`, and `lo` are all reduced from the same `windows` array, and NaN propagates identically through `np.median`/`.max()`/`.min()` -- your own docstring comment (lines 46-48) says so. So there is no row where `isfinite(m)` is False but `h > 0.0` is True, or the reverse. You wrote a two-part guard where one part can never do anything the other doesn't already do.
    fix:      Drop `np.isfinite(m) &` and leave `valid = h > 0.0`, or if you want the NaN case spelled out explicitly for a future reader, say so in one line instead of carrying silent dead logic -- don't make me prove numpy's NaN semantics to find out your condition has a free rider.
SUMMARY: I went through the arithmetic, the mutant, the four measurement scripts, and reran every one of them myself -- the window slicing lands on bar 59 exactly, the strict inequality and even-median handling are right, the mutant is a genuine off-by-one causal bug and gets caught, the bad-close blast radius is exactly N=60 windows as claimed, and every number in `MedBrp60Measured.md` reproduced bit-for-bit when I ran the scripts, including the Gate-F ledger failure naming exactly `['medbrp_60', 'ovlp']`. The NM_PRICE_DENSITY_10 rho=NaN story checks out against that module's actual formula instead of just trusting the prose. The only thing I found is a redundant clause that does nothing -- not a bug, just unexamined code sitting next to a comment that, if read twice, kills it. That was acceptable. Barely.

### Fixes applied
- None -- the single finding is a NIT (not CRITICAL/MAJOR), so it does not block the gate; left
  unacted per the same precedent as the LEVCORR-250 port's own round-1 NITs.

## Outcome
PASS (round 1)
