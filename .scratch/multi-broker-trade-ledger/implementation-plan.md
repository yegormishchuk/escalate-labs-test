# Multi-broker trade ledger implementation plan

**Goal:** implement the agreed spec with Python 3.11+ on the current branch.
**Spec:** [spec.md](spec.md), including its agreed clarifications.
**Architecture:** standard-library CLI, broker parsers, pure ledger/FIFO calculation, one batched Frankfurter v1 FX adapter, staged CSV publication.
**Testing seams:** user confirmed parsers, ledger/FIFO with supplied FX, and CLI with local HTTP on 2026-12-08.
**Execution:** implement inline; review standards and spec independently after commits.

## Constraints

- Preserve physical source lines/global fill numbers and original anomaly values.
- Decimal arithmetic; ROUND_HALF_UP only on output; exact CSV schemas/sorts.
- Deduplicate before sorting; long-only FIFO across brokers; charge all kept fees.
- At most 10 FX calls; USD needs none; use latest earlier available rate.
- README at most 10 lines; NOTES records assumptions, limitations and actual time.

## Tasks

- [x] Parsing: `ledger/models.py`, `ledger/parsing.py`, `tests/test_parsing.py`. Public `parse_inputs(Path) -> ParseResult`. Tracer test: BOM/blank lines/EU grouped decimals/JSON UTC fill numbering produce normalized trades; add invalid-row tests in successive red/green cycles.
- [x] Calculation: `ledger/calculation.py`, `tests/test_calculation.py`. Public `build_ledger(ParseResult, rates) -> LedgerResult`. Tracer test: known cross-broker FIFO gives literal expected profit and quantity; successive tests cover duplicate chains, oversells, all fees and same-time string ID sorting.
- [x] FX and CLI: `ledger/fx.py`, `ledger/output.py`, `ledger/__main__.py`, `tests/test_cli.py`. CLI tracer uses local HTTP fixture and checks literal CSV values; subsequent tests cover holiday fallback, unrounded calculations, fatal errors preserving output, and USD without HTTP.
- [x] Delivery: generate real `output/*.csv`, README, NOTES, development typecheck configuration; run individual test files regularly and full suite at end; commit explicit task files, review against pre-implementation baseline, commit fixes separately.

## Review focus

1. Invalid nonfinite numbers must become anomalies, not poison arithmetic (parser test).
2. One invalid row may have several independently detectable errors (parser test).
3. Weekend/holiday fallback must not choose future FX (CLI fixture test).
4. Unmatched sells must not consume later buys (calculation test).
5. Fatal parsing/network errors must leave previous outputs intact (CLI test).

## Verification

Use `python -m unittest tests.test_parsing -v`, then the corresponding calculation/CLI module per slice; `python -m mypy ledger` regularly; `python -m unittest discover -s tests -v` once at final validation (repeat only after fixes).

## Execution notes

- Current branch is `main`, with no initial commit. An empty initial commit provides a stable review base without staging unrelated pre-existing files.
- The supplied input data and agreed specification/glossary are deliverable context; stage them explicitly. Existing agent skills are left untouched.

- Final verification: 16 tests pass, strict mypy clean, both review findings fixed with regression tests. Real output hashes unchanged. GitHub publication remains pending explicit approval after automatic review rejected the push.
