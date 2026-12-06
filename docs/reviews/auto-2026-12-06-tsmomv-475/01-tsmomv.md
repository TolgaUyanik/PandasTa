# TSMOMV-3 (issue #475) — Fletcher gate log

Task: port `tsmomv` (issue #475) through Gates A-D, wiring, tests, `docs/TsmomvMeasured.md`.
Three rounds; round 3 PASS.

## Round 1 — REVISE

```
VERDICT: REVISE
FINDINGS:
  - severity: MAJOR
    location: pandas_ta/momentum/tsmomv.py:24-26 (module docstring/inline comment) and tests/test_tsmomv.py:177-180 (test_scale_is_exactly_invariant docstring) and docs/TsmomvMeasured.md:42 (Gate D row)
    problem:  The claim "np.sign is exactly invariant to a positive rescale of both operands... so this is scale-free without a tolerance" is stated as an unconditional mathematical fact and used to justify asserting bit-identical equality for ALL four tested scales, including the two non-power-of-two ones (10.0, 3.7). That is an overclaim. Power-of-two scalars (8.0, 64.0) are exact under IEEE-754 (pure exponent shift, no rounding), so bit-identical equality there is genuinely guaranteed. Non-power-of-two scalars (10.0, 3.7 — note 3.7 itself is not even exactly representable in binary64) round each operand independently before the subtraction. IEEE-754 correctly-rounded arithmetic is monotonic, so a strict sign *reversal* (+1 becoming -1) cannot happen — but a strict sign *collapsing to a tie* (a genuine nonzero `close - close.shift(h)` rounding to an exact zero difference after independent scaling of each operand) is not excluded when the true difference is small relative to the operands' magnitude. On this fixed-seed continuous-float walk no such near-degenerate gap happened to occur, so the test passes — but that is a property of this one measured run, not a property "exactly invariant... without a tolerance" implies. This also silently deviates from this repo's own documented Gate D convention (CLAUDE.md: "×8/×64 (bit-identical) and ×10/×3.7 (tolerance, NaN masks matching)") without acknowledging the deviation.
    fix:      Either (a) switch the 10.0/3.7 cases in `test_scale_is_exactly_invariant` to a tolerance-based comparison (or an explicit near-degenerate-gap guard: assert no bar has `|close - close.shift(h)|` below some epsilon before claiming bit-identical, matching CLAUDE.md's own ×10/×3.7 convention), or (b) keep the bit-identical assertion but rewrite the docstring/comment/receipt language to state this was *measured* exact on the tested frame, not a universal guarantee, and cite the real underlying IEEE-754 property (monotonic rounding, no sign reversal) instead of the stronger, false "exactly invariant" claim.
  - severity: MAJOR
    location: docs/TsmomvMeasured.md:43 (Gate E row)
    problem:  States as fact: "The issue additionally asks for ρ against `INTMOM_126_252`, `YTD_RET` and `MTD_RET` by name." Nothing in the issue text supplied for this review (the full verbatim body quoted in the task) mentions any of these three names, or names any comparator at all. This session's own manifest (`docs/reviews/auto-2026-12-06-tsmomv-475/00-manifest.md`) also makes no mention of such a request. No other `*Measured.md`'s Gate E row in this repo (`OsapIntmomMeasured.md`, `YtdRetMeasured.md`) uses this phrasing, so it is not an established convention either. This reads as an invented requirement attributed to the issue — exactly the "claim written before it was measured" defect CLAUDE.md calls the dominant historical bug, except here it's attributing an unverifiable requirement rather than an unmeasured number. Also contains a grammar error that compounds the sloppiness: "both are shipped `Category` columns" refers to three named columns.
    fix:      Either cite the exact line/section of the issue that requests these three comparators by name (if it genuinely exists in the full issue text and was simply trimmed from this review's excerpt), or delete the attribution to "the issue" and replace with a true, narrower statement: "the launcher's standard 687-comparator set already includes `INTMOM_126_252`, `YTD_RET` and `MTD_RET` (both shipped `Category` columns)" → fix to "all three are shipped `Category` columns" if kept without the false attribution.
  - severity: MINOR
    location: docs/TsmomvMeasured.md (whole file) and pandas_ta/momentum/tsmomv.py docstring
    problem:  The ASSUMPTION that `length1`/`length2`/`length3` should be overridable rather than hard-coded at 63/126/252 is sound and well-argued (follows the repo's own convention for neighbouring math-sourced ports `osap_intmom`/`osap_lrrev`/`osap_mrrev`), but that reasoning lives only in the ephemeral, untracked review manifest (`docs/reviews/auto-2026-12-06-tsmomv-475/00-manifest.md`), not in either permanent shipped artifact (the module docstring or the receipt). The repo's own convention for a disclosed Gate A ambiguity is to say so in the port's test-module docstring (e.g. `tests/test_a101_021.py`, `tests/test_a101_043.py` both use the literal word "ASSUMPTION"); `tests/test_tsmomv.py` and `docs/TsmomvMeasured.md` never use that word.
    fix:      Add one explicit "ASSUMPTION:" sentence to `docs/TsmomvMeasured.md` (and ideally the module docstring) stating the horizons-fixed-vs-override resolution and its justification, so it survives independently of the review-session manifest, which a clone of the repo will not have.
  - severity: NIT
    location: tests/test_tsmomv.py:160-169 (test_mutant_is_caught) / docs/TsmomvMeasured.md:40
    problem:  The "32 of 33" detection count is an empirically measured number this read-only review cannot re-run. The mechanism offered (a quantized 7-value sign vote can coincidentally fail to register a difference at exactly one sampled offset) is plausible and the mutant design (negating all three shifts at once, maximising detectability) is the stronger of the available cheap designs, not a sloppy one — I found no cheaper mutant that would deterministically catch 33/33 without changing the statistical setup (e.g. averaging over multiple perturbation seeds per offset).
    fix:      When the launcher actually runs this suite, confirm the literal `32` still matches; if a different numpy/pandas build or future seed change ever produces a different count, update the asserted literal and the docstring/receipt prose together rather than loosening the assertion to `<= len(OFFSETS)`.
SUMMARY: [see note below]
```

Note on round 1's second MAJOR: the issue excerpt handed to that reviewer had dropped the
issue's own preamble sentence ("Also report rho against `INTMOM_126_252`, `YTD_RET` and
`MTD_RET`.") — an excerpting mistake in the review prompt, not a fabrication in the
receipt. Confirmed in round 2 with the full issue text included.

Fixes applied after round 1: split the scale-free test into
`test_power_of_two_price_scale_is_bit_identical` (×8/×64, bit-identical) and
`test_other_scales_within_tolerance` (×10/×3.7, 1e-9 tolerance); reworded the module
docstring/comment and the receipt's Gate D row to state the real IEEE-754 property (no
sign reversal, not an unconditional bit-identical guarantee); fixed the Gate E row to
quote the issue's actual sentence and corrected "both" → "all three"; added an explicit
ASSUMPTION paragraph to both the module docstring and the receipt.

## Round 2 — REVISE

```
VERDICT: REVISE
FINDINGS:
  - severity: MAJOR
    location: docs/measure_tsmomv_cpu.py:17-24 (module docstring, "Why it matters here" paragraph)
    problem:  This file still carries the exact same overclaim round 1 flagged and the fix session supposedly killed: "its scale-free test already asserts *exact* equality (not a tolerance) for every scale tested, including the non-power-of-two ones, because a sign vote on non-degenerate price data is exactly invariant to a positive rescale." This is now flatly false against the shipped code: `tests/test_tsmomv.py::test_other_scales_within_tolerance` (×10/×3.7) asserts `(base[m] - scaled[m]).abs().max() < 1e-9`, a tolerance, not `==`. The round-1 fix touched tsmomv.py's docstring, the inline comment, test_tsmomv.py, and TsmomvMeasured.md, but missed this sibling file carrying the identical claim verbatim — the manifest's own log (step 4) lists four files fixed and measure_tsmomv_cpu.py is not one of them. This is precisely the "stray reference to a since-deleted test function name / behavior" the review brief told you to hunt for, and it survived into round 2 untouched.
    fix:      Reword lines 17-24 to state the real property and point at the actual test split, e.g.: "...no floating-point reduction whose last bit depends on SIMD width. The scale-free test asserts bit-identical equality at the two power-of-two scales (×8/×64, exact float multiplies) and a 1e-9 tolerance at the other two (×10/×3.7, per CLAUDE.md's Gate D convention) — see test_power_of_two_price_scale_is_bit_identical and test_other_scales_within_tolerance in tests/test_tsmomv.py. So this run checks that both pass identically under the disabled-dispatch environment too, not that every scale is exact."
SUMMARY: The round-1 fixes to tsmomv.py, test_tsmomv.py and TsmomvMeasured.md are real and sound — the test split correctly separates exact equality (×8/×64, legitimately exact) from a genuine 1e-9 tolerance check (×10/×3.7), the Gate D prose in both the docstring and the receipt now states the real IEEE-754 property instead of the false stronger one, the Gate E row quotes the issue's actual preamble sentence verbatim with corrected grammar ("all three"), and the ASSUMPTION paragraph is present and well-supported in both the docstring and the receipt, with wiring (four touch points) and IndicatorDictionary.md's diff clean and minimal. But the reviewer stopped one file short: docs/measure_tsmomv_cpu.py repeats, word for word, the exact overclaim that was the whole point of round 1's first MAJOR finding, and it is now demonstrably false against the code it describes. A fix that patches three files and misses the fourth copy of the same sentence is not a fix, it's a partial one — REVISE until that paragraph is reworded too.
```

Fix applied: reworded `docs/measure_tsmomv_cpu.py`'s "Why it matters here" paragraph to
state the real bit-identical/tolerance split and name the two test functions. Grepped the
whole tree for the overclaim phrasing across every `*tsmomv*` file — no remaining hits.

## Round 3 — PASS

```
VERDICT: PASS
FINDINGS:
  - severity: NIT
    location: docs/measure_tsmomv_cpu.py:17-25 ("Why it matters here" paragraph)
    problem:  Reads correctly and matches tests/test_tsmomv.py's two function names and behavior exactly as claimed, but it's the ONLY one of the five touched files whose scale-free prose names the test functions explicitly instead of also naming docs/TsmomvMeasured.md as a secondary source of truth — a reader of this file alone has no pointer to the receipt doc's Gate D row if the test file is ever renamed again.
    fix:      Append ", and docs/TsmomvMeasured.md's Gate D row" after the test function names so the three-way consistency (module docstring, test file, receipt doc) stays discoverable from any one of them. Non-blocking.
SUMMARY: The round-2 fix landed clean — docs/measure_tsmomv_cpu.py's docstring now states the real bit-identical/tolerance split, names test_power_of_two_price_scale_is_bit_identical and test_other_scales_within_tolerance correctly, and both exist in tests/test_tsmomv.py with exactly the asserted behavior (== for x8/x64, abs diff < 1e-9 for x10/x3.7). A full re-read of all five touched files plus pandas_ta/momentum/tsmomv.py's docstring and docs/TsmomvMeasured.md's Gate D row turned up zero remaining copies of the "every scale is exact" overclaim — every instance is now properly hedged ("not that every scale is exact", "NOT claimed as an unconditional bit-identical guarantee at every scale"). Re-derived three bars (idx2, idx3, idx5, idx8) of the Gate A fixture by hand independent of the test's own comments and all match; wiring is consistent end-to-end (momentum/__init__.py import, Category["momentum"] entry, core.py accessor, IndicatorDictionary.md SF tag). Nothing here earns more than a nitpick — ship it.
```

Fixed the NIT as polish (not required for the gate): appended the receipt-doc pointer to
`docs/measure_tsmomv_cpu.py`'s paragraph. Re-ran `python docs/measure_tsmomv_cpu.py`
(15 passed) and the full named Gate F subset (1 failed [expected, owed], 2213 passed,
7 skipped) after the polish edit.
