# Manifest — GRIMESFREE batch run (Mode C)

Run: `docs/reviews/auto-2026-12-03-grimesfree/`
Started: 2026-12-03

## Phase 1 — Select

One free-form task (not a TODO tag, not a plan file):

> GRIMESFREE: port the indicator of issue #467 through Gates A-D, the wiring, the tests and
> `docs/<Name>Measured.md`, per the issue and the rules in the issue-solver system prompt (a flag
> for bars lying completely above (+1) or completely below (-1) the Grimes-modified Keltner
> channel, 0 otherwise). Gate E and the whole suites are run by the launcher afterwards.

## Phase 2 — Clarify

`AskUserQuestion` is unavailable in this headless issue-solver session (per the issue-solver
system prompt). No clarification round was run; ambiguities were resolved by the most conservative
reading and logged as ASSUMPTIONs below, per the issue-solver's own instruction for this case.

ASSUMPTIONs made:

1. **Column naming always encodes both parameters** (`GRIMESFREE_{length}_{scalar}`), not
   conditional on default like `ddays`'s `loss` — chosen because the issue's own literal
   `Output: GRIMESFREE_20_2.25` already states both numbers at the default, and the majority
   in-repo precedent (`kc`, `bbands`, `atr`) always encodes every parameter unconditionally.
2. **`ATR(20)` is a new simple rolling mean of `true_range`, reusing the fork's `true_range`
   helper but NOT its `atr()` function**, per the issue's explicit instruction ("not the fork's
   atr, whose smoothing differs").
3. **`EMA(close, 20)` reuses the fork's own `ema()` unmodified**, since its existing seeding
   (SMA-seeded, `alpha = 2/(length+1)`, first value at bar `length-1`) already matches the issue's
   literal seeding rule word-for-word.
4. **Gate A's source kind is "paper or book" (the weakest of the four)**, since the issue cites a
   book, not Pine/TA-Lib/another Python library — disclosed as such in the receipt per
   `docs/ImplementingAnIndicator.md`.

## Phase 3 — Plan execution

One task, non-parallelizable (the five wiring touch points and the test module are
interdependent), run on the main thread in dependency order: scaffold -> indicator -> wiring
fix (core.py accessor signature) -> tests -> dictionary regen -> receipt -> measure scripts ->
CPU-variant run -> commit -> gate (this review).

## Phase 4 — Execute + gate

See `01-grimesfree.md` for the task log and review round(s).
