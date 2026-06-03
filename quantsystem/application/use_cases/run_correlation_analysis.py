"""Application use case: correlation analysis for multiple assets."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Dict, List

import pandas as pd

from quantsystem.application.ports import MarketDataPort
from quantsystem.domain.entities import Timeframe
from quantsystem.domain.services import (
    build_aligned_returns,
    compute_correlation_matrix,
    compute_pairwise_correlations,
    compute_returns,
    compute_rolling_correlations,
    extract_price_series,
    summarize_series,
)


@dataclass
class CorrelationAnalysisRequest:
    symbols: List[str]
    timeframe: str
    start_date: datetime
    end_date: datetime
    price_field: str = "close"
    return_type: str = "log"
    method: str = "pearson"
    base_symbol: str | None = None
    rolling_window: int | None = None
    min_overlap: int = 60


@dataclass
class CorrelationAnalysisResponse:
    request: CorrelationAnalysisRequest
    summary: Dict[str, Any]
    correlation_matrix: pd.DataFrame
    pairwise: List[Dict[str, Any]]
    rolling: pd.DataFrame | None


class RunCorrelationAnalysisUseCase:
    """Application orchestration for correlation analysis."""

    def __init__(self, market_data: MarketDataPort):
        self._market_data = market_data

    def execute(self, request: CorrelationAnalysisRequest) -> CorrelationAnalysisResponse:
        symbols = _normalize_symbols(request.symbols)
        if len(symbols) < 2:
            raise ValueError("Correlation analysis requires at least two symbols")

        if request.start_date >= request.end_date:
            raise ValueError("start_date must be earlier than end_date")

        timeframe = Timeframe.from_string(request.timeframe)
        start = _ensure_utc(request.start_date)
        end = _ensure_utc(request.end_date)

        returns_map: Dict[str, pd.Series] = {}
        series_stats: Dict[str, Dict[str, Any]] = {}

        for symbol in symbols:
            data = self._market_data.get_candles(
                symbol=symbol,
                timeframe=timeframe.value,
                start=start,
                end=end,
            )
            if data.empty:
                raise ValueError(
                    f"No market data found for {symbol} {timeframe.value} between {start.isoformat()} and {end.isoformat()}"
                )

            prices = extract_price_series(data, request.price_field)
            returns = compute_returns(prices, request.return_type)
            if returns.empty:
                raise ValueError(f"Return series is empty for {symbol} using {request.return_type} returns")

            returns_map[symbol] = returns
            series_stats[symbol] = summarize_series(returns)

        aligned = build_aligned_returns(returns_map)
        if len(aligned) < request.min_overlap:
            raise ValueError(
                f"Aligned return series has {len(aligned)} bars; requires at least {request.min_overlap}"
            )

        correlation_matrix = compute_correlation_matrix(aligned, request.method)

        base_symbol = request.base_symbol or symbols[0]
        if base_symbol not in returns_map:
            raise ValueError(f"Base symbol '{base_symbol}' not found in symbol list")

        pairwise = compute_pairwise_correlations(
            returns_map=returns_map,
            base_symbol=base_symbol,
            method=request.method,
            min_overlap=request.min_overlap,
        )

        rolling = None
        if request.rolling_window:
            rolling = compute_rolling_correlations(
                returns_map=returns_map,
                base_symbol=base_symbol,
                window=request.rolling_window,
                method=request.method,
            )

        summary = {
            "symbols": symbols,
            "base_symbol": base_symbol,
            "timeframe": timeframe.value,
            "start": start.isoformat(),
            "end": end.isoformat(),
            "price_field": request.price_field,
            "return_type": request.return_type,
            "method": request.method,
            "min_overlap": request.min_overlap,
            "rolling_window": request.rolling_window,
            "alignment_bars": int(len(aligned)),
            "alignment_start": _iso_or_none(aligned.index.min()),
            "alignment_end": _iso_or_none(aligned.index.max()),
            "series_stats": series_stats,
        }

        return CorrelationAnalysisResponse(
            request=request,
            summary=summary,
            correlation_matrix=correlation_matrix,
            pairwise=pairwise,
            rolling=rolling,
        )


def _normalize_symbols(symbols: List[str]) -> List[str]:
    cleaned: List[str] = []
    seen = set()
    for symbol in symbols:
        value = str(symbol or "").strip()
        if not value or value in seen:
            continue
        seen.add(value)
        cleaned.append(value)
    return cleaned


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _iso_or_none(value) -> str | None:
    if value is None:
        return None
    if hasattr(value, "isoformat"):
        return value.isoformat()
    return str(value)
