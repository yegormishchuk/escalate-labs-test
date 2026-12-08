from collections import deque
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal

from .models import (
    Anomaly, FxRate, FxRates, LedgerError, LedgerResult, LedgerTrade, ParseResult, TickerPnl,
)


@dataclass
class _Lot:
    quantity: Decimal
    price_usd: Decimal


def build_ledger(parsed: ParseResult, rates: FxRates) -> LedgerResult:
    """Convert trades and compute long-only FIFO per ticker across all brokers."""
    converted: list[LedgerTrade] = []
    anomalies = list(parsed.anomalies)
    kept: dict[tuple[str, str, str, Decimal, Decimal], list[datetime]] = {}
    for trade in parsed.trades:
        key = (trade.broker, trade.ticker, trade.side, trade.quantity, trade.price)
        times = kept.setdefault(key, [])
        if any(abs((trade.executed_at - previous).total_seconds()) <= 1 for previous in times):
            anomalies.append(Anomaly(trade.source_file, trade.source_row, "duplicate", trade.raw))
            continue
        times.append(trade.executed_at)
        day = trade.executed_at.date()
        if trade.currency == "USD":
            fx = FxRate(Decimal(1), day)
        else:
            try:
                fx = rates[day, trade.currency]
            except KeyError as exc:
                raise LedgerError(f"Missing FX for {trade.currency} on {day}") from exc
        converted.append(LedgerTrade(trade, fx, trade.price * fx.rate, trade.fee * fx.rate))
    # FIFO follows the written ledger order; duplicate comparison above uses exact instants.
    converted.sort(key=lambda row: (row.trade.executed_at.replace(microsecond=0), row.trade.trade_id))
    summaries: dict[str, TickerPnl] = {}
    lots: dict[str, deque[_Lot]] = {}
    for row in converted:
        trade = row.trade
        summary = summaries.setdefault(trade.ticker, TickerPnl(trade.ticker))
        holdings = lots.setdefault(trade.ticker, deque())
        summary.fees_usd += row.fee_usd
        summary.realized_pnl_usd -= row.fee_usd
        if trade.side == "BUY":
            summary.buys += 1
            summary.quantity_bought += trade.quantity
            summary.open_quantity += trade.quantity
            holdings.append(_Lot(trade.quantity, row.price_usd))
        else:
            summary.sells += 1
            summary.quantity_sold += trade.quantity
            remaining = trade.quantity
            while remaining > 0 and holdings:
                lot = holdings[0]
                matched = min(remaining, lot.quantity)
                summary.realized_pnl_usd += matched * (row.price_usd - lot.price_usd)
                summary.open_quantity -= matched
                remaining -= matched
                lot.quantity -= matched
                if lot.quantity == 0:
                    holdings.popleft()
            if remaining > 0:
                anomalies.append(Anomaly(trade.source_file, trade.source_row, "sell_exceeds_holdings", trade.raw))
    return LedgerResult(converted, [summaries[ticker] for ticker in sorted(summaries)], anomalies)
