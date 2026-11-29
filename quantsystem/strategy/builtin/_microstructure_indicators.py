"""Causal, zero look-ahead indicator helpers for microstructure edge strategies."""

from __future__ import annotations

from typing import Dict, Tuple

import numpy as np
import pandas as pd


def ensure_utc_index(index: pd.Index) -> pd.DatetimeIndex:
    """Return a UTC-aware DatetimeIndex without mutating caller data."""
    dt_index = index if isinstance(index, pd.DatetimeIndex) else pd.to_datetime(index)
    if dt_index.tz is None:
        return dt_index.tz_localize("UTC")
    return dt_index.tz_convert("UTC")


def compute_atr(
    high: pd.Series,
    low: pd.Series,
    close: pd.Series,
    period: int = 14,
) -> pd.Series:
    """Compute causal Simple Moving Average True Range (ATR)."""
    if period < 1:
        raise ValueError("ATR period must be >= 1")
    prev_close = close.shift(1)
    tr1 = high - low
    tr2 = (high - prev_close).abs()
    tr3 = (low - prev_close).abs()
    true_range = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
    return true_range.rolling(period, min_periods=period).mean()


def compute_ema(close: pd.Series, span: int) -> pd.Series:
    """Compute causal Exponential Moving Average."""
    if span < 1:
        raise ValueError("EMA span must be >= 1")
    return close.ewm(span=span, adjust=False).mean()


def compute_bb_width(
    close: pd.Series,
    period: int = 20,
    num_std: float = 2.0,
) -> pd.Series:
    """Compute causal Bollinger Band Width: (Upper - Lower) / Middle."""
    if period < 2:
        raise ValueError("Bollinger period must be >= 2")
    mid = close.rolling(period, min_periods=period).mean()
    std = close.rolling(period, min_periods=period).std(ddof=0)
    return (2.0 * float(num_std) * std) / mid.replace(0.0, np.nan)


def compute_rolling_percentile_rank(
    series: pd.Series,
    window: int = 120,
) -> pd.Series:
    """Compute causal rolling percentile rank in [0, 1] over the last `window` bars."""
    if window < 2:
        raise ValueError("Percentile rank window must be >= 2")

    vals = series.to_numpy(dtype=float)
    n = len(vals)
    out = np.full(n, np.nan, dtype=float)

    if n >= window:
        windows = np.lib.stride_tricks.sliding_window_view(vals, window)
        current = windows[:, -1:]
        valid_mask = ~np.isnan(windows).any(axis=1)
        ranks = np.mean(windows <= current, axis=1)
        out[window - 1 :] = np.where(valid_mask, ranks, np.nan)

    return pd.Series(out, index=series.index, dtype=float)


def compute_donchian(
    high: pd.Series,
    low: pd.Series,
    period: int,
) -> Tuple[pd.Series, pd.Series]:
    """Compute Donchian Channel shifted back by 1 bar (zero look-ahead)."""
    if period < 1:
        raise ValueError("Donchian period must be >= 1")
    don_high = high.rolling(period, min_periods=period).max().shift(1)
    don_low = low.rolling(period, min_periods=period).min().shift(1)
    return don_high, don_low


def compute_asia_session_levels(
    data: pd.DataFrame,
    asia_start_hour: int = 0,
    asia_end_hour: int = 7,
) -> Tuple[pd.Series, pd.Series]:
    """Compute causal per-UTC-day Asia session High and Low levels.

    Uses expanding cummax/cummin strictly within the Asia UTC window followed by
    intra-day forward-fill, guaranteeing zero look-ahead at every bar.
    """
    utc_index = ensure_utc_index(data.index)
    minutes = utc_index.hour * 60 + utc_index.minute
    start_min = int(asia_start_hour) * 60
    end_min = int(asia_end_hour) * 60

    asia_mask = (minutes >= start_min) & (minutes <= end_min)
    utc_dates = pd.Series(utc_index.date, index=data.index)

    asia_high_raw = data["high"].where(asia_mask)
    asia_low_raw = data["low"].where(asia_mask)

    asia_high = asia_high_raw.groupby(utc_dates).cummax().groupby(utc_dates).ffill()
    asia_low = asia_low_raw.groupby(utc_dates).cummin().groupby(utc_dates).ffill()
    return asia_high, asia_low


def compute_common_microstructure_indicators(
    data: pd.DataFrame,
    atr_period: int = 14,
    ema_fast_period: int = 50,
    ema_slow_period: int = 200,
    bb_period: int = 20,
    bb_std: float = 2.0,
    bb_pct_window: int = 120,
    donchian_short_period: int = 20,
    donchian_long_period: int = 50,
) -> Dict[str, pd.Series]:
    """Compute the shared causal baseline indicators specified in Section 3."""
    close = data["close"]
    high = data["high"]
    low = data["low"]

    atr_14 = compute_atr(high, low, close, period=atr_period)
    ema_50 = compute_ema(close, span=ema_fast_period)
    ema_200 = compute_ema(close, span=ema_slow_period)
    bb_width = compute_bb_width(close, period=bb_period, num_std=bb_std)
    bb_width_pct_rank_prev = compute_rolling_percentile_rank(
        bb_width, window=bb_pct_window
    ).shift(1)
    don_high_20, don_low_20 = compute_donchian(high, low, period=donchian_short_period)
    don_high_50, don_low_50 = compute_donchian(high, low, period=donchian_long_period)

    return {
        "atr_14": atr_14,
        "ema_50": ema_50,
        "ema_200": ema_200,
        "bb_width": bb_width,
        "bb_width_pct_rank_prev": bb_width_pct_rank_prev,
        "donchian_high_20": don_high_20,
        "donchian_low_20": don_low_20,
        "donchian_high_50": don_high_50,
        "donchian_low_50": don_low_50,
    }
