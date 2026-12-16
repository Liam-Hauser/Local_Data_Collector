"""
API-specific configuration handling.
"""

# TODO: Restructure how this works to make it as easy as possible to add new API's
from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Optional

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import (
    QDialog, QFormLayout, QLineEdit, QSpinBox, QVBoxLayout,
    QDialogButtonBox, QMessageBox
)

_CONFIG_DIR = Path.home() / ".local" / "share" / "local_data_collector"

# ----------------------------------------------------------------------
# Theta Data
# ----------------------------------------------------------------------
@dataclass
class ThetaConfig:
    jar_path: str = "ThetaTerminal/ThetaTerminalv3.jar"
    timeout: int = 15
    email: str = ""
    password: str = ""

    def is_complete(self) -> bool:
        return bool(self.jar_path and self.email and self.password)

def load_theta_config() -> Optional[ThetaConfig]:
    path = _CONFIG_DIR / "theta_config.json"
    try:
        if path.exists():
            data = json.loads(path.read_text())
            return ThetaConfig(**data)
    except Exception:
        pass
    return None

def save_theta_config(cfg: ThetaConfig) -> None:
    _CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    (_CONFIG_DIR / "theta_config.json").write_text(json.dumps(asdict(cfg), indent=2))

class ThetaConfigDialog(QDialog):
    def __init__(self, current: Optional[ThetaConfig] = None, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Theta Data Configuration")
        self.setMinimumWidth(400)
        self._build(current or ThetaConfig())

    def _build(self, cfg: ThetaConfig):
        layout = QVBoxLayout(self)
        form = QFormLayout()
        form.setLabelAlignment(Qt.AlignRight)

        self.jar_path = QLineEdit(cfg.jar_path)
        self.jar_path.setPlaceholderText("Full path to ThetaTerminalv3.jar")
        form.addRow("JAR Path:", self.jar_path)

        self.timeout = QSpinBox()
        self.timeout.setRange(1, 120)
        self.timeout.setValue(cfg.timeout)
        form.addRow("Timeout (seconds):", self.timeout)

        self.email = QLineEdit(cfg.email)
        self.email.setPlaceholderText("Your email")
        form.addRow("Email:", self.email)

        self.password = QLineEdit(cfg.password)
        self.password.setEchoMode(QLineEdit.Password)
        self.password.setPlaceholderText("Your password")
        form.addRow("Password:", self.password)

        layout.addLayout(form)

        btns = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        btns.accepted.connect(self._on_accept)
        btns.rejected.connect(self.reject)
        layout.addWidget(btns)

    def _on_accept(self):
        cfg = ThetaConfig(
            jar_path=self.jar_path.text().strip(),
            timeout=self.timeout.value(),
            email=self.email.text().strip(),
            password=self.password.text(),
        )
        if not cfg.is_complete():
            QMessageBox.warning(self, "Incomplete", "JAR path, email, and password are required.")
            return
        save_theta_config(cfg)
        self.accept()

    def get_config(self) -> ThetaConfig:
        return ThetaConfig(
            jar_path=self.jar_path.text().strip(),
            timeout=self.timeout.value(),
            email=self.email.text().strip(),
            password=self.password.text(),
        )

# ----------------------------------------------------------------------
# Alpha Advantage
# ----------------------------------------------------------------------
@dataclass
class AlphaConfig:
    api_key: str = ""

    def is_complete(self) -> bool:
        return bool(self.api_key)

def load_alpha_config() -> Optional[AlphaConfig]:
    path = _CONFIG_DIR / "alpha_config.json"
    try:
        if path.exists():
            data = json.loads(path.read_text())
            return AlphaConfig(**data)
    except Exception:
        pass
    return None

def save_alpha_config(cfg: AlphaConfig) -> None:
    _CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    (_CONFIG_DIR / "alpha_config.json").write_text(json.dumps(asdict(cfg), indent=2))

class AlphaConfigDialog(QDialog):
    def __init__(self, current: Optional[AlphaConfig] = None, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Alpha Advantage Configuration")
        self.setMinimumWidth(400)
        self._build(current or AlphaConfig())

    def _build(self, cfg: AlphaConfig):
        layout = QVBoxLayout(self)
        form = QFormLayout()
        form.setLabelAlignment(Qt.AlignRight)

        self.api_key = QLineEdit(cfg.api_key)
        self.api_key.setPlaceholderText("Your Alpha Vantage API Key")
        form.addRow("API Key:", self.api_key)

        layout.addLayout(form)

        btns = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        btns.accepted.connect(self._on_accept)
        btns.rejected.connect(self.reject)
        layout.addWidget(btns)

    def _on_accept(self):
        cfg = AlphaConfig(api_key=self.api_key.text().strip())
        if not cfg.is_complete():
            QMessageBox.warning(self, "Incomplete", "API key is required.")
            return
        save_alpha_config(cfg)
        self.accept()

    def get_config(self) -> AlphaConfig:
        return AlphaConfig(api_key=self.api_key.text().strip())