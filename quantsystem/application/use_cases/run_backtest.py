"""Application use case: run a single strategy backtest."""

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, Optional, Protocol

from quantsystem.config import BacktestConfig, RiskEngineConfig
from quantsystem.domain.entities import Timeframe
from quantsystem.domain.services import BacktestEngine, BacktestResult, compute_metrics
from quantsystem.application.ports import MarketDataPort


class StrategyFactoryPort(Protocol):
    def create(self, name: str, params: Dict[str, Any] | None = None) -> Any:
        ...


@dataclass
class BacktestRunRequest:
    strategy_name: str
    symbol: str
    timeframe: str
    start_date: datetime
    end_date: datetime

    initial_capital: float = 100_000.0
    risk_per_trade: float = 0.01
    max_position_size: float = 0.2
    max_positions: int = 1
    max_leverage: float = 1.0

    commission_rate: float = 0.001
    min_commission: float = 0.0
    slippage_rate: float = 0.0005
    spread_rate: float = 0.0
    slippage_model: str = "fixed"
    slippage_volatility_multiplier: float = 0.0
    slippage_max_rate: float = 0.01

    execution_mode: str = "next_bar_open"
    enable_gap_protection: bool = False
    use_net_r_multiple: bool = False

    max_drawdown: float = 0.2
    daily_loss_limit: float = 0.05
    risk_engine_config: Optional[RiskEngineConfig] = None

    warmup_bars: int = 200
    strategy_params: Dict[str, Any] = field(default_factory=dict)


@dataclass
class BacktestRunResponse:
    request: BacktestRunRequest
    config: BacktestConfig
    result: BacktestResult
    metrics: Dict[str, Any]


class RunBacktestUseCase:
    """Application orchestration for backtest execution."""

    def __init__(self, market_data: MarketDataPort, strategy_factory: StrategyFactoryPort):
        self._market_data = market_data
        self._strategy_factory = strategy_factory

    def execute(self, request: BacktestRunRequest) -> BacktestRunResponse:
        timeframe = Timeframe.from_string(request.timeframe)

        config = BacktestConfig(
            symbol=request.symbol,
            timeframe=timeframe,
            start_date=_ensure_utc(request.start_date),
            end_date=_ensure_utc(request.end_date),
            initial_capital=request.initial_capital,
            risk_per_trade=request.risk_per_trade,
            max_position_size=request.max_position_size,
            max_positions=request.max_positions,
            max_leverage=request.max_leverage,
            commission_rate=request.commission_rate,
            min_commission=request.min_commission,
            slippage_rate=request.slippage_rate,
            spread_rate=request.spread_rate,
            slippage_model=request.slippage_model,
            slippage_volatility_multiplier=request.slippage_volatility_multiplier,
            slippage_max_rate=request.slippage_max_rate,
            execution_mode=request.execution_mode,
            enable_gap_protection=request.enable_gap_protection,
            use_net_r_multiple=request.use_net_r_multiple,
            max_drawdown=request.max_drawdown,
            daily_loss_limit=request.daily_loss_limit,
            risk_engine_config=request.risk_engine_config,
            warmup_bars=request.warmup_bars,
            strategy_params=request.strategy_params,
        )

        strategy = self._strategy_factory.create(request.strategy_name, request.strategy_params)

        data = self._market_data.get_candles(
            symbol=request.symbol,
            timeframe=timeframe.value,
            start=config.start_date,
            end=config.end_date,
        )

        if data.empty:
            raise ValueError(
                f"No market data found for {request.symbol} {timeframe.value} "
                f"between {config.start_date.isoformat()} and {config.end_date.isoformat()}"
            )

        data = data.copy()
        data.attrs["symbol"] = request.symbol

        engine = BacktestEngine(config)
        result = engine.run(strategy, data)

        metrics = compute_metrics(
            trades=result.trades,
            equity_curve=result.equity_curve,
            initial_capital=result.initial_capital,
            final_capital=result.final_capital,
            timeframe=request.timeframe,
        )

        return BacktestRunResponse(request=request, config=config, result=result, metrics=metrics)


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)
