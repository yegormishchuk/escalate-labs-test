import json
from datetime import date, timedelta
from decimal import Decimal
from typing import Any
from urllib.parse import urlencode
from urllib.request import urlopen

from .models import FxRate, FxRates, LedgerError, Trade

DEFAULT_URL = "https://api.frankfurter.dev/v1"


def _fetch(url: str) -> dict[str, Any]:
    with urlopen(url, timeout=20) as response:
        payload = json.load(response, parse_float=Decimal)
    if not isinstance(payload, dict) or payload.get("base") != "EUR" or not isinstance(payload.get("rates"), dict):
        raise LedgerError("FX service returned an invalid EUR rate response")
    return payload


def _quotes(values: Any) -> dict[str, Decimal]:
    if not isinstance(values, dict):
        raise LedgerError("FX service returned invalid quotes")
    result = {"EUR": Decimal(1)}
    for currency, value in values.items():
        number = Decimal(str(value))
        if not number.is_finite() or number <= 0:
            raise LedgerError(f"FX service returned an invalid {currency} rate")
        result[currency] = number
    return result


def fetch_rates(trades: list[Trade], base_url: str = DEFAULT_URL) -> FxRates:
    """Fetch one EUR-based range; at most one extra request supplies an earlier anchor."""
    needed = {(t.executed_at.date(), t.currency) for t in trades if t.currency != "USD"}
    if not needed:
        return {}
    first, last = min(day for day, _ in needed), max(day for day, _ in needed)
    start = first - timedelta(days=min(7, first.toordinal() - 1))
    symbols = {currency for _, currency in needed} | {"USD"}
    symbols.discard("EUR")
    query = urlencode({"base": "EUR", "symbols": ",".join(sorted(symbols))})
    endpoint = base_url.rstrip("/")
    payload = _fetch(f"{endpoint}/{start.isoformat()}..{last.isoformat()}?{query}")
    history = {date.fromisoformat(day): _quotes(values) for day, values in payload["rates"].items()}

    def find(day: date, currency: str) -> FxRate | None:
        for rate_day in sorted(history, reverse=True):
            quotes = history[rate_day]
            if rate_day <= day and "USD" in quotes and currency in quotes:
                return FxRate(quotes["USD"] / quotes[currency], rate_day)
        return None

    if any(find(day, currency) is None for day, currency in needed):
        anchor = _fetch(f"{endpoint}/{first.isoformat()}?{query}")
        if not isinstance(anchor.get("date"), str):
            raise LedgerError("FX service returned no historical rate date")
        history[date.fromisoformat(anchor["date"])] = _quotes(anchor["rates"])
    result: FxRates = {}
    for day, currency in sorted(needed):
        quote = find(day, currency)
        if quote is None:
            raise LedgerError(f"No FX rate on or before {day} for {currency}")
        result[day, currency] = quote
    return result
