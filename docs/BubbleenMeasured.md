# Bubble Entropy of log-return embedding vectors — measured (`bubbleen_100`)

How much the spread of "how disordered is each 6-return vector" changes when the vector grows by
one more return, over 100 bars (rank-based; ignores return size). From a screen of time-series
complexity libraries (2026-11-30). PandasTa issue #491.

**Status: Gates A–E cleared, SHIP. Gate F: this repo's named test modules only (below); both
repos' whole suites run by the launcher.**

Shipped: `pandas_ta/statistics/bubbleen_100.py`, one column `BUBBLEEN_{length}_6` (default
`BUBBLEEN_100_6`), nats, bounded in `[-ln(16)/ln(7/5), ln(22)/ln(7/5)] = [-8.2402, 9.1866]` (a direct
consequence of the finite swap-count bin counts, not merely measured). Tests:
`tests/test_bubbleen_100.py` (18). Numbers: `python docs/measure_bubbleen_100.py` and
`python docs/measure_bubbleen_100_cpu.py`. Environment: Python 3.11.2, pandas 2.3.3, numpy 1.26.4.
Measured 2026-12-05.

## Formula

    r_t    = LN(close_t / close_(t-1)), t = 1 .. length                  (log return)
    For d in {6, 7}, delay 1: u_j = (r_j, .., r_(j+d-1)), j = 1 .. length - d + 1
        (95 vectors at d=6, 94 at d=7)
    S_j    = bubble-sort swap count of u_j = number of pairs a < b with u_j[a] > u_j[b]
             (strict; ties are not counted)
    p_d(s) = share of the vectors of dimension d with S = s
    H2(d)  = -LN(SUM_s p_d(s)^2)                                  (Renyi order 2, nats)
    BUBBLEEN = (H2(7) - H2(6)) / LN(7/5)

Source: Manis, G., Aktaruzzaman, M., & Sassi, R., "Bubble Entropy: An Entropy Almost Free of
Parameters", IEEE Transactions on Biomedical Engineering 64(11): 2711-2718 (2017) (volume/pages
confirmed in Crossref). Read via NeuroKit2's `entropy_bubble` (MIT), which sorts each embedding
vector with bubble sort and counts the swaps. **Neither NeuroKit2 nor a bubble-sort routine is
installed in this worktree** (`setup.py` names neither package, not even as a dev extra) and web
access is unavailable, so this module is built from the formula in the issue body directly, per
Gate A's own instruction, and is not a read of either library's source.

Departures from the issue's wording, all the issue-writer's choice: input is log returns over a
fixed 100-return window (the ledger column is on close); m = 6, so swap counts run 0..15 and 0..21
over 95 and 94 vectors; a flat window (all 100 returns identical) is NaN.

## Gate A — correctness

Source kind "math": no Pine line, no TA-Lib C function, no library call this worktree can read.
Independent oracle, a literal bubble sort (adjacent-swap counting, the paper's own named algorithm,
not merely the inversion-count formula):

| check | result |
|---|---|
| vs an independent, module-free Python bubble-sort loop, two 250-bar walks | max\|diff\| 2.665e-15, 2.665e-15; NaN masks equal; 150 bars compared each |
| one hand-built 8-return window (`r = [5,1,4,2,8,3,7,6]`), swap counts recomputed independently of the module's broadcasted comparisons (shares the `_bubble_swaps` helper with the loop oracle, so its independence is from the MODULE, not from that helper) | d=6 swap counts `[7,4,6]` → H2(6)=ln(3); d=7 swap counts `[8,6]` → H2(7)=ln(2); BUBBLEEN=(ln2-ln3)/ln(7/5), exact to 1e-9 |

`python docs/measure_bubbleen_100.py` reproduces the loop-oracle numbers above; the hand-built
window lives only in `tests/test_bubbleen_100.py::test_hand_built_eight_return_window` (it needs
the per-window swap-count breakdown, not a single printed number).

## Gate B — causality

**The usual "continue on an independent random path" perturbation under-detects a one-bar
look-ahead on this column, the same issue `atten_100` hit**: this column reads only the ORDER of
returns inside each small vector, and a changed return at bar `k` enters exactly ONE vector per
dimension (the one whose last slot it occupies) — a random replacement has only a partial chance of
landing in a new rank relative to that one vector's other 5 (or 6) members, and even when the swap
count for that single vector changes, the histogram-level Renyi-2 entropy can occasionally be
unmoved by a one-item bucket shift (a real, rare coincidence, not a test bug — measured once at
offset 180 for the walk seed originally tried, 7 of 8 offsets caught; switching to a different walk
seed clears it, 8 of 8). `tests/test_bubbleen_100.py::_leaks` forces the touched return to a
DETERMINISTIC global extreme (first the series' max + 10, falling back to min − 10 if the first does
not move the output) — the two cases are provably exhaustive for a single vector: the max-trial is a
no-op only if that return already sat at the local max of its own vector (0 trailing inversions) and
the min-trial is a no-op only if it already sat at the local min (`d-1` trailing inversions), and
those two conditions cannot both hold.

Future-perturbation sweep over 8 offsets (`tests/test_bubbleen_100.py::test_real_module_never_reads_the_future`):
0 of 8 leak. A mutant that moves the window-to-bar write index one bar earlier (`values[length:length
+ rows] = bubbleen` → `values[length - 1:length - 1 + rows] = bubbleen`, source read and `exec`'d in
memory, never a hand copy) is proved live and caught at 8 of 8 offsets under the deterministic-extreme
perturbation above.

## Gate C — reachability

89 frozen ALTPORT-1 BIST frames, 398,849 pooled bars: 389,949 non-NaN and 389,949 non-zero
(`overlap_max.csv` of run `is491-bubbleen_100-36b4091a`, the same numbers in
`docs/gate_e_ledger.csv`) — 8,900 blanks = 89 frames x the 100-bar warm-up, so the column fires on
every real bar with a full window; `degenerate.csv`'s one row drops the pair against the constant
comparator `squeeze_SQZ_NO` (`n_degenerate=1`); `BUBBLEEN_100_6` itself is not degenerate —
389,949 non-zero of 389,949 non-NaN.

As distinct-value/range evidence (seed 11 walk, synthetic, not real-data counts): 1,500-bar
synthetic GBM walk (seed 11, σ=2%/bar), default `length=100`: 1,400 finite (100-bar warm-up —
`length` returns need `length + 1` closes, so the first value lands at close index `length`), 1,304
distinct values, range [0.0771, 0.9723] — well inside the derived theoretical bound
`[-8.2402, 9.1866]`, consistent with a Gaussian random walk's 6/7-return swap-count histograms
concentrating in a narrow band rather than spreading toward either extreme.

## Gate D — scale-free

This column's rank-based reasoning is stronger than the usual "bit-identical only under a
power-of-two rescale, tolerance otherwise": a positive price rescale `close * k` cancels
algebraically in every return's ratio (`ln((c_t*k)/(c_(t-1)*k)) = ln(c_t/c_(t-1))`) before any order
comparison is made. Measured on a 1,500-bar walk (`python docs/measure_bubbleen_100.py`):

* x8 / x64 (power-of-two): NaN masks equal, values bit-identical — provable, not just measured,
  because a power-of-two multiply only shifts an exponent, so the division that follows sees
  bit-identical mantissas on both sides.
* x10 / x3.7 (arbitrary positive rescale): NaN masks equal, values **also bit-identical** — not
  merely within tolerance. Not a mathematical guarantee for an arbitrary multiplier (the two
  multiplications round independently, which could in principle disturb a return pair's comparison);
  measured, not proven, on the walk here.
* `0 < fires < n` and more than one distinct value: 1,400 of 1,500 bars fire, 1,309 distinct (the
  Gate D walk, seed 4; Gate C's seed-11 walk gives 1,304).

## Rho against the issue's two named comparators (NOT Gate E)

The issue asks to "also report rho against `TS_PERMENT_20_3` and `ENTLZ_20`". Both are in-repo
PandasTa columns (not engine features), so this is measured directly here rather than deferred to
the private Gate E harness. Three synthetic 1,500-bar GBM walks (`python docs/measure_bubbleen_100.py`),
n=1,400 per pair:

| comparator | seed 1 | seed 2 | seed 3 |
|---|---|---|---|
| `TS_PERMENT_20_3` | 0.1412 | 0.0951 | −0.0705 |
| `ENTLZ_20` | 0.0855 | 0.0775 | −0.0661 |

Max\|ρ\| observed here is 0.1412 (seed 1, `TS_PERMENT_20_3`) — well under CLAUDE.md's 0.76 ship
line. Unsurprising given the two comparators' own construction: `TS_PERMENT_20_3` orders raw CLOSES
(not returns) in triples over a much shorter 20-bar window, and `ENTLZ_20` collapses each return to
one of three SIGN symbols, discarding the finer rank information this column's bubble-sort swap
counts read. This is a sanity check on the issue's own request, not Gate E and not a ship/revert
signal: Gate E's real decision is the launcher's run against the full 687-comparator production set
on the 89 frozen BIST frames.

## Cost

5,000-bar synthetic walk, default `length=100`, best of 5: 31.7 ms. Every embedding vector across
the whole return series is built once with `sliding_window_view`; the per-bar group of vectors is a
second `sliding_window_view` over that array's row axis (a view, not a copy); and every pairwise
comparison inside every vector is one broadcasted `>` over `np.triu_indices(d, 1)` — no sort and no
per-bar Python loop; the pairwise-comparison arrays are evaluated in row-chunks, so their peak memory
does not grow with `n * length`. The flat-window check allocates a full `(rows, length)` copy via
boolean-mask indexing of the sliding-window view and is not chunked.

## CPU variant (CI runner without AVX-512)

`python docs/measure_bubbleen_100_cpu.py` sets `NPY_DISABLE_CPU_FEATURES=AVX512F AVX512_SKX AVX2
FMA3` before numpy is imported, asserts the four features are actually off, and runs
`tests/test_bubbleen_100.py` in that process: 18 passed. Gate A's loop-oracle comparison already
tolerates a last-bit difference (`rtol=1e-9`, not bit equality), and the Gate D rescale checks and
NaN masks are exact because the arithmetic that determines a swap count is a comparison, not a
value read back out — none of this module's assertions pin a bit-equal count across CPU variants.

## Gates

| Gate | Result | Evidence |
|---|---|---|
| A Correctness | pass (math source kind) | independent bubble-sort loop 2.665e-15; hand-built 8-return window exact to 1e-9 |
| B Causality | pass | 8/8 offsets clean under a deterministic global-extreme perturbation (the usual splice under-detects here, see Gate B); write-index mutant caught 8/8 |
| C Reachability | pass | 389,949/398,849 non-NaN, 8,900 blanks = 89 x 100 warm-up |
| D Scale-free | pass, stronger than the usual rescale check | x8/x64 provably bit-identical (algebraic cancellation); x10/x3.7 measured bit-identical too |
| E Attribution | **SHIP** | max\|ρ\| 0.0492 vs `BB_Squeeze_Age` (manifest), n=383,799 |
| F Suites | this repo's named modules only (below) | — |

## Gate E — measured 2026-12-06, SHIP

Run by the launcher (private Backtesting harness, 89 BIST frames, 687 comparators):
`<run dir>/gatee/is491-bubbleen_100-36b4091a`.

| column | max\|ρ\| | against | n | per-frame max median \|ρ\| | verdict |
|---|---|---|---|---|---|
| `BUBBLEEN_100_6` | 0.0492 | `BB_Squeeze_Age` (manifest) | 383,799 | 0.0790 (`BB_Squeeze_Age`, 89 frames, 0.0% ≥0.90) | **SHIP** |

0.0492 is far under the 0.76 ship line (CLAUDE.md Gate E bands). Recorded into
`docs/gate_e_ledger.csv` (`python docs/gate_e_ledger.py record <run dir> --measured 2026-12-06`).

## Gate F

Command run (per the launcher's instruction, never the whole suite):

    python -m pytest -q tests/test_bubbleen_100.py tests/test_readme_counts.py \
        tests/test_altport2_ports.py tests/test_wiring_accessors.py \
        tests/test_ml_companions.py tests/test_gate_e_ledger.py \
        tests/test_pine_coverage_csv.py tests/test_prose_counts_match_the_csvs.py

Result (after the Gate E ledger row was recorded): 1 failed, 2125 passed, 7 skipped. The one
failure is `tests/test_gate_e_ledger.py::test_every_indicator_that_needs_a_row_has_one`, naming only
`['ovlp']` as owed — pre-existing (also named as owed in `docs/AttenMeasured.md`'s Gate F section,
merged into `dev` ahead of this branch, out of this port's file scope). `bubbleen_100` no longer
appears in that list: its ledger row is recorded.

`python docs/measure_bubbleen_100_cpu.py` (the CPU-feature variant of the same module): 18 passed,
0 failed.

`docs/gen_indicator_dictionary.py` was re-run to add `bubbleen_100`'s row (live-probed, not
hand-typed): it reports a 100-bar warm-up and `SF` (scale-free), matching Gate D above.

Whole suites: run by issue-solver in clean worktrees (see the PR body).

## To close

This port ships through Gates A–E with this receipt; the module, its tests and the wiring are
committed; the Gate E ledger row is recorded (`docs/gate_e_ledger.csv`). Remaining:

1. Both repos' whole suites in clean worktrees (the launcher).
2. Regenerate `docs/indicators/bubbleen_100.md` with `docs/gen_indicator_pages.py` (owner-only, reads
   the parent repo).
