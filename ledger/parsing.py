import csv
import json
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

from .models import Anomaly, LedgerError, ParseResult, Trade


def _number(value: object, european: bool = False) -> Decimal:
    text = str(value).strip()
    if european:
        text = text.replace(" ", "").replace("\u00a0", "").replace(",", ".")
    number = Decimal(text)
    if not number.is_finite():
        raise ValueError("number must be finite")
    return number


def _timestamp(value: object, broker: str) -> datetime:
    text = str(value).strip()
    if broker in {"A", "B"}:
        return datetime.strptime(text, "%m/%d/%Y" if broker == "A" else "%d.%m.%Y").replace(tzinfo=timezone.utc)
    result = datetime.fromisoformat(text.replace("Z", "+00:00"))
    if result.tzinfo is None:
        raise ValueError("JSON execution timestamp requires an offset")
    return result.astimezone(timezone.utc).replace(microsecond=0)


def _raw_json(value: Any) -> str:
    # Decimal JSON numbers remain numbers, with their original precision.
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, dict):
        return "{" + ",".join(json.dumps(k) + ":" + _raw_json(v) for k, v in value.items()) + "}"
    if isinstance(value, list):
        return "[" + ",".join(_raw_json(v) for v in value) + "]"
    return json.dumps(value, ensure_ascii=False)


def _append(result: ParseResult, broker: str, source_file: str, source_row: int,
            raw: str, values: dict[str, Any]) -> None:
    reasons: list[str] = []
    executed_at = None
    try:
        executed_at = _timestamp(values.get("date", ""), broker)
    except (ValueError, OverflowError):
        reasons.append("bad_date")
    ticker = str(values.get("ticker") or "").strip().upper().split(".")[0]
    if not ticker:
        reasons.append("missing_ticker")
    side = str(values.get("side", "")).strip().upper()
    side = {"B": "BUY", "S": "SELL"}.get(side, side)
    if side not in {"BUY", "SELL"}:
        reasons.append("bad_side")
    currency = str(values.get("currency", "USD")).strip().upper()
    if currency not in {"USD", "EUR", "PLN", "CHF", "GBP"}:
        reasons.append("unknown_currency")
    numbers: dict[str, Decimal] = {}
    for name in ("quantity", "price", "fee"):
        value = values.get(name, "")
        if name == "fee" and (value is None or str(value).strip() == ""):
            value = "0"
        try:
            numbers[name] = _number(value, broker == "B")
            if name != "fee" and numbers[name] <= 0:
                reasons.append(f"non_positive_{name}")
        except (InvalidOperation, ValueError):
            reasons.append("unparseable_number")
    if reasons:
        result.anomalies.extend(Anomaly(source_file, source_row, reason, raw) for reason in reasons)
        return
    assert executed_at is not None
    result.trades.append(Trade(
        broker, source_file, source_row, raw, executed_at, ticker, side,
        numbers["quantity"], numbers["price"], currency, numbers["fee"],
    ))


def _csv_file(path: Path, broker: str, result: ParseResult) -> None:
    lines = path.read_text(encoding="utf-8-sig").splitlines(keepends=True)
    reader = csv.reader(lines, delimiter=";" if broker == "B" else ",", strict=True)
    expected = (["Date", "Symbol", "Side", "Quantity", "Price", "Commission"] if broker == "A" else
                ["Trade Date", "Instrument", "Direction", "Quantity", "Price", "Currency", "Fee"])
    header = next(reader, [])
    if [name.strip() for name in header] != expected:
        raise LedgerError(f"{path.name}: unexpected CSV header")
    while True:
        start = reader.line_num
        row = next(reader, None)
        if row is None:
            break
        raw = "".join(lines[start:reader.line_num]).rstrip("\r\n")
        if not raw.strip():
            continue
        if len(row) != len(header):
            raise LedgerError(f"{path.name}:{start + 1}: unexpected CSV field count")
        values = dict(zip(["date", "ticker", "side", "quantity", "price"] +
                          (["fee"] if broker == "A" else ["currency", "fee"]), row))
        _append(result, broker, path.name, start + 1, raw, values)


def parse_inputs(folder: Path) -> ParseResult:
    """Read A/B CSV and C order fills in source order, retaining source locations."""
    result = ParseResult()
    _csv_file(folder / "broker_a.csv", "A", result)
    _csv_file(folder / "broker_b.csv", "B", result)
    path = folder / "broker_c.json"
    document = json.loads(path.read_text(encoding="utf-8-sig"), parse_float=Decimal)
    if not isinstance(document, dict) or not isinstance(document.get("orders"), list):
        raise LedgerError(f"{path.name}: expected an orders array")
    source_row = 0
    for order in document["orders"]:
        if not isinstance(order, dict) or not isinstance(order.get("fills"), list):
            raise LedgerError(f"{path.name}: expected an order with a fills array")
        for fill in order["fills"]:
            source_row += 1
            if not isinstance(fill, dict):
                raise LedgerError(f"{path.name}: fill {source_row} must be an object")
            _append(result, "C", path.name, source_row, _raw_json(fill), {
                "date": fill.get("executed_at", ""), "ticker": order.get("symbol", ""),
                "side": order.get("side", ""), "currency": order.get("currency", ""),
                "quantity": fill.get("quantity", ""), "price": fill.get("price", ""),
                "fee": fill.get("fee"),
            })
    return result
