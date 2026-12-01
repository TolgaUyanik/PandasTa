# SHOCKSTATE — task log and review rounds

Task: port `shockstate` (issue #445) through Gates A–D, wiring, tests, and the receipt.

## Implementation summary

- `pandas_ta/candles/shockstate.py` (new): `TR`/`ATR` computed directly (no reuse of
  this fork's Wilder-smoothed `atr`, per the issue's explicit instruction and #9); four
  vectorized boolean flags for up/down shock × hi/lo close-location zone; fixed,
  non-parameter-encoded column names per the issue's literal naming; zero-ATR and
  `high==low` edge cases handled with no special-case branch and an explicit `rng > 0`
  gate respectively.
- Wiring: `pandas_ta/candles/__init__.py` (import), `pandas_ta/__init__.py`
  (`Category["candles"]`), `pandas_ta/core.py` (`df.ta.shockstate()` accessor
  forwarding `k`/`zone`/`atr_length`/`atr_lag`).
- `tests/test_shockstate.py` (new, 19 tests): hand-built Gate A fixtures (up-shock/hi,
  down-shock/lo, zero-ATR edge, `high==low` edge), Gate B (splice-causality sweep +
  whole-frame-shift mutant), Gate D (dyadic + non-dyadic scale invariance), warm-up
  boundary, at-most-one-flag, reachability, offset, accessor parity, fixed-column-name
  check.
- `docs/measure_shockstate.py`, `docs/measure_shockstate_cpu.py` (new): reproduce every
  number in the receipt, including the AVX-512/AVX2/FMA3-disabled CPU variant.
- `docs/ShockstateMeasured.md` (new): the receipt.
- `docs/IndicatorDictionary.md`: regenerated (`python docs/gen_indicator_dictionary.py`);
  diff is the one new `shockstate` row plus its own generated counts/shortlists.
- No edit to README.md (its counts are checked against the live package, not typed).

## Round 1 — commit `ba6c002`

Reviewer (`Explore` subagent, Fletcher persona), verbatim:

```
VERDICT: REVISE
FINDINGS:
  - severity: CRITICAL
    location: docs/ShockstateMeasured.md (Gate C and Gate D sections) vs. docs/IndicatorDictionary.md lines ~59 and ~851 (same commit, ba6c002)
    problem:  The receipt unconditionally claims "`0 < fires < n` on all four columns ... so none is a constant column" (Gate D) and defers only *real-data* reachability to Gate E (Gate C), as if synthetic reachability were settled and clean. But the same commit's own regenerated `docs/IndicatorDictionary.md` — produced by the fork's canonical, standard synthetic probe (`docs/gen_indicator_dictionary.py`'s `make_df`, N=600, seed 7) — tags `SHOCKSTATE_UP_LO`, `SHOCKSTATE_DN_HI`, and `SHOCKSTATE_DN_LO` as `CONST` (never fire) and auto-files `shockstate` into the "Never fires on the probe" / "— unregistered, file one" table, with the project's own adjacent rule stating "A column that cannot fire is worse than an absent one ... Confirm on real data, then repair or delete the column." The "0<fires<n" claim in the receipt is true only for the implementer's own hand-picked fixtures (`tests/test_shockstate.py`'s `_frame(n=3000, seed=7, vol=0.02)` and the 10×1,000-bar sweep) — not for the project's standard probe, which is part of the very diff being described. This contradiction is nowhere acknowledged, reconciled, or even mentioned in the receipt. I independently confirmed the CONST tags are present in the committed `docs/IndicatorDictionary.md` and that the implementer's own `python docs/measure_shockstate.py` numbers (9/5/2/7 of 3,000; per-seed counts) reproduce exactly as written, so the dishonesty is one of *omission*, not of fabricated numbers — but it's exactly the "claim asserted while contradicting evidence sits in the same commit, unaddressed" pattern this codebase has a documented history of (cf. `cdl_pattern`'s hand-written FIXTURE-artifact disclaimer already baked into `gen_indicator_dictionary.py`, which `shockstate` conspicuously lacks).
    fix:      In `docs/ShockstateMeasured.md`'s Gate C section, explicitly report the dictionary-probe result (3 of 4 columns CONST on the fork's canonical 600-bar probe) side by side with the self-chosen-fixture counts, and reconcile them: explain that `k=1.5` on top of the 20%-zone filter makes `UP_LO`/`DN_HI`/`DN_LO` rare enough that a single 600-bar sample can plausibly show zero fires while a 3,000-bar / higher-vol sample does not, and name this explicitly as something the launcher's Gate E real-data run must check per-column (not generic "pending Gate E" boilerplate). If that rarity looks implausible on reflection (e.g., a direction/zone asymmetry bug rather than true rarity), investigate the code before calling Gate D satisfied on a fixture selected after the fact to make the claim true.
  - severity: NIT
    location: docs/ShockstateMeasured.md, Gate B section ("Leaked at 3 of the same 21 swept J values")
    problem:  The receipt cites a "3 of 21" mutant-detection figure from `docs/measure_shockstate.py`'s splice+mutant sweep right next to the strong claim "is live and caught ... on every one of the four columns at once," without explaining why the splice-based detection rate is low (flag sparsity makes the boundary row coincide with 0/0/0/0 in both variants most of the time) — exactly the "CANDLE-1 escape" pattern this fork already documents at length in `tests/test_altport2_ports.py` (`smc_sweep`, 87/775). A reader unfamiliar with that precedent could misread 3/21≈14% as a weak mutant, when the actual CI-blocking check (`test_mutant_backdating_is_caught_on_every_column`, a whole-700-row comparison with no splice) is the real evidence and is robust — confirmed by running it.
    fix:      Add one sentence in the Gate B section naming the CANDLE-1-escape precedent (as `test_altport2_ports.py` does for `smc_sweep`) so the low splice-detection rate is explained rather than left as an unglossed number next to a confident claim.
SUMMARY: The math, warm-up boundary, zero-ATR/high==low edge cases, causality design, scale-free tests, and wiring are all correct and I verified every number in the receipt against live runs (`pytest` gave the exact claimed 1,834 passed/7 skipped/1 failed; `measure_shockstate.py` and `measure_shockstate_cpu.py` reproduced every figure bit-for-bit) — the arithmetic discipline here is genuinely good. But the receipt is not honest by omission: the same commit's auto-regenerated `IndicatorDictionary.md` flags three of the four shipped columns as constant on the project's own canonical probe, directly undercutting the Gate D claim that "none is a constant column," and nobody mentioned it. That is the dominant defect this review was primed to catch, and it alone forces a REVISE — fix the receipt to surface and reconcile that contradiction before this goes back to the launcher.
```

### Fixes applied (commit `3334947`)

- Added `dictionary_probe()` to `docs/measure_shockstate.py`, reproducing the
  dictionary's exact `make_df(100.0)` (N=600, seed 7) frame and printing each column's
  fire count on it.
- `docs/ShockstateMeasured.md` Gate C: added the measured result (`UP_HI` 1/600,
  others 0/600, matching the dictionary's `BIN`/`CONST`/`CONST`/`CONST` tags exactly),
  reconciled against the 3,000-bar and 10×1,000-bar frames (all four columns fire in
  most of 11 total draws; `SHOCKSTATE_DN_LO` the rarest, 6 of 11), and named it as a
  per-column check for the launcher's Gate E run.
- `docs/ShockstateMeasured.md` Gate D: downgraded "`0 < fires < n` on all four columns
  ... so none is a constant column" to an honest "fires on at least one frame tried,
  not every frame," citing the 600-bar counterexample explicitly instead of erasing it.
- `docs/ShockstateMeasured.md` Gate B: added the CANDLE-1/`smc_sweep` precedent
  (0/775 real leaks, 87/775 mutant caught, 11.2%) to explain the 3/21 figure.

## Round 2 — commit `3334947`

Reviewer (`Explore` subagent, Fletcher persona), verbatim:

```
VERDICT: PASS
FINDINGS:
  - severity: NIT
    location: docs/ShockstateMeasured.md, Gate C section (the dictionary_probe paragraph, final sentence)
    problem:  The follow-up action pinned on the launcher's Gate E run ("if SHOCKSTATE_UP_LO/DN_HI/DN_LO turn out to be nonzero on fewer than a handful of the 89 real BIST frames, that is a reason to revisit the port") uses "a handful" as the trigger threshold, which is not a number anyone can mechanically check against — it's more concrete than the round-1 silence, but still leaves the actual go/no-go call to whoever reads "handful" on the day.
    fix:      Replace "a handful" with an actual number or percentage (e.g. "fewer than 3 of the 89 frames" or "<5%"), consistent with how the rest of the receipt already quotes exact counts for everything else measured.
SUMMARY: This is a real fix, not a paint job. Commit 3334947 adds dictionary_probe() to measure_shockstate.py, and running it plus the rest of the script independently reproduces every single number the prose now cites verbatim: UP_HI 1/600 and the other three 0/600 on the dictionary's own make_df(100.0) frame (N=600, seed 7, confirmed by reading gen_indicator_dictionary.py's rng = np.random.default_rng(7) and df1 = make_df(100.0)); the 3,000-bar counts (9/5/2/7); the per-seed 1,000-bar breakdown, whose raw numbers I re-summed myself and which match the prose's "9 of 10," "8 of 10," and "DN_LO only in 6 of those 11" claims exactly; and the Gate B sweep (real 0/21, mutant 3/21). The Gate D section no longer repeats the smashed "0 < fires < n on all four columns ... so none is a constant column" claim — it now explicitly flags the 600-bar counterexample and downgrades the guard's meaning to "fires on at least one frame tried," which is the honest reconciliation round 1 demanded, not an erasure. The NIT fix also lands cleanly: the CANDLE-1/smc_sweep precedent is named with the exact figures I verified against tests/test_altport2_ports.py (0/775 real leaks, 87/775 mutant caught, 11.2%), correctly explaining why a sparse {0,1} flag has a low splice-sweep hit rate. Test suite and CPU-variant runs both match the receipt's claimed numbers (1,834 passed/7 skipped/1 expected-fail; 19 passed). The only residual softness is the vague "a handful" threshold in the Gate E follow-up instruction — a NIT, not grounds for REVISE given everything else is load-bearing and independently reproducible.
```

### Fix applied for the residual NIT (post-PASS cleanup commit)

`docs/ShockstateMeasured.md`: "fewer than a handful of the 89 real BIST frames"
tightened to "fewer than 3 of the 89 real BIST frames (<5%)".
