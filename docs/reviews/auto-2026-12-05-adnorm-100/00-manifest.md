# Auto run adnorm-100 — 2026-12-05

## Tasks
| # | Task id | Source | One-line scope |
|---|---------|--------|----------------|
| 1 | ADNORM-100 | issue #489 (verbatim, given in the invocation) | Port the Anderson-Darling normality statistic of 100 log returns through Gates A-D, wiring, tests and docs/AdnormMeasured.md |

## Clarifications (asked ONCE, before execution)
- (none needed): the issue gives the formula, the window (N=100), the CDF clip (1e-12), the
  output name (`ADNORM_100`), the NaN rules and the two extra comparators to report rho against,
  all literally. The one open question -- `scipy.special.ndtr` is named for the CDF but `scipy`
  is a dev-only dependency here -- is a wiring/environment fact discoverable from `setup.py`, not
  an ambiguity in the issue itself, so it was resolved by reading the repo rather than asked.

## Execution map
| Task | Lane | Why |
|------|------|-----|
| ADNORM-100 | main thread | single task, five wiring touch points plus docs all depend on the same module; no independent scope to parallelize |
