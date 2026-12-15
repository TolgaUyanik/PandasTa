# ASTOCH-ER run manifest

**Task (free-form, one item):** port the indicator of issue #441 through Gates A-D,
the wiring, the tests and `docs/AstochErMeasured.md`, per the issue and the launcher's
rules. Gate E and the whole suites run afterward (launcher).

## Clarifications

None needed. The issue's "Definition" section fully specifies the formula (ER, the
flat-path ER=0 choice, `per_t`'s truncation and bound, HH/LL, the NaN rule, the NaN
floor), the parameters, the output column name and category, and the source kind
("math"), so no gap required a conservative-reading ASSUMPTION.

## Execution map

One task, sequential internal steps (module -> wiring -> tests -> dictionary ->
receipt), no parallelizable sub-scope: main thread, gated once by a Fletcher review
subagent before commit.
