# Task: fix astoch_er receipt per round-1 pre-push gate

## Implementation

Edited `docs/AstochErMeasured.md` only:

1. Status block (was :3-11): rewrote the headline sentence so `smi_SMI_5_20_5` carries
   its own measured `pct_frames_ge_090` (76.40449438202246%, `perframe.csv` row 5) and
   `Stoch_K`'s separate median (0.9147818230509429) and percentage
   (95.50561797752809%, `perframe.csv` row 1) are stated on their own. Also reworded
   "the code at `d9c2c06c` (commit `c8fcef4`)" to "The launcher's Gate E run, slug
   `is441-astoch_er-d9c2c06c`, measured commit `c8fcef4`" so only one sha is presented
   as a commit.
2. Gate C row (Gates table): "395,825 of those non-zero (218 at exactly 0 or 100)" →
   "395,825 of those non-zero, i.e. 218 bars read exactly 0.0 (`non_nan - non_zero`);
   the harness does not report bars at exactly 100, so the 100 rail is unmeasured on
   real data." Verified `396,043 - 395,825 = 218` against `overlap_max.csv`'s
   `non_nan`/`non_zero` columns.
3. Gate E section preamble (was :65-74): removed the two-sha framing and the false
   "only outputs file handed to this session" parenthetical — all five run-folder
   files (`overlap_max.csv`, `top25.csv`, `perframe.csv`, `degenerate.csv`,
   `meta.json`) exist and were read.
4. Gate E results table: fixed doubled `%%` → `%`; `687, **1** degenerate` →
   `687, **1** degenerate (\`squeeze_SQZ_NO\`, constant)`; appended a paragraph
   quoting `top25.csv`'s top-5 pooled |ρ| ranking and `perframe.csv`'s per-frame
   medians/percentages for the same five comparators, and named the single
   `degenerate.csv` entry.
5. "Not measured" section: deleted the stale "full per-frame ranking... only
   overlap_max.csv and meta.json were handed" bullet (false — all five files were
   available and are now quoted above); rewrote the 0-or-100 bullet to
   "the 2,806 NaN bars, the 218 bars at exactly 0.0, and the (unmeasured) count at
   exactly 100."
6. Post-gate NIT (flagged by the Fletcher reviewer below, not the original gate):
   split the "Why STRUCK" sentence that glued `smi_SMI_5_20_5` and 95.5% in the same
   clause (readable as mis-attributed on a first pass, though not actually wrong) into
   two sentences, each number against its correct comparator.

All new numbers were copied from, and cross-checked against, the raw files under
`/home/tolga/.issue-solver/runs/20261130-164643-441/gatee/is441-astoch_er-d9c2c06c/`
(`overlap_max.csv`, `top25.csv`, `perframe.csv`, `degenerate.csv`, `meta.json`) and
the committed `docs/gate_e_ledger.csv` row — not retyped from the old prose.

## Verification run

```
python -m pytest -q tests/test_readme_counts.py tests/test_altport2_ports.py \
    tests/test_wiring_accessors.py tests/test_ml_companions.py tests/test_gate_e_ledger.py \
    tests/test_pine_coverage_csv.py tests/test_prose_counts_match_the_csvs.py
```
Result (both before and after the final NIT fix): `1813 passed, 7 skipped` — unchanged
from the pre-fix receipt session's own count, since this is a doc-only edit.

## Review round 1

```
VERDICT: PASS
FINDINGS:
  - severity: NIT
    location: docs/AstochErMeasured.md:106-108 ("Why STRUCK" paragraph)
    problem: The sentence "the top-5 comparator by per-frame median (`smi_SMI_5_20_5`)
      sits at 0.9151, with 95.5% of the 89 frames at or over 0.90 for the `Stoch_K`
      comparator alone" reads, on a first pass, as if the 95.5% belongs to
      `smi_SMI_5_20_5` (same clause, same subject) until the trailing "for the
      `Stoch_K` comparator alone" saves it. It is factually correct (95.5% is indeed
      Stoch_K's figure per perframe.csv row 1) but is the same kind of glued-together
      sentence structure that caused MAJOR 1, just not actually wrong this time.
    fix: Split into two sentences, e.g.: "...and the top-5 comparator by per-frame
      median, `smi_SMI_5_20_5`, sits at 0.9151 (76.4% of frames >= 0.90). `Stoch_K`
      alone clears the per-frame bar even harder, at 95.5% of the 89 frames >= 0.90."
SUMMARY: All five originally-flagged defects were fixed and the fixes are accurate.
MAJOR 1 is resolved — the headline block now correctly pairs smi_SMI_5_20_5 with
76.40449438202246% and Stoch_K with 95.50561797752809%, both verified against
perframe.csv. MAJOR 2 is resolved — the Gate C row and the "Not measured" bullet now
correctly state 218 bars read exactly 0.0 (396,043 non_nan - 395,825 non_zero,
verified against overlap_max.csv) and explicitly flag the 100 rail as unmeasured,
dropping the old false "0 or 100" merge. The MINOR is resolved — the false "only
outputs file" claim is gone, replaced with real quotes from top25.csv's top-5 pooled
rho ranking and perframe.csv's per-frame medians/percentages for the same five
comparators (every figure checked byte-for-byte against the CSVs and matching), and
degenerate.csv's single entry is now named (`squeeze_SQZ_NO`, constant) instead of
the bare "1 degenerate." NIT 1 is resolved — all three mentions of `d9c2c06c` now
correctly read as the run slug, with `c8fcef4` unambiguously identified as the
measured commit. NIT 2 is resolved — the doubled "%%" is gone, confirmed absent by
grep. The only residual issue is a stylistic near-miss in the unedited "Why STRUCK"
prose that echoes the shape of the original MAJOR 1 bug without actually reproducing
its error; it's accurate as written, just awkward, and does not block the gate.
```

PASS, round 1. The one residual NIT (the "Why STRUCK" sentence) was fixed anyway
(see Implementation step 6, applied after this review returned, before committing) —
cheap and safe, no re-review needed since the gate already PASSed and the fix is a
pure rewording of already-correct numbers into two sentences.

## Outcome

Task done, round 1 PASS (plus one cheap post-PASS stylistic cleanup). No escalation.
