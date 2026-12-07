# -*- coding: utf-8 -*-
"""VISGR_100_NVG / VISGR_100_HVG -- issue #507. Lacasa, Luque, Ballesteros, Luque and Nuno, "From
time series to complex networks: The visibility graph", Proceedings of the National Academy of
Sciences 105(13): 4972-4975 (2008), DOI 10.1073/pnas.0709247105 (natural visibility graph, NVG),
and Luque, Lacasa, Ballesteros and Luque, "Horizontal visibility graphs: Exact results for random
time series", Physical Review E 80(4): 046103 (2009), DOI 10.1103/PhysRevE.80.046103 (horizontal
visibility graph, HVG, and its exact iid degree law); both metadata confirmed against Crossref.
Found in the description of the MATLAB operation `NW_VisibilityGraph` of the hctsa library
(GPL-3.0; Fulcher, Little and Jones 2013, J. R. Soc. Interface 10(83): 20130048), read for its
description only, no hctsa code used.

    Natural graph: x_i = ln(close_i), i = 1 .. 100 in time order, node j = 100 the newest.
    Node i < j is linked to j iff every k with i < k < j satisfies the strict Source inequality
    (equal-height obstacles block). Equivalent O(W) scan the issue gives directly:
        s_i = (x_i - x_j) / (j - i)
        node i sees j iff s_i is strictly greater than max{s_k : i < k < j}
        node j - 1 is always linked (no k between)
    VISGR_100_NVG = (count of i linked to j) / 99

    Horizontal graph: r_t = x_t - x_(t-1), 99 returns. Nodes i < j linked iff every k between
    satisfies r_k < min(r_i, r_j); adjacent nodes (j = i+1, no k between) always linked. Degree of
    a node counts links on both sides; p(k) the histogram of the 99 nodes' degrees; H = -sum p ln p
    (0 ln 0 = 0, nats).
    VISGR_100_HVG = H / 1.9095...,  1.9095 = ln(3) + 2 ln(1.5)

The issue restates the exact iid degree law of the second paper from memory and asks the
implementer to confirm it: P(k) = (1/3)(2/3)^(k-2), k >= 2. It sums to 1 (a shifted geometric
series, ratio 2/3) and its Shannon entropy is, algebraically:
    H_inf = -sum_k P(k) ln P(k) = -ln(1/3) - ln(2/3) * E[k-2]
with k-2 geometric on {0, 1, 2, ...} at success probability 1/3, mean E[k-2] = (2/3)/(1/3) = 2, so
    H_inf = ln(3) - 2 ln(2/3) = ln(3) + 2 ln(1.5) = 1.909542...
which matches the issue's divisor exactly: the restated law is internally consistent with the
divisor built from it (both independently algebraic, not a measurement). `ENTROPY_DIVISOR` below is
computed from `np.log`, not hand-typed, so it carries the full float, not the four-digit rounding
in the issue body.

Departures, each the issue-writer's choice: fixed 100-bar window; NVG on log closes, HVG on log
returns; only the newest node's NVG degree (hctsa returns many degree statistics and curve fits,
none proposed here).
"""
import numpy as np
from numpy.lib.stride_tricks import sliding_window_view
from pandas import DataFrame

from pandas_ta.utils import get_offset, verify_series

WINDOW_LEN = 100                 # W: closes per window
N_RET = WINDOW_LEN - 1           # 99: earlier NVG nodes / HVG return-nodes per window

#: ln(3) + 2 ln(1.5), the Shannon entropy (nats) of the infinite-sample iid HVG degree law
#: P(k) = (1/3)(2/3)^(k-2), k >= 2 -- see the derivation in the module docstring above.
ENTROPY_DIVISOR = np.log(3.0) + 2.0 * np.log(1.5)

#: Windows processed per batch, bounding memory to O(CHUNK * N_RET^2) rather than
#: O(bars * N_RET^2) -- the same chunking device `rqa_100_3` / `corrdim_100` use for their own
#: O(window^2) per-bar matrices.
CHUNK = 100


def _nvg_newest_degree(y):
    """`y`: (v, WINDOW_LEN) windows of log closes, oldest first, no NaN. Returns the newest
    node's NVG degree (float, un-normalised) for each window via the issue's own O(W) scan:
    walking the earlier nodes closest-first and counting strict records of the slope
    s_i = (x_i - x_j) / (j - i) against the running maximum of slopes already walked -- exactly
    "s_i greater than every s_k with i < k < j", since by the time i is visited every k > i has
    already been folded into the running maximum, and no k <= i has."""
    v = y.shape[0]
    j = WINDOW_LEN - 1
    i_idx = np.arange(N_RET)                               # i = 0 .. W-2
    denom = (j - i_idx).astype(float)                      # j - i, ranges W-1 .. 1
    s = (y[:, :N_RET] - y[:, j:j + 1]) / denom[None, :]     # (v, N_RET), s_i for i = 0 .. W-2

    # Reverse so index 0 is i = W-2 (closest to j, denom 1) and index N_RET-1 is i = 0 (farthest,
    # denom W-1): the walk the issue describes, closest-first.
    s_rev = s[:, ::-1]
    running_max_incl = np.maximum.accumulate(s_rev, axis=1)
    running_max_excl = np.empty_like(running_max_incl)
    running_max_excl[:, 0] = -np.inf                        # i = j-1 has no k between: always linked
    running_max_excl[:, 1:] = running_max_incl[:, :-1]
    is_record = s_rev > running_max_excl                    # strict: equal-height obstacles block
    return is_record.sum(axis=1).astype(float)


def _hvg_entropy_scaled(y):
    """`y`: (v, WINDOW_LEN) windows of log closes, oldest first, no NaN. Returns
    H / ENTROPY_DIVISOR for the horizontal-visibility-graph degree histogram of the window's 99
    returns, for each window.

    `link(i, j)` for i < j holds iff every interior r_k (i < k < j) is strictly below
    min(r_i, r_j), which is equivalent to: every interior r_k is strictly below r_i AND strictly
    below r_j simultaneously (max(interior) < min(r_i, r_j) iff max(interior) < r_i and
    max(interior) < r_j). `cm[i, m]` below is the running interior maximum
    max(r_(i+1) .. r_m) for m > i (built with one `np.maximum.accumulate` over a masked matrix,
    not a Python loop over node pairs); `m_mat[i, j] = cm[i, j-1]` is then that interior maximum
    restricted to strictly BETWEEN i and j (j-1 excludes j itself), with `m_mat[i, i+1]` correctly
    -inf (no interior at all, so adjacent nodes always link, matching the issue's rule with no
    special case)."""
    v = y.shape[0]
    n = N_RET
    r = np.diff(y, axis=1)                                  # (v, n), r_t = x_t - x_(t-1)

    idx = np.arange(n)
    gt = idx[None, :] > idx[:, None]                        # (n, n): True where column m > row i
    masked = np.where(gt[None, :, :], r[:, None, :], -np.inf)   # (v, n, n)
    cm = np.maximum.accumulate(masked, axis=2)              # cm[:, i, m] = max(r_(i+1) .. r_m)

    m_mat = np.full_like(cm, np.inf)
    m_mat[:, :, 1:] = cm[:, :, :-1]                          # m_mat[:, i, j] = cm[:, i, j-1]

    min_mat = np.minimum(r[:, :, None], r[:, None, :])       # min_mat[:, i, j] = min(r_i, r_j)
    linked_upper = (m_mat < min_mat) & gt[None, :, :]        # j > i and interior strictly below

    degree = linked_upper.sum(axis=2) + linked_upper.sum(axis=1)  # (v, n): out-degree + in-degree

    # Per-window histogram of the n = 99 node degrees (values in [1, n-1]) via one scatter-add,
    # not a Python loop over windows or over degree values.
    counts = np.zeros((v, n), dtype=np.int64)
    rows = np.repeat(np.arange(v), n)
    cols = degree.reshape(-1)
    np.add.at(counts, (rows, cols), 1)

    p = counts.astype(float) / n
    with np.errstate(divide="ignore", invalid="ignore"):
        logp = np.where(p > 0.0, np.log(p), 0.0)             # 0 ln 0 = 0
    h = -(p * logp).sum(axis=1)
    return h / ENTROPY_DIVISOR


def _visgr_block(raw_windows):
    """`raw_windows`: (c, WINDOW_LEN) raw closes, oldest first. Returns (nvg, hvg), each length
    c, NaN where the window holds a close that is not finite or not positive (no logarithm,
    poisoning the window -- the same convention `rqa_100_3` / `polvar_100` use)."""
    c = raw_windows.shape[0]
    nvg = np.full(c, np.nan)
    hvg = np.full(c, np.nan)
    valid = np.isfinite(raw_windows).all(axis=1) & (raw_windows > 0.0).all(axis=1)
    if not valid.any():
        return nvg, hvg
    idx = np.nonzero(valid)[0]
    raw = raw_windows[idx]                                  # (v, WINDOW_LEN)

    # Ratio against the window's OWN first close before logging -- the `otsu_60` / `polvar_100`
    # / `mpdisc_250` device: bit-identical under a power-of-two price rescale, since the anchor
    # cancels EXACTLY, in real arithmetic, out of every difference NVG and HVG read below (both
    # read x only through x_i - x_j differences), and the ratio-before-log form makes that
    # cancellation hold bit-for-bit under such a rescale too, not merely in real-number algebra.
    with np.errstate(divide="ignore", invalid="ignore"):
        y = np.log(raw / raw[:, :1])                        # (v, WINDOW_LEN)

    nvg[idx] = _nvg_newest_degree(y) / N_RET
    hvg[idx] = _hvg_entropy_scaled(y)
    return nvg, hvg


def _visgr_columns(close, offset=None, **kwargs):
    """Both VISGR_100_NVG and VISGR_100_HVG, as a DataFrame."""
    close = verify_series(close, WINDOW_LEN)
    offset = get_offset(offset)
    if close is None:
        return None

    c = close.to_numpy(dtype=float)
    n = c.size
    nvg_out = np.full(n, np.nan)
    hvg_out = np.full(n, np.nan)

    if n >= WINDOW_LEN:
        windows = sliding_window_view(c, WINDOW_LEN)        # (n_windows, WINDOW_LEN), raw closes
        n_windows = windows.shape[0]
        nvg_vals = np.empty(n_windows)
        hvg_vals = np.empty(n_windows)
        for start in range(0, n_windows, CHUNK):
            block = windows[start:start + CHUNK]
            nvg_block, hvg_block = _visgr_block(block)
            nvg_vals[start:start + CHUNK] = nvg_block
            hvg_vals[start:start + CHUNK] = hvg_block
        nvg_out[WINDOW_LEN - 1:WINDOW_LEN - 1 + n_windows] = nvg_vals
        hvg_out[WINDOW_LEN - 1:WINDOW_LEN - 1 + n_windows] = hvg_vals

    df = DataFrame({
        "VISGR_100_NVG": nvg_out,
        "VISGR_100_HVG": hvg_out,
    }, index=close.index)

    if offset != 0:
        df = df.shift(offset)
    if "fillna" in kwargs:
        df.fillna(kwargs["fillna"], inplace=True)
    return df


def visgr_100(close, offset=None, **kwargs):
    """Indicator: newest-bar natural-visibility degree and horizontal-visibility degree entropy
    over a 100-bar window (VISGR)"""
    df = _visgr_columns(close, offset=offset, **kwargs)
    if df is None:
        return

    df.name = "VISGR_100"
    df.category = "statistics"
    return df


visgr_100.__doc__ = \
"""Newest-bar natural-visibility degree and horizontal-visibility degree entropy (VISGR)

How many of the earlier 99 bars the newest close "sees" over a 100-bar window (natural visibility
graph), and how structured the window of returns is (scaled Shannon entropy of its
horizontal-visibility-graph degree histogram).

Source: Lacasa, Luque, Ballesteros, Luque and Nuno, "From time series to complex networks: The
visibility graph", Proceedings of the National Academy of Sciences 105(13): 4972-4975 (2008), DOI
10.1073/pnas.0709247105 (natural visibility graph); Luque, Lacasa, Ballesteros and Luque,
"Horizontal visibility graphs: Exact results for random time series", Physical Review E 80(4):
046103 (2009), DOI 10.1103/PhysRevE.80.046103 (horizontal visibility graph and its exact iid degree
law); both confirmed in Crossref. Found in the description of hctsa's `NW_VisibilityGraph`
(GPL-3.0; Fulcher, Little and Jones 2013, J. R. Soc. Interface 10(83): 20130048), description only,
no hctsa code used. PandasTa issue #507.

    x_i = ln(close_i), i = 1 .. 100 (window, time order), node j = 100 the newest
    NATURAL: i < j linked iff every k with i < k < j has y_k < y_j + (y_i - y_j)(j-k)/(j-i)
        equivalently: s_i = (x_i - x_j)/(j-i); i sees j iff s_i > max{s_k : i < k < j}
        (node j-1 always linked); VISGR_100_NVG = (# linked i) / 99, in (0, 1]
    r_t = x_t - x_(t-1), t = 2 .. 100 (99 returns)
    HORIZONTAL: i < j linked iff every k with i < k < j has r_k < min(r_i, r_j)
        (adjacent nodes always linked); degree counts links on both sides; p(k) the histogram
        of the 99 nodes' degrees; H = -sum p ln p (0 ln 0 = 0, nats)
        VISGR_100_HVG = H / 1.9095...  (1.9095 = ln(3) + 2 ln(1.5), the entropy of the
        infinite-sample iid degree law P(k) = (1/3)(2/3)^(k-2), k >= 2 -- both the law and the
        divisor are algebraically self-consistent, derived in this module's top docstring)

Departures from hctsa's description, each the issue-writer's choice: fixed 100-bar window; the
natural graph on log closes, the horizontal graph on log returns; only two summary numbers (hctsa
returns many degree statistics and curve fits, none proposed here); only the newest node's degree
for the natural graph.

Causal: bar T reads only closes T-99 .. T (100 closes), via a plain forward `sliding_window_view`
with no negative offset anywhere in the write path.

Scale-free: both columns depend on the window's closes only through order relations on
differences of ln(close) -- NVG through s_i = (x_i-x_j)/(j-i) record comparisons, HVG through
r_k < min(r_i,r_j) comparisons on log-return differences -- so both are invariant, in real
arithmetic, under any transform of the window's closes that multiplies every close by the same
positive constant (an additive shift of every x_t that cancels out of every difference read
above). Computed via `ln(close / anchor)` with `anchor` the window's own first close (the
`otsu_60` / `polvar_100` device), which additionally makes this bit-identical under a power-of-two
rescale, not merely invariant in real-number algebra -- measured, not proven, since this is still
two independent floating-point divisions and one `log` call rather than an algebraic identity.

NaN until 100 closes exist; NaN on any window holding a close that is not finite or not positive
(no logarithm, poisoning the window).

Cost: O(W) per bar for VISGR_100_NVG (one forward scan with a running maximum, no node-pair loop);
O(W^2) = 9,801 comparisons per bar for VISGR_100_HVG, vectorised across a chunk of windows with one
masked `np.maximum.accumulate` for the running interior maximum and one scatter-add for the degree
histogram -- no per-bar Python loop over node pairs, and no per-window Python loop either (the
whole chunk is processed as one batch of (chunk, 99, 99) arrays); windows processed in chunks of
`CHUNK` bars so memory stays O(chunk * 99^2) rather than O(bars * 99^2).

Calculation:
    Default Inputs:
        window=100 closes
    x[i]   = ln(close[i] / close[window_start])              i = 1 .. 100
    s[i]   = (x[i] - x[100]) / (100 - i)                      i = 1 .. 99
    VISGR_100_NVG = (count of i with s[i] a strict record walking i = 99 downto 1) / 99
    r[t]   = x[t] - x[t-1]                                    t = 2 .. 100
    VISGR_100_HVG = (-sum_k p(k) ln p(k)) / 1.9095, p(k) the degree histogram of the 99 r-nodes
        under horizontal visibility (i<j linked iff every r between is < min(r_i, r_j))

Args:
    close (pd.Series): Series of 'close's
    offset (int): How many periods to offset the result. Default: 0

Kwargs:
    fillna (value, optional): pd.DataFrame.fillna(value)

Returns:
    pd.DataFrame: VISGR_100_NVG in (0, 1], VISGR_100_HVG a scaled entropy -- both dimensionless
        and scale-free
"""
