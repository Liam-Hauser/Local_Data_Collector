import socket, time, json, httpx
from dotenv import load_dotenv
from typing import Optional, Dict, Iterator
from urllib.parse import urlparse

from endpoints.params import StockEODParams, OptionsEODParams, ExpirationsParams, StrikesParams
from datetime import datetime, timedelta


load_dotenv()


class ThetaDataSource:
    def __init__(self, process_handle=None):
        self.base_url = "http://127.0.0.1:25503/v3"
        self.start_date_options = '2016-01-01'
        self.start_date_stocks  = '2023-06-01'

    def wait_for_server(self, timeout=10):
        parsed = urlparse(self.base_url)
        host   = parsed.hostname or '127.0.0.1'
        port   = parsed.port     or 25503

        start_time = time.time()
        while time.time() - start_time < timeout:
            try:
                with socket.create_connection((host, port), timeout=1):
                    print(f"Theta Terminal is reachable at {self.base_url}")
                    return
            except (socket.timeout, ConnectionRefusedError):
                time.sleep(0.5)
        raise ConnectionError(
            f"Theta Terminal not reachable at {self.base_url} after {timeout} seconds"
        )

    def _stream_ndjson(self, endpoint: str, params: Optional[Dict] = None, symbol: Optional[str]  = None) -> Iterator[Dict]:
        url = f"{self.base_url}/{endpoint.lstrip('/')}"
        with httpx.stream("GET", url, params=params, timeout=60) as response:
            response.raise_for_status()
            for line in response.iter_lines():
                try:
                    row = json.loads(line)
                    if symbol:
                        row['symbol'] = symbol
                    yield row
                except json.JSONDecodeError as e:
                    print(f"Skipping malformed line: {line[:100]}... Error: {e}")

    @staticmethod
    def _split_date_range(start_date: str, end_date: str, max_days: int = 365) -> list[tuple]:
        """
        Split [start_date, end_date] into chunks of at most max_days days.

        Both endpoints of every chunk are inclusive, matching the Theta Data
        API contract.  Consecutive chunks are non-overlapping:

            chunk 1: (start,        start + max_days)
            chunk 2: (start + max_days + 1 day,  ...)
            ...

        The final chunk ends exactly on end_date.
        """
        start = datetime.strptime(start_date, '%Y-%m-%d')
        end = datetime.strptime(end_date,   '%Y-%m-%d')

        if (end - start).days <= max_days:
            return [(start_date, end_date)]

        chunks = []
        current = start
        while current <= end:
            chunk_end = min(current + timedelta(days=max_days), end)
            chunks.append((
                current.strftime('%Y-%m-%d'),
                chunk_end.strftime('%Y-%m-%d'),
            ))
            current = chunk_end + timedelta(days=1)
        return chunks

    def _validate_date_range(self, start_date: str, end_date: str, first_date_available: str, max_days: Optional[int] = 365) -> list[tuple]:
        if start_date < first_date_available:
            raise ValueError(
                f"Start date {start_date!r} is before the earliest available "
                f"date {first_date_available!r}."
            )
        if start_date > end_date:
            raise ValueError("Start date must be before end date.")
        return self._split_date_range(start_date, end_date, max_days)

    def _stream_chunks(self,endpoint: str, base_params: Dict, date_chunks: list[tuple], symbol: Optional[str] = None) -> Iterator[Dict]:
        for chunk_start, chunk_end in date_chunks:
            params = {
                **base_params,
                "start_date": chunk_start,
                "end_date":   chunk_end,
            }
            yield from self._stream_ndjson(endpoint, params, symbol)


    def fetch_stock_eod(self, params: StockEODParams, verbose: bool) -> Iterator[Dict]:
        endpoint = "stock/history/eod"
        base_params = {
            "symbol": params.symbol,
            "format": "ndjson",
        }
        if verbose:
            print(f"Collecting data for params: {params}")
        date_chunks = self._validate_date_range(
            params.start_date, params.end_date, self.start_date_stocks
        )
        if verbose:
            print(f"Collecting data over date chunks: {date_chunks}")
        return self._stream_chunks(endpoint, base_params, date_chunks, params.symbol)

    def fetch_option_eod(self, params: OptionsEODParams, verbose: bool) -> Iterator[Dict]:
        endpoint = "option/history/eod"
        base_params = {
            "symbol": params.symbol,
            "format": "ndjson",
        }

        if params.expiration is not None:
            base_params["expiration"] = params.expiration
        else:
            base_params["expiration"] = '*'
        if params.strike is not None:
            base_params["strike"] = params.strike
        if params.right is not None:
            base_params["right"] = params.right
        if params.strike_range is not None:
            base_params["strike_range"] = params.strike_range
        if verbose:
            print(f"Collecting data for params: {params}")
        date_chunks = self._validate_date_range(
            params.start_date, params.end_date, self.start_date_options
        )
        if verbose:
            print(f"Collecting data over date chunks: {date_chunks}")
        return self._stream_chunks(endpoint, base_params, date_chunks)

    def fetch_expirations(self, params: ExpirationsParams, verbose: bool) -> Iterator[Dict]:
        endpoint = "option/list/expirations"
        base_params = {
            "symbol": params.symbol,
            "format": "ndjson",
        }
        if verbose:
            print(f"Collecting data for params: {params}")
        return self._stream_ndjson(endpoint, base_params)

    def fetch_strikes(self, params: StrikesParams, verbose: bool) -> Iterator[Dict]:
        endpoint = "option/list/strikes"
        base_params = {
            "symbol": params.symbol,
            "expiration": params.expiration,
            "format": "ndjson",
        }
        if verbose:
            print(f"Collecting data for params: {params}")
        return self._stream_ndjson(endpoint, base_params)