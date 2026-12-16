"""
  DatabaseConfig       — connection parameters dataclass
  load_saved_config()  — load last-used config from disk (JSON)
  save_config()        — persist config to disk
  get_engine()         — create / cache a SQLAlchemy engine
  get_session()        — create a Session factory for the given config
  normalise_result()   — coerce fetch-function output to Iterator[dict]
  generate_alembic_migration(name) — runs 'alembic revision --autogenerate -m "name"'
  run_migration()      — runs `alembic upgrade head`
  DbConfigDialog       — PyQt5 dialog for entering / editing connection params
"""

from __future__ import annotations

import csv
import json
import os
import subprocess
import traceback
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Callable, Dict, Iterator, List, Optional, Tuple, Type

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QGroupBox,
    QLabel,
    QLineEdit,
    QMessageBox,
    QSpinBox,
    QVBoxLayout,
)

_CONFIG_DIR  = Path.home() / ".local" / "share" / "local_data_collector"
_CONFIG_FILE = _CONFIG_DIR / "db_config.json"


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  Connection config + persistence
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

@dataclass
class DatabaseConfig:
    driver:   str = "postgresql+psycopg2"
    host:     str = ""
    port:     int = 5432
    database: str = ""
    username: str = ""
    password: str = ""

    def is_complete(self) -> bool:
        return bool(self.host and self.database and self.username)

    def build_url(self) -> str:
        return (
            f"{self.driver}://{self.username}:{self.password}"
            f"@{self.host}:{self.port}/{self.database}"
        )


def load_saved_config() -> Optional[DatabaseConfig]:
    try:
        if not _CONFIG_FILE.exists():
            return None
        data = json.loads(_CONFIG_FILE.read_text())
        return DatabaseConfig(**data)
    except Exception:
        return None


def save_config(cfg: DatabaseConfig) -> None:
    try:
        _CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        _CONFIG_FILE.write_text(json.dumps(asdict(cfg), indent=2))
    except Exception as exc:
        print(f"[db] Warning: could not save config: {exc}")


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  Engine / session helpers
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

def get_engine(config: DatabaseConfig):
    from sqlalchemy import create_engine
    return create_engine(config.build_url())


def get_session_factory(config: DatabaseConfig):
    from sqlalchemy.orm import sessionmaker
    return sessionmaker(bind=get_engine(config))


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  normalise_result
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

def normalise_result(result) -> Iterator[Dict]:
    """
    Accept whatever a fetch function returns and yield individual dicts.

      dict with a single list value  → iterate that list
      dict (any other shape)         → yield as a single row
      Iterator[dict] / generator     → pass through
    """
    if isinstance(result, dict):
        list_values = [v for v in result.values() if isinstance(v, list)]
        if list_values:
            yield from list_values[0]
        else:
            yield result
    else:
        yield from result


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  Streaming CSV write
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

def stream_to_csv(
    rows:       Iterator[Dict],
    path:       "str | Path",
    batch_size: int = 500,
    on_batch:   Optional[Callable[[int, int], None]] = None,
) -> int:
    """
    Write an Iterator[dict] to a CSV file in batches.
    Header is written once from the first row. Existing file is overwritten.
    Returns total rows written.
    """
    path       = Path(path)
    total_rows = 0
    batch_num  = 0
    batch: List[Dict] = []
    writer     = None
    fh         = None

    try:
        fh = path.open("w", newline="", encoding="utf-8")

        def _flush():
            nonlocal writer, batch_num, total_rows
            if not batch:
                return
            if writer is None:
                writer = csv.DictWriter(
                    fh, fieldnames=list(batch[0].keys()), extrasaction="ignore"
                )
                writer.writeheader()
            writer.writerows(batch)
            fh.flush()
            total_rows += len(batch)
            if on_batch:
                on_batch(batch_num, total_rows)
            batch_num += 1
            batch.clear()

        for row in rows:
            batch.append(row)
            if len(batch) >= batch_size:
                _flush()
        _flush()

    finally:
        if fh:
            fh.close()

    return total_rows


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  Streaming ORM DB insert
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

def stream_to_db(
    rows:       Iterator[Dict],
    config:     DatabaseConfig,
    orm_model:  Type,
    if_exists:  str = "append",
    batch_size: int = 500,
    on_batch:   Optional[Callable[[int, int], None]] = None,
) -> int:
    """
    Batch-insert an Iterator[dict] into the database via ORM.

    Parameters
    ----------
    rows       : Iterator[dict] — one dict per row, keys must match ORM columns
    config     : DatabaseConfig
    orm_model  : SQLAlchemy declarative ORM class (required)
    if_exists  : 'append' | 'replace' | 'fail'
    batch_size : rows per INSERT
    on_batch   : callback(batch_index, cumulative_rows)

    Returns total rows inserted.
    """
    from sqlalchemy.orm import sessionmaker
    from sqlalchemy import inspect as sa_inspect, text

    engine  = get_engine(config)
    Session = sessionmaker(bind=engine)

    if if_exists == "replace":
        orm_model.__table__.create(engine, checkfirst=True)
        with engine.connect() as conn:
            conn.execute(text(
                f'TRUNCATE TABLE "{orm_model.__tablename__}" RESTART IDENTITY CASCADE'
            ))
            conn.commit()
    elif if_exists == "fail":
        inspector = sa_inspect(engine)
        if orm_model.__tablename__ in inspector.get_table_names():
            with engine.connect() as conn:
                n = conn.execute(
                    text(f'SELECT COUNT(*) FROM "{orm_model.__tablename__}"')
                ).scalar()
            if n and n > 0:
                raise RuntimeError(
                    f"Table '{orm_model.__tablename__}' already has rows "
                    "and if_exists='fail'."
                )
    else:
        orm_model.__table__.create(engine, checkfirst=True)

    total_rows = 0
    batch_num  = 0
    batch: List[Dict] = []

    def _flush():
        nonlocal batch_num, total_rows
        if not batch:
            return
        session = Session()
        try:
            session.bulk_insert_mappings(orm_model, batch)
            session.commit()
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()
        total_rows += len(batch)
        if on_batch:
            on_batch(batch_num, total_rows)
        batch_num += 1
        batch.clear()

    for row in rows:
        batch.append(row)
        if len(batch) >= batch_size:
            _flush()
    _flush()
    return total_rows


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  Alembic migration
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

def generate_alembic_migration(name: str, config: DatabaseConfig) -> Tuple[bool, str]:
    env = os.environ.copy()
    env["DATABASE_URL"] = config.build_url()
    try:
        result = subprocess.run(
            ["alembic", "revision", "--autogenerate", "-m", name],
            capture_output=True, text=True, env=env,
        )
        if result.returncode == 0:
            return True, result.stdout or "Migration generated."
        return False, result.stderr or "Unknown error."
    except FileNotFoundError:
        return False, "alembic not found on PATH.  Run:  pip install alembic"
    except Exception:
        return False, traceback.format_exc()


def run_migration(config: DatabaseConfig) -> Tuple[bool, str]:
    env = os.environ.copy()
    env["DATABASE_URL"] = config.build_url()
    try:
        result = subprocess.run(
            ["alembic", "upgrade", "head"],
            capture_output=True, text=True, env=env,
        )
        if result.returncode == 0:
            return True, result.stdout or "Migration completed."
        return False, result.stderr or "Unknown error."
    except FileNotFoundError:
        return False, "alembic not found on PATH.  Run:  pip install alembic"
    except Exception:
        return False, traceback.format_exc()


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  Connection-parameters dialog
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

class DbConfigDialog(QDialog):
    def __init__(self, current: Optional[DatabaseConfig] = None, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Database Connection")
        self.setMinimumWidth(460)
        self.setWindowFlags(self.windowFlags() & ~Qt.WindowContextHelpButtonHint)
        self._build(current or DatabaseConfig())

    def _build(self, cfg: DatabaseConfig) -> None:
        layout = QVBoxLayout(self)
        layout.setSpacing(12)

        form_box = QGroupBox("Connection Parameters")
        form     = QFormLayout(form_box)
        form.setSpacing(8)
        form.setLabelAlignment(Qt.AlignRight)

        self.driver = QComboBox()
        self.driver.addItems([
            "postgresql+psycopg2",
            "postgresql+asyncpg",
            "sqlite",
        ])
        idx = self.driver.findText(cfg.driver)
        if idx >= 0:
            self.driver.setCurrentIndex(idx)
        form.addRow("Driver:", self.driver)

        self.host = QLineEdit(cfg.host)
        self.host.setPlaceholderText("localhost")
        form.addRow("Host:", self.host)

        self.port = QSpinBox()
        self.port.setRange(1, 65535)
        self.port.setValue(cfg.port)
        form.addRow("Port:", self.port)

        self.database = QLineEdit(cfg.database)
        self.database.setPlaceholderText("database name")
        form.addRow("Database:", self.database)

        self.username = QLineEdit(cfg.username)
        self.username.setPlaceholderText("db user")
        form.addRow("Username:", self.username)

        self.password = QLineEdit(cfg.password)
        self.password.setEchoMode(QLineEdit.Password)
        self.password.setPlaceholderText("••••••••")
        form.addRow("Password:", self.password)

        layout.addWidget(form_box)

        self._preview = QLabel()
        self._preview.setStyleSheet(
            "color: #888; font-size: 10px; font-family: monospace;"
        )
        self._preview.setWordWrap(True)
        layout.addWidget(self._preview)

        btns = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        btns.accepted.connect(self._on_accept)
        btns.rejected.connect(self.reject)
        layout.addWidget(btns)

        for w in (self.host, self.database, self.username, self.password):
            w.textChanged.connect(self._refresh_preview)
        self.driver.currentTextChanged.connect(self._refresh_preview)
        self.port.valueChanged.connect(self._refresh_preview)
        self._refresh_preview()

    def _refresh_preview(self) -> None:
        cfg  = self._read()
        user = cfg.username or "<user>"
        pw   = "••••" if cfg.password else "<password>"
        host = cfg.host     or "<host>"
        db   = cfg.database or "<database>"
        self._preview.setText(
            f"{cfg.driver}://{user}:{pw}@{host}:{cfg.port}/{db}"
        )

    def _on_accept(self) -> None:
        cfg = self._read()
        if not cfg.is_complete():
            QMessageBox.warning(self, "Incomplete",
                                "Host, database and username are required.")
            return
        save_config(cfg)
        self.accept()

    def _read(self) -> DatabaseConfig:
        return DatabaseConfig(
            driver   = self.driver.currentText(),
            host     = self.host.text().strip(),
            port     = self.port.value(),
            database = self.database.text().strip(),
            username = self.username.text().strip(),
            password = self.password.text(),
        )

    def get_config(self) -> DatabaseConfig:
        return self._read()