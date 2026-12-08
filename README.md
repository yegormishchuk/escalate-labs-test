# Multi-broker trade ledger
Requires Python 3.11+; no runtime dependencies or installation step.
Run from this repository: `python -m ledger --input data/ --out output/`
Writes `ledger.csv`, `pnl.csv`, and `anomalies.csv`; fetching historical FX requires internet.
Development setup: `python -m pip install -r requirements-dev.txt`
Tests: `python -m unittest discover -s tests -v`
Typecheck: `python -m mypy ledger`
Assumptions, output snapshot, and limitations: [NOTES.md](NOTES.md).
