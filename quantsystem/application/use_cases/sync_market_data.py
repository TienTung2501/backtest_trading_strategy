"""Application use case: fetch and store market data."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Protocol, Tuple

import pandas as pd


class MarketDataFetcherPort(Protocol):
    def fetch(
        self,
        symbol: str,
        timeframe: str,
        start: datetime,
        end: datetime,
        auto_adjust: bool = False,
    ) -> pd.DataFrame:
        ...


class MarketDataStorePort(Protocol):
    def store(self, symbol: str, timeframe: str, data: pd.DataFrame, overwrite: bool = False) -> int:
        ...

    def refresh_metadata(self) -> Dict[str, Any]:
        ...

    def get_status(self, symbol: str | None = None) -> Dict[str, Any]:
        ...


@dataclass
class SyncMarketDataRequest:
    target_symbol: str
    source_symbol: str
    timeframe: str
    start_date: datetime
    end_date: datetime
    overwrite: bool = False
    auto_adjust: bool = False


@dataclass
class SyncMarketDataResponse:
    target_symbol: str
    timeframe: str
    rows_written: int
    rows_fetched: int
    status: Dict[str, Any]
    skipped: bool = False
    fetched_windows: List[Tuple[str, str]] | None = None


class SyncMarketDataUseCase:
    """Fetch from external provider and persist to parquet store."""

    def __init__(self, fetcher: MarketDataFetcherPort, store: MarketDataStorePort):
        self._fetcher = fetcher
        self._store = store

    def execute(self, request: SyncMarketDataRequest) -> SyncMarketDataResponse:
        windows = self._resolve_fetch_windows(request)
        if not windows:
            return SyncMarketDataResponse(
                target_symbol=request.target_symbol,
                timeframe=request.timeframe,
                rows_written=0,
                rows_fetched=0,
                status=self._store.get_status(request.target_symbol),
                skipped=True,
                fetched_windows=[],
            )

        fetched_batches: List[pd.DataFrame] = []
        for fetch_start, fetch_end in windows:
            data = self._fetcher.fetch(
                symbol=request.source_symbol,
                timeframe=request.timeframe,
                start=fetch_start,
                end=fetch_end,
                auto_adjust=request.auto_adjust,
            )
            if not data.empty:
                fetched_batches.append(data)

        if not fetched_batches:
            status = self._store.get_status(request.target_symbol)
            timeframes = status.get("timeframes", {}) if isinstance(status, dict) else {}
            if isinstance(timeframes.get(request.timeframe), dict):
                return SyncMarketDataResponse(
                    target_symbol=request.target_symbol,
                    timeframe=request.timeframe,
                    rows_written=0,
                    rows_fetched=0,
                    status=status,
                    skipped=True,
                    fetched_windows=[(a.isoformat(), b.isoformat()) for a, b in windows],
                )

            raise ValueError(
                f"No data fetched for {request.source_symbol} {request.timeframe} "
                f"between {request.start_date.isoformat()} and {request.end_date.isoformat()}"
            )

        data = pd.concat(fetched_batches).sort_index()
        data = data[~data.index.duplicated(keep="last")]

        rows_written = self._store.store(
            symbol=request.target_symbol,
            timeframe=request.timeframe,
            data=data,
            overwrite=request.overwrite,
        )
        self._store.refresh_metadata()

        return SyncMarketDataResponse(
            target_symbol=request.target_symbol,
            timeframe=request.timeframe,
            rows_written=rows_written,
            rows_fetched=len(data),
            status=self._store.get_status(request.target_symbol),
            skipped=False,
            fetched_windows=[(a.isoformat(), b.isoformat()) for a, b in windows],
        )

    def _resolve_fetch_windows(self, request: SyncMarketDataRequest) -> List[Tuple[datetime, datetime]]:
        start = _ensure_utc(request.start_date)
        end = _ensure_utc(request.end_date)

        if end < start:
            raise ValueError("end_date must be greater than or equal to start_date")

        if request.overwrite:
            return [(start, end)]

        status = self._store.get_status(request.target_symbol)
        timeframes = status.get("timeframes", {}) if isinstance(status, dict) else {}
        tf_status = timeframes.get(request.timeframe)
        if not isinstance(tf_status, dict):
            return [(start, end)]

        first = _parse_iso_datetime(tf_status.get("first_date"))
        last = _parse_iso_datetime(tf_status.get("last_date"))
        if first is None or last is None:
            return [(start, end)]

        # Request already fully covered by local storage.
        if start >= first and end <= last:
            return []

        step = _bar_step(request.timeframe)
        windows: List[Tuple[datetime, datetime]] = []

        if start < first:
            head_end = min(end, first - step)
            if start <= head_end:
                windows.append((start, head_end))

        if end > last:
            tail_start = max(start, last + step)
            if tail_start <= end:
                windows.append((tail_start, end))

        return windows


def _ensure_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def _parse_iso_datetime(value: Any) -> datetime | None:
    if not isinstance(value, str) or not value:
        return None
    try:
        return _ensure_utc(datetime.fromisoformat(value))
    except ValueError:
        return None


def _bar_step(timeframe: str) -> timedelta:
    mapping = {
        "1m": timedelta(minutes=1),
        "5m": timedelta(minutes=5),
        "15m": timedelta(minutes=15),
        "30m": timedelta(minutes=30),
        "1h": timedelta(hours=1),
        "4h": timedelta(hours=4),
        "1d": timedelta(days=1),
        "1w": timedelta(weeks=1),
        "1M": timedelta(days=31),
    }
    return mapping.get(timeframe, timedelta(seconds=1))
