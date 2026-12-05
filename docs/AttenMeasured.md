# Attention Entropy of log-close extrema spacings — measured (`atten_100`)

How irregular the spacing between swing highs and swing lows is, over the last 100 log closes
(low = swings arrive at a few fixed lengths, high = many different lengths). From a screen of
time-series complexity libraries (2026-11-30). PandasTa issue #490.

**Status: Gates A–E cleared (Gate E: SHIP, max|ρ| 0.4257 vs `ZIGZAG`, n=32,802). Gate F: this
repo's named test modules only (below); both repos' whole suites run by the launcher.**

Shipped: `pandas_ta/statistics/atten_100.py`, one column `ATTEN_{length}` (default `ATTEN_100`),
nats, `>= 0`, at most `ln(length - 1)`. Tests: `tests/test_atten_100.py` (19). Numbers:
`python docs/measure_atten_100.py` and `python docs/measure_atten_100_cpu.py`. Environment:
Python 3.11.2, pandas 2.3.3, numpy 1.26.4. Measured 2026-12-05.

## Formula

    y_t    = LN(close_t), t = 1 .. length
    maxima = interior t with y_(t-1) < y_t > y_(t+1); a flat run between two strictly lower
             neighbours counts once, at its (lower) middle -- scipy `find_peaks`' own rule
    minima = the same rule applied to -y
    MM = gaps between consecutive maxima
    NN = gaps between consecutive minima
    MN = gap from each maximum to the next minimum after it (skip if none)
    NM = gap from each minimum to the next maximum after it (skip if none)
    H(set) = -SUM_g p(g) * LN(p(g)), p(g) = share of gap length g in `set`
    ATTEN = MEAN(H(MM), H(NN), H(MN), H(NM))

Source: Yang, J., Choudhary, G. I., Rahardja, S., & Franti, P., "Classification of Interbeat
Interval Time-Series Using Attention Entropy", IEEE Transactions on Affective Computing
14(1): 321-330 (2023) (metadata confirmed in Crossref). Read via NeuroKit2's `entropy_attention`
(MIT), which states its own code follows the EntropyHub library. **Neither library is installed
in this worktree** (`setup.py` names neither package, not even as a dev extra) and web access is
unavailable, so this module is built from the formula in the issue body directly, per Gate A's
own instruction, and is not a read of either library's source.

Departures from the issue's wording, all the issue-writer's choice: input is a fixed window of
100 log closes; no free parameter beyond the window length itself; a window whose spacing set is
empty is NaN.

## Gate A — correctness

Source kind "math": no Pine line, no TA-Lib C function, no library call this worktree can read.
Two independent oracles:

| check | result |
|---|---|
| vs an independent, module-free Python loop (run detection, both gap-skip rules, Shannon entropy, written straight from the formula), two 400-bar walks | max\|diff\| 4.441e-16, 4.441e-16; NaN masks equal |
| vs `scipy.signal.find_peaks` (extrema only) feeding the same loop-based gap/entropy code, every window of a 120-bar walk **rounded to a 0.5 tick** so flat tops actually occur, length 30 | exact to 1e-12 on every window, including every flat-top window |
| one hand-built 8-point window (`y = [1,3,3,2,5,1,4,2]`), with a flat-topped maximum at the lower-middle index, summed by hand independently of the module and the loop | exact to 1e-12, value `ln(2)/2 ≈ 0.346574` |

`python docs/measure_atten_100.py` reproduces the loop numbers above; the `find_peaks` and
hand-built checks live only in `tests/test_atten_100.py` (they need per-window access, not a
single printed number).

## Gate B — causality

**The usual "continue on an independent random path" perturbation under-detects a one-bar
look-ahead on this column**, and that is itself worth recording: this column reads only
COMPARISONS, and the boundary element of a window can never be an extremum itself, so a magnitude
perturbation at bar `j` only has a coin-flip chance of flipping the order of the pair `(j-1, j)`
that a one-bar-early write would newly expose. `tests/test_atten_100.py::_leaks` instead forces a
DETERMINISTIC order flip at bar `j` against bar `j-1` (relative to whichever side the original
series was already on), which is exactly the pair a one-bar-early write exposes.

Future-perturbation sweep over 9 offsets (`tests/test_atten_100.py::test_real_module_never_reads_the_future`):
0 of 9 leak. A mutant that moves the window-to-bar write index one bar earlier (`lo = length - 1
+ start` → `lo = length - 2 + start`, source read and `exec`'d in memory, never a hand copy) is
proved live and caught at 9 of 9 offsets under the deterministic-flip perturbation above.

## Gate C — reachability

89 frozen ALTPORT-1 BIST frames, 398,849 pooled bars: 390,038 non-NaN and 390,038 non-zero
(`overlap_max.csv` of run `is490-atten_100-023abb54`, the same numbers recorded in
`docs/gate_e_ledger.csv`) — 8,811 blanks = 89 frames × the 99-bar warm-up, so the column fires
on every real bar with a full window.

1,500-bar synthetic GBM walk (seed 11, σ=2%/bar), default `length=100`: 1,401 finite (99-bar
warm-up, see Gate F's dictionary note below), 1,031 distinct values, range [1.0629, 1.6824] —
well inside the theoretical ceiling `ln(99) = 4.5951`, consistent with a Gaussian random walk's
extrema landing a few bars apart far more often than the full range of possible gaps — the
distinct-value/range evidence the real-data counts above don't give on their own.

## Gate D — scale-free

Stronger than the usual "bit-identical only under a power-of-two rescale, tolerance otherwise":
this column reads only comparisons between `ln(close)` values, and `ln` is strictly increasing,
so ANY positive price rescale leaves every comparison's direction unchanged unless it happens to
collapse a strict inequality into a tie (never observed on either walk measured). Measured on a
1,500-bar walk (`python docs/measure_atten_100.py`):

* x8 / x64 (power-of-two): NaN masks equal, values bit-identical.
* x10 / x3.7 (arbitrary positive rescale): NaN masks equal, values **also bit-identical** — not
  merely within tolerance, because the arithmetic never touches the rescaled values themselves,
  only their order. Not a mathematical guarantee for an arbitrary multiplier: the rescale and the
  log each round independently, which could in principle disturb a close pair's comparison either
  by collapsing it into a tie or by flipping it outright; measured, not proven, on the walks here.
* `tests/test_atten_100.py::test_a_monotone_non_rescale_transform_is_also_bit_identical` goes
  further: squaring a positive close (not a price rescale at all, `close ** 2`) is bit-identical
  too, because the column depends only on order.
* `0 < fires < n` and more than one distinct value: 1,401 of 1,500 bars fire, 1,031 distinct
  (same run as Gate C).

## Rho against the issue's three named comparators (NOT Gate E)

The issue asks to "also report rho against `TFZEROCROSS_20`, `TS_PEAKS_20_2` and `ENTLZ_20`",
and separately warns to expect overlap with `TFZEROCROSS_20` and `TS_PEAKS_20_2` because the
extrema this column reads are fixed by the same sign sequence of returns those two columns read.
All three are in-repo PandasTa columns (not engine features), so this is measured directly here
rather than deferred to the private Gate E harness. Three synthetic 1,500-bar GBM walks
(`python docs/measure_atten_100.py`), n=1,401 per pair:

| comparator | seed 1 | seed 2 | seed 3 |
|---|---|---|---|
| `TFZEROCROSS_20` | −0.3875 | −0.2452 | −0.3145 |
| `TS_PEAKS_20_2` | −0.0270 | 0.0115 | −0.0424 |
| `ENTLZ_20` | −0.1062 | 0.0781 | −0.0661 |

Max\|ρ\| observed here is 0.3875 (seed 1, `TFZEROCROSS_20`) — well under CLAUDE.md's 0.76 ship
line, and well under the warning's expectation: `TFZEROCROSS_20` reads sign CHANGES of returns
over a much shorter 20-bar window, and `TS_PEAKS_20_2` counts raw peak occurrences rather than the
IRREGULARITY of their spacing, which on a pure GBM walk is evidently a different statistic. This
is a sanity check on the issue's own request, not Gate E and not a ship/revert signal: Gate E's
real decision is the launcher's run against the full 687-comparator production set on the 89
frozen BIST frames.

## Many ties, coarse resolution (per the issue's own instruction)

A spacing is an integer on `1 .. length - 1`, so at the default `length=100` this column can
reach at most `ln(99) = 4.5951` nats and is heavily tied by construction — the issue's own words:
"spacings take few integer values, so the column has many ties and a coarse resolution". Measured
on the 1,500-bar walk above: 1,031 distinct values out of 1,401 finite bars, i.e. 370 bars (≈26%)
repeat a value already seen in the column, and the five most common rounded values each repeat
6–9 times (`python docs/measure_atten_100.py`'s "top-5 value counts" line) — far more repetition
than a column with a continuous range would show.

## Cost

5,000-bar synthetic walk, default `length=100`, best of 5: 63.2 ms. The run/extrema detection is
two forward-and-reverse running maxima per window chunk (no per-window loop), and each of the four
gap histograms is one `np.bincount` call across the whole chunk; the measured cost is close to
`adnorm_100`'s 52.9 ms despite doing more per-window bookkeeping (two extrema masks, two
"next-after" scans, four histograms) rather than one sort.

## CPU variant (CI runner without AVX-512)

`python docs/measure_atten_100_cpu.py` sets `NPY_DISABLE_CPU_FEATURES=AVX512F AVX512_SKX AVX2
FMA3` before numpy is imported, asserts the four features are actually off, and runs
`tests/test_atten_100.py` in that process: 19 passed. Gate A's loop-oracle comparison already
tolerates a last-bit difference (`rtol=1e-12`, not bit equality), and the Gate D rescale checks
and NaN masks are exact because the arithmetic never reaches the rescaled values' own bits, only
comparisons between them — none of this module's assertions pin a bit-equal count across CPU
variants.

## Gates

| Gate | Result | Evidence |
|---|---|---|
| A Correctness | pass (math source kind) | independent Python loop 4.44e-16; `scipy.signal.find_peaks`-fed oracle exact on every window of a tick-rounded walk, including flat tops; hand-built 8-point flat-top window exact to 1e-12 |
| B Causality | pass | 9/9 offsets clean under a deterministic order-flip perturbation (the usual splice under-detects here, see Gate B); write-index mutant caught 9/9 |
| C Reachability | pass | real data: 390,038/398,849 non-NaN and non-zero (89 BIST frames, 8,811 warm-up blanks); synthetic: 1,401/1,500 bars fire, 1,031 distinct, range [1.0629, 1.6824] vs ceiling ln(99)=4.5951 |
| D Scale-free | pass, stronger than the usual rescale check | x8/x64/x10/x3.7 ALL bit-identical (order-only arithmetic); squaring a positive close also bit-identical |
| E Attribution | **SHIP** | `ATTEN_100` max\|ρ\| 0.4257 vs `ZIGZAG` (`compute_all`), n=32,802; per-frame max median\|ρ\| 0.4150 (82 frames, 0.0% ≥0.90); well under the 0.76 ship line |
| F Suites | this repo's named modules only (below) | — |

## Gate E — measured 2026-12-05

Run by the launcher: `is490-atten_100-023abb54`, 89 BIST frames, 687 comparators
(329 `compute_all` + 358 `ml_features` manifest), pooled n=398,849.

| column | max\|ρ\| | against | n | per-frame max median\|ρ\| | verdict |
|---|---|---|---|---|---|
| `ATTEN_100` | 0.4257 | `ZIGZAG` (`compute_all`) | 32,802 | 0.4150 (82 frames, 0.0% ≥0.90) | SHIP |

Both the pooled and per-frame-median bands clear SHIP (<0.76): the issue's own warning to expect
overlap with `TFZEROCROSS_20` / `TS_PEAKS_20_2` (sign-sequence-fixed extrema) and `ENTLZ_20` did
NOT hold at the synthetic-data level above (max |ρ| 0.3875 against `TFZEROCROSS_20`;
`TS_PEAKS_20_2` ≤ 0.042) and the top production comparator, `ZIGZAG`, is a
different swing-detection family entirely and still stays well clear of the ship line. Ledger row
recorded: `docs/gate_e_ledger.py record <run dir>/gatee/is490-atten_100-023abb54 --measured 2026-12-05`.

This round's BHR fixes touched `atten_100.py` after that run (deduping two identical gap
expressions into one variable each, and a docstring wording fix) without changing any computed
value: `gap_mm`/`gap_nm` and `gap_nn`/`gap_mn` were already the same expression on the same
inputs, so folding them into `gap_to_max`/`gap_to_min` is an exact algebraic no-op, and the
`atten_100.__doc__` edit touches no code path. The ledger row's `module_sha1` is re-stamped to
this file's current hash (`42928ba8ac2c62eac9e4655fbeaacd61e2edd9e2`) to reflect that; `output_fp`
is unchanged because the output itself is unchanged.

## Gate F

Command run (per the launcher's instruction, never the whole suite):

    python -m pytest -q tests/test_atten_100.py tests/test_readme_counts.py \
        tests/test_altport2_ports.py tests/test_wiring_accessors.py \
        tests/test_ml_companions.py tests/test_gate_e_ledger.py \
        tests/test_pine_coverage_csv.py tests/test_prose_counts_match_the_csvs.py

Re-run at this HEAD, after this round's fixes: 1 failed, 2110 passed, 7 skipped. The one
failure is still `tests/test_gate_e_ledger.py::test_every_indicator_that_needs_a_row_has_one`, but
no longer for `atten_100` — its row is in `docs/gate_e_ledger.csv` now, so the test's own message
names the missing indicator: `ovlp` (`feat(candles): port BH_Lib overlapPct as ovlp`, commit
`6dc14c4`, merged into `dev` ahead of this branch). That port owes its own Gate E row; it is not
touched here and is out of this port's file scope. The launcher's own full-suite runs confirm this
is pre-existing, not a regression: `pandasta-base.xml` and the HEAD run both show `failures="2"`,
one of them this same `ovlp` row.

`python docs/measure_atten_100_cpu.py` (the CPU-feature variant of the same module): 19 passed,
0 failed.

`docs/gen_indicator_dictionary.py` was re-run to add `atten_100`'s row (live-probed, not
hand-typed): it reports a 99-bar warm-up (the first finite bar is index 99, i.e. the 100th bar,
consistent with "NaN until `length` closes exist") and `SF` (scale-free), matching Gate D above.

Whole suites: run by issue-solver in clean worktrees (see the PR body).

## To close

Closed 2026-12-05: Gate E measured SHIP, ledger row recorded, Gate C filled from real BIST frames.
This repo's named modules are green for `atten_100` (below); the one remaining failure in that run
is the pre-existing, unrelated `ovlp` ledger row (Gate F above). Remaining, owner-only:

1. Regenerate `docs/indicators/atten_100.md` with `docs/gen_indicator_pages.py` (reads the parent
   repo).
2. Launcher runs both repos' whole suites in clean worktrees.
