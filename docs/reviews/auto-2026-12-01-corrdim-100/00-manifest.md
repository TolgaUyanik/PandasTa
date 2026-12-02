# Mode C manifest — corrdim-100

⚠ Frozen transcript of the 2026-12-01 Mode C run. The ASSUMPTIONs below (Gate C
synthetic-only, Gate E/F pending) describe state AS OF THAT RUN ONLY. Gate C's real-data
counts and Gate E's SHIP verdict landed in commits `acff0e7`/`e2df2b9` after this run;
see `docs/Corrdim100Measured.md` for current state.

## Tasks

1. **corrdim-100** — port CORRDIM-100 (issue #450) through Gates A-D, wiring, tests, and
   `docs/Corrdim100Measured.md`, per the issue body and the session's system-prompt rules.
   Scope: free-form task text (not a TODO tag, not a plan file) → taken as given, one task.

## Clarifications

None asked (`AskUserQuestion` unavailable in this headless session per the system prompt).
Gaps resolved by the most conservative reading, logged as ASSUMPTIONs:

- **ASSUMPTION (naming):** no tunable parameter is exposed for `length`/`emb_dim`/`lag` —
  the issue fixes every one of them (L=100, m=4, lag=1, radius grid = library default), so
  `corrdim_100(close, offset=None, **kwargs)` takes no indicator-specific keyword, and the
  column name is the fixed literal `CORRDIM_100`, not built from a parameter. Precedent:
  `kalman_trend`'s accessor also drops the generic `length` kwarg in favour of its own fixed
  shape; `macp2_10_30` kept `fast`/`slow` as real arguments only because the issue left them
  tunable, which this issue does not for any of its parameters.
- **ASSUMPTION (Gate C):** no real-data fixture is available in this worktree (`data/SPY_D.csv`
  is gitignored and absent), so Gate C is synthetic-only, same as `pfe`'s original receipt.
  Marked "owed" in `docs/Corrdim100Measured.md`, not treated as a blocker.
- **ASSUMPTION (Gate E / Gate F):** per the session's system-prompt override, Gate E is not run
  here (`gate_e_overlap.py` is launcher-only) and the whole suites are not run here (launcher
  re-runs them in clean worktrees). `docs/Corrdim100Measured.md` states both as pending/owed
  rather than measuring them.

## Execution map

One task, main thread (no parallel lane: single task, needs judgment on the formula and the
delay-embedding implementation, not mechanically parallelizable).

## Destructive/irreversible steps

None encountered. No force-push, deletion of data, deploy, or external publish anywhere in
this task's scope.
