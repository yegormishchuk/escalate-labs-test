# Implementation review

Base: `1be4fb4f17e600d103634ac38649865a9c3ef3ec` (initial empty commit).
Reviewed implementation: `a582801`, `f3ee91a` on `main`.
Two independent fresh-context reviewers; existing untracked agent skills and skills-lock were excluded.

## Standards

No findings. Documented rules are followed: spec in `.scratch/multi-broker-trade-ledger/`, domain vocabulary follows `GLOSSARY.md`, no ADR conflicts. No material baseline code smells found. Parsing, calculation, FX, output and CLI responsibilities are separated appropriately for this task; additional abstractions for the three fixed broker formats are not justified.

## Spec

1. **P2: fractional timestamp truncation could discard distinct trades.** Rule: duplicate execution times must be within one second. The parser truncated before comparing; `00:00:00.100Z` and `00:00:01.900Z` became one second apart despite actually being 1.8 seconds apart.
   **Fixed:** retain exact UTC instants for comparison; format seconds only on output. FIFO sorts on the written second plus string trade ID, so its ordering still matches ledger.csv. Parser precision, same-output-second ordering, and CLI false-duplicate regression tests reproduced the failure and now pass.
2. **P2: short CSV rows incorrectly failed the whole run.** Rules: invalid rows are logged and omitted; missing fee is zero. A row `04/01/2026,AAPL,BUY` raised a fatal field-count error, and a missing trailing fee also failed.
   **Fixed:** missing columns reach field validation; missing quantity/price each emit `unparseable_number`; missing trailing fee becomes zero. A parser regression test reproduced the failure and now passes. Extra columns and invalid document/header structures remain fatal.

No other missing requirements or material scope creep found. Publication is separately blocked by automatic approval review pending the user's specific permission for the configured GitHub destination.

## Final validation

- `python -m unittest discover -s tests -v`: **16 passed**.
- `python -m mypy ledger`: **no issues in 7 source files**.
- `git diff --check`: passed.
- Real Frankfurter CLI run: **159 trades, 10 tickers, 14 anomalies**; all three CSV hashes unchanged after review fixes.
- Independent CSV reconciliation: unique IDs, specified sorting, per-ticker counts/quantities, nonnegative holdings, no future FX dates; passed.
- README: **8 lines**.

Findings: Standards **0**; Spec **2 P2, both fixed and regression-tested**; remaining known review findings **0**.
