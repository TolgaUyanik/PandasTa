# Pre-push gate — round 1 fixes (HEAD 52e2098352b6)

This is a second gate, run by the issue-solver launcher's pre-push review
(not this skill's own round-1 Mode-B loop, recorded in `01-stetsonj-pv-20.md`)
against the committed receipt at HEAD `52e2098352b6`. Its verdict was
REVISE with one MAJOR, two MINOR and two NIT findings.

## Gate's verdict (verbatim, abbreviated)

```
VERDICT: REVISE
FINDINGS:
  - severity: MAJOR
    location: docs/StetsonjPv20Measured.md:143-153 and :155-167
    problem:  the issue asks to report rho against PVCORR_20, RD_CORR_C_OBV_20
              and VPCI_5_20; the receipt instead asserted "all three sit below
              0.4322" inferred from absence in top25.csv, without establishing
              that the three columns are even in the frozen 687-comparator set.
    fix:      compute the three rho values directly, or (if that's not
              possible) delete the unsupported bound and say the requirement
              is owed.
  - severity: MINOR
    location: docs/StetsonjPv20Measured.md:122 (Gate C row)
    problem:  Gate C row disclaims real-data counts already present elsewhere
              in the same document.
    fix:      mark Gate C "pass", cite the real-data counts.
  - severity: MINOR
    location: docs/StetsonjPv20Measured.md:13-15 vs :193-199
    problem:  status banner says "tests green"; suite-run section says
              "1 failed, 2396 passed, 7 skipped".
    fix:      make the banner match the suite-run section.
  - severity: NIT
    location: tests/test_stetsonj_pv_20.py:1061-1074
    problem:  no combined-axis (price+volume) tolerance test, though the
              receipt's Gate D table cites a combined-axis number.
    fix:      add a parametrized [10.0, 3.7] combined-scale test.
  - severity: NIT
    location: pandas_ta/volume/stetsonj_pv_20.py:27 and :45-47
    problem:  "ddof=1, pandas' default" (misleading: computed via numpy,
              whose default is ddof=0); "an exec'd ... mutant" singular when
              two exist.
    fix:      correct both docstring lines.
```

## What this session could and couldn't do

Both repos' Gate E engine (`../Backtesting`) is outside this worktree and
this session is barred from reading or writing it — Gate E is the
launcher's job, never this session's. So the MAJOR finding's primary fix
(measure the three named comparators directly) was not available. The
finding itself names the fallback for exactly this case: "If the owner
cannot re-run over those frames, delete both 'all three sit below 0.4322'
sentences and say plainly that the run's frozen 687-comparator set does not
contain the three named columns ... and the requirement is owed." That
fallback was applied.

## Fixes applied

1. **MAJOR** — rewrote `docs/StetsonjPv20Measured.md`'s "Gate E (measured)"
   and "Non-redundancy" sections. Deleted both "all three sit below 0.4322"
   sentences. In their place: counted `n_comparators` directly across all
   292 data rows of `docs/gate_e_ledger.csv` (687 on every row, no
   exceptions); cited `pvcorr`'s own ledger row (`docs/gate_e_ledger.csv:178`,
   run `is18-pvcorr-24bedf24`, measured 2026-10-31, max_abs_rho
   `0.647491564221929` against `PVT_Slope_norm`) exactly as recorded, not
   paraphrased; stated the reasoning that if any of the three columns had
   grown the comparator set on addition, a ledger row recorded after that
   addition would show `n_comparators` > 687, and none does — so whether the
   set contains them is unestablished, not "below 0.4322". Closed with an
   explicit statement that this session cannot measure the three ρ values
   (private Gate E cache, outside this worktree) and the requirement is
   owed to the launcher's run or a later receipt session.
2. **MINOR** (Gate C row) — changed `pass`, cited the real-data counts
   (387,130 non-NaN/non-zero of 398,849 pooled bars, 89 frames, run
   `is506-stetsonj_pv_20-e60d9c0c`) alongside the synthetic-walk detail.
3. **MINOR** (banner/suite-run mismatch) — rewrote the status banner to
   state the actual suite result rather than "tests green".
4. **NIT** (combined-scale test) — added
   `test_both_scales_within_tolerance`, parametrized `[10.0, 3.7]`, to
   `tests/test_stetsonj_pv_20.py`, mirroring the two adjacent price-only /
   volume-only tolerance tests but scaling both `close` and `volume`
   together. Test count: 23 -> 25. Propagated the new count everywhere it
   is cited in the receipt doc, including re-running
   `python docs/measure_stetsonj_pv_20_cpu.py` (CPU-dispatch-disabled run:
   23 -> 25 passed).
5. **NIT** (docstring slips) — applied both wording fixes, then discovered
   they changed `pandas_ta/volume/stetsonj_pv_20.py`'s byte content, which
   changed its sha1, which broke
   `tests/test_gate_e_ledger.py::test_row_still_describes_its_module` (the
   already-recorded Gate E ledger row for `stetsonj_pv_20` pins the old
   module sha1, and this session cannot re-run Gate E to re-record it).
   **Reverted** both docstring edits — `git diff HEAD --
   pandas_ta/volume/stetsonj_pv_20.py` is empty. This NIT is deliberately
   left open: fixing it is not safe while the ledger row stands unrecomputed.

## Verification

Targeted suite, same list the pre-push gate named:

    python -m pytest -q tests/test_stetsonj_pv_20.py tests/test_readme_counts.py \
        tests/test_altport2_ports.py tests/test_wiring_accessors.py \
        tests/test_ml_companions.py tests/test_gate_e_ledger.py \
        tests/test_pine_coverage_csv.py tests/test_prose_counts_match_the_csvs.py

Result: **1 failed, 2398 passed, 7 skipped**. The one failure,
`tests/test_gate_e_ledger.py::test_every_indicator_that_needs_a_row_has_one`,
is expected per this session's standing instructions (Gate E owed until the
launcher runs it) — not a finding.

## Round-2 reviewer verdict

A fresh `Explore` subagent (Fletcher persona, read-only) re-reviewed the
fixes against the gate's own findings, independently recomputing the
`n_comparators` count, cross-checking the `pvcorr` ledger citation, reading
the raw `gatee/is506-stetsonj_pv_20-e60d9c0c/` run output, re-running the
targeted suite and the CPU-dispatch wrapper, and confirming the module file
diff is empty.

```
VERDICT: PASS
FINDINGS:
SUMMARY: All five round-1 findings are honestly closed. The MAJOR
comparator-rho claim was not disguised as a re-measurement -- it was
rewritten into a hedged, fully-evidenced "owed" disclosure ... Clean round.
```

(Full text in the session transcript; abbreviated here for the receipt.)
