"""Strategy B — Volatility Compression Breakout."""

from __future__ import annotations

import math
from typing import Any, Dict, Optional

import pandas as pd

from quantsystem.domain.entities import Signal, SignalType
from quantsystem.strategy.base import BaseStrategy
from quantsystem.strategy.builtin._microstructure_indicators import (
    compute_common_microstructure_indicators,
)


class VolatilityCompressionBreakout(BaseStrategy):
    """Breakout from compressed Bollinger Band Width with Donchian(20) and EMA trend alignment."""

    default_params: Dict[str, Any] = {
        "atr_period": 14,
        "ema_fast_period": 50,
        "ema_slow_period": 200,
        "bb_period": 20,
        "bb_std": 2.0,
        "bb_pct_window": 120,
        "bb_pct_threshold": 0.20,
        "body_atr_mult": 0.6,
        "donchian_period": 20,
        "sl_atr_mult": 1.5,
        "tp_atr_mult": 4.5,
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
            bb_period=int(self.params["bb_period"]),
            bb_std=float(self.params["bb_std"]),
            bb_pct_window=int(self.params["bb_pct_window"]),
            donchian_short_period=int(self.params["donchian_period"]),
        )

    def _bind_arrays(self, data: pd.DataFrame) -> Dict[str, Any]:
        key = (id(data), len(data))
        if self._cache_key != key:
            self._arrays = {
                "open": data["open"].to_numpy(dtype=float),
                "close": data["close"].to_numpy(dtype=float),
                "atr_14": data["atr_14"].to_numpy(dtype=float),
                "ema_50": data["ema_50"].to_numpy(dtype=float),
                "ema_200": data["ema_200"].to_numpy(dtype=float),
                "bb_pct": data["bb_width_pct_rank_prev"].to_numpy(dtype=float),
                "don_high": data["donchian_high_20"].to_numpy(dtype=float),
                "don_low": data["donchian_low_20"].to_numpy(dtype=float),
                "index": data.index,
                "symbol": str(data.attrs.get("symbol", "ASSET")),
            }
            self._cache_key = key
        return self._arrays

    def generate_signals(self, data: pd.DataFrame, idx: int) -> Optional[Signal]:
        arr = self._bind_arrays(data)
        bb_pct_prev = float(arr["bb_pct"][idx])
        if not math.isfinite(bb_pct_prev) or bb_pct_prev >= float(self.params["bb_pct_threshold"]):
            return None

        atr_val = float(arr["atr_14"][idx])
        if not math.isfinite(atr_val) or atr_val <= 0.0:
            return None

        open_ = float(arr["open"][idx])
        close = float(arr["close"][idx])
        if abs(close - open_) <= float(self.params["body_atr_mult"]) * atr_val:
            return None

        ema_50_val = float(arr["ema_50"][idx])
        ema_200_val = float(arr["ema_200"][idx])
        don_high_val = float(arr["don_high"][idx])
        don_low_val = float(arr["don_low"][idx])
        if (
            not math.isfinite(ema_50_val)
            or not math.isfinite(ema_200_val)
            or not math.isfinite(don_high_val)
            or not math.isfinite(don_low_val)
        ):
            return None

        sl_dist = float(self.params["sl_atr_mult"]) * atr_val
        tp_dist = float(self.params["tp_atr_mult"]) * atr_val
        ts = arr["index"][idx]
        symbol = arr["symbol"]

        if bool(self.params.get("allow_long", True)) and close > don_high_val and ema_50_val > ema_200_val:
            return Signal(
                signal_type=SignalType.LONG,
                symbol=symbol,
                timestamp=ts,
                price=close,
                stop_loss=close - sl_dist,
                take_profit=close + tp_dist,
                strategy_name=self.name,
                reason="volatility_compression_breakout_long",
                metadata={"bb_width_pct_rank_prev": bb_pct_prev},
            )

        if bool(self.params.get("allow_short", True)) and close < don_low_val and ema_50_val < ema_200_val:
            return Signal(
                signal_type=SignalType.SHORT,
                symbol=symbol,
                timestamp=ts,
                price=close,
                stop_loss=close + sl_dist,
                take_profit=close - tp_dist,
                strategy_name=self.name,
                reason="volatility_compression_breakout_short",
                metadata={"bb_width_pct_rank_prev": bb_pct_prev},
            )

        return None
