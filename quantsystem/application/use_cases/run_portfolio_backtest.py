"""Application use case: run a weighted multi-asset portfolio backtest."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Dict, List

import pandas as pd

from quantsystem.application.use_cases.run_backtest import (
    BacktestRunRequest,
    BacktestRunResponse,
    RunBacktestUseCase,
)
from quantsystem.domain.entities import TradeRecord
from quantsystem.domain.services import BacktestResult, compute_metrics


@dataclass
class PortfolioLegRequest:
    leg_id: str
    strategy_name: str
    symbol: str
    timeframe: str
    weight: float = 1.0
    strategy_params: Dict[str, Any] = field(default_factory=dict)


@dataclass
class PortfolioRunRequest:
    start_date: datetime
    end_date: datetime
    initial_capital: float

    commission_rate: float = 0.001
    slippage_rate: float = 0.0005
    risk_per_trade: float = 0.01
    max_position_size: float = 0.2
    max_positions: int = 1
    max_leverage: float = 1.0
    max_drawdown: float = 0.2
    daily_loss_limit: float = 0.05
    warmup_bars: int = 200

    legs: List[PortfolioLegRequest] = field(default_factory=list)


@dataclass
class PortfolioLegResult:
    leg_id: str
    weight: float
    request: PortfolioLegRequest
    response: BacktestRunResponse


@dataclass
class PortfolioRunResponse:
    request: PortfolioRunRequest
    result: BacktestResult
    metrics: Dict[str, Any]
    legs: List[PortfolioLegResult]


class RunPortfolioBacktestUseCase:
    """Run weighted portfolio by orchestrating single-strategy backtests per leg."""

    def __init__(self, single_run_use_case: RunBacktestUseCase):
        self._single = single_run_use_case

    def execute(self, request: PortfolioRunRequest) -> PortfolioRunResponse:
        if not request.legs:
            raise ValueError("Portfolio requires at least one leg")

        normalized_legs = _normalize_weights(request.legs)

        leg_results: List[PortfolioLegResult] = []
        for leg, weight in normalized_legs:
            leg_request = BacktestRunRequest(
                strategy_name=leg.strategy_name,
                symbol=leg.symbol,
                timeframe=leg.timeframe,
                start_date=request.start_date,
                end_date=request.end_date,
                initial_capital=request.initial_capital * weight,
                commission_rate=request.commission_rate,
                slippage_rate=request.slippage_rate,
                risk_per_trade=request.risk_per_trade,
                max_position_size=request.max_position_size,
                max_positions=request.max_positions,
                max_leverage=request.max_leverage,
                max_drawdown=request.max_drawdown,
                daily_loss_limit=request.daily_loss_limit,
                warmup_bars=request.warmup_bars,
                strategy_params=leg.strategy_params,
            )
            leg_response = self._single.execute(leg_request)
            leg_results.append(
                PortfolioLegResult(
                    leg_id=leg.leg_id,
                    weight=weight,
                    request=leg,
                    response=leg_response,
                )
            )

        portfolio_equity = _combine_equity_curves(leg_results)
        drawdown = _drawdown_curve(portfolio_equity)

        merged_trades = _merge_trades(leg_results)
        final_capital = sum(leg.response.result.final_capital for leg in leg_results)

        result = BacktestResult(
            strategy_name="PortfolioBacktest",
            symbol="MULTI_ASSET",
            timeframe="mixed",
            start_date=request.start_date,
            end_date=request.end_date,
            initial_capital=request.initial_capital,
            final_capital=final_capital,
            trades=merged_trades,
            equity_curve=portfolio_equity,
            drawdown_curve=drawdown,
        )

        metrics = compute_metrics(
            trades=result.trades,
            equity_curve=result.equity_curve,
            initial_capital=result.initial_capital,
            final_capital=result.final_capital,
        )

        return PortfolioRunResponse(
            request=request,
            result=result,
            metrics=metrics,
            legs=leg_results,
        )


def _normalize_weights(legs: List[PortfolioLegRequest]) -> List[tuple[PortfolioLegRequest, float]]:
    positive = [(leg, float(leg.weight)) for leg in legs if leg.weight > 0]
    if not positive:
        raise ValueError("All portfolio leg weights are zero or negative")
    total = sum(weight for _, weight in positive)
    return [(leg, weight / total) for leg, weight in positive]


def _combine_equity_curves(legs: List[PortfolioLegResult]) -> pd.Series:
    curves: List[tuple[pd.Series, float]] = []
    for leg in legs:
        curve = leg.response.result.equity_curve
        if curve is None or len(curve) == 0:
            continue
        curves.append((curve.sort_index(), leg.response.result.initial_capital))

    if not curves:
        return pd.Series(dtype=float)

    combined_index = curves[0][0].index
    for curve, _ in curves[1:]:
        combined_index = combined_index.union(curve.index)
    combined_index = combined_index.sort_values()

    total = pd.Series(0.0, index=combined_index)
    for curve, initial_capital in curves:
        aligned = curve.reindex(combined_index).ffill().fillna(initial_capital)
        total = total.add(aligned, fill_value=0.0)

    return total


def _drawdown_curve(equity_curve: pd.Series | None) -> pd.Series | None:
    if equity_curve is None or len(equity_curve) == 0:
        return None
    peak = equity_curve.cummax()
    return (equity_curve - peak) / peak


def _merge_trades(legs: List[PortfolioLegResult]) -> List[TradeRecord]:
    merged: List[TradeRecord] = []
    for leg in legs:
        merged.extend(leg.response.result.trades)

    merged = sorted(merged, key=lambda t: t.entry_time)

    out: List[TradeRecord] = []
    for i, trade in enumerate(merged, start=1):
        out.append(
            TradeRecord(
                trade_id=i,
                symbol=trade.symbol,
                direction=trade.direction,
                entry_time=trade.entry_time,
                entry_price=trade.entry_price,
                entry_size=trade.entry_size,
                exit_time=trade.exit_time,
                exit_price=trade.exit_price,
                exit_reason=trade.exit_reason,
                initial_stop_loss=trade.initial_stop_loss,
                initial_take_profit=trade.initial_take_profit,
                final_stop_loss=trade.final_stop_loss,
                pnl=trade.pnl,
                pnl_percent=trade.pnl_percent,
                r_multiple=trade.r_multiple,
                mae=trade.mae,
                mfe=trade.mfe,
                commission=trade.commission,
                bars_held=trade.bars_held,
            )
        )
    return out
