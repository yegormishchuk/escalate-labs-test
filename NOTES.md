# Input data

- CSV files are read as UTF-8, including the BOM—a marker at the beginning of Broker A’s file.
- For Broker B, `1 179,46` is converted to `1179.46`.
- An empty commission is treated as zero.
- The specific column headers from the provided files are supported.
- In JSON, the ticker, side, and currency are taken from the order; all other fields come from an individual trade execution.

# How ambiguities in the specification are interpreted

- Blank lines are skipped but still count toward line numbering.
- If a record has multiple errors, each error is reported separately.
- The original JSON in raw preserves values but may lose indentation and line breaks.
- Duplicates are detected before sorting by comparing only against trades already saved. Currency and commission are excluded, following the list of fields in the specification.
- Selling more than the current holdings does not create a short position, and future purchases do not offset the excess.
- In pnl.csv, monetary amounts are rounded to two decimal places; quantities retain their precision.
- Exact halfway values are rounded away from zero: 1.245 → 1.25.

# Error handling

Invalid trades are recorded as anomalies, and processing continues. A missing file, malformed JSON, or unavailable exchange rates abort the run.
Reports are first generated in a temporary directory, then replace the existing files. Recovery is supported for ordinary write errors, but there is no protection against the process being terminated midway through replacing the three files or against multiple processes running simultaneously

# Results and validation

The provided data produced:
- 159 saved trades;
- 10 tickers;
- 14 anomalies: 7 data errors, 6 duplicates, and 1 sale exceeding current holdings.
Latest checks: all 16 tests passed, and mypy reported no errors

# Suggested improvements

Suggested improvements include caching exchange rates between runs, recording their sources for reproducibility, streaming large files, and making report publication more reliable.

# Time spent

I spent 15-20 minute for developing using my actual skills. 10-15 minute  for reviewing result, tests. 10-15 minute for docs review and rewriting after AI generated.
