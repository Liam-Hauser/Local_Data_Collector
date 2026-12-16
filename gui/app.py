"""
Main application window.

Layout (all panes resizable via QSplitter):
  ┌─ Header: title + API dropdown ─────────────────────────────────────┐
  ├─ Splitter (vertical) ──────────────────────────────────────────────┤
  │  ├─ Endpoint pane                                                  │
  │  │    Endpoint dropdown  (popup always opens downward)             │
  │  │    ├─ Splitter (vertical)                                       │
  │  │    │  ├─ Fields scroll area  (Required / Optional groups)       │
  │  │    │  └─ Verbose output pane  [shown only when Verbose ✓]       │
  │  │    Verbose checkbox  +  progress label                          │
  │  └─ Output pane                                                    │
  │       Batch size spinner                                           │
  │       ☐ CSV   → path + Browse                                      │
  │       ☐ Database → Configure + table + if-exists                   │
  │       Alembic migration row                                        │
  │       Progress bar + Run button                                    │
  └─ Log strip ────────────────────────────────────────────────────────┘

Data flow  (no in-memory accumulation)
──────────────────────────────────────
StreamWorker calls the fetch function, normalises the result into an
Iterator[dict], and for each batch writes directly to whichever outputs
are selected (CSV and/or DB).  Nothing is kept in RAM beyond the current
batch.
"""

from __future__ import annotations

from pathlib import Path
_CONFIG_DIR = Path.home() / ".local" / "share" / "local_data_collector"

import csv
import inspect
import io
import os
import traceback
from contextlib import redirect_stdout
from datetime import date
from typing import Any, Dict, Iterator, List, Optional, Tuple, Type, get_type_hints
import typing

from endpoints.exceptions import ConfigIncompleteError
from pydantic import BaseModel, ValidationError
from PyQt5.QtCore import QDate, QObject, QPoint, QRect, QThread, Qt, pyqtSignal
from PyQt5.QtGui import QColor, QFont, QPalette, QIntValidator, QDoubleValidator, QIcon
from PyQt5.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QDateEdit,
    QDialog,
    QDoubleSpinBox,
    QFileDialog,
    QFrame,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListView,
    QMainWindow,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSpinBox,
    QSplitter,
    QStatusBar,
    QTextEdit,
    QVBoxLayout,
    QWidget,
    QInputDialog,
)

from db.database import (
    DatabaseConfig,
    DbConfigDialog,
    load_saved_config,
    normalise_result,
    generate_alembic_migration,
    run_migration,
    get_engine,
)
from endpoints.registry import EndpointEntry, registry


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  Dropdown that always opens below its own widget
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

class DownwardComboBox(QComboBox):
    MAX_VISIBLE_ITEMS = 12

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMaxVisibleItems(self.MAX_VISIBLE_ITEMS)
        self.setView(QListView(self))

    def showPopup(self):
        pos   = self.mapToGlobal(QPoint(0, self.height()))
        super().showPopup()
        popup = self.findChild(QFrame)
        if popup is None:
            for w in QApplication.topLevelWidgets():
                if w.isVisible() and w is not self and isinstance(w, QFrame):
                    popup = w
                    break
        if popup is not None:
            popup.move(pos.x(), pos.y())


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  Theme
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

def apply_theme(app: QApplication) -> None:
    app.setStyle("Fusion")
    pal = QPalette()
    bg   = QColor(24, 24, 30)
    mid  = QColor(36, 36, 44)
    surf = QColor(48, 48, 58)
    txt  = QColor(210, 212, 220)
    dim  = QColor(120, 122, 135)
    acc  = QColor(99, 149, 255)
    pal.setColor(QPalette.Window,          bg)
    pal.setColor(QPalette.WindowText,      txt)
    pal.setColor(QPalette.Base,            mid)
    pal.setColor(QPalette.AlternateBase,   bg)
    pal.setColor(QPalette.Text,            txt)
    pal.setColor(QPalette.Button,          surf)
    pal.setColor(QPalette.ButtonText,      txt)
    pal.setColor(QPalette.BrightText,      Qt.white)
    pal.setColor(QPalette.Link,            acc)
    pal.setColor(QPalette.Highlight,       acc)
    pal.setColor(QPalette.HighlightedText, Qt.white)
    pal.setColor(QPalette.Disabled, QPalette.Text,       dim)
    pal.setColor(QPalette.Disabled, QPalette.ButtonText, dim)
    app.setPalette(pal)
    app.setStyleSheet("""
        QGroupBox {
            border: 1px solid #38384a;
            border-radius: 6px;
            margin-top: 10px;
            padding-top: 6px;
            font-size: 11px;
            font-weight: 600;
            color: #7a9aee;
            letter-spacing: 0.5px;
        }
        QGroupBox::title {
            subcontrol-origin: margin;
            left: 10px;
            padding: 0 5px;
        }
        QLineEdit, QSpinBox, QDoubleSpinBox, QDateEdit, QComboBox {
            background: #1c1c26;
            border: 1px solid #3a3a50;
            border-radius: 4px;
            padding: 5px 8px;
            color: #d2d4dc;
            min-height: 22px;
        }
        QLineEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus,
        QDateEdit:focus, QComboBox:focus { border-color: #6395ff; }
        QLineEdit:disabled, QSpinBox:disabled, QDoubleSpinBox:disabled,
        QDateEdit:disabled, QComboBox:disabled {
            background: #16161e;
            color: #44445a;
            border-color: #28283a;
        }
        QComboBox::drop-down { border: none; padding-right: 6px; }
        QComboBox QAbstractItemView {
            background: #1c1c26;
            border: 1px solid #4a4a65;
            selection-background-color: #3d6de0;
            color: #d2d4dc;
            outline: none;
        }
        QPushButton {
            border-radius: 5px;
            padding: 7px 18px;
            font-weight: 600;
            font-size: 12px;
        }
        QPushButton#apiCfgBtn {
            background: #1c1c26;
            color: #7a9aee;
            border: 1px solid #3a3a50;
            border-radius: 4px;
            padding: 5px 10px;
            font-size: 11px;
        }
        QPushButton#apiCfgBtn:hover {
            border-color: #6395ff;
            color: #aac0ff;
        }
        QPushButton#runBtn   { background: #3d6de0; color: #fff; min-width: 90px; }
        QPushButton#runBtn:hover    { background: #5585f5; }
        QPushButton#runBtn:disabled { background: #253050; color: #445; }
        QPushButton#generateBtn { background: #1c1c26; color: #5a9e6e; border: 1px solid #3a3a50; }
        QPushButton#generateBtn:hover { border-color: #5a9e6e; }
        QPushButton#generateBtn:disabled {background: #2a3a2a; color: #6a7a6a; border: 1px solid #3a4a3a; }
        QPushButton#dbCfgBtn { background: #1c1c26; color: #7a9aee;
                                border: 1px solid #3a3a50; }
        QPushButton#dbCfgBtn:hover  { border-color: #6395ff; color: #aac0ff; }
        QPushButton#migrateBtn { background: #1c1c26; color: #c09050;
                                  border: 1px solid #3a3a50; }
        QPushButton#migrateBtn:hover { border-color: #c09050; }
        QPushButton#clearVerboseBtn { background: #1c1c26; color: #888;
                                       border: 1px solid #2e2e3e;
                                       padding: 3px 10px; font-size: 11px; }
        QPushButton#clearVerboseBtn:hover { color: #bbb; }
        QPushButton#browseBtn { background: #1c1c26; color: #7a9aee;
                                 border: 1px solid #3a3a50; }
        QPushButton#browseBtn:hover { border-color: #6395ff; }
        QPushButton#browseBtn:disabled { color: #44445a; border-color: #28283a; }
        QTextEdit {
            background: #13131b;
            color: #7ec87e;
            font-family: Consolas, "Courier New", monospace;
            font-size: 11px;
            border: 1px solid #2a2a3a;
            border-radius: 4px;
        }
        QTextEdit#verboseBox { color: #d4b870; }
        QScrollBar:vertical {
            background: #18181f; width: 7px; border-radius: 3px;
        }
        QScrollBar::handle:vertical {
            background: #44445a; border-radius: 3px; min-height: 20px;
        }
        QProgressBar {
            background: #1c1c26; border: 1px solid #3a3a50;
            border-radius: 4px; text-align: center; color: #888;
        }
        QProgressBar::chunk { background: #3d6de0; border-radius: 3px; }
        QSplitter::handle:vertical   { background: #2a2a38; height: 5px;
                                        margin: 1px 0; }
        QSplitter::handle:horizontal { background: #2a2a38; width: 5px;
                                        margin: 0 1px; }
        QLabel   { color: #c0c2cc; }
        QCheckBox { color: #c0c2cc; spacing: 6px; }
        QCheckBox::indicator { width: 14px; height: 14px; border: 1px solid #555;
                               border-radius: 3px; background: #1c1c26; }
        QCheckBox::indicator:checked { background: #3d6de0; border-color: #3d6de0; }
        QCheckBox::indicator:disabled { background: #16161e; border-color: #333; }
        QFrame#outputSection {
            border: 1px solid #2a2a3a;
            border-radius: 5px;
            background: #1a1a24;
        }
    """)


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  Pydantic → widget helpers
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

def _unwrap_optional(annotation) -> Tuple[Any, bool]:
    origin = getattr(annotation, "__origin__", None)
    if origin is typing.Union:
        args = [a for a in annotation.__args__ if a is not type(None)]
        if len(args) == 1:
            return args[0], True
    return annotation, False


def _make_widget(field_info, annotation: Any) -> QWidget:
    inner, _ = _unwrap_optional(annotation)
    tooltip  = field_info.description or ""

    if inner is bool:
        w = QCheckBox()
        if tooltip:
            w.setToolTip(tooltip)
        return w

    if inner is int:
        w = QLineEdit()
        w.setValidator(QIntValidator())
        if tooltip:
            w.setPlaceholderText(tooltip)
            w.setToolTip(tooltip)
        return w

    if inner is float:
        w = QLineEdit()
        w.setValidator(QDoubleValidator())
        if tooltip:
            w.setPlaceholderText(tooltip)
            w.setToolTip(tooltip)
        return w

    if inner is date:
        w = QDateEdit()
        w.setCalendarPopup(True)
        w.setDisplayFormat("yyyy-MM-dd")
        if tooltip:
            w.setToolTip(tooltip)
        return w

    w = QLineEdit()
    if tooltip:
        w.setPlaceholderText(tooltip)
        w.setToolTip(tooltip)
    return w


def _read_widget(widget: QWidget) -> Any:
    if isinstance(widget, QCheckBox):
        return widget.isChecked()
    if isinstance(widget, QSpinBox):
        return widget.value()
    if isinstance(widget, QDoubleSpinBox):
        return widget.value()
    if isinstance(widget, QDateEdit):
        qd = widget.date()
        return date(qd.year(), qd.month(), qd.day())
    if isinstance(widget, QLineEdit):
        v = widget.text().strip()
        return v if v else None
    return None


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  Dynamic fields panel
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

class FieldsPanel(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._layout = QVBoxLayout(self)
        self._layout.setContentsMargins(0, 0, 0, 0)
        self._layout.setSpacing(6)
        self._widgets: Dict[str, QWidget] = {}

    def load(self, model: Type[BaseModel]) -> None:
        while self._layout.count():
            item = self._layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        self._widgets = {}

        hints    = get_type_hints(model)
        required = []
        optional = []

        for name, fi in model.model_fields.items():
            ann = hints[name]
            if fi.is_required():
                required.append((name, fi, ann))
            else:
                optional.append((name, fi, ann))

        if required:
            self._layout.addWidget(self._make_group("Required", required))
        if optional:
            self._layout.addWidget(self._make_group("Optional", optional))
        self._layout.addStretch(1)

    def _make_group(self, title: str, fields) -> QGroupBox:
        box    = QGroupBox(title)
        layout = QVBoxLayout(box)
        layout.setSpacing(6)
        layout.setContentsMargins(10, 12, 10, 10)
        for name, fi, ann in fields:
            label_text = fi.title or name.replace("_", " ").title()
            row = QHBoxLayout()
            lbl = QLabel(label_text + ":")
            lbl.setFixedWidth(155)
            lbl.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            w = _make_widget(fi, ann)
            w.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
            row.addWidget(lbl)
            row.addWidget(w)
            layout.addLayout(row)
            self._widgets[name] = w
        return box

    def get_raw_values(self) -> Dict[str, Any]:
        return {n: _read_widget(w) for n, w in self._widgets.items()}


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  Stream worker  (fetch + write in a single pass, no RAM accumulation)
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

class StreamWorker(QObject):
    """
    Fetches data and streams it directly to selected outputs.

    One streaming pass: each batch is written to CSV and/or DB as it
    arrives — nothing is accumulated in RAM.

    Signals
    -------
    progress(rows, batches)  — emitted after every batch is written
    finished(total_rows)     — all data written successfully
    errored(str)             — traceback string
    verbose_line(str)        — one line of print() output (verbose mode)
    """
    progress     = pyqtSignal(int, int)   # (total_rows, batches_done)
    finished     = pyqtSignal(int)        # total_rows
    errored      = pyqtSignal(str)
    verbose_line = pyqtSignal(str)

    def __init__(
        self,
        entry:      EndpointEntry,
        raw:        Dict[str, Any],
        verbose:    bool,
        batch_size: int,
        source:     Any = None,
        # CSV output
        csv_enabled: bool = False,
        csv_path:    str  = "",
        # DB output
        db_enabled:  bool = False,
        db_config:   Optional[DatabaseConfig] = None,
        if_exists:   str  = "append",
    ):
        super().__init__()
        self._entry      = entry
        self._raw        = raw
        self._verbose    = verbose
        self._batch_size = batch_size
        self._source     = source

        self._csv_enabled = csv_enabled
        self._csv_path    = csv_path

        self._db_enabled  = db_enabled
        self._db_config   = db_config
        self._if_exists   = if_exists

    # ── helpers ───────────────────────────────────────────────────────

    def _open_csv(self):
        """Return (file_handle, csv_writer) or raise."""
        path = Path(self._csv_path)
        fh   = path.open("w", newline="", encoding="utf-8")
        return fh, None   # writer created lazily on first batch

    def _init_db(self):
        """
        Prepare the DB table (create / truncate / fail-check) and return
        a flush callable that accepts List[dict].
        """
        orm = self._entry.orm_model
        engine = get_engine(self._db_config)

        if orm is not None:
            from sqlalchemy.orm import sessionmaker
            from sqlalchemy import inspect as sa_inspect, text

            if self._if_exists == "replace":
                orm.__table__.create(engine, checkfirst=True)
                with engine.connect() as conn:
                    conn.execute(text(
                        f'TRUNCATE TABLE "{orm.__tablename__}" RESTART IDENTITY CASCADE'
                    ))
                    conn.commit()
            elif self._if_exists == "fail":
                inspector = sa_inspect(engine)
                if orm.__tablename__ in inspector.get_table_names():
                    with engine.connect() as conn:
                        n = conn.execute(
                            text(f'SELECT COUNT(*) FROM "{orm.__tablename__}"')
                        ).scalar()
                    if n and n > 0:
                        raise RuntimeError(
                            f"Table '{orm.__tablename__}' already has rows "
                            "and if_exists='fail'."
                        )
            else:
                orm.__table__.create(engine, checkfirst=True)

            Session = sessionmaker(bind=engine)

            def flush_orm(batch: List[Dict]) -> None:
                session = Session()
                try:
                    session.bulk_insert_mappings(orm, batch)
                    session.commit()
                except Exception:
                    session.rollback()
                    raise
                finally:
                    session.close()

            return flush_orm

        else:
            # Generic Core path
            from sqlalchemy import (
                Column, MetaData, Table, Text,
                inspect as sa_inspect, text,
            )
            metadata = MetaData()
            tbl_ref  = [None]

            def _ensure(sample: Dict):
                if tbl_ref[0] is not None:
                    return
                inspector = sa_inspect(engine)
                exists    = self._table in inspector.get_table_names()
                if exists and self._if_exists == "fail":
                    raise RuntimeError(
                        f"Table '{self._table}' exists and if_exists='fail'."
                    )
                if exists and self._if_exists == "replace":
                    with engine.connect() as conn:
                        conn.execute(text(f'DROP TABLE IF EXISTS "{self._table}"'))
                        conn.commit()
                    exists = False
                if not exists:
                    tbl_ref[0] = Table(
                        self._table, metadata,
                        *[Column(k, Text) for k in sample.keys()]
                    )
                    metadata.create_all(engine)
                else:
                    tbl_ref[0] = Table(self._table, metadata, autoload_with=engine)

            def flush_core(batch: List[Dict]) -> None:
                _ensure(batch[0])
                with engine.connect() as conn:
                    conn.execute(
                        tbl_ref[0].insert(),
                        [{k: str(v) if v is not None else None for k, v in r.items()}
                         for r in batch],
                    )
                    conn.commit()

            return flush_core

    # ── main run ──────────────────────────────────────────────────────

    def run(self) -> None:
        buf = _SignalBuffer(self.verbose_line)

        # --- validate params -----------------------------------------
        try:
            params = self._entry.model(
                **{k: v for k, v in self._raw.items() if v is not None}
            )
        except ValidationError as e:
            errors = []
            for error in e.errors():
                loc = " → ".join(str(x) for x in error["loc"])
                errors.append(f"{loc}: {error['msg']}")
            self.errored.emit("Input validation failed:\n\n" + "\n".join(errors))
            return
        except Exception:
            self.errored.emit(traceback.format_exc())
            return

        # --- open outputs --------------------------------------------
        csv_fh     = None
        csv_writer = None
        db_flush   = None

        try:
            if self._csv_enabled:
                csv_fh = Path(self._csv_path).open("w", newline="", encoding="utf-8")

            if self._db_enabled:
                db_flush = self._init_db()

        except Exception:
            if csv_fh:
                csv_fh.close()
            self.errored.emit(traceback.format_exc())
            return

        # --- stream --------------------------------------------------
        total_rows = 0
        batches    = 0
        batch: List[Dict] = []

        def _flush_batch():
            nonlocal csv_writer, total_rows, batches
            if not batch:
                return

            # CSV
            if self._csv_enabled and csv_fh:
                if csv_writer is None:
                    csv_writer = csv.DictWriter(
                        csv_fh,
                        fieldnames=list(batch[0].keys()),
                        extrasaction="ignore",
                    )
                    csv_writer.writeheader()
                csv_writer.writerows(batch)
                csv_fh.flush()

            # DB
            if self._db_enabled and db_flush:
                db_flush(list(batch))

            total_rows += len(batch)
            batches    += 1
            self.progress.emit(total_rows, batches)
            batch.clear()

        try:
            with redirect_stdout(buf):
                sig = inspect.signature(self._entry.fn)
                if "source" in sig.parameters:
                    raw_result = self._entry.fn(
                        params, source=self._source, verbose=self._verbose
                    )
                else:
                    raw_result = self._entry.fn(params, verbose=self._verbose)

            for row in normalise_result(raw_result):
                batch.append(row)
                if len(batch) >= self._batch_size:
                    _flush_batch()

            _flush_batch()   # final partial batch
            self.finished.emit(total_rows)

        except Exception:
            self.errored.emit(traceback.format_exc())

        finally:
            if csv_fh:
                csv_fh.close()


class _SignalBuffer(io.TextIOBase):
    """Captures print() and re-emits each line as a Qt signal."""
    def __init__(self, signal):
        super().__init__()
        self._signal = signal
        self._buf    = ""

    def write(self, s: str) -> int:
        self._buf += s
        while "\n" in self._buf:
            line, self._buf = self._buf.split("\n", 1)
            self._signal.emit(line)
        return len(s)

    def flush(self):
        if self._buf:
            self._signal.emit(self._buf)
            self._buf = ""


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  Main window
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Delta Local Data Collector")
        self.setMinimumSize(900, 820)
        self.setWindowIcon(QIcon("gui/icon.png"))

        self._stream_thread:  Optional[QThread]        = None
        self._db_cfg:         Optional[DatabaseConfig] = load_saved_config()
        self._current_source     = None
        self._current_source_ctx = None
        self._current_api        = None

        self._build()
        if self._db_cfg:
            self._refresh_db_status()

    # ── Build ─────────────────────────────────────────────────────────

    def _build(self) -> None:
        root  = QWidget()
        self.setCentralWidget(root)
        outer = QVBoxLayout(root)
        outer.setContentsMargins(14, 12, 14, 8)
        outer.setSpacing(8)

        # ── Header ────────────────────────────────────────────────────
        hdr = QHBoxLayout()
        ttl = QLabel("Delta Local Data Collector")
        ttl.setFont(QFont("Segoe UI", 16, QFont.Bold))
        ttl.setStyleSheet("color: #8ab0ff;")
        hdr.addWidget(ttl)
        hdr.addStretch()
        api_lbl = QLabel("API:")
        api_lbl.setStyleSheet("color: #888; font-size: 12px;")
        self.api_combo = DownwardComboBox()
        self.api_combo.setMinimumWidth(190)
        self.api_combo.addItems(registry.apis())
        self.api_combo.currentTextChanged.connect(self._on_api_changed)
        self.api_cfg_btn = QPushButton("⚙ Configure API")
        self.api_cfg_btn.setObjectName("apiCfgBtn")
        self.api_cfg_btn.setFixedWidth(120)
        self.api_cfg_btn.clicked.connect(self._configure_api)
        hdr.addWidget(api_lbl)
        hdr.addWidget(self.api_combo)
        hdr.addWidget(self.api_cfg_btn)
        outer.addLayout(hdr)

        sep = QFrame()
        sep.setFrameShape(QFrame.HLine)
        sep.setStyleSheet("border:none; background:#2e2e3e; max-height:1px;")
        outer.addWidget(sep)

        # ── Main vertical splitter ────────────────────────────────────
        main_split = QSplitter(Qt.Vertical)
        main_split.setChildrenCollapsible(False)
        outer.addWidget(main_split, stretch=1)

        # ── Endpoint pane ─────────────────────────────────────────────
        ep_pane = QGroupBox("Endpoint")
        ep_vbox = QVBoxLayout(ep_pane)
        ep_vbox.setSpacing(8)
        ep_vbox.setContentsMargins(10, 14, 10, 10)

        self.ep_combo = DownwardComboBox()
        self.ep_combo.currentTextChanged.connect(self._on_endpoint_changed)
        ep_vbox.addWidget(self.ep_combo)

        # Inner splitter: fields ║ verbose output
        self._inner_split = QSplitter(Qt.Vertical)
        self._inner_split.setChildrenCollapsible(False)

        fields_scroll = QScrollArea()
        fields_scroll.setWidgetResizable(True)
        fields_scroll.setFrameShape(QFrame.NoFrame)
        fields_scroll.setMinimumHeight(120)
        self.fields = FieldsPanel()
        fields_scroll.setWidget(self.fields)
        self._inner_split.addWidget(fields_scroll)

        # Verbose pane
        self._verbose_pane = QWidget()
        v_layout = QVBoxLayout(self._verbose_pane)
        v_layout.setContentsMargins(0, 4, 0, 0)
        v_layout.setSpacing(4)
        v_hdr = QHBoxLayout()
        v_lbl = QLabel("Verbose Output")
        v_lbl.setStyleSheet("color:#c09050; font-size:11px; font-weight:600;")
        v_hdr.addWidget(v_lbl)
        v_hdr.addStretch()
        clear_btn = QPushButton("Clear")
        clear_btn.setObjectName("clearVerboseBtn")
        clear_btn.clicked.connect(lambda: self.verbose_box.clear())
        v_hdr.addWidget(clear_btn)
        v_layout.addLayout(v_hdr)
        self.verbose_box = QTextEdit()
        self.verbose_box.setObjectName("verboseBox")
        self.verbose_box.setReadOnly(True)
        self.verbose_box.setMinimumHeight(80)
        v_layout.addWidget(self.verbose_box)
        self._verbose_pane.setVisible(False)
        self._inner_split.addWidget(self._verbose_pane)
        self._inner_split.setSizes([320, 0])

        ep_vbox.addWidget(self._inner_split, stretch=1)

        # Verbose checkbox row (no Run button here anymore)
        verbose_row = QHBoxLayout()
        self.verbose_chk = QCheckBox("Verbose")
        self.verbose_chk.setToolTip(
            "Show print() output from fetch functions in real time"
        )
        self.verbose_chk.toggled.connect(self._on_verbose_toggled)
        verbose_row.addWidget(self.verbose_chk)
        verbose_row.addStretch()
        ep_vbox.addLayout(verbose_row)

        main_split.addWidget(ep_pane)

        # ── Output pane ───────────────────────────────────────────────
        out_pane = QGroupBox("Output")
        out_vbox = QVBoxLayout(out_pane)
        out_vbox.setSpacing(10)
        out_vbox.setContentsMargins(10, 14, 10, 10)

        # Batch size row
        batch_row = QHBoxLayout()
        batch_lbl = QLabel("Batch size:")
        batch_lbl.setStyleSheet("color:#888; font-size:11px;")
        self.batch_size = QSpinBox()
        self.batch_size.setRange(1, 100_000)
        self.batch_size.setValue(500)
        self.batch_size.setToolTip(
            "Rows per write batch.  Larger = fewer round-trips; "
            "smaller = more responsive progress."
        )
        self.batch_size.setMaximumWidth(110)
        batch_row.addWidget(batch_lbl)
        batch_row.addWidget(self.batch_size)
        batch_row.addStretch()
        out_vbox.addLayout(batch_row)

        div0 = self._divider()
        out_vbox.addWidget(div0)

        # ── CSV section ───────────────────────────────────────────────
        csv_section = QVBoxLayout()
        csv_section.setSpacing(6)

        csv_hdr = QHBoxLayout()
        self.csv_chk = QCheckBox("Export to CSV")
        self.csv_chk.setStyleSheet("font-weight: 600; color: #7ec8a0;")
        self.csv_chk.toggled.connect(self._on_csv_toggled)
        csv_hdr.addWidget(self.csv_chk)
        csv_hdr.addStretch()
        csv_section.addLayout(csv_hdr)

        csv_path_row = QHBoxLayout()
        csv_path_row.setContentsMargins(20, 0, 0, 0)
        self.csv_path = QLineEdit()
        self.csv_path.setPlaceholderText("Output path  (leave blank to prompt on run)")
        self.csv_path.setEnabled(False)
        self.csv_browse_btn = QPushButton("Browse")
        self.csv_browse_btn.setObjectName("browseBtn")
        self.csv_browse_btn.setFixedWidth(80)
        self.csv_browse_btn.setEnabled(False)
        self.csv_browse_btn.clicked.connect(self._browse_csv)
        csv_path_row.addWidget(self.csv_path)
        csv_path_row.addWidget(self.csv_browse_btn)
        csv_section.addLayout(csv_path_row)

        out_vbox.addLayout(csv_section)

        div1 = self._divider()
        out_vbox.addWidget(div1)

        # ── DB section ────────────────────────────────────────────────
        db_section = QVBoxLayout()
        db_section.setSpacing(6)

        db_hdr = QHBoxLayout()
        self.db_chk = QCheckBox("Save to Database")
        self.db_chk.setStyleSheet("font-weight: 600; color: #a08ada;")
        self.db_chk.toggled.connect(self._on_db_toggled)
        self.db_cfg_btn = QPushButton("⚙  Configure Connection")
        self.db_cfg_btn.setObjectName("dbCfgBtn")
        self.db_cfg_btn.clicked.connect(self._open_db_dialog)
        self._db_status = QLabel("No connection configured")
        self._db_status.setStyleSheet("color:#555; font-size:11px;")
        db_hdr.addWidget(self.db_chk)
        db_hdr.addWidget(self.db_cfg_btn)
        db_hdr.addWidget(self._db_status)
        db_hdr.addStretch()
        db_section.addLayout(db_hdr)

        # if-exists row
        mode_row = QHBoxLayout()
        mode_row.setContentsMargins(20, 0, 0, 0)
        mode_lbl = QLabel("If exists:")
        mode_lbl.setStyleSheet("color:#888; font-size:11px;")
        self.if_exists = DownwardComboBox()
        self.if_exists.addItems(["append", "replace", "fail"])
        self.if_exists.setMaximumWidth(110)
        self.if_exists.setEnabled(False)
        mode_row.addWidget(mode_lbl)
        mode_row.addWidget(self.if_exists)
        mode_row.addStretch()
        db_section.addLayout(mode_row)

        out_vbox.addLayout(db_section)

        div2 = self._divider()
        out_vbox.addWidget(div2)

        # ── Alembic row ───────────────────────────────────────────────
        alembic_row = QHBoxLayout()
        self.generate_btn = QPushButton("Generate Migration")
        self.generate_btn.setObjectName("generateBtn")
        self.generate_btn.clicked.connect(self._generate_migration)
        self.migrate_btn = QPushButton("Run Alembic Migration")
        self.migrate_btn.setObjectName("migrateBtn")
        self.migrate_btn.clicked.connect(self._run_migration)
        alembic_row.addWidget(self.generate_btn)
        alembic_row.addWidget(self.migrate_btn)
        alembic_row.addStretch()
        out_vbox.addLayout(alembic_row)

        div3 = self._divider()
        out_vbox.addWidget(div3)

        # ── Progress + Run ────────────────────────────────────────────
        run_row = QHBoxLayout()
        self.progress = QProgressBar()
        self.progress.setRange(0, 0)
        self.progress.setFixedWidth(140)
        self.progress.setVisible(False)
        self.progress_lbl = QLabel("")
        self.progress_lbl.setStyleSheet("color:#888; font-size:11px;")
        self.run_btn = QPushButton("▶  Run")
        self.run_btn.setObjectName("runBtn")
        self.run_btn.setMinimumHeight(34)
        self.run_btn.clicked.connect(self._on_run)
        run_row.addWidget(self.progress)
        run_row.addWidget(self.progress_lbl)
        run_row.addStretch()
        run_row.addWidget(self.run_btn)
        out_vbox.addLayout(run_row)

        main_split.addWidget(out_pane)

        # ── Log pane ──────────────────────────────────────────────────
        log_pane = QGroupBox("Log")
        log_layout = QVBoxLayout(log_pane)
        log_layout.setContentsMargins(6, 8, 6, 6)
        self.log = QTextEdit()
        self.log.setReadOnly(True)
        self.log.setPlaceholderText("Log…")
        log_layout.addWidget(self.log)
        main_split.addWidget(log_pane)

        main_split.setSizes([460, 310, 100])

        self.status = QStatusBar()
        self.setStatusBar(self.status)
        self.status.showMessage("Ready.")
        made_label = QLabel("Made by Liam Hauser")
        made_label.setStyleSheet("color: #666; font-size: 9px;")
        self.status.addPermanentWidget(made_label)

        if registry.apis():
            self._on_api_changed(registry.apis()[0])

    @staticmethod
    def _divider() -> QFrame:
        d = QFrame()
        d.setFrameShape(QFrame.HLine)
        d.setStyleSheet("border:none; background:#2a2a3a; max-height:1px;")
        return d

    # ── DB status helper ──────────────────────────────────────────────

    def _refresh_db_status(self) -> None:
        if self._db_cfg and self._db_cfg.is_complete():
            self._db_status.setText(
                f"{self._db_cfg.username}@{self._db_cfg.host}"
                f":{self._db_cfg.port}/{self._db_cfg.database}"
            )
            self._db_status.setStyleSheet(
                "color:#7ec87e; font-size:11px; font-family:monospace;"
            )
        else:
            self._db_status.setText("No connection configured")
            self._db_status.setStyleSheet("color:#555; font-size:11px;")

    # ── Output checkbox toggles ───────────────────────────────────────

    def _on_csv_toggled(self, checked: bool) -> None:
        self.csv_path.setEnabled(checked)
        self.csv_browse_btn.setEnabled(checked)

    def _on_db_toggled(self, checked: bool) -> None:
        self.if_exists.setEnabled(checked)

    # ── Combo handlers ────────────────────────────────────────────────

    def _on_api_changed(self, api: str) -> None:
        self.ep_combo.blockSignals(True)
        self.ep_combo.clear()
        self.ep_combo.addItems(registry.endpoints(api))
        self.ep_combo.blockSignals(False)
        eps = registry.endpoints(api)
        if eps:
            self.ep_combo.setCurrentIndex(0)
            self._on_endpoint_changed(eps[0])
        self._cleanup_source()
        self._current_api = None

    def _on_endpoint_changed(self, ep: str) -> None:
        api   = self.api_combo.currentText()
        entry = registry.get(api, ep)
        if entry:
            self.fields.load(entry.model)

    def _on_verbose_toggled(self, checked: bool) -> None:
        self._verbose_pane.setVisible(checked)
        total = sum(self._inner_split.sizes()) or 480
        if checked:
            self._inner_split.setSizes([int(total * 0.65), int(total * 0.35)])
        else:
            self._inner_split.setSizes([total, 0])

    # ── Run ───────────────────────────────────────────────────────────

    def _on_run(self) -> None:
        if self._stream_thread and self._stream_thread.isRunning():
            return

        # --- validate output selection -------------------------------
        csv_enabled = self.csv_chk.isChecked()
        db_enabled  = self.db_chk.isChecked()

        if not csv_enabled and not db_enabled:
            QMessageBox.warning(
                self, "No Output Selected",
                "Please select at least one output destination:\n"
                "  ☐ Export to CSV\n  ☐ Save to Database"
            )
            return

        # --- resolve CSV path ----------------------------------------
        csv_path = ""
        if csv_enabled:
            csv_path = self.csv_path.text().strip()
            if not csv_path:
                csv_path, _ = QFileDialog.getSaveFileName(
                    self, "Export CSV", "", "CSV Files (*.csv)"
                )
                if not csv_path:
                    return   # user cancelled
                self.csv_path.setText(csv_path)
            # Remove existing file so we start fresh
            try:
                os.remove(csv_path)
            except FileNotFoundError:
                pass

        # --- validate DB config --------------------------------------
        if db_enabled:
            if not self._db_cfg or not self._db_cfg.is_complete():
                QMessageBox.warning(
                    self, "No DB Connection",
                    "Configure a database connection before running."
                )
                return

        # --- resolve endpoint ----------------------------------------
        api   = self.api_combo.currentText()
        ep    = self.ep_combo.currentText()
        entry = registry.get(api, ep)
        if not entry:
            return

        if registry.requires_terminal(api):
            if not self._setup_source_for_api(api):
                return

        raw        = self.fields.get_raw_values()
        verbose    = self.verbose_chk.isChecked()
        batch_size = self.batch_size.value()

        destinations = []
        if csv_enabled:
            destinations.append(f"CSV → {csv_path}")
        if db_enabled:
            destinations.append(
                f"DB → {self.if_exists.currentText()}"
            )
        self._log(
            f"Run: {api} / {ep}  verbose={verbose}  batch={batch_size}\n"
            + "\n".join(f"  {d}" for d in destinations)
        )

        self.run_btn.setEnabled(False)
        self.progress.setVisible(True)
        self.progress_lbl.setText("")
        self.status.showMessage("Streaming…")
        if verbose:
            self.verbose_box.clear()

        self._worker = StreamWorker(
            entry      = entry,
            raw        = raw,
            verbose    = verbose,
            batch_size = batch_size,
            source     = self._current_source,
            csv_enabled = csv_enabled,
            csv_path    = csv_path,
            db_enabled  = db_enabled,
            db_config   = self._db_cfg,
            if_exists   = self.if_exists.currentText(),
        )
        self._stream_thread = QThread()
        self._worker.moveToThread(self._stream_thread)
        self._stream_thread.started.connect(self._worker.run)
        self._worker.progress.connect(self._on_stream_progress)
        self._worker.finished.connect(self._on_stream_finished)
        self._worker.errored.connect(self._on_stream_error)
        self._worker.verbose_line.connect(self._on_verbose_line)
        self._worker.finished.connect(self._stream_thread.quit)
        self._worker.errored.connect(self._stream_thread.quit)
        self._stream_thread.finished.connect(self._on_thread_done)
        self._stream_thread.start()

    def _on_stream_progress(self, total_rows: int, batches: int) -> None:
        self.progress_lbl.setText(f"{total_rows:,} rows  ({batches} batches)")
        self.status.showMessage(f"Streaming… {total_rows:,} rows written")

    def _on_stream_finished(self, total_rows: int) -> None:
        msg = f"Done — {total_rows:,} rows streamed and written."
        self._log(msg)
        self.status.showMessage(msg)

    def _on_stream_error(self, tb: str) -> None:
        self._log(f"ERROR:\n{tb}")
        self.status.showMessage("Stream failed — see log.")
        QMessageBox.critical(self, "Stream Error", tb[:1000])

    def _on_thread_done(self) -> None:
        self.run_btn.setEnabled(True)
        self.progress.setVisible(False)
        self.progress_lbl.setText("")

    def _on_verbose_line(self, line: str) -> None:
        self.verbose_box.append(line)
        sb = self.verbose_box.verticalScrollBar()
        sb.setValue(sb.maximum())

    # ── CSV browse ────────────────────────────────────────────────────

    def _browse_csv(self) -> None:
        path, _ = QFileDialog.getSaveFileName(self, "Save CSV", "", "CSV Files (*.csv)")
        if path:
            self.csv_path.setText(path)

    # ── Database ──────────────────────────────────────────────────────

    def _open_db_dialog(self) -> None:
        dlg = DbConfigDialog(current=self._db_cfg, parent=self)
        if dlg.exec_() == QDialog.Accepted:
            self._db_cfg = dlg.get_config()
            self._refresh_db_status()

    # ── Alembic ───────────────────────────────────────────────────────

    def _generate_migration(self) -> None:
        if not self._db_cfg:
            QMessageBox.warning(self, "No Connection",
                                "Configure a database connection first.")
            return
        name, ok = QInputDialog.getText(
            self, "Migration Name",
            "Enter a descriptive name for the migration:", text=""
        )
        if not ok or not name.strip():
            return
        ok, msg = generate_alembic_migration(name.strip(), self._db_cfg)
        if ok:
            self._log("Migration OK:\n" + msg)
            self.status.showMessage("Migration complete.")
        else:
            self._log("Migration FAILED:\n" + msg)
            QMessageBox.critical(self, "Migration Failed", msg[:800])

    def _run_migration(self) -> None:
        if not self._db_cfg:
            QMessageBox.warning(self, "No Connection",
                                "Configure a database connection first.")
            return
        if QMessageBox.question(
            self, "Alembic Migration",
            f"Run  alembic upgrade head  on:\n"
            f"{self._db_cfg.host}:{self._db_cfg.port}/{self._db_cfg.database}",
            QMessageBox.Yes | QMessageBox.No,
        ) != QMessageBox.Yes:
            return
        ok, msg = run_migration(self._db_cfg)
        if ok:
            self._log("Migration OK:\n" + msg)
            self.status.showMessage("Migration complete.")
        else:
            self._log("Migration FAILED:\n" + msg)
            QMessageBox.critical(self, "Migration Failed", msg[:800])

    # ── API config ────────────────────────────────────────────────────

    def _cleanup_source(self):
        if self._current_source_ctx is not None:
            try:
                self._current_source_ctx.__exit__(None, None, None)
            except Exception as e:
                self._log(f"Error closing source: {e}")
        self._current_source     = None
        self._current_source_ctx = None

    def _setup_source_for_api(self, api: str) -> bool:
        if self._current_source is not None and self._current_api == api:
            return True

        self._cleanup_source()
        self._current_api = api

        meta = registry.api_meta(api)
        if not (meta and meta.requires_terminal):
            return True

        factory = meta.terminal_factory
        if factory is None:
            QMessageBox.critical(
                self, "Configuration Error",
                f"API '{api}' requires a terminal but no factory is registered."
            )
            return False

        try:
            ctx = factory()
        except ConfigIncompleteError as e:
            self._log(f"Configuration incomplete for {api}: {e}")
            reply = QMessageBox.question(
                self, "Configuration Required",
                f"{api} requires configuration before it can be used.\n\n"
                "Would you like to configure it now?",
                QMessageBox.Yes | QMessageBox.No,
            )
            if reply == QMessageBox.Yes:
                self._configure_api()
            return False
        except Exception as e:
            QMessageBox.critical(
                self, "Terminal Startup Failed",
                f"Could not create terminal for {api}:\n{e}\n\n"
                "Please check your configuration and try again."
            )
            return False

        try:
            source = ctx.__enter__()
            self._current_source     = source
            self._current_source_ctx = ctx
            self._log(f"Terminal started for {api}")
            return True
        except Exception as e:
            QMessageBox.critical(
                self, "Terminal Connection Failed",
                f"Terminal for {api} started but could not connect:\n{e}\n\n"
                "Please ensure the terminal is working correctly."
            )
            return False

    def _configure_api(self) -> None:
        api  = self.api_combo.currentText()
        meta = registry.api_meta(api)
        if not meta:
            QMessageBox.critical(self, "Error",
                                  f"No metadata found for API '{api}'.")
            return

        dialog_class = getattr(meta, "config_dialog", None)
        if not dialog_class:
            QMessageBox.information(self, "No Configuration",
                                    f"API '{api}' does not require configuration.")
            return

        try:
            dlg = dialog_class(parent=self)
        except Exception as e:
            self._log(f"Failed to create config dialog: {e}")
            QMessageBox.critical(self, "Dialog Error",
                                  f"Could not create configuration dialog:\n{e}")
            return

        if dlg.exec_() == QDialog.Accepted:
            self._cleanup_source()
            self._setup_source_for_api(api)

    # ── Helpers ───────────────────────────────────────────────────────

    def _log(self, msg: str) -> None:
        from datetime import datetime
        self.log.append(f"[{datetime.now().strftime('%H:%M:%S')}] {msg}")
        sb = self.log.verticalScrollBar()
        sb.setValue(sb.maximum())

    def closeEvent(self, event):
        self._cleanup_source()
        self._cleanup_config_files()
        event.accept()

    def _cleanup_config_files(self):
        config_files = [
            _CONFIG_DIR / "theta_config.json",
            _CONFIG_DIR / "alpha_config.json",
        ]
        for file in config_files:
            try:
                if file.exists():
                    file.unlink()
                    self._log(f"Deleted config file: {file.name}")
            except Exception as e:
                self._log(f"Failed to delete {file.name}: {e}")