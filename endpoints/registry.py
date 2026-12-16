"""
endpoints/registry.py
=====================
Endpoint registry.

Return types for fetch functions
─────────────────────────────────
  dict                — small / batch result  (e.g. _return_json)
  Iterator[dict]      — streaming line-by-line result  (e.g. _stream_ndjson)

The GUI handles batching and routing to CSV / DB automatically.

Terminal-dependent APIs
────────────────────────
Some APIs (e.g. Theta Data) require an external process to be running before
any endpoint can be queried.  Mark these by passing requires_terminal=True to
the registry and implementing a `terminal_factory` — a callable that returns
a context manager yielding the live data-source object.

The GUI will show the Terminal pane whenever the selected API has
requires_terminal=True, and will pass the live source object as the keyword
argument `source` to the fetch function.

Signature for terminal-dependent endpoints:
    def fetch(params: MyModel, source: MySourceType, verbose: bool = False) -> ...:
        ...

Signature for normal endpoints:
    def fetch(params: MyModel, verbose: bool = False) -> ...:
        ...
"""

from __future__ import annotations

from contextlib import AbstractContextManager
from typing import (
    Callable, Dict, List, Optional, Type, get_type_hints,
)

from pydantic import BaseModel
from PyQt5.QtWidgets import QDialog


class EndpointEntry:
    def __init__(
        self,
        api:   str,
        name:  str,
        model: Type[BaseModel],
        fn:    Callable,
        orm_model: Optional[Type] = None,
    ):
        self.api       = api
        self.name      = name
        self.model     = model
        self.fn        = fn
        # SQLAlchemy ORM model class used when saving to DB.
        # If None the generic dict-based insert is used instead.
        self.orm_model = orm_model


class ApiMeta:
    """Metadata about an entire API (not a single endpoint)."""
    def __init__(
        self,
        name:              str,
        requires_terminal: bool = False,
        terminal_factory:  Optional[Callable[[], AbstractContextManager]] = None,
        config_dialog: Optional[Type[QDialog]] = None,
    ):
        self.name              = name
        self.requires_terminal = requires_terminal
        self.terminal_factory  = terminal_factory
        self.config_dialog = config_dialog


class EndpointRegistry:
    def __init__(self):
        self._entries:  Dict[str, Dict[str, EndpointEntry]] = {}
        self._api_meta: Dict[str, ApiMeta]                  = {}

    # ── API-level registration ─────────────────────────────────────────

    def register_api(
        self,
        name:              str,
        requires_terminal: bool = False,
        terminal_factory:  Optional[Callable] = None,
        config_dialog: Optional[Type[QDialog]] = None,
    ) -> None:
        """
        Register metadata for a whole API.

        Parameters
        ----------
        name
            Display name (must match the string used in @register calls).
        requires_terminal
            True if this API needs an external process started before use.
        terminal_factory
            A zero-argument callable that returns a context manager.  The
            context manager should yield the live source object, which the
            GUI will pass as `source=` to every fetch function belonging
            to this API.

            Example:
                def _make_theta():
                    return start_theta_terminal(timeout=15)

                registry.register_api(
                    "Theta Data",
                    requires_terminal=True,
                    terminal_factory=_make_theta,
                )
        """
        self._api_meta[name] = ApiMeta(name, requires_terminal, terminal_factory, config_dialog)

    # ── Endpoint-level registration ────────────────────────────────────

    def register(
        self,
        api:           str,
        endpoint_name: str,
        orm_model:     Optional[Type] = None,
    ):
        """
        Decorator.

        Parameters
        ----------
        api
            Must match a name passed to register_api().
        endpoint_name
            Display name shown in the endpoint dropdown.
        orm_model
            Optional SQLAlchemy ORM class.  When provided, the DB output
            layer will use the ORM session to insert mapped objects instead
            of raw dict INSERT statements.  The ORM class must have a
            constructor that accepts keyword arguments matching the dict
            keys returned by the fetch function.

        The decorated function's first parameter must be annotated with a
        Pydantic BaseModel subclass.

        If the API has requires_terminal=True the function must also accept
        a `source` keyword argument for the live data-source object.

        Example (streaming, with ORM, terminal-dependent):
            @registry.register("Theta Data", "Stock - EOD", orm_model=StockEODORM)
            def fetch(params: StockEODParams, source: ThetaDataSource,
                      verbose: bool = False) -> Iterator[dict]:
                yield from source.fetch_stock_eod(params.root, ...)

        Example (batch, no terminal):
            @registry.register("My API", "Reference Data")
            def fetch(params: RefParams, verbose: bool = False) -> dict:
                return client._return_json("/ref", params={"sym": params.symbol})
        """
        def decorator(fn: Callable):
            hints = get_type_hints(fn)
            model_cls = next(
                (v for k, v in hints.items()
                 if k not in ("return", "verbose", "source")),
                None,
            )
            if model_cls is None or not issubclass(model_cls, BaseModel):
                raise TypeError(
                    f"First parameter of '{fn.__name__}' must be annotated "
                    "with a Pydantic BaseModel subclass."
                )
            self._entries.setdefault(api, {})[endpoint_name] = EndpointEntry(
                api, endpoint_name, model_cls, fn, orm_model=orm_model
            )
            return fn
        return decorator

    # ── Accessors ──────────────────────────────────────────────────────

    def apis(self) -> List[str]:
        return list(self._entries.keys())

    def endpoints(self, api: str) -> List[str]:
        return list(self._entries.get(api, {}).keys())

    def get(self, api: str, endpoint: str) -> Optional[EndpointEntry]:
        return self._entries.get(api, {}).get(endpoint)

    def api_meta(self, api: str) -> Optional[ApiMeta]:
        return self._api_meta.get(api)

    def requires_terminal(self, api: str) -> bool:
        meta = self._api_meta.get(api)
        return meta.requires_terminal if meta else False

    def terminal_factory(self, api: str) -> Optional[Callable]:
        meta = self._api_meta.get(api)
        return meta.terminal_factory if meta else None


registry = EndpointRegistry()