"""Configuration dataclasses."""

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Dict, Any

from quantsystem.domain.entities.candle import Timeframe


class TradingMode(Enum):
    BACKTEST = "backtest"
    PAPER = "paper"
    LIVE = "live"


@dataclass
class BacktestConfig:
    """Configuration for a backtest or paper/live session."""

    symbol: str
    timeframe: Timeframe
    start_date: datetime
    end_date: datetime

    # Capital
    initial_capital: float = 100_000.0
    risk_per_trade: float = 0.01
    max_position_size: float = 0.2
    max_positions: int = 1

    # Leverage
    max_leverage: float = 1.0

    # Costs
    commission_rate: float = 0.001
    min_commission: float = 0.0
    slippage_rate: float = 0.0005
    slippage_model: str = "fixed"
    slippage_volatility_multiplier: float = 0.0
    slippage_max_rate: float = 0.01

    # Execution
    execution_mode: str = "next_bar_open"

    # Risk limits
    max_drawdown: float = 0.2
    daily_loss_limit: float = 0.05

    # Warmup
    warmup_bars: int = 200

    # Extra strategy params
    strategy_params: Dict[str, Any] = field(default_factory=dict)

    def __post_init__(self):
        if not isinstance(self.timeframe, Timeframe):
            raise TypeError("timeframe must be a Timeframe enum value")
        if self.start_date >= self.end_date:
            raise ValueError("start_date must be earlier than end_date")
        if self.initial_capital <= 0:
            raise ValueError("initial_capital must be positive")
        if not 0 < self.risk_per_trade <= 1:
            raise ValueError("risk_per_trade must be between 0 and 1")
        if not 0 < self.max_position_size <= 1:
            raise ValueError("max_position_size must be between 0 and 1")
        if self.max_positions < 1:
            raise ValueError("max_positions must be >= 1")
        if self.max_leverage < 1:
            raise ValueError("max_leverage must be >= 1")
        if not 0 <= self.commission_rate < 1:
            raise ValueError("commission_rate must be between 0 and 1")
        if self.min_commission < 0:
            raise ValueError("min_commission must be >= 0")
        if not 0 <= self.slippage_rate < 1:
            raise ValueError("slippage_rate must be between 0 and 1")
        if self.slippage_model not in {"fixed", "volatility_scaled"}:
            raise ValueError("slippage_model must be one of: fixed, volatility_scaled")
        if self.slippage_volatility_multiplier < 0:
            raise ValueError("slippage_volatility_multiplier must be >= 0")
        if not 0 <= self.slippage_max_rate < 1:
            raise ValueError("slippage_max_rate must be between 0 and 1")
        if self.execution_mode not in {"next_bar_open", "next_bar_vwap", "on_close"}:
            raise ValueError("execution_mode must be one of: next_bar_open, next_bar_vwap, on_close")
        if not 0 < self.max_drawdown < 1:
            raise ValueError("max_drawdown must be between 0 and 1")
        if not 0 < self.daily_loss_limit < 1:
            raise ValueError("daily_loss_limit must be between 0 and 1")
        if self.warmup_bars < 0:
            raise ValueError("warmup_bars must be >= 0")


