"""
V8 Trend Rider â€” Long-Only Trend Following with Trailing Stop.

Entry: EMA200 rising + Donchian(10) breakout + impulse bar.
Exit:  2-ATR initial stop, 3-ATR trailing stop (activates after 1R profit).
"""

import pandas as pd
from typing import Dict, Optional, Any

from quantsystem.domain.entities import Signal, SignalType
from quantsystem.strategy.base import BaseStrategy


class TrendRider(BaseStrategy):
    """Long-only trend rider with ATR trailing stop."""

    default_params: Dict[str, Any] = {
        "ema_trend": 200,
        "donchian_period": 10,
        "min_body_atr": 0.3,
        "atr_period": 14,
        "atr_stop_mult": 2.0,
        "trail_atr_mult": 3.0,
        "trail_activate_r": 1.0,
        "min_atr_pct": 0.003,
        "max_atr_pct": 0.06,
        "cooldown_bars": 5,
        "risk_per_trade": 0.015,
        "slope_bars": 20,
        "allow_long": True,
        "allow_short": False,
    }

    def _init_strategy(self):
        self._last_signal_bar = -999
        self._in_position = False
        self._entry_price = 0.0
        self._initial_risk = 0.0
        self._trail_stop = 0.0
        self._highest_since_entry = 0.0

    def calculate_indicators(self, data: pd.DataFrame) -> Dict[str, pd.Series]:
        close = data["close"]
        high = data["high"]
        low = data["low"]

        ema_trend = close.ewm(span=self.params["ema_trend"], adjust=False).mean()

        tr1 = high - low
        tr2 = (high - close.shift(1)).abs()
        tr3 = (low - close.shift(1)).abs()
        tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
        atr = tr.rolling(self.params["atr_period"]).mean()
        atr_pct = atr / close

        don_high = high.rolling(self.params["donchian_period"]).max()

        return {
            "ema_trend": ema_trend,
            "atr": atr,
            "atr_pct": atr_pct,
            "don_high": don_high,
        }

    def generate_signals(self, data: pd.DataFrame, idx: int) -> Optional[Signal]:
        warmup = self.params["ema_trend"] + 10
        if idx < warmup:
            return None

        close = data["close"].iloc[idx]
        high = data["high"].iloc[idx]
        atr = data["atr"].iloc[idx]

        if pd.isna(atr):
            return None

        # â”€â”€ TRAILING STOP MANAGEMENT â”€â”€
        if self._in_position:
            prev_low = data["low"].iloc[idx - 1]
            if prev_low <= self._trail_stop:
                self._in_position = False
            else:
                self._highest_since_entry = max(self._highest_since_entry, high)
                profit_r = (
                    (close - self._entry_price) / self._initial_risk
                    if self._initial_risk > 0
                    else 0
                )
                if profit_r >= self.params["trail_activate_r"]:
                    new_trail = self._highest_since_entry - atr * self.params["trail_atr_mult"]
                    new_trail = max(new_trail, self._entry_price)
                    if new_trail > self._trail_stop:
                        self._trail_stop = new_trail
                        symbol = data.attrs.get("symbol", "ASSET")
                        return Signal(
                            signal_type=SignalType.UPDATE_STOP,
                            symbol=symbol,
                            timestamp=data.index[idx],
                            price=close,
                            stop_loss=self._trail_stop,
                        )
                return None

        # â”€â”€ ENTRY LOGIC â”€â”€
        open_ = data["open"].iloc[idx]
        ema_trend = data["ema_trend"].iloc[idx]
        atr_pct = data["atr_pct"].iloc[idx]
        prev_don_high = data["don_high"].iloc[idx - 1]

        if pd.isna(ema_trend) or pd.isna(prev_don_high):
            return None

        if atr_pct < self.params["min_atr_pct"] or atr_pct > self.params["max_atr_pct"]:
            return None

        if idx - self._last_signal_bar < self.params["cooldown_bars"]:
            return None

        slope_bars = self.params["slope_bars"]
        ema_prev = data["ema_trend"].iloc[idx - slope_bars]
        if pd.isna(ema_prev) or ema_trend <= ema_prev:
            return None

        symbol = data.attrs.get("symbol", "ASSET")
        body = abs(close - open_)
        min_body = atr * self.params["min_body_atr"]

        if (
            close > ema_trend
            and high > prev_don_high
            and close > open_
            and body >= min_body
        ):
            stop_loss = close - atr * self.params["atr_stop_mult"]
            risk_dist = max(close - stop_loss, close * 0.002)

            self._in_position = True
            self._entry_price = close
            self._initial_risk = risk_dist
            self._trail_stop = stop_loss
            self._highest_since_entry = high

            self._last_signal_bar = idx
            return Signal(
                signal_type=SignalType.LONG,
                symbol=symbol,
                timestamp=data.index[idx],
                price=close,
                stop_loss=stop_loss,
                take_profit=None,
                risk_pct=self.params["risk_per_trade"],
                reason="Momentum breakout long (trail)",
            )

        return None


