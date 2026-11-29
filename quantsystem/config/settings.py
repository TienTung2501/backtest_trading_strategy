"""Configuration dataclasses."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, Dict, Optional

from quantsystem.domain.entities.candle import Timeframe


class TradingMode(Enum):
    BACKTEST = "backtest"
    PAPER = "paper"
    LIVE = "live"


class RiskMode(Enum):
    """Supported position sizing modes for the 3-layer Risk Engine."""

    FIXED = "fixed"
    QUARTER_KELLY = "quarter_kelly"

    @classmethod
    def from_string(cls, value: str) -> "RiskMode":
        normalized = str(value or "").strip().lower().replace("-", "_")
        for mode in cls:
            if mode.value == normalized:
                return mode
        raise ValueError(f"Unknown risk mode: {value}. Supported: fixed, quarter_kelly")


@dataclass(frozen=True)
class RiskEngineConfig:
    """Configuration for the 3-layer Risk Engine (Sizer + DD Throttle + Daily CB)."""

    mode: RiskMode = RiskMode.FIXED

    # Layer 1: Position Sizer
    base_risk_pct: float = 0.01
    cold_start_trades: int = 25
    cold_start_risk_pct: float = 0.005
    kelly_window: int = 50
    kelly_fraction: float = 0.25
    min_risk_pct: float = 0.0025
    max_risk_pct: float = 0.0125

    # Layer 2: Drawdown Throttling
    dd_throttle_tier1: float = 0.05
    dd_throttle_tier2: float = 0.10

    # Layer 3: Daily Circuit Breaker (UTC day)
    daily_loss_limit_pct: float = 0.025

    def __post_init__(self) -> None:
        if not isinstance(self.mode, RiskMode):
            raise TypeError("mode must be a RiskMode enum value")
        if not 0 < self.min_risk_pct <= self.max_risk_pct <= 1.0:
            raise ValueError("min_risk_pct and max_risk_pct must satisfy 0 < min <= max <= 1")
        if not 0 < self.base_risk_pct <= 1.0:
            raise ValueError("base_risk_pct must be in (0, 1]")
        if self.cold_start_trades < 0:
            raise ValueError("cold_start_trades must be >= 0")
        if not 0 < self.cold_start_risk_pct <= 1.0:
            raise ValueError("cold_start_risk_pct must be in (0, 1]")
        if self.kelly_window < 1:
            raise ValueError("kelly_window must be >= 1")
        if not 0 < self.kelly_fraction <= 1.0:
            raise ValueError("kelly_fraction must be in (0, 1]")
        if not 0 < self.dd_throttle_tier1 < self.dd_throttle_tier2 < 1.0:
            raise ValueError("dd_throttle_tier1 and dd_throttle_tier2 must satisfy 0 < tier1 < tier2 < 1")
        if not 0 < self.daily_loss_limit_pct < 1.0:
            raise ValueError("daily_loss_limit_pct must be in (0, 1)")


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
    spread_rate: float = 0.0
    slippage_model: str = "fixed"
    slippage_volatility_multiplier: float = 0.0
    slippage_max_rate: float = 0.01

    # Execution
    execution_mode: str = "next_bar_open"
    enable_gap_protection: bool = False
    use_net_r_multiple: bool = False
    trade_start_date: Optional[datetime] = None

    # Risk limits
    max_drawdown: float = 0.2
    daily_loss_limit: float = 0.05
    risk_engine_config: Optional[RiskEngineConfig] = None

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
        if not 0 <= self.spread_rate < 1:
            raise ValueError("spread_rate must be between 0 and 1")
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
        if self.risk_engine_config is not None and not isinstance(self.risk_engine_config, RiskEngineConfig):
            raise TypeError("risk_engine_config must be a RiskEngineConfig instance or None")
        if self.warmup_bars < 0:
            raise ValueError("warmup_bars must be >= 0")


