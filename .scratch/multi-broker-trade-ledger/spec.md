# Take-home: Multi-broker trade ledger

Status: needs-triage

> Transcribed from the three supplied screenshots. The assignment below is source material; this file does not indicate that implementation has started.

**Time box:** ~3 hours. Don't polish past that — ship what you have and write down what's left.

**AI assistants:** allowed and expected. We look at the result, the repo and your commit history.

**Language:** Python 3.11+ (preferred) or TypeScript/Node 20+.

## Context

A client exports trades from three brokers, and every export is messy in its own way. Build a small CLI that merges them into one clean ledger, converts money to USD, computes realized P&L per ticker and reports every data problem.

## Inputs

Folder `data/` in `data.zip` (download it from the task page):

- `broker_a.csv` — US style: `MM/DD/YYYY`, amounts in USD, plain tickers.
- `broker_b.csv` — EU style: `;`-separated, `DD.MM.YYYY`, decimal comma, EUR/PLN/CHF, tickers with an exchange suffix (`AAPL.US`), separate fee column.
- `broker_c.json` — orders with fills: ISO timestamps with offsets, quantities as strings, sides written as `BUY` / `buy` / `B` / …

Expect encoding quirks, blank lines, stray spaces, duplicates and rows that cannot be parsed.

## What to build

```sh
python -m ledger --input data/ --out output/
```

or

```sh
npm run ledger -- --input data/ --out output/
```

The command writes three files:

1. `ledger.csv` — one row per kept trade:

   ```csv
   trade_id,broker,executed_at_utc,ticker,side,quantity,price,currency,fee,price_usd,fee_usd,fx_rate,fx_date,source_file,source_row
   ```

   Sorted by `executed_at_utc`, then `trade_id` (plain string order).

2. `pnl.csv`:

   ```csv
   ticker,buys,sells,quantity_bought,quantity_sold,realized_pnl_usd,fees_usd,open_quantity
   ```

   Sorted by ticker. `buys` / `sells` = number of BUY / SELL rows of that ticker in the ledger.

3. `anomalies.csv`:

   ```csv
   source_file,source_row,reason,raw
   ```

   Every row dropped or flagged; `raw` is the original line or fill as text.

## Rules

- **Fields.** `broker` is `A`, `B` or `C`; `trade_id = <broker>-<source_row>`; `ticker` upper case without suffix; `side` is `BUY` or `SELL`; `price` and `fee` in the trade currency (missing fee = 0); `source_file` is the file name (`broker_a.csv`). `executed_at_utc` is `YYYY-MM-DDTHH:MM:SSZ`; a date-only trade is at `T00:00:00Z`. Numbers use `.` and no thousands separators.

- **`source_row`.** CSV: physical line number, header = 1, blank lines count. JSON: number of the fill (from 1) across all orders, in document order.

- **FX.** ECB rates from <https://api.frankfurter.dev/v1> (free, no key). Use the UTC date of `executed_at_utc`; if that date has no rate (weekend, holiday), use the latest earlier date. `fx_date` = date of the rate used; `fx_rate` = USD per 1 unit of the trade currency; USD trades have `fx_rate` 1 and `fx_date` = their UTC date. `price_usd = price × fx_rate`, `fee_usd = fee × fx_rate`. Known currencies: `USD`, `EUR`, `PLN`, `CHF`, `GBP`. Be polite: batch or cache, at most 10 HTTP calls per run (one range request is enough).

- **Rounding** only when writing files: `fx_rate` 6 decimals, `price_usd` and `fee_usd` 4, P&L columns 2.

- **Duplicates.** A row with the same broker, ticker, side, quantity and price as a kept row, and `executed_at_utc` within 1 s of it, is a duplicate: keep the first, log every other one (exact copies too) as `duplicate`.

- **P&L.** FIFO per ticker across all brokers, in ledger order.

  ```text
  realized_pnl_usd = Σ matched_qty × (sell price_usd − lot price_usd)
                    − Σ fee_usd of all the ticker's ledger trades
  ```

  `quantity_sold` counts all SELLs; `open_quantity = quantity_bought − matched quantity sold`; `fees_usd = Σ fee_usd`. A SELL larger than holdings stays in the ledger, its unmatched part is left out of P&L, and the row is logged as `sell_exceeds_holdings`.

- **Invalid rows** (bad date, missing ticker, quantity or price ≤ 0, unknown currency, unknown side, unparseable number) are left out of the ledger and logged.

- **`reason`** is exactly one of: `duplicate`, `bad_date`, `missing_ticker`, `non_positive_quantity`, `non_positive_price`, `unknown_currency`, `bad_side`, `unparseable_number`, `sell_exceeds_holdings`.

## Deliverables

A public GitHub repo, pushed as you go (we read the history), containing:

- `README.md` (≤ 10 lines to install and run).
- `NOTES.md` (assumptions the data forced, what you'd do next, time spent).
- A few tests for parsing and FIFO.
- The three output files from the provided data, committed to `output/`.

Send the repo link to the bot.

## Comments

### Уточнения на обсуждении спецификации

- Дубликаты определяются в порядке исходных записей: сохраняется первая запись во входном файле, затем сохранённые сделки сортируются для ledger. Например, строка 10 с временем `12:00:01` сохраняется вместо идентичной строки 20 с временем `12:00:00`.
- Если у записи несколько независимо определяемых ошибок, каждая записывается отдельной строкой в `anomalies.csv` с теми же источником и исходным текстом. Проверки, зависящие от значения, которое не удалось разобрать, не выполняются.
- Ошибки уровня запуска (например, недоступность сервиса FX, отсутствие входного файла или повреждение JSON-документа целиком) завершают команду с ненулевым кодом и понятным сообщением. Предыдущие выходные файлы сохраняются; три выходных файла заменяются только после успешной обработки.
- Округление при записи: в `ledger.csv` поля `price_usd` и `fee_usd` — до 4 знаков, `fx_rate` — до 6; в `pnl.csv` только денежные поля `realized_pnl_usd` и `fees_usd` — до 2 знаков. Количества сохраняют точность, счётчики `buys` и `sells` записываются целыми числами. Расчёты выполняются до округления.
- Дубликаты сравниваются только с сохранёнными сделками; граница в 1 секунду включительна. В цепочке одинаковых сделок со временем `12:00:00`, `12:00:01`, `12:00:02`, поступающих в таком порядке, сохраняются первая и третья.
- Валюта и комиссия не входят в критерий дубликата: при совпадении перечисленных в ТЗ полей более поздняя входная запись удаляется даже при различии валюты или комиссии. Это допущение следует отразить в `NOTES.md`.
- Продажа сверх остатка не создаёт короткую позицию: непокрытая часть не сопоставляется с будущими покупками. Например, BUY 5 → SELL 8 → BUY 4 оставляет 4 акции; SELL отмечается как `sell_exceeds_holdings`, его комиссия учитывается целиком.
- Пустые и состоящие только из пробелов строки CSV пропускаются без аномалии, но учитываются в физических номерах строк. Строка с разделителями и пустыми полями считается записью и проходит валидацию.
- При записи чисел используется обычное округление до ближайшего значения: при точной половине округляем от нуля (`ROUND_HALF_UP`), например `1.245 → 1.25`, `-1.245 → -1.25` при двух знаках. Промежуточное округление не выполняется.
- Для JSON поле `raw` в аномалиях может содержать компактную JSON-сериализацию исходного объекта fill: все поля и значения сохраняются до нормализации, исходные пробелы и переносы строк сохранять не требуется.
