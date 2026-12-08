import argparse
import csv
import sys
from decimal import DecimalException
from pathlib import Path
from urllib.error import URLError

from .calculation import build_ledger
from .fx import DEFAULT_URL, fetch_rates
from .output import write_reports
from .parsing import parse_inputs


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Merge broker exports and calculate USD FIFO P&L.")
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--fx-url", default=DEFAULT_URL, help="Frankfurter v1 endpoint (default: %(default)s)")
    args = parser.parse_args(argv)
    try:
        parsed = parse_inputs(args.input)
        result = build_ledger(parsed, fetch_rates(parsed.trades, args.fx_url))
        write_reports(result, args.out)
    except (OSError, ValueError, DecimalException, csv.Error, URLError, OverflowError) as exc:
        print(f"ledger: {exc}", file=sys.stderr)
        return 1
    print(f"Wrote {len(result.ledger)} trades, {len(result.pnl)} tickers, {len(result.anomalies)} anomalies to {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
