# /brutally-honest-review -- VDU-5-50, round 2

Target: fixes applied after the pre-push gate's round-1 REVISE (HEAD 7d9307128970),
committed at 44c41cc. Files: `docs/VduMeasured.md`, `docs/measure_vdu.py`, `tests/test_vdu.py`.

VERDICT: PASS
FINDINGS:
  - severity: MINOR
    location: pandas_ta/volume/vdu.py:56
    problem:  The docstring still says "(49 bars in all at the defaults)" for the NaN footprint of a gap bar; the true total is 50 (own bar + 49 following), per the port's own test (`tests/test_vdu.py:102`, `isna().sum() == 49 + 50`) and the sibling `maxvol_adv.py` ("50 bars in all"). This is a real, still-wrong number in the shipped module. Verified the decline is honest, not an excuse: `sha1sum pandas_ta/volume/vdu.py` = `0417140716176e4c9b4a9215c51478d45156a2de`, which is exactly the `module_sha1` already recorded in `docs/gate_e_ledger.csv` for `vdu:VDU_5_50` (run `is476-vdu-25487876`, measured 2026-12-05); `tests/test_gate_e_ledger.py::test_row_still_describes_its_module` hashes the on-disk file and fails outright (not skip) on any mismatch when `GATE_E_PENDING_OK` is unset, which is confirmed by reading `_owed()`'s logic. Re-recording the ledger was correctly not attempted (Gate E is owner/launcher-only in this workflow). The decline is real and correctly bounded, not a convenience.
    fix:      Carry this as a tracked follow-up for the next round that re-runs Gate E anyway (already noted in `docs/VduMeasured.md` Gate F section): change "(49 bars in all at the defaults)" to "(50 bars in all at the defaults)" in the same commit that re-measures and re-records the ledger row, so the sha1 and the ledger move together.
SUMMARY: Every CRITICAL and MAJOR from round 1 is genuinely fixed, not just reworded to look fixed. The invented "<0.31" bound on MAXVOLADV_14_50 is gone, replaced with an honest "not measured on real data by this run" plus a synthetic sanity figure independently re-run (`python docs/measure_vdu.py` reproduces n=1151, rho=-0.02645309214419723 to the last digit), clearly labeled as not a substitute for the real Gate E run. The per-frame table count/membership, the dropped 0.8302/4-of-89 and squeeze_SQZ_NO disclosures, the "pending" staleness, the x1000->x0.001 header, and the 2.3e-16/4.3e-16->2.2e-16/4.2e-16 rounding NIT all check out byte-for-byte against perframe.csv, degenerate.csv, top25.csv, and the ledger row's module_sha1. The one declined MINOR fix is not a dodge: confirmed the sha1 match, confirmed the test fails outright (not skips) locally, and the author correctly avoided the worse move of hand-re-recording an owner-only ledger row.

Round cap: PASS at round 2 of 3. No round 3 needed.
