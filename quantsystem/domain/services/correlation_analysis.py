"""Correlation analysis helpers for multi-asset research."""

from __future__ import annotations

from typing import Dict, List

import numpy as np
import pandas as pd

SUPPORTED_RETURN_TYPES = {"simple", "log"}
SUPPORTED_CORR_METHODS = {"pearson", "spearman"}


def extract_price_series(data: pd.DataFrame, price_field: str) -> pd.Series:
    if data is None or len(data) == 0:
        raise ValueError("Price data is empty")
    if price_field not in data.columns:
        raise ValueError(f"Missing price field '{price_field}' in data")

    series = data[price_field].copy()
    idx = _ensure_datetime_index(series.index)
    series.index = idx
    series = series[~series.index.duplicated(keep="last")]
    return series.sort_index()


def compute_returns(prices: pd.Series, return_type: str) -> pd.Series:
    if return_type not in SUPPORTED_RETURN_TYPES:
        raise ValueError(f"Unsupported return type: {return_type}")

    prices = prices.dropna().sort_index()
    if return_type == "log":
        if (prices <= 0).any():
            raise ValueError("Log returns require all prices > 0")
        returns = np.log(prices).diff()
    else:
        returns = prices.pct_change()

    return returns.dropna()


def build_aligned_returns(returns_map: Dict[str, pd.Series]) -> pd.DataFrame:
    if not returns_map:
        return pd.DataFrame()
    aligned = pd.concat(returns_map, axis=1, join="inner")
    return aligned.dropna(how="any")


def compute_correlation_matrix(returns: pd.DataFrame, method: str) -> pd.DataFrame:
    if method not in SUPPORTED_CORR_METHODS:
        raise ValueError(f"Unsupported correlation method: {method}")
    if returns is None or returns.empty:
        return pd.DataFrame()
    return returns.corr(method=method)


def compute_pairwise_correlations(
    returns_map: Dict[str, pd.Series],
    base_symbol: str,
    method: str,
    min_overlap: int,
) -> List[dict]:
    if method not in SUPPORTED_CORR_METHODS:
        raise ValueError(f"Unsupported correlation method: {method}")
    if base_symbol not in returns_map:
        raise ValueError(f"Base symbol '{base_symbol}' not found in returns map")

    base = returns_map[base_symbol].dropna()
    results: List[dict] = []

    for symbol, series in returns_map.items():
        if symbol == base_symbol:
            continue
        pair = pd.concat([base, series.dropna()], axis=1, join="inner").dropna()
        overlap = int(len(pair))
        corr_value = None
        if overlap >= 2:
            corr_value = float(pair.corr(method=method).iloc[0, 1])

        results.append(
            {
                "symbol": symbol,
                "correlation": corr_value,
                "overlap_bars": overlap,
                "overlap_start": _iso_or_none(pair.index.min()),
                "overlap_end": _iso_or_none(pair.index.max()),
                "status": "ok" if overlap >= min_overlap else "insufficient_overlap",
            }
        )

    return results


def compute_rolling_correlations(
    returns_map: Dict[str, pd.Series],
    base_symbol: str,
    window: int,
    method: str,
    min_periods: int | None = None,
) -> pd.DataFrame:
    if method != "pearson":
        raise ValueError("Rolling correlation currently supports pearson only")
    if base_symbol not in returns_map:
        raise ValueError(f"Base symbol '{base_symbol}' not found in returns map")
    if window < 2:
        raise ValueError("Rolling window must be >= 2")

    base = returns_map[base_symbol].dropna()
    rolling_series: Dict[str, pd.Series] = {}
    min_periods = min_periods or window

    for symbol, series in returns_map.items():
        if symbol == base_symbol:
            continue
        pair = pd.concat([base, series.dropna()], axis=1, join="inner").dropna()
        if len(pair) < min_periods:
            continue
        rolling_series[symbol] = pair.iloc[:, 0].rolling(window, min_periods=min_periods).corr(pair.iloc[:, 1])

    if not rolling_series:
        return pd.DataFrame()
    return pd.DataFrame(rolling_series)


def summarize_series(series: pd.Series) -> dict:
    if series is None or len(series) == 0:
        return {"bars": 0, "start": None, "end": None}
    return {
        "bars": int(len(series)),
        "start": _iso_or_none(series.index.min()),
        "end": _iso_or_none(series.index.max()),
    }


def _ensure_datetime_index(index: pd.Index) -> pd.DatetimeIndex:
    if not isinstance(index, pd.DatetimeIndex):
        index = pd.to_datetime(index)
    if index.tz is None:
        index = index.tz_localize("UTC")
    return index


def _iso_or_none(value) -> str | None:
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return None
    if hasattr(value, "isoformat"):
        return value.isoformat()
    return str(value)
