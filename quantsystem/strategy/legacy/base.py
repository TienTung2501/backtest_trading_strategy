"""Legacy strategy compatibility base.

This module intentionally avoids redefining domain models.
Legacy strategies should use canonical entities from the domain layer.
"""

from typing import Any, Dict, Optional, Tuple

import pandas as pd

from quantsystem.domain.entities import Signal, SignalType, TradeRecord
from quantsystem.strategy.base import BaseStrategy as ModernBaseStrategy

DEFAULT_STOP_LOSS_PCT: float = 0.05
DEFAULT_RISK_REWARD_RATIO: float = 2.0
DEFAULT_TRAILING_STOP_PCT: float = 0.05
MIN_WARMUP_BARS: int = 100
TRADING_DAYS_PER_YEAR: int = 252

Trade = TradeRecord
Position = Any


class BaseStrategy(ModernBaseStrategy):
    """Compatibility base for legacy strategy implementations."""

    default_params: Dict[str, Any] = {
        "risk_per_trade": 0.05,
        "max_position_pct": 0.20,
        "use_stops": True,
        "use_trailing_stop": False,
        "trailing_stop_pct": DEFAULT_TRAILING_STOP_PCT,
    }

    def calculate_stop_loss(self, data: pd.DataFrame, idx: int, direction: str) -> float:
        current_price = data["close"].iloc[idx]
        if direction == "long":
            return current_price * (1 - DEFAULT_STOP_LOSS_PCT)
        return current_price * (1 + DEFAULT_STOP_LOSS_PCT)

    def calculate_take_profit(
        self,
        data: pd.DataFrame,
        idx: int,
        direction: str,
        stop_loss: float,
    ) -> Optional[float]:
        entry = data["close"].iloc[idx]
        risk = abs(entry - stop_loss)
        if direction == "long":
            return entry + risk * DEFAULT_RISK_REWARD_RATIO
        return entry - risk * DEFAULT_RISK_REWARD_RATIO

    def should_close_position(self, data: pd.DataFrame, idx: int, position: Any) -> Tuple[bool, str]:
        current_low = data["low"].iloc[idx]
        current_high = data["high"].iloc[idx]

        stop_loss = getattr(position, "stop_loss", None)
        take_profit = getattr(position, "take_profit", None)
        direction = getattr(position, "direction", "long")

        if stop_loss is not None:
            if direction == "long" and current_low <= stop_loss:
                return True, "Stop Loss"
            if direction == "short" and current_high >= stop_loss:
                return True, "Stop Loss"

        if take_profit is not None:
            if direction == "long" and current_high >= take_profit:
                return True, "Take Profit"
            if direction == "short" and current_low <= take_profit:
                return True, "Take Profit"

        return False, ""

    def update_trailing_stop(self, position: Any, current_price: float) -> None:
        if not self.params.get("use_trailing_stop", False):
            return

        trail_pct = self.params.get("trailing_stop_pct", DEFAULT_TRAILING_STOP_PCT)
        direction = getattr(position, "direction", "long")
        current_trailing = getattr(position, "trailing_stop", None)

        if direction == "long":
            new_stop = current_price * (1 - trail_pct)
            if current_trailing is None or new_stop > current_trailing:
                setattr(position, "trailing_stop", new_stop)
                setattr(position, "stop_loss", new_stop)
        else:
            new_stop = current_price * (1 + trail_pct)
            if current_trailing is None or new_stop < current_trailing:
                setattr(position, "trailing_stop", new_stop)
                setattr(position, "stop_loss", new_stop)

    def get_param(self, key: str, default: Any = None) -> Any:
        return self.params.get(key, default)

    def set_param(self, key: str, value: Any) -> None:
        self.params[key] = value
