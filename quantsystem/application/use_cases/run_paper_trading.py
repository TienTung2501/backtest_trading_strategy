"""Application use case: run paper trading simulation with execution receipts."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Dict, List

from quantsystem.application.ports import ExecutionIntent, ExecutionPort, ExecutionReceipt
from quantsystem.application.use_cases.run_backtest import (
    BacktestRunRequest,
    BacktestRunResponse,
    RunBacktestUseCase,
)


@dataclass
class PaperTradingRunRequest:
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

    max_drawdown: float = 0.2
    daily_loss_limit: float = 0.05

    warmup_bars: int = 200
    strategy_params: Dict[str, Any] = field(default_factory=dict)


@dataclass
class PaperTradingRunResponse:
    request: PaperTradingRunRequest
    backtest: BacktestRunResponse
    execution_receipts: List[ExecutionReceipt]
    execution_summary: Dict[str, Any]


class RunPaperTradingUseCase:
    """Replay historical bars and emit simulated execution receipts."""

    def __init__(self, backtest_use_case: RunBacktestUseCase, execution_adapter: ExecutionPort):
        self._backtest = backtest_use_case
        self._execution = execution_adapter

    def execute(self, request: PaperTradingRunRequest) -> PaperTradingRunResponse:
        backtest_request = BacktestRunRequest(
            strategy_name=request.strategy_name,
            symbol=request.symbol,
            timeframe=request.timeframe,
            start_date=request.start_date,
            end_date=request.end_date,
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
            max_drawdown=request.max_drawdown,
            daily_loss_limit=request.daily_loss_limit,
            warmup_bars=request.warmup_bars,
            strategy_params=request.strategy_params,
        )
        backtest_response = self._backtest.execute(backtest_request)

        receipts: List[ExecutionReceipt] = []
        for trade in backtest_response.result.trades:
            entry_side = "buy" if trade.direction == "long" else "sell"
            entry_intent = ExecutionIntent(
                symbol=trade.symbol,
                side=entry_side,
                quantity=trade.entry_size,
                reference_price=trade.entry_price,
                stop_loss=trade.initial_stop_loss,
                take_profit=trade.initial_take_profit,
                timestamp=trade.entry_time,
                metadata={"phase": "entry", "trade_id": trade.trade_id},
            )
            receipts.append(self._execution.execute(entry_intent))

            if trade.exit_time is not None and trade.exit_price is not None:
                exit_side = "sell" if trade.direction == "long" else "buy"
                exit_intent = ExecutionIntent(
                    symbol=trade.symbol,
                    side=exit_side,
                    quantity=trade.entry_size,
                    reference_price=trade.exit_price,
                    timestamp=trade.exit_time,
                    metadata={
                        "phase": "exit",
                        "trade_id": trade.trade_id,
                        "exit_reason": trade.exit_reason,
                    },
                )
                receipts.append(self._execution.execute(exit_intent))

        summary = _build_execution_summary(receipts)

        return PaperTradingRunResponse(
            request=request,
            backtest=backtest_response,
            execution_receipts=receipts,
            execution_summary=summary,
        )


def _build_execution_summary(receipts: List[ExecutionReceipt]) -> Dict[str, Any]:
    if not receipts:
        return {"execution_count": 0, "filled_count": 0, "simulated_count": 0}

    filled = sum(1 for r in receipts if r.status.lower() == "filled")
    simulated = sum(1 for r in receipts if r.status.lower() == "simulated")

    return {
        "execution_count": len(receipts),
        "filled_count": filled,
        "simulated_count": simulated,
    }
