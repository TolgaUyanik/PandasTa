# Auto run lyapr-100 — 2026-12-01

## Tasks
| # | Task id | Source | One-line scope |
|---|---------|--------|----------------|
| 1 | LYAPR-100 | PandasTa issue #449 | Port Rosenstein largest Lyapunov exponent of log returns as `lyapr_100` through Gates A-D, wiring, tests and `docs/Lyapr100Measured.md`; Gate E and both repos' whole suites run later by the launcher. |

## Clarifications (asked ONCE, before execution)
- none needed. The one genuinely ambiguous reading in the issue text (whether the
  "88 start vectors" are indexed `0..86` or `0..87`) was resolved by re-reading the
  issue's own sentence rather than by asking: it names both the count ("88 start
  vectors") and the inclusive range ("i = 0 .. M-K = 87") in the same breath, and an
  inclusive `0..87` range is 88 values, so `starts = M - K + 1 = 88` is the issue's own
  arithmetic, not a reinterpretation. Recorded as an ASSUMPTION in the task log below
  and in `docs/Lyapr100Measured.md` ("What `starts` actually is...").
- AskUserQuestion is unavailable in this headless session per the launcher's rules;
  no other ambiguity needed it.

## Execution map
| Task | Lane | Why |
|------|------|-----|
| LYAPR-100 | main thread | a single, non-decomposable port: the algorithm's correctness (embedding, neighbour search, OLS fit) needs continuous judgment across the module, its oracle, and its tests, not independent parallel work. |
