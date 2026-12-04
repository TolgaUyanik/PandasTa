# hvbal — HVBAL-25-50, O'Neil heavy-volume up/down day balance

Task text (verbatim, from the issue-solver session prompt):

> HVBAL-25-50: port the indicator of issue #469 through Gates A-D, the wiring, the tests and
> docs/<Name>Measured.md, per the issue and the rules in your system prompt (over the last 25
> bars, the count of up days on heavy volume minus the count of down days on heavy volume,
> divided by 25.). Gate E and the whole suites are run by the launcher afterwards.

Clarifications: none needed (see 00-manifest.md).

## Execution log

- Scaffolded the five wiring touch points with `python docs/new_indicator.py volume hvbal`.
- Wrote `pandas_ta/volume/hvbal.py`: `heavy_t = volume_t > volume.shift(1).rolling(adv).mean()`
  (bar `t` excluded from its own threshold, strict comparison), contribution `+1`/`-1`/`0` from
  `close.diff()`'s sign gated by `heavy`, `HVBAL = rolling(length, min_periods=length).sum() /
  length` so any NaN in the 25-bar window propagates. Source attributed in the module docstring
  (O'Neil 2009, ch. 2) per Gate A's requirement.
- Extended the scaffolded `core.py` accessor to take both `close` and `volume` (the scaffold only
  wired `close`), forwarding each under its own keyword name.
- Wrote `tests/test_hvbal.py` (15 tests): hand-computed window, independent per-bar loop,
  strict-comparison / unchanged-close unit tests, NaN placement (bar index 74 first valid, NaN
  propagation through the rolling sum), future-perturbation causality sweep + look-ahead mutant,
  scale-free (price-only, volume-only, x8/x64 bit-identical / x10/x3.7 tolerance), wiring
  (`Category`, misaligned-index guard, accessor forwards `volume` under its own name — the
  `supertrend` failure mode).
- Regenerated `docs/IndicatorDictionary.md` (purely additive, 2 inserted lines, 0 deletions).
- Wrote `docs/measure_hvbal.py` and `docs/measure_hvbal_cpu.py`, ran both, wrote
  `docs/HvbalMeasured.md` with every number traced to a command.
- Ran the required named test subset: 1 failed (expected —
  `test_every_indicator_that_needs_a_row_has_one`, Gate E row owed to the launcher), 2,034
  passed, 7 skipped.
- No README/MLCompanionContract edits needed: both already read counts from the package (#331),
  no retyped number to bump.
- Committed (`6194be5`): "HVBAL-25-50: port O'Neil's heavy-volume up/down day balance..."

## Review round 1

```
VERDICT: REVISE

FINDINGS:
  - severity: MAJOR
    location: pandas_ta/volume/hvbal.py:48-55 (module docstring, "SCALE-FREE" section, line 53) and docs/HvbalMeasured.md:39 (Gate D row, "bit-identical on all 826 fired bars at EVERY factor including the non-power-of-two ones... Stronger than the house pattern")
    problem: The claim that the heavy-volume boolean test is "bit-identical for ANY positive k, not merely a power of two" is an overclaim presented as a mathematical certainty, when it is only an empirically-observed coincidence of one random seed's test data. `heavy_t = volume_t > mean(volume_window)` requires comparing `volume_t*k` against `mean(volume_window*k)`. Floating-point summation is not associative: summing `k*x_i` for 50 terms and dividing is not bit-identical to `k * (sum(x_i)/50)` for an arbitrary (non-power-of-two) `k` — only power-of-two `k` is guaranteed exact in IEEE-754, because it only shifts the exponent and touches no mantissa bits. This is exactly the risk the same file family's `rd_obv_dev5.py` (lines 70-75) explicitly and correctly hedges against for the identical SMA-linearity mechanism ("bit-identical for a power-of-two k ... within tolerance otherwise"). HVBAL's docstring goes further and claims to be "Stronger than the house pattern" specifically because this formula allegedly lacks the rounding risk rd_obv_dev5 has — but it has the exact same single-term-SMA floating-point risk, it simply wasn't triggered because no volume value in the lognormal test data landed close enough to its own 50-bar trailing mean to flip under x3.7/x10 scaling. A near-tie (`volume_t` within ~1 ULP-after-scaling of `mean(volume_window)`) would flip the strict comparison, change an integer count by ±1 or ±2, and produce a non-tiny divergence (≥ 1/25 = 0.04) at that output bar — not floating-point noise, an actual wrong HVBAL value — and the current test suite has no case anywhere near that boundary to catch it.
    fix: Downgrade the docstring/receipt claim to match the house convention: "bit-identical for a power-of-two k; within tolerance otherwise, because summing scaled volumes is not bit-associative with scaling the sum" — delete "Stronger than the house pattern" and the unconditional "ANY positive k" language. Then add an adversarial test that constructs a volume series with `volume_t` deliberately placed exactly at (or 1 ULP from) its own 50-bar trailing mean and asserts the heavy/not-heavy boolean is stable (or is explicitly documented as unstable) under a non-power-of-two rescale, instead of relying only on a random walk where near-ties never occur by chance.

SUMMARY: The arithmetic, NaN propagation, causality harness, and wiring are solid — I hand-checked the 74-bar warm-up derivation, the hand-computed window, and re-ran every number in the receipt (626/626 Gate A match, 826/900 fires, 0-of-14/10-of-14 causality sweep, bit-identical Gate D runs, 2,034 passed/7 skipped/1 expected-failed) and every single one reproduced exactly as claimed — that part of the work is not in dispute. But the Gate D section oversells itself: it claims mathematical certainty of bit-identical output for any positive volume rescale, boasts about being stronger than this very codebase's own established and more honest convention (`rd_obv_dev5`), and that boast rests on nothing but the luck of one random seed never producing a near-tie. A receipt that brags about exceeding the house's rigor while quietly skipping the house's own documented caveat does not pass — fix the claim and the test coverage that should back it, then come back.
```

### Fixes applied

- `pandas_ta/volume/hvbal.py`: SCALE-FREE paragraph rewritten to state the real-arithmetic
  (exact for any positive `k`) vs floating-point (exact only for power-of-two `k`, because the
  50-term sum behind the mean is not bit-associative with scaling) distinction explicitly;
  dropped the "stronger than the house pattern" framing.
- `docs/HvbalMeasured.md`: Gate D row reworded to match; added that x10/x3.7 bit-identity on the
  measured data is this test data's outcome, not a guarantee.
- `docs/measure_hvbal.py`: added `near_tie_probe()` — constructs a flat 50-bar volume window with
  `volume_t` one ULP above its own mean, measures the heavy/not-heavy boolean under 10 rescale
  factors. Measured: flips at k=7.1, 1000.3, 0.37; holds at k=3.7, 10.0, 1.3, 2.5, 9.9, 1.1, 5.5
  (this machine; numpy 1.26.4).
- `tests/test_hvbal.py`: added
  `test_near_tie_volume_rescale_is_not_bit_exact_by_guarantee` — constructs the same near-tie
  directly (not relying on a random walk), and pins the CPU-portable invariant that a
  volume-only rescale can move a day's contribution only within `{+1, 0}` or `{-1, 0}`, never
  directly `+1` to `-1` (direction comes solely from `close`), without pinning which exact
  factors flip.
- Re-ran the named test subset: 1 failed (same expected failure), 2,035 passed, 7 skipped.
  Re-ran `docs/measure_hvbal_cpu.py`: 16/16 passed under `NPY_DISABLE_CPU_FEATURES`.
- Committed (`842a1b6`): "HVBAL-25-50: review round 1 -- fix overclaimed Gate D scale-free guarantee..."

## Review round 2

```
VERDICT: PASS
FINDINGS:
  - severity: NIT
    location: pandas_ta/volume/hvbal.py:49-50 (SCALE-FREE paragraph)
    problem: The round-1 wording "cannot turn a genuine zero diff into a nonzero one or vice versa" was trimmed to "cannot turn a genuine zero diff into a nonzero one," silently dropping the reverse-direction claim (nonzero diff rescaled to exactly zero). The dropped half was true and harmless to state (a nonzero diff times a positive finite k cannot underflow to exactly 0.0 for any price-realistic magnitude), so nothing false was introduced, but the edit was unexplained collateral trimming during an unrelated fix.
    fix: Either restore "...or vice versa" (it's true and free) or, if intentionally dropped as redundant, note why in the round-1 receipt paragraph so a future reviewer doesn't have to independently re-derive that the omission isn't a new gap.
  - severity: NIT
    location: tests/test_hvbal.py::test_near_tie_volume_rescale_is_not_bit_exact_by_guarantee
    problem: The constructed near-tie bar sits inside a `length=1, adv=50` call, so the per-bar contribution and the final `HVBAL` output are identical by construction. The test comment and docstring talk about "a day's contribution," but a reader skimming only the assertion (`out.iloc[-1] in (...)`) could mistake this for a claim about the aggregate `length=25` ratio, which the comment does correctly scope elsewhere but not at the assertion site itself.
    fix: Add a one-line comment at the assertion (`# length=1 so the ratio IS the single day's contribution`) so the scoping is visible without reading the full docstring.
SUMMARY: The fix is real, not cosmetic — the overclaim is gone, the reworded docstring/receipt now draw the real-arithmetic vs. floating-point line correctly and match what the tests actually assert, and I independently reran both measurement scripts and the full named test list and got every number in the doc verbatim (near-tie flips at k=7.1/1000.3/0.37 and not at the other seven, 826 fired bars, 2,035/7/1, 16/16 under the CPU-restricted run). The new test is not theater: its baseline assertion is load-bearing, its permissive two-outcome check is still falsifiable against a real sign-swap regression, and the invariant it pins is correctly scoped to a single bar's contribution rather than overreaching into an aggregate-ratio guarantee. Scope stayed inside the four files touched by this round's diff. Nothing here rises above a nit — ship it.
```

### Fixes applied (post-PASS polish — NITs, not gating)

- `pandas_ta/volume/hvbal.py`: restored the "or a nonzero diff into exactly zero" half of the
  price-rescale claim.
- `tests/test_hvbal.py`: added a one-line comment at the assertion site scoping it to
  `length=1`'s single-day contribution, not the aggregate 25-bar ratio.
- Re-ran the named test subset (2,035 passed, 7 skipped, 1 expected-failed) and
  `docs/measure_hvbal_cpu.py` (16/16) to confirm no regression.
- Committed (`1367734`): "HVBAL-25-50: round-2 review NITs..."

## Outcome

PASS (round 2). The two round-2 NITs were applied anyway as free, low-risk polish; the gate rule
only requires action on CRITICAL/MAJOR, so round 3 was not run.
