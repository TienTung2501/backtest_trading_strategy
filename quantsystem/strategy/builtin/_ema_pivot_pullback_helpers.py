"""Pure mathematical indicators and price-action helpers for EMA Pivot Pullback.

All functions in this module are stateless, causal (zero look-ahead bias),
and safe against NaN, zero-range candles, and division-by-zero edge cases.
"""

from __future__ import annotations

from dataclasses import dataclass
import math
from typing import Optional, Tuple

import numpy as np
import pandas as pd

_FLOAT_TOL: float = 1e-10
_VALID_DIRECTIONS = frozenset({"LONG", "SHORT"})
_VALID_SL_MODES = frozenset({"candle_extreme", "full_candle_range"})


@dataclass(frozen=True)
class LineBodyCheckResult:
    """Result of evaluating the level + EMA(20/50) line-body constraint."""

    passed: bool
    touched_level: bool
    ema_matched: Optional[str]
    reject_reason: Optional[str]


def compute_ema(close: pd.Series, span: int) -> pd.Series:
    """Compute TradingView-compatible Exponential Moving Average (EMA).

    Uses ``ewm(span=span, adjust=False).mean()`` so values at bar ``t`` depend
    strictly on bars ``<= t``.
    """
    if span < 1:
        raise ValueError(f"EMA span must be >= 1, got {span}")
    if close.empty:
        return pd.Series(dtype=float, index=close.index)
    return close.astype(float).ewm(span=int(span), adjust=False).mean()


def compute_wilder_atr(
    high: pd.Series,
    low: pd.Series,
    close: pd.Series,
    period: int = 14,
) -> pd.Series:
    """Compute Wilder's Average True Range (RMA with alpha = 1 / period).

    Matches TradingView ``ta.atr(period)`` smoothing without look-ahead bias.
    Returns ``NaN`` until ``period`` valid true-range observations are available.
    """
    if period < 1:
        raise ValueError(f"ATR period must be >= 1, got {period}")
    if close.empty:
        return pd.Series(dtype=float, index=close.index)

    h = high.astype(float)
    l = low.astype(float)
    c = close.astype(float)
    prev_c = c.shift(1)

    tr_components = pd.concat(
        [(h - l).abs(), (h - prev_c).abs(), (l - prev_c).abs()],
        axis=1,
    )
    true_range = tr_components.max(axis=1, skipna=True)
    return true_range.ewm(
        alpha=1.0 / float(period),
        adjust=False,
        min_periods=int(period),
    ).mean()


def compute_causal_pivot_high(
    high: pd.Series,
    left: int = 5,
    right: int = 5,
    strict_both_sides: bool = False,
) -> pd.Series:
    """Compute causal pivot highs confirmed strictly at bar ``t = p + right``.

    A candidate pivot at bar ``p`` is recorded at confirmation bar ``t = p + right``
    iff all values in ``[p - left, p + right]`` are finite, ``high[p]`` is strictly
    greater than all ``left`` preceding bars (preventing flat-top duplicates), and
    ``high[p] >=`` (or ``>`` if ``strict_both_sides=True``) all ``right`` following bars.

    Guarantees Zero Look-Ahead Bias: output at bar ``t`` inspects only ``<= t``.
    """
    if left < 0 or right < 0 or (left == 0 and right == 0):
        raise ValueError(f"Invalid pivot window: left={left}, right={right}")

    n = len(high)
    out = np.full(n, np.nan, dtype=float)
    window_len = left + right + 1
    if n < window_len:
        return pd.Series(out, index=high.index, dtype=float)

    arr = high.to_numpy(dtype=float, copy=False)
    windows = np.lib.stride_tricks.sliding_window_view(arr, window_len)
    center = windows[:, left : left + 1]
    left_slice = windows[:, :left]
    right_slice = windows[:, left + 1 :]

    finite_mask = np.all(np.isfinite(windows), axis=1)
    left_ok = np.all(center > left_slice, axis=1) if left > 0 else np.ones(len(windows), dtype=bool)
    if right > 0:
        right_ok = (
            np.all(center > right_slice, axis=1)
            if strict_both_sides
            else np.all(center >= right_slice, axis=1)
        )
    else:
        right_ok = np.ones(len(windows), dtype=bool)

    is_pivot = finite_mask & left_ok & right_ok
    out[left + right :] = np.where(is_pivot, center[:, 0], np.nan)
    return pd.Series(out, index=high.index, dtype=float)


def compute_causal_pivot_low(
    low: pd.Series,
    left: int = 5,
    right: int = 5,
    strict_both_sides: bool = False,
) -> pd.Series:
    """Compute causal pivot lows confirmed strictly at bar ``t = p + right``.

    Exact symmetric counterpart to :func:`compute_causal_pivot_high`:
    ``low[p]`` is strictly less than all ``left`` preceding bars (preventing
    flat-bottom duplicates) and ``<=`` (or ``<`` if ``strict_both_sides=True``)
    all ``right`` following bars.
    """
    if left < 0 or right < 0 or (left == 0 and right == 0):
        raise ValueError(f"Invalid pivot window: left={left}, right={right}")

    n = len(low)
    out = np.full(n, np.nan, dtype=float)
    window_len = left + right + 1
    if n < window_len:
        return pd.Series(out, index=low.index, dtype=float)

    arr = low.to_numpy(dtype=float, copy=False)
    windows = np.lib.stride_tricks.sliding_window_view(arr, window_len)
    center = windows[:, left : left + 1]
    left_slice = windows[:, :left]
    right_slice = windows[:, left + 1 :]

    finite_mask = np.all(np.isfinite(windows), axis=1)
    left_ok = np.all(center < left_slice, axis=1) if left > 0 else np.ones(len(windows), dtype=bool)
    if right > 0:
        right_ok = (
            np.all(center < right_slice, axis=1)
            if strict_both_sides
            else np.all(center <= right_slice, axis=1)
        )
    else:
        right_ok = np.ones(len(windows), dtype=bool)

    is_pivot = finite_mask & left_ok & right_ok
    out[left + right :] = np.where(is_pivot, center[:, 0], np.nan)
    return pd.Series(out, index=low.index, dtype=float)


def evaluate_line_body_constraint(
    open_: float,
    high: float,
    low: float,
    close: float,
    level: float,
    ema_20: Optional[float],
    ema_50: Optional[float],
    direction: str,
    touch_tolerance: float = 0.0,
    touch_extreme_override: Optional[float] = None,
) -> LineBodyCheckResult:
    """Evaluate the dual Line-Body constraint against broken level and EMA 20/50.

    - **LONG**: wick touches ``level`` (``touch_low <= level + eps``) and full body
      stays above ``level`` (``min(open_, close) >= level``), AND the same condition
      holds for at least one of ``ema_20`` or ``ema_50``.
    - **SHORT**: symmetric (``touch_high >= level - eps`` and ``max(open_, close) <= level``,
      AND at least one of ``ema_20`` or ``ema_50``).

    ``touch_extreme_override`` supports ``engulfing_touch_scope="pattern_pair"`` where
    wick reach is checked across bars ``(t-1, t)`` while body placement remains strictly
    checked on signal bar ``t``.
    """
    dir_norm = direction.upper() if isinstance(direction, str) else ""
    if dir_norm not in _VALID_DIRECTIONS:
        return LineBodyCheckResult(
            passed=False,
            touched_level=False,
            ema_matched=None,
            reject_reason="invalid_bar",
        )

    if not all(math.isfinite(v) for v in (open_, high, low, close, level)):
        return LineBodyCheckResult(
            passed=False,
            touched_level=False,
            ema_matched=None,
            reject_reason="invalid_bar",
        )

    if high - low <= 0.0:
        return LineBodyCheckResult(
            passed=False,
            touched_level=False,
            ema_matched=None,
            reject_reason="invalid_bar",
        )

    eps = float(touch_tolerance) if math.isfinite(touch_tolerance) and touch_tolerance > 0.0 else 0.0
    body_bottom = min(open_, close)
    body_top = max(open_, close)

    ema20_valid = ema_20 is not None and math.isfinite(ema_20)
    ema50_valid = ema_50 is not None and math.isfinite(ema_50)

    if dir_norm == "LONG":
        touch_low = (
            float(touch_extreme_override)
            if (touch_extreme_override is not None and math.isfinite(touch_extreme_override))
            else low
        )
        touched_level = touch_low <= level + eps
        if not touched_level:
            return LineBodyCheckResult(
                passed=False,
                touched_level=False,
                ema_matched=None,
                reject_reason="no_level_touch",
            )
        if body_bottom < level:
            return LineBodyCheckResult(
                passed=False,
                touched_level=True,
                ema_matched=None,
                reject_reason="body_crossed_level",
            )

        ema20_touched = ema20_valid and (touch_low <= float(ema_20) + eps)  # type: ignore[arg-type]
        ema20_passed = ema20_touched and (body_bottom >= float(ema_20))  # type: ignore[arg-type]

        ema50_touched = ema50_valid and (touch_low <= float(ema_50) + eps)  # type: ignore[arg-type]
        ema50_passed = ema50_touched and (body_bottom >= float(ema_50))  # type: ignore[arg-type]
    else:
        touch_high = (
            float(touch_extreme_override)
            if (touch_extreme_override is not None and math.isfinite(touch_extreme_override))
            else high
        )
        touched_level = touch_high >= level - eps
        if not touched_level:
            return LineBodyCheckResult(
                passed=False,
                touched_level=False,
                ema_matched=None,
                reject_reason="no_level_touch",
            )
        if body_top > level:
            return LineBodyCheckResult(
                passed=False,
                touched_level=True,
                ema_matched=None,
                reject_reason="body_crossed_level",
            )

        ema20_touched = ema20_valid and (touch_high >= float(ema_20) - eps)  # type: ignore[arg-type]
        ema20_passed = ema20_touched and (body_top <= float(ema_20))  # type: ignore[arg-type]

        ema50_touched = ema50_valid and (touch_high >= float(ema_50) - eps)  # type: ignore[arg-type]
        ema50_passed = ema50_touched and (body_top <= float(ema_50))  # type: ignore[arg-type]

    if ema20_passed and ema50_passed:
        return LineBodyCheckResult(
            passed=True,
            touched_level=True,
            ema_matched="BOTH",
            reject_reason=None,
        )
    if ema20_passed:
        return LineBodyCheckResult(
            passed=True,
            touched_level=True,
            ema_matched="EMA20",
            reject_reason=None,
        )
    if ema50_passed:
        return LineBodyCheckResult(
            passed=True,
            touched_level=True,
            ema_matched="EMA50",
            reject_reason=None,
        )

    reject_reason = "body_crossed_ema" if (ema20_touched or ema50_touched) else "no_ema_touch"
    return LineBodyCheckResult(
        passed=False,
        touched_level=True,
        ema_matched=None,
        reject_reason=reject_reason,
    )


def detect_pinbar(
    open_: float,
    high: float,
    low: float,
    close: float,
    direction: str,
    min_wick_ratio: float = 0.60,
    max_body_ratio: float = 0.30,
    max_opp_wick_ratio: float = 0.20,
    wick_to_body_min: float = 2.0,
    require_directional_close: bool = False,
) -> bool:
    """Detect a Bullish (LONG) or Bearish (SHORT) Pinbar candle."""
    dir_norm = direction.upper() if isinstance(direction, str) else ""
    if dir_norm not in _VALID_DIRECTIONS:
        return False

    if not all(math.isfinite(v) for v in (open_, high, low, close)):
        return False

    candle_range = high - low
    if candle_range <= 0.0:
        return False

    body_top = max(open_, close)
    body_bottom = min(open_, close)
    body = abs(close - open_)
    upper_wick = max(0.0, high - body_top)
    lower_wick = max(0.0, body_bottom - low)

    if dir_norm == "LONG":
        if require_directional_close and close < open_:
            return False
        dom_wick = lower_wick
        opp_wick = upper_wick
    else:
        if require_directional_close and close > open_:
            return False
        dom_wick = upper_wick
        opp_wick = lower_wick

    if (dom_wick / candle_range) + _FLOAT_TOL < min_wick_ratio:
        return False
    if (body / candle_range) - _FLOAT_TOL > max_body_ratio:
        return False
    if (opp_wick / candle_range) - _FLOAT_TOL > max_opp_wick_ratio:
        return False
    if dom_wick + _FLOAT_TOL < wick_to_body_min * max(body, 1e-9):
        return False

    return True


def detect_engulfing(
    prev_open: float,
    prev_close: float,
    open_: float,
    high: float,
    low: float,
    close: float,
    direction: str,
    require_opposite_prev: bool = True,
    min_body_ratio: float = 0.50,
) -> bool:
    """Detect a Bullish (LONG) or Bearish (SHORT) Engulfing pattern on bar ``t``."""
    dir_norm = direction.upper() if isinstance(direction, str) else ""
    if dir_norm not in _VALID_DIRECTIONS:
        return False

    if not all(math.isfinite(v) for v in (prev_open, prev_close, open_, high, low, close)):
        return False

    candle_range = high - low
    if candle_range <= 0.0:
        return False

    prev_body_top = max(prev_open, prev_close)
    prev_body_bottom = min(prev_open, prev_close)
    prev_body = abs(prev_close - prev_open)
    body = abs(close - open_)

    if body <= prev_body:
        return False
    if (body / candle_range) + _FLOAT_TOL < min_body_ratio:
        return False

    if dir_norm == "LONG":
        if require_opposite_prev and not (prev_close < prev_open):
            return False
        if not (close > open_):
            return False
        return open_ <= prev_body_bottom and close >= prev_body_top

    if require_opposite_prev and not (prev_close > prev_open):
        return False
    if not (close < open_):
        return False
    return open_ >= prev_body_top and close <= prev_body_bottom


def compute_sl_tp(
    high: float,
    low: float,
    close: float,
    direction: str,
    sl_mode: str = "candle_extreme",
    sl_buffer: float = 0.0,
    rr_ratio: float = 3.5,
    min_risk: float = 0.0,
) -> Optional[Tuple[float, float, float]]:
    """Compute fixed Stop-Loss, Take-Profit, and risk distance ``(sl, tp, risk_dist)``.

    Returns ``None`` when numerical guardrails fail (non-finite inputs, zero/negative
    candle range, non-positive risk distance, or ``risk_dist < min_risk``).
    """
    dir_norm = direction.upper() if isinstance(direction, str) else ""
    if dir_norm not in _VALID_DIRECTIONS:
        raise ValueError(f"Unsupported direction: {direction!r}")
    if sl_mode not in _VALID_SL_MODES:
        raise ValueError(f"Unsupported sl_mode: {sl_mode!r}")

    if not all(math.isfinite(v) for v in (high, low, close, sl_buffer, rr_ratio, min_risk)):
        return None

    candle_range = high - low
    if candle_range <= 0.0 or rr_ratio <= 0.0 or sl_buffer < 0.0 or min_risk < 0.0:
        return None

    if sl_mode == "candle_extreme":
        if dir_norm == "LONG":
            stop_loss = low - sl_buffer
            risk_dist = close - stop_loss
            take_profit = close + rr_ratio * risk_dist
        else:
            stop_loss = high + sl_buffer
            risk_dist = stop_loss - close
            take_profit = close - rr_ratio * risk_dist
    else:
        risk_dist = candle_range + sl_buffer
        if dir_norm == "LONG":
            stop_loss = close - risk_dist
            take_profit = close + rr_ratio * risk_dist
        else:
            stop_loss = close + risk_dist
            take_profit = close - rr_ratio * risk_dist

    if not (math.isfinite(stop_loss) and math.isfinite(take_profit) and math.isfinite(risk_dist)):
        return None
    if risk_dist <= 0.0:
        return None
    if min_risk > 0.0 and risk_dist < min_risk:
        return None

    return (float(stop_loss), float(take_profit), float(risk_dist))


__all__ = [
    "LineBodyCheckResult",
    "compute_ema",
    "compute_wilder_atr",
    "compute_causal_pivot_high",
    "compute_causal_pivot_low",
    "evaluate_line_body_constraint",
    "detect_pinbar",
    "detect_engulfing",
    "compute_sl_tp",
]
