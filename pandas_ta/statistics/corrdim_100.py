# -*- coding: utf-8 -*-
import numpy as np
from numpy.lib.stride_tricks import sliding_window_view
from pandas import Series

from pandas_ta.utils import get_offset, verify_series

# Every parameter below is fixed by issue #450, not a tunable argument: emb_dim
# has no library default so the issue chose 4, lag and the radius grid are the
# nolds `corr_dim` defaults, and the window is fixed at 100 returns (101
# closes). None of them is exposed as a keyword, and the column name is the
# fixed string "CORRDIM_100" rather than built from a parameter, matching
# `macp2_10_30`'s retired pattern of baking fixed numbers into the name --
# except there both numbers were still arguments; here there is nothing left
# to vary.
WINDOW_LEN = 100       # L: returns per window
EMB_DIM = 4            # m: embedding dimension
# lag = 1 is not a separate variable: at lag 1 the delay-embedded vector
# y_i = [w_i, .., w_{i+3}] is 4 CONSECUTIVE returns, exactly what
# `sliding_window_view(window, EMB_DIM, axis=-1)` below reads with no stride
# argument -- so "lag 1" is encoded by the absence of a stride, not by a flag.
VEC_COUNT = WINDOW_LEN - (EMB_DIM - 1)          # n = 97 delay-embedded vectors
N_PAIRS = VEC_COUNT * (VEC_COUNT - 1) // 2      # 4,656 unordered pairs i < j
ORDERED_DENOM = VEC_COUNT * (VEC_COUNT - 1)     # n * (n - 1) ordered pairs, i != j
# r_k = 0.1 * sd * 1.03^k for k = 0 .. floor(ln(5) / ln(1.03)) = 54: 55 radii
# from 0.1 sd to about 0.49 sd (the nolds `corr_dim` default grid).
RADIUS_BASE, RADIUS_GROWTH, RADIUS_MAX_MULT = 0.1, 1.03, 5.0
N_RADII = int(np.floor(np.log(RADIUS_MAX_MULT) / np.log(RADIUS_GROWTH))) + 1  # 55
RADIUS_MULTIPLIERS = RADIUS_BASE * RADIUS_GROWTH ** np.arange(N_RADII)
# Unordered pair index, used to read the 97x97 distance matrix's upper
# triangle once per bar rather than build it (the diagonal and the lower
# triangle are redundant: C(r) is symmetric in i, j).
_IU = np.triu_indices(VEC_COUNT, k=1)
# Bars per batch for the O(n^2) embedding-distance step, so memory stays
# O(CHUNK * N_PAIRS * EMB_DIM) rather than O(bars * N_PAIRS * EMB_DIM) --
# the issue's "batched ... with chunking to bound memory".
CHUNK = 200


def _corrdim_slopes(windows):
    """`windows`: (c, WINDOW_LEN) return-windows, oldest first. Returns the
    OLS slope of ln C(r) on ln r for each row, NaN where fewer than 2 radii
    survive (sd == 0, or every radius keeps C == 0)."""
    sd = windows.std(axis=1, ddof=1)
    out = np.full(windows.shape[0], np.nan)
    live = np.nonzero(sd > 0)[0]
    if live.size == 0:
        return out

    # Delay embedding: y_i = [w_i, .., w_{i+3}], n = 97 vectors per window.
    embed = sliding_window_view(windows, EMB_DIM, axis=1)      # (c, VEC_COUNT, EMB_DIM)
    diff = embed[:, _IU[0], :] - embed[:, _IU[1], :]            # (c, N_PAIRS, EMB_DIM)
    dist = np.sqrt(np.square(diff).sum(axis=-1))                # (c, N_PAIRS)
    assert dist.shape[1] == N_PAIRS
    dist.sort(axis=1)   # sort each bar's pair distances once, ascending

    for i in live:
        radii = RADIUS_MULTIPLIERS * sd[i]
        # C(r_k) = ordered pairs i != j with dist <= r_k, over n * (n - 1).
        # Each unordered pair below the radius counts for BOTH (i, j) and
        # (j, i), hence the factor of 2; binary search on the sorted row.
        counts = np.searchsorted(dist[i], radii, side="right")
        c_r = (2.0 * counts) / ORDERED_DENOM
        keep = c_r > 0
        if keep.sum() < 2:
            continue
        slope, _intercept = np.polyfit(np.log(radii[keep]), np.log(c_r[keep]), 1)
        out[i] = slope
    return out


def corrdim_100(close, offset=None, **kwargs):
    """Indicator: Grassberger-Procaccia correlation dimension of returns (CORRDIM)"""
    # Validate Arguments
    close = verify_series(close, WINDOW_LEN + 1)
    offset = get_offset(offset)

    if close is None: return

    # Calculate Result
    c = close.to_numpy(dtype=float)
    with np.errstate(divide="ignore", invalid="ignore"):
        r = np.log(c[1:] / c[:-1])   # r[i] is the return ending at close index i + 1

    out = np.full(c.size, np.nan)
    if r.size >= WINDOW_LEN:
        # window i = r[i : i + WINDOW_LEN] ends at close index i + WINDOW_LEN,
        # which reads closes i .. i + WINDOW_LEN (101 of them) -- bars <= t only.
        windows = sliding_window_view(r, WINDOW_LEN)
        slopes = np.empty(windows.shape[0])
        for start in range(0, windows.shape[0], CHUNK):
            block = windows[start:start + CHUNK]
            slopes[start:start + CHUNK] = _corrdim_slopes(block)
        out[WINDOW_LEN:WINDOW_LEN + slopes.size] = slopes

    result = Series(out, index=close.index)

    # Offset
    if offset != 0:
        result = result.shift(offset)

    # Handle fills
    if "fillna" in kwargs:
        result.fillna(kwargs["fillna"], inplace=True)

    # Name and Categorize it
    result.name = "CORRDIM_100"
    result.category = "statistics"

    return result


corrdim_100.__doc__ = \
"""Grassberger-Procaccia correlation dimension of returns (CORRDIM)

How fast the fraction of close pairs of delay-embedded return patterns grows
with the radius, over a 100-return window: the OLS slope of ln C(r) on ln r,
the estimator Grassberger and Procaccia give in "Characterization of strange
attractors" (Physical Review Letters 50(5):346-349, 1983) and "Measuring the
strangeness of strange attractors" (Physica D 9(1-2):189-208, 1983), as
implemented in `corr_dim` of the nolds library (MIT), PandasTa issue #450.

    y_i = [w_i, w_(i+1), w_(i+2), w_(i+3)]                 i = 0 .. 96
    C(r) = #{(i, j), i != j : ||y_i - y_j||_2 <= r} / (n * (n - 1))
    CORRDIM_100 = OLS slope of ln C(r_k) on ln r_k, k over the radii kept

Departures from the library, the issue's own choices: `emb_dim` has no
library default, so m = 4 here (nolds' only worked examples use m = 1 or 2,
neither stated as a default); the line fit is OLS, not the library default
RANSAC fit, because RANSAC's random sampling would make the column
non-deterministic. The radius grid -- r_k = 0.1 * sd * 1.03^k for 55 steps up
to about 0.49 sd -- IS the library default (`corr_dim`'s `rvals` argument,
`logarithmic_r(0.1*sd, 0.5*sd, 1.03)`).

⚠ nolds is NOT installed in this worktree and web access is unavailable, so
the formula under test is the issue's restatement of the two cited papers,
not a read of nolds' own source.

Near `m` for noise that fills the embedding space, and lower for a
structured series: a correlation dimension estimate is scale-free by
construction here because `sd` sets both the window's own unit and the
radius grid in that unit, so rescaling the returns rescales every distance
and every radius by the same factor and C(r) -- a ratio of counts -- does
not move.

Causal: bar T reads only closes T - 100 .. T (101 closes), via a plain
forward slide of `sliding_window_view` with no negative offset anywhere in
the write path -- no shift, no `.shift(-k)`, measured by a future-perturbation
mutant test in `tests/test_corrdim_100.py`.
Scale-free: C(r) is a ratio of pair counts under a radius grid defined in
units of the window's own standard deviation, so multiplying every close by
a constant k multiplies every return's magnitude context by the same
relative amount and leaves C(r) unchanged in exact arithmetic; in floating
point this is bit-identical under a power-of-two rescale (k = 8, 64) and
within tolerance otherwise (k = 10, 3.7) -- both measured in
`tests/test_corrdim_100.py` and `docs/Corrdim100Measured.md`.
NaN until 101 closes exist (the first 100 bars), when the window's standard
deviation is exactly 0 (a flat window: every radius is 0, so every count is
0), or when fewer than 2 of the 55 radii keep a non-zero C(r).

Cost: per bar, an O(n^2 * m) pairwise-distance pass over the n = 97
delay-embedded vectors (about 38,000 flops, 4,656 pairs), then one sort and
one binary search (`np.searchsorted`) of the 55 radii against the sorted
pair distances. Bars are processed in chunks of 200 (`CHUNK`) so the
embedding/distance arrays stay O(chunk * pairs * m) rather than
O(total_bars * pairs * m); see `docs/Corrdim100Measured.md`, Cost.

Calculation:
    Default Inputs:
        length=100 returns (101 closes), emb_dim=4, lag=1, radii library default
    r_t      = ln(close_t / close_(t-1))
    w        = [r_(t-99) .. r_t]                sd = std(w, ddof=1)
    y_i      = [w_i, w_(i+1), w_(i+2), w_(i+3)]  i = 0 .. 96  (n = 97)
    r_k      = 0.1 * sd * 1.03^k                 k = 0 .. 54  (55 radii)
    C(r_k)   = #{(i, j), i != j : ||y_i - y_j|| <= r_k} / (n * (n - 1))
    CORRDIM_100 = OLS slope of ln C(r_k) on ln r_k, over the r_k with C(r_k) > 0
                  (NaN if fewer than 2 are kept)

Args:
    close (pd.Series): Series of 'close's

Returns:
    pd.Series: CORRDIM_100, dimensionless (a fractal-dimension estimate,
        expected near 4 for noise and lower for a structured series; not
        clipped to that range)
"""
