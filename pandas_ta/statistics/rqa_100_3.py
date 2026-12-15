# -*- coding: utf-8 -*-
"""RQADET_100_3 -- issue #505. Recurrence quantification analysis (RQA): Webber, C.L. and Zbilut,
J.P., "Dynamical assessment of physiological systems and states using recurrence plot strategies",
Journal of Applied Physiology 76(2): 965-973 (1994); measure definitions as in Marwan, N., Romano,
M.C., Thiel, M. and Kurths, J., "Recurrence plots for the analysis of complex systems", Physics
Reports 438(5-6): 237-329 (2007). Read in `complexity_rqa` of the NeuroKit2 library (MIT) and
`NL_RQA` of the hctsa library (GPL-3.0; header only, no code copied); both citations confirmed
against Crossref. Both libraries agree on the construction: delay embedding, a recurrence matrix
from a distance threshold, DET and LAM as shares of recurrent points on diagonal and vertical
lines.

Departures, each the issue-writer's own choice: a fixed recurrence rate of 10% sets the radius
(hctsa's convention; NeuroKit2's default of 0.2 sd leaves almost no recurrent points at m = 3); a
Theiler window of 3 excludes near-diagonal self-matches; input is the window of LOG CLOSES, not
returns (hctsa standardises the return series, but on returns the 3-vectors are a noise cloud); m =
3, delay 1, minimum line length 2 (lmin). One recurrence matrix yields both DET and LAM, but only
DET ships (see "Why LAM does not ship" in `rqa_100_3`'s docstring below): the issue's own rule is
"ship both only if their mutual |rho| is below the gate, else keep DET", and Spearman rho(DET, LAM)
measured across 10 independent GBM-noise frames in [0.8837, 0.9308], mean 0.9070, median 0.9072 --
right at this repo's 0.90 redundancy line (individually, 6 of the 10 clear it; 4 do not) --
`docs/RqaMeasured.md`. This is a different object from SAMPEN_60 (#473): SAMPEN counts template
MATCHES, this counts LINE STRUCTURE (runs of consecutive matches) in the same matrix.
"""
import numpy as np
from numpy.lib.stride_tricks import sliding_window_view
from pandas import DataFrame

from pandas_ta.utils import get_offset, verify_series

WINDOW_LEN = 100            # L: log closes per window
M = 3                        # embedding dimension
# delay = 1 is not a separate variable: at delay 1 the embedded vector
# X_j = (y_j, y_(j+1), y_(j+2)) is 3 CONSECUTIVE log closes, exactly what
# `sliding_window_view(window, M, axis=-1)` below reads with no stride argument.
N_VEC = WINDOW_LEN - (M - 1)                       # n = 98 delay-embedded vectors, j = 1 .. 98
THEILER = 3                  # Theiler window w: |j - k| < 3 is excluded, treated as 0 in R
RR = 0.10                    # fixed recurrence rate (hctsa's convention)
LMIN = 2                     # minimum diagonal/vertical line length

# Admissible upper-triangle pairs (j < k, k - j >= THEILER): np.triu_indices(n, k=THEILER) selects
# exactly the pairs with column - row >= THEILER, i.e. k - j >= 3 -- 4,560 of them for n = 98,
# matching the issue's own count (sum_{g=3}^{97} (98 - g) = sum_{m=1}^{95} m = 95*96/2 = 4,560).
_IU = np.triu_indices(N_VEC, k=THEILER)
N_PAIRS = _IU[0].size
assert N_PAIRS == 4560
# The 10% quantile BY RANK: the RANK-th smallest (1-indexed) of the N_PAIRS admissible distances.
RANK = int(round(RR * N_PAIRS))
assert RANK == 456

# Full symmetric admissible mask (both triangles, diagonal excluded by the same |j-k| < THEILER
# test): used to build R and to count recurrent points "over the full symmetric matrix", which the
# issue states gives the same DET/LAM ratio as counting the upper triangle alone.
_ROWS, _COLS = np.indices((N_VEC, N_VEC))
_MASK_FULL = np.abs(_ROWS - _COLS) >= THEILER

# Bars per batch for the O(n^2) distance-matrix step, bounding memory to O(CHUNK * n^2) rather
# than O(bars * n^2) -- the same chunking device `corrdim_100` / `quantlg_250` use.
CHUNK = 200


def _rqa_det_lam(windows):
    """`windows`: (c, WINDOW_LEN) windows of log closes, oldest first. Returns (det, lam), each
    length c, NaN where the window holds a non-finite value or is flat (every admissible distance
    is 0, so the 10%-rank radius has nothing to resolve). Both are computed from the SAME
    recurrence matrix even though only `det` is shipped -- `lam` is kept so Gate A and the
    mutual-rho measurement behind "why LAM does not ship" run against the exact code path that
    produced the shipped column, not a second reimplementation."""
    c = windows.shape[0]
    det = np.full(c, np.nan)
    lam = np.full(c, np.nan)
    valid = np.isfinite(windows).all(axis=1)
    if not valid.any():
        return det, lam
    idx = np.nonzero(valid)[0]
    w = windows[idx]                                        # (v, WINDOW_LEN)

    # Delay embedding: X_j = (y_j, y_(j+1), y_(j+2)), j = 0 .. 97 (n = 98 vectors per window).
    x = sliding_window_view(w, M, axis=1)                    # (v, N_VEC, M)

    # Full pairwise Euclidean distance matrix via the sum-of-squares identity
    # ||a - b||^2 = ||a||^2 + ||b||^2 - 2 a.b -- same O(v * n^2 * m) work as a direct difference,
    # but peak memory O(v * n^2) instead of the O(v * n^2 * m) difference tensor a naive
    # `(x[:, :, None] - x[:, None, :])` would materialise.
    sq = np.square(x).sum(axis=-1)                           # (v, N_VEC)
    dot = np.matmul(x, x.transpose(0, 2, 1))                 # (v, N_VEC, N_VEC)
    d2 = sq[:, :, None] + sq[:, None, :] - 2.0 * dot
    np.maximum(d2, 0.0, out=d2)                               # clamp float noise at/near 0
    d = np.sqrt(d2)                                           # (v, N_VEC, N_VEC), symmetric

    # Radius = the RANK-th smallest (1-indexed) of the N_PAIRS admissible upper-triangle distances.
    dist_admissible = d[:, _IU[0], _IU[1]]                    # (v, N_PAIRS)
    dist_sorted = np.sort(dist_admissible, axis=1)
    eps = dist_sorted[:, RANK - 1]
    flat = dist_sorted[:, -1] <= 0.0                          # every admissible distance is 0

    # R_jk = 1 if D_jk <= eps (ties at eps count as recurrent) for admissible pairs, else 0.
    r = (d <= eps[:, None, None]) & _MASK_FULL[None, :, :]    # (v, N_VEC, N_VEC), symmetric
    total = r.sum(axis=(1, 2)).astype(np.float64)             # over the FULL symmetric matrix

    # A diagonal line is a maximal run of 1s at fixed offset k - j; a vertical line is a maximal
    # run of 1s down a fixed column. Since lmin = 2, a recurrent point lies on a line of length
    # >= 2 IFF at least one of its two same-line neighbours is also recurrent -- a point with
    # neither neighbour set is, by definition, an isolated run of length 1. Each neighbour test is
    # one diagonal shift (same offset k - j, so it never crosses into the excluded Theiler band,
    # which is excluded by offset, not by position) or one vertical shift (automatically cut by
    # the band, since R is already 0 there). This equivalence is specific to lmin = 2; it would
    # not hold for lmin > 2, which needs an actual run-length scan.
    diag_up = np.zeros_like(r)
    diag_up[:, :-1, :-1] = r[:, 1:, 1:]
    diag_down = np.zeros_like(r)
    diag_down[:, 1:, 1:] = r[:, :-1, :-1]
    det_points = (r & (diag_up | diag_down)).sum(axis=(1, 2)).astype(np.float64)

    vert_up = np.zeros_like(r)
    vert_up[:, :-1, :] = r[:, 1:, :]
    vert_down = np.zeros_like(r)
    vert_down[:, 1:, :] = r[:, :-1, :]
    lam_points = (r & (vert_up | vert_down)).sum(axis=(1, 2)).astype(np.float64)

    ok = ~flat & (total > 0)
    d_out = np.full(idx.size, np.nan)
    l_out = np.full(idx.size, np.nan)
    d_out[ok] = det_points[ok] / total[ok]
    l_out[ok] = lam_points[ok] / total[ok]
    det[idx] = d_out
    lam[idx] = l_out
    return det, lam


def _rqa_columns(close, offset=None, **kwargs):
    """Both RQADET_100_3 and RQALAM_100_3, as a DataFrame -- the full computation `rqa_100_3`
    below ships only the first column of. Not registered in `Category`, not exposed as a `df.ta.`
    accessor: used only by `tests/test_rqa_100_3.py` (Gate A against both columns) and
    `docs/measure_rqa_100_3.py` (the mutual-rho measurement that justifies dropping LAM)."""
    close = verify_series(close, WINDOW_LEN)
    offset = get_offset(offset)
    if close is None:
        return None

    c = close.to_numpy(dtype=float)
    # A close that is not finite or not positive has no logarithm: bad data, poisons every window
    # that holds it (the same convention `quantlg_250`, `hurstrs_100` use).
    bad = ~(np.isfinite(c) & (c > 0.0))
    c_safe = np.where(bad, np.nan, c)
    with np.errstate(divide="ignore", invalid="ignore"):
        y = np.log(c_safe)                                   # y_t = ln(close_t)

    n = c.size
    det_out = np.full(n, np.nan)
    lam_out = np.full(n, np.nan)

    if n >= WINDOW_LEN:
        # window i = y[i : i + WINDOW_LEN] ends at close index i + WINDOW_LEN - 1 -- bars <= t only.
        windows = sliding_window_view(y, WINDOW_LEN)          # (n_windows, WINDOW_LEN)
        n_windows = windows.shape[0]
        det_vals = np.empty(n_windows)
        lam_vals = np.empty(n_windows)
        for start in range(0, n_windows, CHUNK):
            block = windows[start:start + CHUNK]
            d_block, l_block = _rqa_det_lam(block)
            det_vals[start:start + CHUNK] = d_block
            lam_vals[start:start + CHUNK] = l_block
        det_out[WINDOW_LEN - 1:WINDOW_LEN - 1 + n_windows] = det_vals
        lam_out[WINDOW_LEN - 1:WINDOW_LEN - 1 + n_windows] = lam_vals

    df = DataFrame({
        "RQADET_100_3": det_out,
        "RQALAM_100_3": lam_out,
    }, index=close.index)

    if offset != 0:
        df = df.shift(offset)
    if "fillna" in kwargs:
        df.fillna(kwargs["fillna"], inplace=True)
    return df


def rqa_100_3(close, offset=None, **kwargs):
    """Indicator: Recurrence quantification -- determinism of 100 log closes (RQADET)"""
    df = _rqa_columns(close, offset=offset, **kwargs)
    if df is None:
        return

    result = df["RQADET_100_3"].copy()

    # Name and Categorize it
    result.name = "RQADET_100_3"
    result.category = "statistics"

    return result


rqa_100_3.__doc__ = \
"""Recurrence quantification -- determinism of 100 log closes (RQADET)

How much of the recurring path structure of the last 100 closes sits on diagonal lines: the path
retraces an earlier path.

Source: Webber, C.L. and Zbilut, J.P., "Dynamical assessment of physiological systems and states
using recurrence plot strategies", Journal of Applied Physiology 76(2): 965-973 (1994); measure
definitions as in Marwan, N., Romano, M.C., Thiel, M. and Kurths, J., "Recurrence plots for the
analysis of complex systems", Physics Reports 438(5-6): 237-329 (2007). Read in `complexity_rqa` of
the NeuroKit2 library (MIT) and `NL_RQA` of the hctsa library (GPL-3.0; header only, no code
copied); both citations confirmed against Crossref. PandasTa issue #505.

    y_t = ln(close_t), window of L = 100 closes
    X_j = (y_j, y_(j+1), y_(j+2))                      j = 1 .. 98  (m = 3, delay = 1, n = 98)
    D_jk = ||X_j - X_k||_2
    admissible pairs: |j - k| >= 3 (Theiler window w = 3; the band, including the main diagonal,
                       is excluded and treated as 0 in R) -- 4,560 pairs with j < k
    eps = the 456th smallest of those 4,560 distances (the 10% quantile by rank)
    R_jk = 1 if D_jk <= eps (ties at eps count as recurrent), for admissible pairs, else 0
    RQADET_100_3 = (recurrent points on diagonal lines of length >= 2) / (all recurrent points)
    counted over the full symmetric R (the upper triangle alone gives the same ratio)

Departures from the two libraries, each the issue-writer's own choice: a fixed recurrence rate of
10% sets the radius (hctsa's convention; NeuroKit2's default of 0.2 sd leaves almost no recurrent
points at m = 3); a Theiler window of 3; input is the window of LOG CLOSES, not returns (on returns
the 3-vectors are a noise cloud, a reasoning not yet measured here); m = 3, delay 1, lmin = 2.
Different object from `SAMPEN_60` (#473): SAMPEN counts template MATCHES, this counts LINE
STRUCTURE (runs of consecutive matches) in the same recurrence matrix.

Why LAM does not ship: the same recurrence matrix also yields LAM (recurrent points on vertical
lines of length >= 2, over all recurrent points -- the path lingering in one neighbourhood rather
than retracing one). The issue's own rule is "ship both only if their mutual |rho| is below the
gate, else keep DET". Measured Spearman rho(RQADET_100_3, RQALAM_100_3) on 11 independent synthetic
1,500-bar frames (`docs/RqaMeasured.md`, "rho between the two columns"): a GBM-noise walk and 9
further independently-seeded GBM walks give rho in [0.8837, 0.9308], mean 0.9070, median 0.9072 --
right at this repo's 0.90 redundancy line (individually, 6 of the 10 clear it; 4 do not); only a
clean-sine structured frame reads materially lower (0.5014). On the GBM-type behaviour real closes
most resemble, DET and LAM sit close enough to the same signal twice that shipping both would
double-weight it, so only DET ships. `_rqa_columns` in this module still computes both, so this
measurement and Gate A run against the exact code that produced the shipped column, not a second
reimplementation.

Line-counting shortcut: since lmin = 2, a recurrent point lies on a diagonal line of length >= 2
iff at least one of its two same-diagonal neighbours is also recurrent -- a vectorised neighbour
test (one diagonal shift) replaces an explicit run-length scan. This equivalence is specific to
lmin = 2 (see `_rqa_det_lam`'s comment); it does not generalise to a longer minimum line length.

Causal: bar T reads only closes T - 99 .. T (100 closes), via a plain forward
`sliding_window_view` with no negative offset anywhere in the write path -- no shift, no
`.shift(-k)`, measured by a future-perturbation mutant test in `tests/test_rqa_100_3.py`.

Scale-free: RQADET_100_3 depends on the recurrence matrix R only through the RANK ORDER of the
admissible pairwise distances (eps is itself the 456th-ranked distance, not an absolute unit), so
it is invariant under ANY transform of the closes that preserves the order of every pairwise
distance -- in particular a close rescale by a positive constant k, which shifts every
y_t = ln(close_t) by the same additive ln(k) and so cancels EXACTLY, in real arithmetic, out of
every pairwise difference X_j - X_k and therefore out of every distance and its rank order. In
floating point this is MEASURED, not proven, since `ln(k * close_t)` and `ln(close_t)` are two
independent transcendental evaluations whose difference is not guaranteed to be exactly `ln(k)` --
the same caveat `atten_100`'s order-based scale-free claim carries. Measured bit-identical at x8,
x64, x10 and x3.7 (`tests/test_rqa_100_3.py::test_scale_is_bit_identical`, all four factors; see
`docs/RqaMeasured.md`).

NaN until 100 closes exist; NaN on any window holding a close that is not finite or not positive (no
logarithm, poisoning the window); NaN when the window is flat (every admissible distance is 0, so
the rank-456 radius has nothing to resolve).

Cost: O(L^2) per bar -- 4,560 admissible distances via one batched sum-of-squares matmul (no
O(n^2 * m) difference tensor materialised), one sort for the quantile, and two O(n^2)
neighbour-shift passes (one for DET, one for the unshipped LAM column computed alongside it; no
run-length scan, no per-bar Python loop); windows processed in chunks of `CHUNK` bars so memory
stays O(chunk * n^2) rather than O(bars * n^2).

Calculation:
    Default Inputs:
        length=100 closes, m=3, delay=1, recurrence rate=0.10, Theiler window=3, lmin=2
    y_t    = ln(close_t)                                   window: y_(T-99) .. y_T
    X_j    = (y_j, y_(j+1), y_(j+2))                        j = 1 .. 98 (n = 98 vectors)
    D_jk   = ||X_j - X_k||_2,                               admissible iff |j - k| >= 3
    eps    = 456th smallest of the 4,560 admissible D_jk (j < k)
    R_jk   = 1 if D_jk <= eps and admissible, else 0 (symmetric)
    RQADET_100_3 = (recurrent points on diagonal lines of length >= 2) / (all recurrent points)

Args:
    close (pd.Series): Series of 'close's
    offset (int): How many periods to offset the result. Default: 0

Kwargs:
    fillna (value, optional): pd.DataFrame.fillna(value)

Returns:
    pd.Series: RQADET_100_3, in [0, 1], dimensionless, scale-free
"""
