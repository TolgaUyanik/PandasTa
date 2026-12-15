# Task: STETSONJ-PV-20 (issue #506)

## Implementation

Ported Stetson's (1996) light-curve `J` index onto one price series' own
(log return, log volume change) pairs over a 20-pair window, as
`pandas_ta.volume.stetsonj_pv_20`, column `STETSONJ_PV_20`. Five wiring
touch points (module, category `__init__.py`, `Category` entry, `core.py`
accessor forwarding `close`+`volume`, test module). Receipt in
`docs/StetsonjPv20Measured.md`; measurement scripts
`docs/measure_stetsonj_pv_20.py` and `docs/measure_stetsonj_pv_20_cpu.py`.
`docs/IndicatorDictionary.md` regenerated. Committed as `50d06b8`.

Required test subset green except the expected
`tests/test_gate_e_ledger.py::test_every_indicator_that_needs_a_row_has_one`
failure (Gate E owed, per the issue-solver's own rules — not a finding).

## Review round 1

Dispatched a Fletcher reviewer (`Explore`, read-only) against the module,
test module, receipt, measurement scripts, the wiring diffs, and
`docs/IndicatorDictionary.md`'s diff, with the original task text, the
issue's own formula, and the session's override rules (Gate E/F deferral,
file-scope allowlist) all passed in verbatim.

```
VERDICT: PASS
FINDINGS:
  - severity: MINOR
    location: tests/test_stetsonj_pv_20.py:134-139 (test_nan_volume_mid_span_poisons_the_window)
    problem:  The close-poison test proves both poisoning AND recovery once the bad bar
              falls out of the trailing span; the volume-poison sibling only proved
              poisoning (frame too short for the bad bar to ever fall out).
    fix:      Bump the frame and add a recovery assertion mirroring the close test.
  - severity: NIT
    location: pandas_ta/volume/stetsonj_pv_20.py:52-54 (docstring) and :143 (code)
    problem:  Docstring implied the sd==0 mask changes behavior; by hand-trace it is a
              no-op given IEEE754 0/0 already propagating to NaN with no
              nanmean/nanstd anywhere in the module.
    fix:      Reword the docstring to say the mask is a visible assertion of the rule,
              not a correction to different arithmetic; add an inline comment.
SUMMARY: The index arithmetic was hand-traced and checks out against the issue's
formula; every number in the receipt was independently reproduced bit-for-bit.
Gate B mutants are real, proven live and caught at all 16 offsets. Gate D's
bit-identical claim is sound. Wiring hits all five touch points, file scope stayed
inside the allowlist, nothing deleted or renamed, and the three named comparators
(PVCORR_20/RD_CORR_C_OBV_20/VPCI_5_20) and the Gate E/F deferral are handled per the
session rules. Only a test-symmetry gap and a slightly overstated docstring claim
survive, both cosmetic.
```

## Outcome

**PASS** on round 1 (only MINOR/NIT findings — does not gate). Both findings
were cheap and were applied anyway: the volume-poison test now asserts
recovery (frame 30 → 40 bars, added `out.iloc[36:].notna().all()`), and the
`sd == 0` mask's docstring + an inline comment now state plainly that it is
a visible assertion of an already-NaN rule, not a behavior change.
Required test subset re-run clean after the fix: same single expected
Gate-E-owed failure, 2389 passed, 7 skipped. CPU-restricted run (AVX512F/
AVX512_SKX/AVX2/FMA3 disabled): 23 passed.

No round 2 needed.
