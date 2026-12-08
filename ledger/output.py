import csv
import os
import shutil
import tempfile
from dataclasses import asdict
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from typing import Iterable

from .models import LedgerResult

LEDGER_FIELDS = "trade_id,broker,executed_at_utc,ticker,side,quantity,price,currency,fee,price_usd,fee_usd,fx_rate,fx_date,source_file,source_row".split(",")
PNL_FIELDS = "ticker,buys,sells,quantity_bought,quantity_sold,realized_pnl_usd,fees_usd,open_quantity".split(",")
ANOMALY_FIELDS = "source_file,source_row,reason,raw".split(",")


def _fixed(value: Decimal, places: int) -> str:
    rounded = value.quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP)
    return format(abs(rounded) if rounded == 0 else rounded, f".{places}f")


def _write(path: Path, fields: list[str], rows: Iterable[dict[str, object]]) -> None:
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def write_reports(result: LedgerResult, folder: Path) -> None:
    """Prepare every report before publication, rolling back failed replacements."""
    ledger_rows: list[dict[str, object]] = []
    for row in result.ledger:
        trade = row.trade
        values = asdict(trade)
        values.pop("raw")
        values.pop("executed_at")
        values.update(trade_id=trade.trade_id, executed_at_utc=trade.executed_at.strftime("%Y-%m-%dT%H:%M:%SZ"),
                      price_usd=_fixed(row.price_usd, 4), fee_usd=_fixed(row.fee_usd, 4),
                      fx_rate=_fixed(row.fx.rate, 6), fx_date=row.fx.date.isoformat())
        for name in ("quantity", "price", "fee"):
            values[name] = format(getattr(trade, name), "f")
        ledger_rows.append(values)
    pnl_rows: list[dict[str, object]] = []
    for summary in result.pnl:
        values = asdict(summary)
        for name in ("realized_pnl_usd", "fees_usd"):
            values[name] = _fixed(getattr(summary, name), 2)
        for name in ("quantity_bought", "quantity_sold", "open_quantity"):
            values[name] = format(getattr(summary, name), "f")
        pnl_rows.append(values)
    folder.mkdir(parents=True, exist_ok=True)
    names = ("ledger.csv", "pnl.csv", "anomalies.csv")
    with tempfile.TemporaryDirectory(prefix=".ledger-", dir=folder) as temporary:
        stage = Path(temporary)
        _write(stage / names[0], LEDGER_FIELDS, ledger_rows)
        _write(stage / names[1], PNL_FIELDS, pnl_rows)
        _write(stage / names[2], ANOMALY_FIELDS, (asdict(a) for a in result.anomalies))
        for name in names:
            if (folder / name).exists():
                shutil.copy2(folder / name, stage / (name + ".bak"))
        replaced: list[str] = []
        try:
            for name in names:
                os.replace(stage / name, folder / name)
                replaced.append(name)
        except OSError:
            for name in reversed(replaced):
                backup = stage / (name + ".bak")
                if backup.exists():
                    os.replace(backup, folder / name)
                else:
                    (folder / name).unlink()
            raise
