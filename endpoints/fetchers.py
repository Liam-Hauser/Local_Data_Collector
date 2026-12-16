from __future__ import annotations

import os
import subprocess
import signal
from contextlib import contextmanager
from typing import Dict, Iterator

from endpoints.exceptions import ConfigIncompleteError
from endpoints.registry import registry

from endpoints.api_config import (
    load_theta_config, ThetaConfigDialog,
    load_alpha_config, AlphaConfigDialog,
)

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  Theta Data
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

def _kill_process(process: subprocess.Popen, timeout: int = 5) -> None:
    """
    Reliably terminate a subprocess on Windows and Linux/Mac.

    Windows : taskkill /F /T /PID  — force-kills the process AND its entire
              child tree. Unconditional; the JVM cannot ignore it.
    Linux   : os.killpg(SIGKILL)   — sends SIGKILL to the whole process
              group, so any children the JVM spawned also die.
    """
    if process.poll() is not None:
        return  # already dead

    pid = process.pid

    if os.name == "nt":
        # Windows
        try:
            subprocess.run(
                ["taskkill", "/F", "/T", "/PID", str(pid)],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
        except OSError:
            pass
    else:
        # Linux / Mac — kill the entire process group
        try:
            os.killpg(os.getpgid(pid), signal.SIGKILL) # Test with SIGINT
        except (OSError, ProcessLookupError):
            # Fallback: just kill the process directly
            try:
                process.kill()
            except OSError:
                pass

    try:
        process.wait(timeout=timeout)
    except subprocess.TimeoutExpired:
        pass


@contextmanager
def _theta_terminal_factory(jar_path: str, timeout: int, email: str, password: str):
    from data_sources.theta_data import ThetaDataSource

    cwd        = os.path.dirname(os.path.abspath(jar_path))
    creds_file = os.path.join(cwd, "creds.txt")
    process    = None

    try:
        with open(creds_file, "w") as f:
            f.write(f"{email}\n{password}")

        # On Linux, start_new_session=True puts the process in its own
        # process group so os.killpg can cleanly kill the whole tree.
        # On Windows this flag is ignored (we use taskkill instead).
        process = subprocess.Popen(
            ["java", "-jar", os.path.basename(jar_path)],
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            bufsize=1,
            cwd=cwd,
            start_new_session=True,
        )

        source = ThetaDataSource(process_handle=process)
        source.wait_for_server(timeout=timeout)
        yield source

    finally:
        if process is not None:
            _kill_process(process)

        if os.path.exists(creds_file):
            try:
                os.remove(creds_file)
            except OSError:
                pass

def _make_theta_factory():
    cfg = load_theta_config()
    if cfg is None or not cfg.is_complete():
        raise ConfigIncompleteError("Theta Data configuration is incomplete. Please configure it.")
    return _theta_terminal_factory(cfg.jar_path, cfg.timeout, cfg.email, cfg.password)


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  Alpha Advantage
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

@contextmanager
def _alpha_source_context(api_key: str):
    from data_sources.alpha_advantage import AlphaAdvantageSource
    source = AlphaAdvantageSource(api_key=api_key)
    yield source

def _make_alpha_factory():
    cfg = load_alpha_config()
    if cfg is None or not cfg.is_complete():
        raise ConfigIncompleteError("Alpha Advantage configuration is incomplete. Please configure it.")
    return _alpha_source_context(cfg.api_key)

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  Register APIs
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

registry.register_api(
    "Theta Data",
    requires_terminal=True,
    terminal_factory=_make_theta_factory,
    config_dialog=ThetaConfigDialog,
)

registry.register_api(
    "Alpha Advantage",
    requires_terminal=True,
    terminal_factory=_make_alpha_factory,
    config_dialog=AlphaConfigDialog,
)

# ── Theta Data ORM model imports ───────────────────────────────────────
from db.models.theta_data.options.option_eod import OptionEODORM
from db.models.theta_data.options.strikes import StrikesORM
from db.models.theta_data.options.expirations import ExpirationsORM
from db.models.theta_data.stocks.stock_eod  import StockEODORM

# ── Theta Data param model imports ─────────────────────────────────────
from endpoints.params import OptionsEODParams, StrikesParams, ExpirationsParams
from endpoints.params import StockEODParams

# Option Endpoints
@registry.register("Theta Data", "Options - EOD", orm_model=OptionEODORM)
def fetch_options_eod(params: OptionsEODParams, source, verbose: bool = False) -> Iterator[Dict]:
    if verbose:
        print(f"[Options EOD] {params.symbol} strike={params.strike} "
              f"right={params.right} exp={params.expiration} "
              f"{params.start_date}→{params.end_date}")
    return source.fetch_option_eod(params, verbose)

@registry.register("Theta Data", "Expirations", orm_model=ExpirationsORM)
def fetch_expirations(params: ExpirationsParams, source, verbose: bool = False) -> Iterator[Dict]:
    if verbose:
        print(f"[Expirations] {params.symbol}")
    return source.fetch_expirations(params, verbose)

@registry.register("Theta Data", "Strikes", orm_model=StrikesORM)
def fetch_strikes(params: StrikesParams, source, verbose: bool = False) -> Iterator[Dict]:
    if verbose:
        print(f"[Strikes] {params.symbol} exp={params.expiration} ")
    return source.fetch_strikes(params, verbose)


# Stock Endpoints
@registry.register("Theta Data", "Stock - EOD", orm_model=StockEODORM)
def fetch_stock_eod(params: StockEODParams, source, verbose: bool = False) -> Iterator[Dict]:
    if verbose:
        print(f"[Stock EOD] {params.symbol} {params.start_date}→{params.end_date}")
    return source.fetch_stock_eod(params, verbose)


# ── Alpha Advantage ORM model imports ─────────────────────────────────
from db.models.alpha_advantage.income_statement import IncomeStatementORM
from db.models.alpha_advantage.balance_sheet import BalanceSheetORM
from db.models.alpha_advantage.cash_flow import CashFlowORM

# ── Alpha Advantage param model imports ───────────────────────────────
from endpoints.params import IncomeStatementParams
from endpoints.params import BalanceSheetParams
from endpoints.params import CashFlowParams

@registry.register("Alpha Advantage", "Income Statement", orm_model=IncomeStatementORM)
def fetch_income_statement(params: IncomeStatementParams, source, verbose: bool = False) -> Iterator[Dict]:
    if verbose:
        print(f"[Income Statement] {params.symbol}")
    return source.fetch_income_statement(params, verbose)

@registry.register("Alpha Advantage", "Balance Sheet", orm_model=BalanceSheetORM)
def fetch_balance_sheet(params: BalanceSheetParams, source, verbose: bool = False) -> Iterator[Dict]:
    if verbose:
        print(f"[Balance Sheet] {params.symbol}")
    return source.fetch_balance_sheet(params, verbose)

@registry.register("Alpha Advantage", "Cash Flow", orm_model=CashFlowORM)
def fetch_cash_flow(params: CashFlowParams, source, verbose: bool = False) -> Iterator[Dict]:
    if verbose:
        print(f"[Cash Flow] {params.symbol}")
    return source.fetch_cash_flow(params, verbose)