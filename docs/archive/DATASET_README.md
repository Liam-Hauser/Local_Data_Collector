# SPY Options — End-of-Day Data (2016–2025)

Full daily SPY option chains (every strike × expiration, calls and puts) from Theta Data,
one Parquet file per year, ~30M rows total.

## Columns

| Column | Meaning |
|---|---|
| `date` | Timestamp of the EOD snapshot (trading day + time it was taken) |
| `underlying_ticker` | Always `SPY` |
| `right` | `CALL` or `PUT` |
| `expiration` | Option expiry date |
| `strike` | Strike price (USD) |
| `open`, `high`, `low`, `close` | Traded prices that day — **0.0 if the contract didn't trade** |
| `volume`, `count` | Contracts traded / number of trades |
| `bid`, `ask` | Closing quote — use the mid `(bid+ask)/2` for illiquid contracts |
| `bid_size`, `ask_size` | Quote sizes |
| `bid_exchange`, `ask_exchange`, `*_condition` | Theta Data exchange / condition codes |
| `last_trade_date` | Date of the contract's most recent trade |

**Gotcha:** OHLC = 0 means "no trades", not a price of zero. Filter `volume > 0`
or use the bid/ask mid instead of `close`.

## Loading

```python
# pandas (pip install pandas pyarrow) — one year
import pandas as pd
df = pd.read_parquet("option_eod_2024.parquet")

# polars (pip install polars) — all years, lazily, only what you need
import polars as pl
df = (pl.scan_parquet("option_eod_*.parquet")
        .filter((pl.col("right") == "PUT") & (pl.col("volume") > 0))
        .select("date", "expiration", "strike", "bid", "ask", "close", "volume")
        .collect())
```

```sql
-- DuckDB (pip install duckdb, or the duckdb CLI): SQL straight on the files
SELECT date::DATE AS day, expiration, strike, right, (bid + ask) / 2 AS mid
FROM 'option_eod_*.parquet'
WHERE expiration = '2024-12-20' AND strike BETWEEN 550 AND 600
ORDER BY day, strike;
```

Loading everything at once into pandas needs several GB of RAM — prefer polars/DuckDB
with filters, which only read the columns and row groups you ask for.
