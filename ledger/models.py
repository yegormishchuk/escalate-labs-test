from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal


@dataclass(frozen=True)
class Trade:
    broker: str
    source_file: str
    source_row: int
    raw: str
    executed_at: datetime
    ticker: str
    side: str
    quantity: Decimal
    price: Decimal
    currency: str
    fee: Decimal

    @property
    def trade_id(self) -> str:
        return f"{self.broker}-{self.source_row}"


@dataclass(frozen=True)
class Anomaly:
    source_file: str
    source_row: int
    reason: str
    raw: str


@dataclass
class ParseResult:
    trades: list[Trade] = field(default_factory=list)
    anomalies: list[Anomaly] = field(default_factory=list)


class LedgerError(ValueError):
    """A fatal input, FX or output problem; no usable report was produced."""


@dataclass(frozen=True)
class FxRate:
    rate: Decimal
    date: date


FxRates = dict[tuple[date, str], FxRate]


@dataclass(frozen=True)
class LedgerTrade:
    trade: Trade
    fx: FxRate
    price_usd: Decimal
    fee_usd: Decimal


@dataclass
class TickerPnl:
    ticker: str
    buys: int = 0
    sells: int = 0
    quantity_bought: Decimal = Decimal(0)
    quantity_sold: Decimal = Decimal(0)
    realized_pnl_usd: Decimal = Decimal(0)
    fees_usd: Decimal = Decimal(0)
    open_quantity: Decimal = Decimal(0)


@dataclass
class LedgerResult:
    ledger: list[LedgerTrade]
    pnl: list[TickerPnl]
    anomalies: list[Anomaly]
