"""Strategy C — Time-Series Momentum with Monotonic ATR Trailing Stop."""

from __future__ import annotations

import math
from typing import Any, Dict, Optional

import pandas as pd

from quantsystem.domain.entities import Signal, SignalType
from quantsystem.strategy.base import BaseStrategy
from quantsystem.strategy.builtin._microstructure_indicators import (
    compute_common_microstructure_indicators,
)


class TimeSeriesMomentum(BaseStrategy):
    """Donchian(50) breakout with EMA(50/200) trend filter and engine-managed ATR trailing SL."""

    default_params: Dict[str, Any] = {
        "atr_period": 14,
        "ema_fast_period": 50,
        "ema_slow_period": 200,
        "donchian_period": 50,
        "sl_atr_mult": 2.5,
        "trailing_atr_mult": 2.5,
        "allow_long": True,
        "allow_short": True,
    }

    def _init_strategy(self) -> None:
        self._cache_key: Optional[tuple] = None
        self._arrays: Dict[str, Any] = {}

    def calculate_indicators(self, data: pd.DataFrame) -> Dict[str, pd.Series]:
        return compute_common_microstructure_indicators(
            data=data,
            atr_period=int(self.params["atr_period"]),
            ema_fast_period=int(self.params["ema_fast_period"]),
            ema_slow_period=int(self.params["ema_slow_period"]),
            donchian_long_period=int(self.params["donchian_period"]),
        )

    def _bind_arrays(self, data: pd.DataFrame) -> Dict[str, Any]:
        key = (id(data), len(data))
        if self._cache_key != key:
            self._arrays = {
                "close": data["close"].to_numpy(dtype=float),
                "atr_14": data["atr_14"].to_numpy(dtype=float),
                "ema_50": data["ema_50"].to_numpy(dtype=float),
                "ema_200": data["ema_200"].to_numpy(dtype=float),
                "don_high": data["donchian_high_50"].to_numpy(dtype=float),
                "don_low": data["donchian_low_50"].to_numpy(dtype=float),
                "index": data.index,
                "symbol": str(data.attrs.get("symbol", "ASSET")),
            }
            self._cache_key = key
        return self._arrays

    def generate_signals(self, data: pd.DataFrame, idx: int) -> Optional[Signal]:
        arr = self._bind_arrays(data)
        close = float(arr["close"][idx])
        don_high_val = float(arr["don_high"][idx])
        don_low_val = float(arr["don_low"][idx])
        if not math.isfinite(don_high_val) or not math.isfinite(don_low_val):
            return None

        is_long_break = close > don_high_val
        is_short_break = close < don_low_val
        if not (is_long_break or is_short_break):
            return None

        atr_val = float(arr["atr_14"][idx])
        ema_50_val = float(arr["ema_50"][idx])
        ema_200_val = float(arr["ema_200"][idx])
        if (
            not math.isfinite(atr_val)
            or atr_val <= 0.0
            or not math.isfinite(ema_50_val)
            or not math.isfinite(ema_200_val)
        ):
            return None

        sl_dist = float(self.params["sl_atr_mult"]) * atr_val
        trailing_mult = float(self.params["trailing_atr_mult"])
        ts = arr["index"][idx]
        symbol = arr["symbol"]

        if bool(self.params.get("allow_long", True)) and is_long_break and ema_50_val > ema_200_val:
            return Signal(
                signal_type=SignalType.LONG,
                symbol=symbol,
                timestamp=ts,
                price=close,
                stop_loss=close - sl_dist,
                take_profit=None,
                strategy_name=self.name,
                reason="time_series_momentum_long",
                metadata={
                    "trailing_atr_mult": trailing_mult,
                    "atr_column": "atr_14",
                },
            )

        if bool(self.params.get("allow_short", True)) and is_short_break and ema_50_val < ema_200_val:
            return Signal(
                signal_type=SignalType.SHORT,
                symbol=symbol,
                timestamp=ts,
                price=close,
                stop_loss=close + sl_dist,
                take_profit=None,
                strategy_name=self.name,
                reason="time_series_momentum_short",
                metadata={
                    "trailing_atr_mult": trailing_mult,
                    "atr_column": "atr_14",
                },
            )

        return None
