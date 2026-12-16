# Delta Local Data Collector

A PyQt5 desktop application for querying financial data APIs and streaming results directly to CSV and/or PostgreSQL - with no in-memory accumulation. Built for datasets that don't fit in RAM.

---

## Features

- **Multi-API support** - Theta Data (via local Java terminal) and Alpha Vantage (HTTP) out of the box, with a registry-based architecture for adding more
- **Streaming pipeline** - data is fetched and written in batches simultaneously; nothing is held in RAM beyond the current batch
- **Dual output** - write to CSV, PostgreSQL, or both in the same run
- **ORM-based inserts** - all database writes go through SQLAlchemy declarative models with proper typing, indexes, and constraints
- **Alembic integration** - generate and run schema migrations directly from the UI

---
## Supported Endpoints

### Theta Data
| Endpoint | ORM Model | Notes |
|---|---|---|
| Options - EOD | `OptionEODORM` | Date-chunked, streams ndjson |
| Stock - EOD | `StockEODORM` | Date-chunked, streams ndjson |
| Expirations | `ExpirationsORM` | Single request per symbol |
| Strikes | `StrikesORM` | Filtered by expiration |

### Alpha Vantage
| Endpoint | ORM Model | Period types |
|---|---|---|
| Income Statement | `IncomeStatementORM` | `annual` / `quarterly` |
| Balance Sheet | `BalanceSheetORM` | `annual` / `quarterly` |
| Cash Flow | `CashFlowORM` | `annual` / `quarterly` |

---

## Requirements

- Python 3.11+
- PostgreSQL (tested with psycopg2)
- Java (for Theta Data terminal)
- Alembic (for migrations)

```bash
pip install -r requirements.txt
```

---

## Setup

### 1. Clone the repo 

```bash
git clone https://github.com/Liam-Hauser/Local_Data_Collector.git
cd local-data-collector
```

### 2. Launch

```bash
python main.py
```

### 3. Configure your database

On first launch, click **⚙ Configure Connection** in the Output panel and enter your PostgreSQL credentials. The config is saved to:

```
~/.local/share/local_data_collector/db_config.json
```
You can download PostgreSQL [here](https://www.postgresql.org/download/)

### 4. Configure APIs

Click **⚙ Configure API** in the header for each API you want to use.

**Theta Data** requires:
- Your Theta Data account email and password
- Connection timeout (seconds)

**Alpha Vantage** requires:
- Your API key

API credentials are stored locally and deleted on app close.

### 5. Migrate

Generate and run migrations to update the database using the **Generate Migration** / **Run Alembic Migration** buttons in the UI.

---

## Usage

1. Select an **API** from the header dropdown
2. Select an **Endpoint** from the endpoint dropdown
3. Fill in the required (and any optional) parameters
4. Check **Export to CSV** and/or **Save to Database**
5. Set **If exists** behaviour (`append`, `replace`, or `fail`)
6. Click **▶ Run**

---

## Architecture

```
gui/
  app.py                  - Main window, StreamWorker, UI layout

endpoints/
  registry.py             - API + endpoint registration
  fetchers.py             - Terminal lifecycle (Theta JAR, Alpha HTTP context)
  params.py               - Pydantic param models for each endpoint
  api_config.py           - Config dataclasses + dialogs per API
  exceptions.py           - Custom exceptions

data_sources/
  theta_data.py           - Theta Data HTTP client (streams ndjson)
  alpha_advantage.py      - Alpha Vantage HTTP client (normalise + key mapping)

db/
  database.py             - DatabaseConfig, engine, stream_to_db, Alembic helpers
  models/
    theta_data/           - ORM models for Theta endpoints
    alpha_advantage/      - ORM models for Alpha Vantage endpoints
```

---

## Streaming Pipeline

The core design principle is that **no row is ever held in memory longer than one batch**. The `StreamWorker` runs in a dedicated `QThread` and owns the entire fetch-to-write lifecycle:

```
fetch() → normalise_result() → Iterator[dict]
                                      │
                       ┌──────────────┴──────────────┐
                       ▼                             ▼
               CSV (DictWriter)         DB (bulk_insert_mappings)
               flushed per batch         committed per batch
                       └──────────────┬──────────────┘
                                      ▼
                              batch.clear()  ← memory released
```

Each batch is written and discarded before the next one is fetched. Batch size is user-configurable - larger batches mean fewer round-trips to Postgres, smaller batches give more responsive progress reporting.

---

## ORM Insert Strategy

All database inserts use `Session.bulk_insert_mappings()` rather than `session.add()` in a loop. This bypasses ORM object instantiation entirely and issues a single parameterised `INSERT` per batch - substantially faster for bulk loads.

```python
session.bulk_insert_mappings(orm_model, batch)  # batch = List[dict]
```

The ORM models have no explicit `__init__` - SQLAlchemy's declarative base generates one automatically. Since `bulk_insert_mappings` accepts plain dicts and never calls `__init__`, an explicit constructor would be dead code.

`if_exists` behaviour maps to:

| Value | Behaviour |
|---|---|
| `append` | `CREATE TABLE IF NOT EXISTS`, then insert |
| `replace` | `CREATE TABLE IF NOT EXISTS`, then `TRUNCATE ... RESTART IDENTITY CASCADE` |
| `fail` | Raise if table exists and already has rows |

---

## Alpha Vantage Normalisation

Alpha Vantage returns all values as JSON strings, uses camelCase keys, and encodes nulls as the literal string `"None"`. None of these are usable by SQLAlchemy without transformation.

Each endpoint has a dedicated `_KEY_MAP` dict that handles both problems in a single pass:

```python
_INCOME_KEY_MAP = {
    "fiscalDateEnding":   "fiscal_date_ending",   # camelCase → snake_case
    "grossProfit":        "gross_profit",
    "ebit":               "ebit",
    ...
}

@staticmethod
def _normalise(record: dict, symbol: str, key_map: dict) -> dict: # type coercion
    out = {"symbol": symbol}
    for api_key, orm_key in key_map.items():
        val = record.get(api_key)
        if orm_key in _STRING_ORM_FIELDS:
            out[orm_key] = val
        else:
            out[orm_key] = float(val) if val not in (None, "None", "", "-") else None
    return out
```

The key map also acts as the authoritative field list for each endpoint - if Alpha Vantage adds a new field, one line in the map and one new column in the ORM is all that needs to change. The `_period_key()` method validates `period_type` at call time and maps `"annual"` → `"annualReports"` / `"quarterly"` → `"quarterlyReports"`, with an explicit `ValueError` for anything else.

---

## Theta Data Date Chunking

Theta Data's HTTP API enforces a maximum date range per request. `ThetaDataSource` splits large ranges into chunks automatically and yields all rows into the same streaming pipeline - from the `StreamWorker`'s perspective, chunking is invisible:

```python
def _split_date_range(start, end, max_days) -> List[Tuple[date, date]]:
    chunks = []
    current = start
    while current <= end:
        chunk_end = min(current + timedelta(days=max_days), end)
        chunks.append((current, chunk_end))
        current = chunk_end + timedelta(days=1)
    return chunks
```

Each chunk is a separate ndjson HTTP request. The base params dict is copied fresh per chunk to prevent mutation bugs across iterations:

```python
for start, end in date_chunks:
    chunk_params = {**base_params, "start_date": start, "end_date": end}
    yield from self._stream_ndjson(endpoint, chunk_params)
```

---

## Process Management (Theta Terminal)

The Theta Data terminal is a Java JAR that must be running before any API requests can be made. The app starts it as a subprocess on first use and force-kills it on exit.

SIGTERM is ignored by the JVM, so platform-specific strategies are used:

```python
if os.name == "nt":
    # Windows: force-kill the entire process tree unconditionally
    subprocess.run(["taskkill", "/F", "/T", "/PID", str(pid)])
else:
    # Linux/Mac: kill the whole process group
    os.killpg(os.getpgid(pid), signal.SIGKILL)
```

On Linux, `start_new_session=True` is passed to `Popen` so the JAR gets its own isolated process group ID, making `killpg` reliable even if the JVM spawns child processes. On Windows, this flag is silently ignored and `taskkill /F /T` handles the tree kill unconditionally.

---

## Registry Pattern

APIs and endpoints are registered declaratively. Adding a new endpoint requires no changes to the core application - only a new decorated function in `fetchers.py`:

```python
@registry.register("My API", "My Endpoint", orm_model=MyORM)
def fetch_my_data(params: MyParams, source, verbose: bool = False) -> Iterator[Dict]:
    return source.fetch_my_data(params)
```

The registry stores the function, its Pydantic params model (introspected via type hints), and its ORM model. The UI builds the fields panel dynamically from the params model at runtime - no UI code changes when endpoints are added or removed.

Pydantic field metadata drives widget selection automatically:

```python
class MyParams(BaseModel):
    symbol: str = Field(title="Symbol", description="e.g. AAPL")
    start:  date = Field(title="Start Date")
    strike: Optional[float] = Field(default=None,title="Strike", description="e.g. 150.0")
```

| Type | Widget |
|---|---|
| `str` | `QLineEdit` |
| `date` | `QDateEdit` with calendar popup |
| `float` / `int` | `QLineEdit` with validator |
| `bool` | `QCheckBox` |
| `Optional[T]` | Same as `T`, placed in Optional group |

Required and optional fields are separated into distinct `QGroupBox` sections automatically, driven entirely by whether `Field` has a default value.

---

## Adding a New API

TODO: Write this section

---

## Adding a New Endpoint

1. Add a Pydantic params model to `endpoints/params.py`
2. Add a fetch method to the relevant data source class in `data_sources/`
3. Create an ORM model under `db/models/`
4. Add import to db/models/__init__.py for automatic migration generation
5. Register in `endpoints/fetchers.py`:
    ```python
    @registry.register("API Name", "Endpoint Name", orm_model=MyORM)
    def fetch_x(params: MyParams, source, verbose=False) -> Iterator[Dict]:
        return source.fetch_x(params)
    ```
6. Generate and apply a migration using the gui or terminal

The UI will pick up the new endpoint automatically on next launch with no further changes.

---

## Configuration Files

| File | Contents | Persists across sessions |
|---|---|---|
| `db_config.json` | PostgreSQL connection parameters | ✅ Yes |
| `theta_config.json` | Theta Data JAR path + credentials | ❌ Deleted on close |
| `alpha_config.json` | Alpha Vantage API key | ❌ Deleted on close |

All files live under `~/.local/share/local_data_collector/`.

---

## Known Limitations & Notes

- **Theta Data first-run latency** - the JAR takes a few seconds to start and authenticate. `wait_for_server()` polls until the local HTTP port is accepting connections before yielding the source object.
- The method used for adding new API's and managing there connections at runtime is a bit clunky. This will be addressed later.

---

## Archived Data

The collected SPY options EOD data (30.2M rows, 2016–2025) was exported to Parquet and dropped from
Postgres on 2026-11-11. See [`docs/archive/README.md`](docs/archive/README.md) for where it lives,
checksums, and how to restore it.

---

## License

MIT