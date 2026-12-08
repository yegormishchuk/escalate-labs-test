# Implementation notes

## Scope and assumptions

- Python 3.11+, standard library only at runtime; developed on Python 3.12.2. `mypy` is a development dependency.
- Agreed clarifications are recorded in `.scratch/multi-broker-trade-ledger/spec.md`. The screenshot assignment remains unchanged above its Comments section.
- CSV is UTF-8 with optional BOM; broker B accepts spaces (including nonbreaking spaces) as numeric grouping separators and a decimal comma. Missing/blank fees become zero. Header names are fixed to the supplied export schemas after trimming spaces.
- Broker A dates are US format and USD; B dates are European format. JSON execution times require offsets and are converted to UTC. Exact instants are retained for duplicate comparison; output timestamps omit fractional seconds, and FIFO follows that written timestamp plus string trade ID order. Input date-only A/B trades are UTC midnight.
- Tickers are trimmed, uppercased and stripped from the first exchange-suffix dot. Sides accept BUY/B and SELL/S without case sensitivity. JSON symbol/side/currency come from the order; execution time/quantity/price/fee come from each fill.
- CSV source rows are physical line numbers (including blank lines); for quoted multiline records, the record's first physical line is used. Blank lines are ignored. JSON fill numbering is global across orders. JSON `raw` retains original field values, types and decimal precision, with compact formatting.
- Validation emits one anomaly per independently detectable problem, including separate `unparseable_number` entries for separate numeric fields. Nonfinite numbers are invalid. Missing tickers include JSON null. Short CSV rows are validated field by field; an omitted trailing fee is zero. Unsupported encodings, invalid headers, extra CSV fields, missing files or malformed JSON document structures are fatal errors.
- Duplicates are evaluated in source order against kept trades only, with an inclusive one-second window. Currency and fee are deliberately excluded from identity, as specified, even if they differ. Final sorting is UTC time, then plain string trade ID.
- FIFO combines all brokers per ticker. Oversells do not create short positions or consume later buys. All kept commissions, including open buys and oversells, are deducted in full.
- All arithmetic uses Decimal (Python's default 28 significant digit context), with no explicit intermediate rounding. ROUND_HALF_UP is applied only on writing: rate 6 places, converted trade money 4, P&L money 2. Counts stay integers and quantities retain precision.

## FX and output

- [Frankfurter v1](https://frankfurter.dev/v1/) EUR-based rates are fetched in one range request, covering the non-USD trade dates plus a seven-day lookback. If necessary, one historical request supplies an earlier anchor; at most two HTTP calls, no automatic retries, 20-second request timeout. USD-only inputs make no HTTP calls.
- USD per currency unit is computed as USD-per-EUR divided by currency-per-EUR. Each trade uses its latest available rate date at or before its UTC execution date. USD has rate 1 and its own execution date.
- `--fx-url` overrides the v1 endpoint for local integration tests or a compatible service. Tests use a real local HTTP server and do not contact Frankfurter.
- All reports are serialized in a staging directory before replacement. Existing reports are backed up and replacements roll back on ordinary I/O failure. This is not a crash-atomic transaction across three paths; concurrent writers and process termination during publication are not covered.
- Fatal input/FX errors return nonzero with a diagnostic and leave existing outputs unchanged. Anomalies are recoverable and do not make a successful run fail.

## Supplied-data snapshot

Generated on 2026-12-08 using the real Frankfurter endpoint: **159 ledger trades**, **10 ticker summaries**, **14 anomalies** (7 validation problems, 6 duplicates, 1 oversell). All three reports are committed under `output/`.

## Time and next steps

Approximately 20 minutes for environment setup, implementation, tests, and review; the earlier specification interview is excluded.

Verification: 16 tests pass; strict mypy reports no issues in seven modules. Independent standards review found no issues; spec review found two P2 issues, both fixed with regression tests (fractional timestamps and short CSV records). Full review: `.scratch/multi-broker-trade-ledger/review.md`.

Next: durable FX caching/provenance for reproducible reruns, streaming large exports and a crash-atomic report-directory publication protocol if this grows beyond a take-home. Broader broker-schema/encoding support is intentionally outside the supplied export formats.

GitHub publication is pending explicit approval: automatic approval review rejected a push to the configured remote because it would publish code and trade data. No bot message has been sent; no bot destination was supplied.
