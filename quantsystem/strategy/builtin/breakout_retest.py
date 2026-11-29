"""Breakout-retest strategy built around pivot support/resistance."""

from __future__ import annotations

from typing import Any, Dict, Optional

import numpy as np
import pandas as pd

from quantsystem.domain.entities import Signal, SignalType
from quantsystem.strategy.base import BaseStrategy


class BreakoutRetest(BaseStrategy):
    """Breakout, retest, and close beyond level with ATR-based risk."""

    default_params: Dict[str, Any] = {
        "allow_long": True,
        "allow_short": True,
        "risk_per_trade": 0.01,
        "cooldown_bars": 6,
        "max_hold_bars": 160,
        "ema_fast": 10,
        "ema_slow": 89,
        "trend_slope_bars": 20,
        "trend_slope_min": 0.0,
        "use_trend_filter": True,
        "pivot_left": 5,
        "pivot_right": 5,
        "max_level_age": 120,
        "breakout_atr_mult": 0.0,
        "retest_atr_mult": 0.25,
        "close_atr_mult": 0.0,
        "retest_window": 24,
        "atr_period": 14,
        "min_atr_pct": 0.0005,
        "max_atr_pct": 0.08,
        "stop_atr_mult": 0.6,
        "min_risk_pct": 0.002,
        "rr_ratio": 2.0,
        "trail_atr_mult": 1.5,
        "trail_activate_r": 1.0,
        "trail_floor_at_entry": True,
    }

    def _init_strategy(self) -> None:
        self._reset_setup()
        self._in_position = False
        self._position_side = ""
        self._entry_idx = -1
        self._entry_price = 0.0
        self._initial_risk = 0.0
        self._current_stop = 0.0
        self._current_tp = 0.0
        self._trail_active = False
        self._highest_since_entry = 0.0
        self._lowest_since_entry = 0.0
        self._last_signal_bar = -999
        self._last_pivot_high: Optional[float] = None
        self._last_pivot_low: Optional[float] = None
        self._last_pivot_high_idx = -1
        self._last_pivot_low_idx = -1

    def _reset_setup(self) -> None:
        self._setup_state = "idle"
        self._setup_side = 0
        self._setup_level = 0.0
        self._breakout_idx = -1

    @staticmethod
    def _atr(high: pd.Series, low: pd.Series, close: pd.Series, period: int) -> pd.Series:
        tr1 = high - low
        tr2 = (high - close.shift(1)).abs()
        tr3 = (low - close.shift(1)).abs()
        tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
        return tr.rolling(period).mean()

    @staticmethod
    def _pivot_high(series: pd.Series, left: int, right: int) -> pd.Series:
        window = left + right + 1
        if window <= 1:
            return series.copy()
        rolling_max = series.rolling(window).max()
        shifted = series.shift(right)
        return shifted.where(shifted == rolling_max)

    @staticmethod
    def _pivot_low(series: pd.Series, left: int, right: int) -> pd.Series:
        window = left + right + 1
        if window <= 1:
            return series.copy()
        rolling_min = series.rolling(window).min()
        shifted = series.shift(right)
        return shifted.where(shifted == rolling_min)

    def calculate_indicators(self, data: pd.DataFrame) -> Dict[str, pd.Series]:
        close = data["close"]
        high = data["high"]
        low = data["low"]

        ema_fast = close.ewm(span=self.params["ema_fast"], adjust=False).mean()
        ema_slow = close.ewm(span=self.params["ema_slow"], adjust=False).mean()

        atr = self._atr(high, low, close, self.params["atr_period"])
        atr_pct = atr / close.replace(0, np.nan)

        slope_bars = max(1, int(self.params["trend_slope_bars"]))
        trend_slope = (ema_slow - ema_slow.shift(slope_bars))
        trend_slope = trend_slope / (atr * slope_bars).replace(0, np.nan)

        pivot_high = self._pivot_high(high, self.params["pivot_left"], self.params["pivot_right"])
        pivot_low = self._pivot_low(low, self.params["pivot_left"], self.params["pivot_right"])

        return {
            "ema_fast": ema_fast,
            "ema_slow": ema_slow,
            "atr": atr,
            "atr_pct": atr_pct,
            "trend_slope": trend_slope,
            "pivot_high": pivot_high,
            "pivot_low": pivot_low,
        }

    def _warmup_bars(self) -> int:
        return max(
            int(self.params["ema_slow"]),
            int(self.params["atr_period"]),
            int(self.params["trend_slope_bars"]),
            int(self.params["pivot_left"]) + int(self.params["pivot_right"]) + 3,
        )

    def _sync_position_state(self, data: pd.DataFrame, idx: int) -> None:
        if not self._in_position or idx <= 0:
            return

        prev_low = data["low"].iloc[idx - 1]
        prev_high = data["high"].iloc[idx - 1]

        if self._position_side == "long":
            if self._current_stop and prev_low <= self._current_stop:
                self._in_position = False
                return
            if self._current_tp and prev_high >= self._current_tp:
                self._in_position = False
                return
        else:
            if self._current_stop and prev_high >= self._current_stop:
                self._in_position = False
                return
            if self._current_tp and prev_low <= self._current_tp:
                self._in_position = False
                return

    def generate_signals(self, data: pd.DataFrame, idx: int) -> Optional[Signal]:
        warmup = self._warmup_bars()
        if idx < warmup:
            return None

        close = data["close"].iloc[idx]
        high = data["high"].iloc[idx]
        low = data["low"].iloc[idx]
        atr = data["atr"].iloc[idx]
        atr_pct = data["atr_pct"].iloc[idx]
        ema_fast = data["ema_fast"].iloc[idx]
        ema_slow = data["ema_slow"].iloc[idx]
        trend_slope = data["trend_slope"].iloc[idx]
        pivot_high = data["pivot_high"].iloc[idx]
        pivot_low = data["pivot_low"].iloc[idx]

        if pd.isna(atr) or atr <= 0:
            return None

        if not pd.isna(pivot_high):
            self._last_pivot_high = float(pivot_high)
            self._last_pivot_high_idx = idx
        if not pd.isna(pivot_low):
            self._last_pivot_low = float(pivot_low)
            self._last_pivot_low_idx = idx

        symbol = data.attrs.get("symbol", "ASSET")
        ts = data.index[idx]

        self._sync_position_state(data, idx)

        if self._in_position:
            bars_held = idx - self._entry_idx
            self._highest_since_entry = max(self._highest_since_entry, high)
            self._lowest_since_entry = min(self._lowest_since_entry, low)

            if bars_held >= self.params["max_hold_bars"]:
                self._in_position = False
                self._last_signal_bar = idx
                return Signal(
                    signal_type=SignalType.CLOSE,
                    symbol=symbol,
                    timestamp=ts,
                    price=close,
                    reason="time_exit",
                )

            trail_mult = self.params.get("trail_atr_mult", 0.0)
            if trail_mult and trail_mult > 0 and self._initial_risk > 0:
                if self._position_side == "long":
                    profit_r = (close - self._entry_price) / self._initial_risk
                else:
                    profit_r = (self._entry_price - close) / self._initial_risk

                if profit_r >= self.params["trail_activate_r"]:
                    self._trail_active = True

                if self._trail_active:
                    if self._position_side == "long":
                        new_stop = self._highest_since_entry - atr * trail_mult
                        if self.params["trail_floor_at_entry"]:
                            new_stop = max(new_stop, self._entry_price)
                        if new_stop > self._current_stop:
                            self._current_stop = new_stop
                            return Signal(
                                signal_type=SignalType.UPDATE_STOP,
                                symbol=symbol,
                                timestamp=ts,
                                price=close,
                                stop_loss=new_stop,
                                reason="trail_stop_update",
                            )
                    else:
                        new_stop = self._lowest_since_entry + atr * trail_mult
                        if self.params["trail_floor_at_entry"]:
                            new_stop = min(new_stop, self._entry_price)
                        if new_stop < self._current_stop:
                            self._current_stop = new_stop
                            return Signal(
                                signal_type=SignalType.UPDATE_STOP,
                                symbol=symbol,
                                timestamp=ts,
                                price=close,
                                stop_loss=new_stop,
                                reason="trail_stop_update",
                            )

            return None

        if idx - self._last_signal_bar < self.params["cooldown_bars"]:
            return None

        if atr_pct < self.params["min_atr_pct"] or atr_pct > self.params["max_atr_pct"]:
            self._reset_setup()
            return None

        long_ok = self.params["allow_long"]
        short_ok = self.params["allow_short"]

        if self.params.get("use_trend_filter", True):
            if pd.isna(ema_fast) or pd.isna(ema_slow) or pd.isna(trend_slope):
                self._reset_setup()
                return None

            slope_min = self.params["trend_slope_min"]
            long_ok = long_ok and close > ema_slow and ema_fast > ema_slow and trend_slope >= slope_min
            short_ok = short_ok and close < ema_slow and ema_fast < ema_slow and trend_slope <= -slope_min

            if not (long_ok or short_ok):
                self._reset_setup()
                return None

        if self._setup_state == "idle":
            breakout_buffer = atr * self.params["breakout_atr_mult"]

            if (
                long_ok
                and self._last_pivot_high is not None
                and idx - self._last_pivot_high_idx <= self.params["max_level_age"]
            ):
                level = self._last_pivot_high
                prev_close = data["close"].iloc[idx - 1]
                if prev_close <= level and close > level + breakout_buffer:
                    self._setup_state = "breakout"
                    self._setup_side = 1
                    self._setup_level = level
                    self._breakout_idx = idx
                    return None

            if (
                short_ok
                and self._last_pivot_low is not None
                and idx - self._last_pivot_low_idx <= self.params["max_level_age"]
            ):
                level = self._last_pivot_low
                prev_close = data["close"].iloc[idx - 1]
                if prev_close >= level and close < level - breakout_buffer:
                    self._setup_state = "breakout"
                    self._setup_side = -1
                    self._setup_level = level
                    self._breakout_idx = idx
                    return None

            return None

        if self._setup_state == "breakout":
            if idx - self._breakout_idx > self.params["retest_window"]:
                self._reset_setup()
                return None

            if self.params.get("use_trend_filter", True):
                if self._setup_side == 1 and not long_ok:
                    self._reset_setup()
                    return None
                if self._setup_side == -1 and not short_ok:
                    self._reset_setup()
                    return None

            retest_buffer = atr * self.params["retest_atr_mult"]
            close_buffer = atr * self.params["close_atr_mult"]
            rr_ratio = self.params["rr_ratio"]

            if self._setup_side == 1:
                if low <= self._setup_level + retest_buffer and close >= self._setup_level + close_buffer:
                    level = self._setup_level
                    breakout_bar = self._breakout_idx
                    stop_loss = min(level, low) - atr * self.params["stop_atr_mult"]
                    risk_dist = max(close - stop_loss, close * self.params["min_risk_pct"])
                    stop_loss = close - risk_dist
                    take_profit = close + risk_dist * rr_ratio if rr_ratio and rr_ratio > 0 else None

                    self._in_position = True
                    self._position_side = "long"
                    self._entry_idx = idx
                    self._entry_price = close
                    self._initial_risk = risk_dist
                    self._current_stop = stop_loss
                    self._current_tp = take_profit or 0.0
                    self._trail_active = False
                    self._highest_since_entry = high
                    self._lowest_since_entry = low
                    self._last_signal_bar = idx
                    self._reset_setup()

                    return Signal(
                        signal_type=SignalType.LONG,
                        symbol=symbol,
                        timestamp=ts,
                        price=close,
                        stop_loss=stop_loss,
                        take_profit=take_profit,
                        risk_pct=self.params["risk_per_trade"],
                        reason="breakout_retest_long",
                        metadata={"level": level, "breakout_bar": breakout_bar},
                    )

                return None

            if self._setup_side == -1:
                if high >= self._setup_level - retest_buffer and close <= self._setup_level - close_buffer:
                    level = self._setup_level
                    breakout_bar = self._breakout_idx
                    stop_loss = max(level, high) + atr * self.params["stop_atr_mult"]
                    risk_dist = max(stop_loss - close, close * self.params["min_risk_pct"])
                    stop_loss = close + risk_dist
                    take_profit = close - risk_dist * rr_ratio if rr_ratio and rr_ratio > 0 else None

                    self._in_position = True
                    self._position_side = "short"
                    self._entry_idx = idx
                    self._entry_price = close
                    self._initial_risk = risk_dist
                    self._current_stop = stop_loss
                    self._current_tp = take_profit or 0.0
                    self._trail_active = False
                    self._highest_since_entry = high
                    self._lowest_since_entry = low
                    self._last_signal_bar = idx
                    self._reset_setup()

                    return Signal(
                        signal_type=SignalType.SHORT,
                        symbol=symbol,
                        timestamp=ts,
                        price=close,
                        stop_loss=stop_loss,
                        take_profit=take_profit,
                        risk_pct=self.params["risk_per_trade"],
                        reason="breakout_retest_short",
                        metadata={"level": level, "breakout_bar": breakout_bar},
                    )

                return None

        return None
