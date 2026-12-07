# Auto run quantlg-250 — 2026-12-07

## Tasks
| # | Task id | Source | One-line scope |
|---|---------|--------|----------------|
| 1 | QUANTLG-250 | issue #504 | Port the Linton-Whang quantilogram lag-1 autocorrelation of the 10%/90% quantile-hit process over a 250-return window (`QUANTLG_250_10`, `QUANTLG_250_90`, `QUANTLG_250_ASYM`) through Gates A-D, wiring, tests, `docs/Quantlg250Measured.md` |

## Clarifications (asked ONCE, before execution)
- none needed — the issue body gives the full formula (window, return definition, round-half-up
  quantile index, hbar centering, numerator/denominator sums, NaN rules) and the exact output
  column names (`QUANTLG_250_10`, `QUANTLG_250_90`, `QUANTLG_250_ASYM`, in its own "Output:" line)
  explicitly. AskUserQuestion is unavailable in this session, but nothing here was underspecified
  enough to need it. Gate E and the whole-suite runs are explicitly out of scope per the
  launcher's rules (run by the launcher/issue-solver afterwards), so no clarification was needed
  there either. One naming choice was made rather than asked: the module/function is named
  `quantlg_250` (file `pandas_ta/statistics/quantlg_250.py`), following this fork's own convention
  of naming the module after its column prefix lower-cased (`polvar_100` -> `POLVAR_100_*`,
  `otsu_60` -> `OTSU_*_60`), applied here to `QUANTLG_250_*`.

## Execution map
| Task | Lane | Why |
|------|------|-----|
| QUANTLG-250 | main thread | single task, no parallel scope to split; needs main-context judgment on the formula, the quantile-hit vectorisation, the complement-autocorrelation identity, and consistency with established repo conventions (`otsu_60`, `polvar_100`'s ratio-before-log / chunked `sliding_window_view` devices) |
