"""Export public.option_eod_entries (postgres DB) to one Parquet file per year.

Per year: Postgres COPY -> temp CSV (fast, done in C) -> pyarrow typed read -> zstd Parquet.
"""
import json
import os
import pathlib
import sys
import time

import psycopg2
import pyarrow as pa
import pyarrow.csv as pcsv
import pyarrow.parquet as pq

OUT = pathlib.Path.home() / "options_eod_export"
OUT.mkdir(exist_ok=True)

cfg = json.loads((pathlib.Path.home() / ".local/share/local_data_collector/db_config.json").read_text())
conn = psycopg2.connect(host=cfg["host"], port=cfg["port"], user=cfg["username"],
                        password=cfg["password"], dbname="postgres")

TYPES = {
    "date": pa.timestamp("ms"), "last_trade_date": pa.timestamp("ms"), "expiration": pa.timestamp("ms"),
    "underlying_ticker": pa.string(), "right": pa.string(),
    "strike": pa.float64(), "open": pa.float64(), "close": pa.float64(), "high": pa.float64(),
    "low": pa.float64(), "ask": pa.float64(), "ask_exchange": pa.float64(), "bid": pa.float64(),
    "bid_exchange": pa.float64(), "volume": pa.float64(),
    "ask_size": pa.int32(), "ask_condition": pa.int32(), "bid_size": pa.int32(),
    "bid_condition": pa.int32(), "count": pa.int32(),
}
COLS = ["date", "underlying_ticker", "right", "expiration", "strike", "open", "high", "low", "close",
        "volume", "count", "bid", "bid_size", "bid_exchange", "bid_condition",
        "ask", "ask_size", "ask_exchange", "ask_condition", "last_trade_date"]
col_sql = ", ".join(f'"{c}"' for c in COLS)

with conn.cursor() as cur:
    cur.execute("select min(date), max(date) from option_eod_entries")
    lo, hi = cur.fetchone()
print(f"date range {lo} -> {hi}", flush=True)

total = 0
for year in range(lo.year, hi.year + 1):
    t0 = time.time()
    tmp = OUT / f"_tmp_{year}.csv"
    with conn.cursor() as cur, tmp.open("w", encoding="utf-8", newline="") as fh:
        cur.copy_expert(
            f"COPY (SELECT {col_sql} FROM option_eod_entries "
            f"WHERE date >= '{year}-01-01' AND date < '{year + 1}-01-01' "
            f"ORDER BY underlying_ticker, date, expiration, strike, \"right\") "
            f"TO STDOUT WITH (FORMAT csv, HEADER true)", fh)
    table = pcsv.read_csv(tmp, convert_options=pcsv.ConvertOptions(column_types=TYPES))
    tmp.unlink()
    if table.num_rows == 0:
        print(f"{year}: no rows", flush=True)
        continue
    dest = OUT / f"option_eod_{year}.parquet"
    pq.write_table(table, dest, compression="zstd", row_group_size=1_000_000)
    total += table.num_rows
    print(f"{year}: {table.num_rows:,} rows -> {dest.name} "
          f"({dest.stat().st_size / 1e6:.0f} MB, {time.time() - t0:.0f}s)", flush=True)
    del table

print(f"DONE: {total:,} rows total in {OUT}", flush=True)
