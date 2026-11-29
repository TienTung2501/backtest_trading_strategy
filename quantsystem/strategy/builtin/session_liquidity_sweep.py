"""Strategy A — Session Liquidity Sweep (Microstructure Edge)."""

from __future__ import annotations

import math
from datetime import date, timezone
from typing import Any, Dict, Optional, Set

import numpy as np
import pandas as pd

from quantsystem.domain.entities import Signal, SignalType
from quantsystem.strategy.base import BaseStrategy
from quantsystem.strategy.builtin._microstructure_indicators import (
    compute_asia_session_levels,
    compute_common_microstructure_indicators,
    ensure_utc_index,
)


class SessionLiquiditySweep(BaseStrategy):
    """Session Liquidity Sweep around UTC Asia High/Low with One-Bullet daily rule."""

    default_params: Dict[str, Any] = {
        "asia_start_hour": 0,
        "asia_end_hour": 7,
        "session_start_hour": 8,
        "session_end_hour": 16,
        "sweep_buf": 0.20,
        "sl_buf": 0.25,
        "tp_r": 2.2,
        "use_partial_tp": False,
        "partial_tp_r": 1.5,
        "partial_tp_fraction": 0.5,
        "atr_period": 14,
        "ema_fast_period": 50,
        "ema_slow_period": 200,
        "allow_long": True,
        "allow_short": True,
    }

    def _init_strategy(self) -> None:
        self._used_high_dates: Set[date] = set()
        self._used_low_dates: Set[date] = set()
        self._cache_key: Optional[tuple] = None
        self._arrays: Dict[str, Any] = {}

    def calculate_indicators(self, data: pd.DataFrame) -> Dict[str, pd.Series]:
        indicators = compute_common_microstructure_indicators(
            data=data,
            atr_period=int(self.params["atr_period"]),
            ema_fast_period=int(self.params["ema_fast_period"]),
            ema_slow_period=int(self.params["ema_slow_period"]),
        )
        asia_high, asia_low = compute_asia_session_levels(
            data=data,
            asia_start_hour=int(self.params["asia_start_hour"]),
            asia_end_hour=int(self.params["asia_end_hour"]),
        )
        indicators["asia_high"] = asia_high
        indicators["asia_low"] = asia_low
        return indicators

    def on_signal_rejected(self, signal: Signal, reason: str) -> None:
        """Refund One-Bullet quota if engine rejects entry (gap/CB/max_positions)."""
        meta = signal.metadata if isinstance(signal.metadata, dict) else {}
        side = meta.get("sweep_side")
        raw_date = meta.get("utc_date")
        if not side or not raw_date:
            return
        try:
            utc_day = date.fromisoformat(str(raw_date))
        except ValueError:
            return
        if side == "asia_high":
            self._used_high_dates.discard(utc_day)
        elif side == "asia_low":
            self._used_low_dates.discard(utc_day)

    def _bind_arrays(self, data: pd.DataFrame) -> Dict[str, Any]:
        key = (id(data), len(data))
        if self._cache_key != key:
            utc_index = ensure_utc_index(data.index)
            self._arrays = {
                "high": data["high"].to_numpy(dtype=float),
                "low": data["low"].to_numpy(dtype=float),
                "close": data["close"].to_numpy(dtype=float),
                "atr_14": data["atr_14"].to_numpy(dtype=float),
                "ema_200": data["ema_200"].to_numpy(dtype=float),
                "asia_high": data["asia_high"].to_numpy(dtype=float),
                "asia_low": data["asia_low"].to_numpy(dtype=float),
                "minutes": (utc_index.hour * 60 + utc_index.minute).to_numpy(dtype=np.int32),
                "utc_dates": utc_index.date,
                "index": data.index,
                "symbol": str(data.attrs.get("symbol", "ASSET")),
                "start_min": int(self.params["session_start_hour"]) * 60,
                "end_min": int(self.params["session_end_hour"]) * 60,
            }
            self._cache_key = key
        return self._arrays

    def generate_signals(self, data: pd.DataFrame, idx: int) -> Optional[Signal]:
        arr = self._bind_arrays(data)
        minutes = int(arr["minutes"][idx])
        if not (arr["start_min"] <= minutes <= arr["end_min"]):
            return None

        atr_val = float(arr["atr_14"][idx])
        ema_200_val = float(arr["ema_200"][idx])
        asia_high_val = float(arr["asia_high"][idx])
        asia_low_val = float(arr["asia_low"][idx])
        if (
            not math.isfinite(atr_val)
            or atr_val <= 0.0
            or not math.isfinite(ema_200_val)
            or not math.isfinite(asia_high_val)
            or not math.isfinite(asia_low_val)
        ):
            return None

        high = float(arr["high"][idx])
        low = float(arr["low"][idx])
        close = float(arr["close"][idx])

        sweep_buf = float(self.params["sweep_buf"])
        sl_buf = float(self.params["sl_buf"])
        tp_r = float(self.params["tp_r"])
        utc_day = arr["utc_dates"][idx]
        ts = arr["index"][idx]
        symbol = arr["symbol"]

        # Short setup: sweep above Asia_High + buffer, close back inside, trend filter Close < EMA200.
        if (
            bool(self.params.get("allow_short", True))
            and utc_day not in self._used_high_dates
            and high >= asia_high_val + (sweep_buf * atr_val)
            and close < asia_high_val
            and close < ema_200_val
        ):
            stop_loss = high + (sl_buf * atr_val)
            risk_dist = stop_loss - close
            if risk_dist > 0.0:
                take_profit = close - (tp_r * risk_dist)
                self._used_high_dates.add(utc_day)
                return Signal(
                    signal_type=SignalType.SHORT,
                    symbol=symbol,
                    timestamp=ts,
                    price=close,
                    stop_loss=stop_loss,
                    take_profit=take_profit,
                    strategy_name=self.name,
                    reason="session_liquidity_sweep_short",
                    metadata=self._build_metadata("asia_high", utc_day, asia_high_val),
                )

        # Long setup: symmetric sweep below Asia_Low - buffer, close back inside, Close > EMA200.
        if (
            bool(self.params.get("allow_long", True))
            and utc_day not in self._used_low_dates
            and low <= asia_low_val - (sweep_buf * atr_val)
            and close > asia_low_val
            and close > ema_200_val
        ):
            stop_loss = low - (sl_buf * atr_val)
            risk_dist = close - stop_loss
            if risk_dist > 0.0:
                take_profit = close + (tp_r * risk_dist)
                self._used_low_dates.add(utc_day)
                return Signal(
                    signal_type=SignalType.LONG,
                    symbol=symbol,
                    timestamp=ts,
                    price=close,
                    stop_loss=stop_loss,
                    take_profit=take_profit,
                    strategy_name=self.name,
                    reason="session_liquidity_sweep_long",
                    metadata=self._build_metadata("asia_low", utc_day, asia_low_val),
                )

        return None

    def _build_metadata(self, sweep_side: str, utc_day: date, level: float) -> Dict[str, Any]:
        meta: Dict[str, Any] = {
            "sweep_side": sweep_side,
            "utc_date": utc_day.isoformat(),
            "asia_level": level,
        }
        if bool(self.params.get("use_partial_tp", False)):
            meta["partial_tp_r"] = float(self.params.get("partial_tp_r", 1.5))
            meta["partial_tp_fraction"] = float(self.params.get("partial_tp_fraction", 0.5))
            meta["move_sl_to_be_on_partial"] = True
        return meta
