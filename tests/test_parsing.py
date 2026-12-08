import json
import tempfile
import unittest
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

from ledger.parsing import parse_inputs


class ParsingTests(unittest.TestCase):
    def test_short_csv_rows_are_validated_and_missing_trailing_fee_is_zero(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "broker_a.csv").write_text(
                'Date,Symbol,Side,Quantity,Price,Commission\n'
                '04/01/2026,AAPL,BUY\n'
                '04/01/2026,AAPL,BUY,1,10\n'
                '04/02/2026,AAPL,BUY,2,11,1\n', encoding="utf-8"
            )
            (root / "broker_b.csv").write_text('Trade Date;Instrument;Direction;Quantity;Price;Currency;Fee\n', encoding="utf-8")
            (root / "broker_c.json").write_text('{"orders":[]}', encoding="utf-8")
            result = parse_inputs(root)
        self.assertEqual([t.trade_id for t in result.trades], ["A-3", "A-4"])
        self.assertEqual(result.trades[0].fee, Decimal(0))
        self.assertEqual([(a.source_row, a.reason, a.raw) for a in result.anomalies], [
            (2, "unparseable_number", "04/01/2026,AAPL,BUY"),
            (2, "unparseable_number", "04/01/2026,AAPL,BUY"),
        ])

    def test_json_raw_preserves_numeric_precision_and_null_ticker_is_missing(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "broker_a.csv").write_text('Date,Symbol,Side,Quantity,Price,Commission\n', encoding="utf-8")
            (root / "broker_b.csv").write_text('Trade Date;Instrument;Direction;Quantity;Price;Currency;Fee\n', encoding="utf-8")
            (root / "broker_c.json").write_text(
                '{"orders":[{"symbol":null,"side":"hold","currency":"USD","fills":['
                '{"executed_at":"2026-04-01T00:00:00Z","quantity":"1O",'
                '"price":100.1234567890123456789,"fee":null}]}]}', encoding="utf-8"
            )
            result = parse_inputs(root)
        self.assertCountEqual([a.reason for a in result.anomalies], ["missing_ticker", "bad_side", "unparseable_number"])
        raw = json.loads(result.anomalies[0].raw, parse_float=Decimal)
        self.assertEqual(raw["quantity"], "1O")
        self.assertEqual(raw["price"], Decimal("100.1234567890123456789"))
        self.assertIsNone(raw["fee"])

    def test_reports_independent_errors_and_rejects_nonfinite_numbers(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            raw = 'nonsense, ,hold,-2,NaN,abc'
            (root / "broker_a.csv").write_text(
                'Date,Symbol,Side,Quantity,Price,Commission\n' + raw + '\n'
                '04/01/2026,AAPL,BUY,Infinity,0,1\n'
                '04/01/2026,AAPL,BUY,2,10,1\n', encoding="utf-8"
            )
            (root / "broker_b.csv").write_text(
                'Trade Date;Instrument;Direction;Quantity;Price;Currency;Fee\n'
                '01.04.2026;SAP.DE;Buy;2;10;XYZ;0\n', encoding="utf-8"
            )
            (root / "broker_c.json").write_text('{"orders": []}', encoding="utf-8")
            result = parse_inputs(root)
        self.assertEqual([t.trade_id for t in result.trades], ["A-4"])
        self.assertCountEqual([a.reason for a in result.anomalies if a.source_row == 2 and a.source_file == "broker_a.csv"], [
            "bad_date", "missing_ticker", "bad_side", "non_positive_quantity",
            "unparseable_number", "unparseable_number",
        ])
        self.assertTrue(all(a.raw == raw for a in result.anomalies if a.source_row == 2 and a.source_file == "broker_a.csv"))
        self.assertCountEqual([a.reason for a in result.anomalies if a.source_row == 3], ["unparseable_number", "non_positive_price"])
        self.assertEqual(result.anomalies[-1].reason, "unknown_currency")

    def test_normalizes_brokers_preserving_physical_lines_and_fill_numbers(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "broker_a.csv").write_text(
                '\ufeffDate,Symbol,Side,Quantity,Price,Commission\n\n'
                '04/01/2026, aapl ,BUY,0.004,10.50,\n', encoding="utf-8"
            )
            (root / "broker_b.csv").write_text(
                'Trade Date;Instrument;Direction;Quantity;Price;Currency;Fee\n'
                '01.04.2026; sap.de ;Buy;2;1 179,46;eur;2,50\n', encoding="utf-8"
            )
            (root / "broker_c.json").write_text(json.dumps({"orders": [
                {"symbol": "msft", "side": "B", "currency": "USD", "fills": [
                    {"executed_at": "2026-04-02T00:30:00.123456+02:00", "quantity": "3", "price": 20},
                ]},
                {"symbol": "MSFT", "side": "s", "currency": "USD", "fills": [
                    {"executed_at": "2026-04-02T12:00:00Z", "quantity": "1", "price": 21},
                ]},
            ]}), encoding="utf-8")
            result = parse_inputs(root)
        self.assertEqual(result.anomalies, [])
        self.assertEqual([t.trade_id for t in result.trades], ["A-3", "B-2", "C-1", "C-2"])
        a, b, c, sell = result.trades
        self.assertEqual((a.ticker, a.quantity, a.fee), ("AAPL", Decimal("0.004"), Decimal(0)))
        self.assertEqual((b.ticker, b.price, b.fee, b.currency), ("SAP", Decimal("1179.46"), Decimal("2.50"), "EUR"))
        self.assertEqual(c.executed_at, datetime(2026, 4, 1, 22, 30, microsecond=123456, tzinfo=timezone.utc))
        self.assertEqual(sell.side, "SELL")


if __name__ == "__main__":
    unittest.main()
