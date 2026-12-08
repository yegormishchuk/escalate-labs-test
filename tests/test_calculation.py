import unittest
from datetime import datetime, timedelta, timezone
from decimal import Decimal as D

from ledger.calculation import build_ledger
from ledger.models import ParseResult, Trade


def trade(broker, row, side, quantity, price, fee="0", seconds=0, currency="USD", microseconds=0):
    return Trade(broker, f"broker_{broker.lower()}.csv", row, f"raw-{row}",
                 datetime(2026, 4, 1, tzinfo=timezone.utc) + timedelta(seconds=seconds, microseconds=microseconds),
                 "AAPL", side, D(quantity), D(price), currency, D(fee))


class CalculationTests(unittest.TestCase):
    def test_sorts_same_timestamp_by_plain_string_id_before_fifo(self):
        result = build_ledger(ParseResult([
            trade("A", 2, "BUY", "5", "10", microseconds=100000),
            trade("A", 10, "SELL", "5", "20", microseconds=900000),
        ]), {})
        self.assertEqual([r.trade.trade_id for r in result.ledger], ["A-10", "A-2"])
        self.assertEqual(result.pnl[0].open_quantity, D(5))
        self.assertEqual(result.pnl[0].realized_pnl_usd, D(0))
        self.assertEqual(result.anomalies[0].reason, "sell_exceeds_holdings")

    def test_oversell_does_not_consume_future_buys_and_keeps_its_entire_fee(self):
        result = build_ledger(ParseResult([
            trade("A", 2, "BUY", "5", "10", "1"),
            trade("C", 1, "SELL", "8", "20", "2", seconds=1),
            trade("B", 2, "BUY", "4", "30", "3", seconds=2),
        ]), {})
        summary = result.pnl[0]
        self.assertEqual((summary.quantity_sold, summary.open_quantity), (D(8), D(4)))
        self.assertEqual((summary.realized_pnl_usd, summary.fees_usd), (D(44), D(6)))
        self.assertEqual([(a.source_file, a.source_row, a.reason, a.raw) for a in result.anomalies],
                         [("broker_c.csv", 1, "sell_exceeds_holdings", "raw-1")])

    def test_deduplicates_in_source_order_against_kept_trades_only(self):
        result = build_ledger(ParseResult([
            trade("C", 1, "BUY", "1", "10", seconds=0),
            trade("C", 2, "BUY", "1", "10", "99", seconds=1, currency="EUR"),
            trade("C", 3, "BUY", "1", "10", seconds=2),
            trade("C", 4, "BUY", "1", "10", seconds=2),
        ]), {})
        self.assertEqual([r.trade.trade_id for r in result.ledger], ["C-1", "C-3"])
        self.assertEqual([(a.source_row, a.reason) for a in result.anomalies], [(2, "duplicate"), (4, "duplicate")])

    def test_fifo_matches_lots_across_brokers_and_deducts_all_fees(self):
        result = build_ledger(ParseResult([
            trade("A", 2, "BUY", "5", "10", "1"),
            trade("B", 2, "BUY", "5", "20", "2", seconds=1),
            trade("C", 1, "SELL", "8", "30", "3", seconds=2),
        ]), {})
        summary = result.pnl[0]
        self.assertEqual((summary.buys, summary.sells), (2, 1))
        self.assertEqual((summary.quantity_bought, summary.quantity_sold, summary.open_quantity), (D(10), D(8), D(2)))
        self.assertEqual((summary.realized_pnl_usd, summary.fees_usd), (D(124), D(6)))
        self.assertEqual(result.anomalies, [])


if __name__ == "__main__":
    unittest.main()
