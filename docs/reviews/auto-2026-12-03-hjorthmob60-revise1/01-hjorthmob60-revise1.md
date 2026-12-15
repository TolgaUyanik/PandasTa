# hjorthmob60-revise1 — fix pre-push review gate findings

Task text (verbatim, from the command's quoted contract):

```
VERDICT: REVISE

FINDINGS:
  - severity: MAJOR
    location: docs/measure_hjorthmob_60.py:140, tests/test_hjorthmob_60.py:204, docs/HjorthMob60Measured.md:48 (Gate A row, third check)
    problem:  Gate A's third check is mis-derived, and the receipt then explains the resulting gap with a false cause. `_ramp_plus_noise` builds `logp = slope*t + np.cumsum(eps)`, i.e. the noise is CUMULATIVE, so `dv[t] = slope + eps[t]` and `sd(dv) = sigma`. The check nevertheless predicts the numerator as `math.sqrt(2.0) * sigma`, which is only correct for iid noise added to the LEVEL (`eps_t - eps_{t-1}`). That spurious 1.414 is essentially the entire reported shortfall: the measured ratios 0.66-0.71 are 1/sqrt(2) = 0.707 scaled slightly by the walk's own contribution to `sd(v)`. The receipt instead attributes the gap to "the issue states an approximation", so the one check that is supposed to connect the column to the issue's own `sd(return)/|slope|` story reports the issue's identity as ~30% off when, on these frames, it actually holds to a few percent. The shipped column's mathematics is unaffected — the two real oracles (per-window `sliding_window_view`, `math.fsum` loop) agree to 1e-13/1e-15 — but this Gate A piece does not hold as written.
    fix:      Drop the `sqrt(2.0)`: `predicted = sigma / (slope * LENGTH / math.sqrt(12.0))` in both the measure script and the test (or switch `_ramp_plus_noise` to level noise, `logp = slope*t + eps`, and keep the `sqrt(2)`). Re-run `python docs/measure_hjorthmob_60.py a` and restate the Gate A row with the new ratios, and name the real residual cause: the window's `sd(v)` also carries the random walk's own spread (≈ `sigma*sqrt((L+1)/6)` ≈ 0.0127 in quadrature with the ramp's 0.0352 at `slope=0.002`), which is why the ratio is a few percent under 1 and rises with `|slope|`.
  - severity: MINOR
    location: docs/HjorthMob60Measured.md:126-135 (Gate F) and tests/test_hjorthmob_60.py:77-80 (module docstring, last paragraph)
    problem:  Both still say the targeted run's one failure is `test_gate_e_ledger.py::test_every_indicator_that_needs_a_row_has_one`, "EXPECTED until the launcher's Gate E run lands and a receipt session records this port's `docs/gate_e_ledger.csv` row" — but HEAD contains that row (`docs/gate_e_ledger.csv:94`), and the same file now records the Gate E SHIP. The receipt contradicts itself, and `tests.md` shows HEAD's single whole-suite failure is the pre-existing base failure, not this one.
    fix:      In the Gate F section, mark the `1 failed` line as the pre-ledger run and add the post-ledger re-run result (or state that the row landed in a later commit and the test now passes); delete the "until the row lands" paragraph from the test docstring.
  - severity: MINOR
    location: docs/HjorthMob60Measured.md:50, :66, :74-78
    problem:  "walk (GBM, σ=1.5%/bar)" and "white noise (iid log returns)" are the same process: `_white_noise` is `100*exp(cumsum(normal))`, identical in form to `_walk`, and the column is exactly invariant to a scaling of all returns (`sqrt(var(dv)/var(v))` is homogeneous of degree 0 in σ), so the two frames differ only by seed. Presenting them as two distinct regimes overstates frame coverage, and the explanation that disclosure magnitude "varies with the frame's own autocorrelation structure (strongest on the walk, weakest on the AR(1) path)" is wrong for the walk/white-noise pair (−0.5902 vs −0.4737 is seed noise between two draws of one law).
    fix:      Either relabel the fourth frame as a second walk seed and say the walk/white-noise spread is sampling noise, or replace `_white_noise` with a genuinely different regime (e.g. iid noise on the LEVEL, or a jump/regime-switch frame) and re-measure both the Gate C row and the disclosure table.
  - severity: MINOR
    location: pandas_ta/statistics/hjorthmob_60.py:174-176
    problem:  "a bad close spoils two log-close positions and so the `length + 1` windows that hold it" — a bad close spoils ONE log-close position in `v` and TWO positions in `dv`. Both routes empty 61 windows, so the stated count is right and the reason is not.
    fix:      Reword to "a bad close empties one `v` position and two `dv` positions, and so the `length + 1` windows that hold it".
  - severity: MINOR
    location: pandas_ta/statistics/hjorthmob_60.py:169
    problem:  "Causal: bar T reads closes T - length .. T" omits the whole-series anchor close, which every bar also reads. It is not look-ahead (the anchor precedes T and cancels to 2.0e-14, as the receipt's Guard 4 measures), but the one-line summary contradicts the anchor design the rest of the same docstring explains.
    fix:      "Causal: bar T reads closes T - length .. T, plus the series' anchor close (earlier than T; it cancels to rounding, measured 2.0e-14 — see Guards in docs/HjorthMob60Measured.md)."
  - severity: NIT
    location: docs/HjorthMob60Measured.md:51 (Gate D row)
    problem:  Two inconsistencies inside one row. It pins the plain-`log(close)` spelling at "0/1,440 at ×8" unhedged, while the design table and the CPU-check section of the same file record "0-1 / 1,440" as CPU-dependent and the test deliberately asserts only `< 1440`. It also says "> 100 distinct values pinned in the test module", but the only `nunique() > 100` pin is at `length=2`; the default-length frames pin `nunique() > 1`.
    fix:      Write "0 or 1 of 1,440 (CPU-dependent; see 'CPU check')" and "`nunique() > 1` pinned at the default length, `> 100` at `length=2`".
```

Clarifications that apply: none (contract fully specified what to fix and the allowed leniency for MINOR/NIT).

## Execution log

- Edited `docs/measure_hjorthmob_60.py` Gate A3: dropped the spurious `sqrt(2.0)` factor. `predicted = sigma / (slope * LENGTH / math.sqrt(12.0))`.
- Edited `tests/test_hjorthmob_60.py::test_tracks_the_issues_own_trending_window_identity`: same predictor fix, tightened tolerance from `0.2x`-`5.0x` to `0.8x`-`1.2x`, rewrote the docstring to name the real residual cause and drop "the issue states an approximation" as the excuse.
- Ran `python docs/measure_hjorthmob_60.py a`: ratios 0.937 / 0.986 / 1.003 for slopes 0.001/0.002/0.004 (previously 0.66-0.71 under the wrong predictor).
- Updated `docs/HjorthMob60Measured.md`'s Gate A row with the new ratios and the quadrature-residual explanation.
- Updated `docs/HjorthMob60Measured.md`'s Gate F section: recorded both the pre-ledger run (`1 failed, 2018 passed, 7 skipped`) and a post-ledger re-run (`2026 passed, 7 skipped`, zero failures).
- Deleted the "until the row lands" paragraph from `tests/test_hjorthmob_60.py`'s module docstring; replaced with a statement that the ledger row has landed.
- Relabeled the fourth frame ("white noise") as a second walk seed throughout `docs/HjorthMob60Measured.md` (Gate C row, disclosure table, disclosure prose) and added the sampling-noise explanation; added clarifying docstrings to `white_noise()`/`_white_noise()` in the measure script and test module (no renames, no assertion changes).
- Fixed the Gate D NIT in `docs/HjorthMob60Measured.md`: "0 or 1 of 1,440 (CPU-dependent...)" and the corrected `nunique()` claim.
- ASSUMPTION: did **not** apply the two MINOR fixes to `pandas_ta/statistics/hjorthmob_60.py` (the causal-line and the "two log-close positions" wording). Reason: `docs/gate_e_ledger.csv` already carries a Gate E SHIP row for this indicator, keyed in part on `module_sha1` — a sha1 of that exact file's bytes at measurement time (`tests/test_gate_e_ledger.py::test_row_still_describes_its_module`, `docs/gate_e_ledger.py`'s `lf_sha1`/`_check_run`). Editing the file (verified empirically) immediately broke that test, because the file's sha1 no longer matched the recorded row, and this session cannot re-run Gate E (no access to the private Backtesting engine) to re-establish it. Reverted the file to the exact committed state (`git restore pandas_ta/statistics/hjorthmob_60.py`) and left those two MINOR findings unfixed rather than break ledger integrity. This is the most conservative reading available: an unfixed wording nit is reversible; a broken, unrecoverable-this-session ledger row is not.

## Review round 1

```
VERDICT: PASS
FINDINGS:
SUMMARY: The sqrt(2) derivation error is actually gone — both the measure script and the test now use predicted = sigma / (slope * LENGTH / sqrt(12)), the tolerance band was tightened to 0.8x-1.2x instead of left loose, and I reran the script myself and got your exact 0.937/0.986/1.003 — that's not theater, that's a fixed check. Measured.md states the real cause (the walk's own contribution to sd(v) in quadrature) and explicitly disavows the old "issue states an approximation" excuse instead of quietly deleting it. The Gate F self-contradiction is resolved with both runs on record, not just a search-and-replace. The white-noise relabeling touched every location the finding named, is honest about being sampling noise between two draws of one law, and didn't rename anything that would've broken other tests. The refusal to touch the module file isn't an excuse — I computed sha1sum on the file myself, it matches the ledger's module_sha1 bit for bit, and I read lf_sha1/test_row_still_describes_its_module myself: that assertion is real, and a docstring edit would trip it. The Gate D NIT landed as described. I ran your test suite and your measure script independently rather than taking your numbers on faith, and they match. This is what a fix looks like when someone actually checks their own work instead of asserting it's done.
```

### Fixes applied
n/a — PASS on round 1, no further fixes needed.

## Outcome
PASS (round 1)
