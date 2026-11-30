"""Application use case: run a weighted multi-asset portfolio backtest."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Dict, List, Tuple

import numpy as np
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
    min_commission: float = 0.0
    slippage_rate: float = 0.0005
    spread_rate: float = 0.0
    slippage_model: str = "fixed"
    slippage_volatility_multiplier: float = 0.0
    slippage_max_rate: float = 0.01

    execution_mode: str = "next_bar_open"

    risk_per_trade: float = 0.01
    max_position_size: float = 0.2
    max_positions: int = 1
    max_leverage: float = 1.0
    max_drawdown: float = 0.2
    daily_loss_limit: float = 0.05
    warmup_bars: int = 200

    rebalance_frequency: str = "M"
    rebalance_cost_bps: float = 0.0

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
    attribution_data: Dict[str, Any] = field(default_factory=dict)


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
                min_commission=request.min_commission,
                slippage_rate=request.slippage_rate,
                spread_rate=request.spread_rate,
                slippage_model=request.slippage_model,
                slippage_volatility_multiplier=request.slippage_volatility_multiplier,
                slippage_max_rate=request.slippage_max_rate,
                execution_mode=request.execution_mode,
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

        portfolio_equity, attribution_data = _combine_equity_curves_with_attribution(
            legs=leg_results,
            initial_capital=request.initial_capital,
            rebalance_frequency=request.rebalance_frequency,
            rebalance_cost_bps=request.rebalance_cost_bps,
        )
        drawdown = _drawdown_curve(portfolio_equity)

        merged_trades = _merge_trades(leg_results)
        if portfolio_equity is not None and len(portfolio_equity) > 0:
            final_capital = float(portfolio_equity.iloc[-1])
        else:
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
            timeframe=None,
        )

        return PortfolioRunResponse(
            request=request,
            result=result,
            metrics=metrics,
            legs=leg_results,
            attribution_data=attribution_data,
        )


def _normalize_weights(legs: List[PortfolioLegRequest]) -> List[tuple[PortfolioLegRequest, float]]:
    positive = [(leg, float(leg.weight)) for leg in legs if leg.weight > 0]
    if not positive:
        raise ValueError("All portfolio leg weights are zero or negative")
    total = sum(weight for _, weight in positive)
    return [(leg, weight / total) for leg, weight in positive]


def _combine_equity_curves(
    legs: List[PortfolioLegResult],
    initial_capital: float,
    rebalance_frequency: str,
    rebalance_cost_bps: float,
) -> pd.Series:
    portfolio_equity, _ = _combine_equity_curves_with_attribution(
        legs=legs,
        initial_capital=initial_capital,
        rebalance_frequency=rebalance_frequency,
        rebalance_cost_bps=rebalance_cost_bps,
    )
    return portfolio_equity


def _empty_attribution_data() -> Dict[str, Any]:
    return {
        "leg_bar_pnl_contributions": pd.DataFrame(dtype=float),
        "leg_bar_weights": pd.DataFrame(dtype=float),
        "bar_rebalance_costs": pd.Series(dtype=float),
    }


def _combine_equity_curves_with_attribution(
    legs: List[PortfolioLegResult],
    initial_capital: float,
    rebalance_frequency: str,
    rebalance_cost_bps: float,
) -> Tuple[pd.Series, Dict[str, Any]]:
    curves: List[tuple[str, pd.Series]] = []
    for leg in legs:
        curve = leg.response.result.equity_curve
        if curve is None or len(curve) == 0:
            continue
        curves.append((leg.leg_id, curve.sort_index()))

    if not curves:
        return pd.Series(dtype=float), _empty_attribution_data()

    combined_index = curves[0][1].index
    for _, curve in curves[1:]:
        combined_index = combined_index.union(curve.index)
    combined_index = combined_index.sort_values()

    returns = pd.DataFrame(index=combined_index)
    target_weights = pd.Series({leg.leg_id: leg.weight for leg in legs}, dtype=float)

    for leg_id, curve in curves:
        leg_initial = next((l.response.result.initial_capital for l in legs if l.leg_id == leg_id), 0.0)
        aligned = curve.reindex(combined_index).ffill().fillna(leg_initial)
        leg_returns = aligned.pct_change().replace([float("inf"), float("-inf")], 0.0).fillna(0.0)
        returns[leg_id] = leg_returns

    available_cols = [c for c in target_weights.index if c in returns.columns]
    if not available_cols:
        return pd.Series(dtype=float), _empty_attribution_data()

    target_weights = target_weights[available_cols]
    total_weight = float(target_weights.sum())
    if total_weight <= 0:
        return pd.Series(dtype=float), _empty_attribution_data()
    target_weights = target_weights / total_weight

    target_vec = target_weights.to_numpy(dtype=float)
    weights_vec = target_vec.copy()
    returns_matrix = returns[available_cols].fillna(0.0).to_numpy(dtype=float)

    n_bars = len(combined_index)
    n_legs = len(available_cols)
    out_vals = np.empty(n_bars, dtype=float)
    contrib_arr = np.zeros((n_bars, n_legs), dtype=float)
    weights_arr = np.zeros((n_bars, n_legs), dtype=float)
    rebal_arr = np.zeros(n_bars, dtype=float)

    equity = float(initial_capital)
    last_period_key = None
    fee_rate = max(0.0, float(rebalance_cost_bps)) / 10_000.0

    for idx, ts in enumerate(combined_index):
        equity_before_rebal = equity
        period_key = _period_key(ts, rebalance_frequency)
        if last_period_key is None:
            last_period_key = period_key
        elif period_key != last_period_key:
            turnover = float(np.abs(weights_vec - target_vec).sum() * 0.5)
            if turnover > 0 and fee_rate > 0:
                equity *= max(0.0, 1.0 - turnover * fee_rate)
            weights_vec = target_vec.copy()
            last_period_key = period_key

        equity_after_rebal = equity
        rebal_arr[idx] = equity_before_rebal - equity_after_rebal
        weights_arr[idx, :] = weights_vec

        row_vec = returns_matrix[idx, :]
        contrib_arr[idx, :] = equity_after_rebal * weights_vec * row_vec
        portfolio_return = float(np.dot(weights_vec, row_vec))
        equity = equity_after_rebal * (1.0 + portfolio_return)
        out_vals[idx] = equity

        drifted = weights_vec * (1.0 + row_vec)
        drifted_sum = float(drifted.sum())
        if drifted_sum > 0:
            weights_vec = drifted / drifted_sum

    out = pd.Series(out_vals, index=combined_index, dtype=float)
    attribution_data: Dict[str, Any] = {
        "leg_bar_pnl_contributions": pd.DataFrame(
            contrib_arr,
            index=combined_index,
            columns=available_cols,
            dtype=float,
        ),
        "leg_bar_weights": pd.DataFrame(
            weights_arr,
            index=combined_index,
            columns=available_cols,
            dtype=float,
        ),
        "bar_rebalance_costs": pd.Series(
            rebal_arr,
            index=combined_index,
            dtype=float,
        ),
    }
    return out, attribution_data


def _period_key(ts: pd.Timestamp, frequency: str) -> str:
    freq = (frequency or "M").upper()
    if freq.startswith("Y"):
        return f"{ts.year:04d}"
    if freq.startswith("Q"):
        quarter = ((ts.month - 1) // 3) + 1
        return f"{ts.year:04d}Q{quarter}"
    if freq.startswith("W"):
        iso = ts.isocalendar()
        return f"{int(iso.year):04d}W{int(iso.week):02d}"
    return f"{ts.year:04d}-{ts.month:02d}"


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
                position_id=trade.position_id,
                execution_mode=trade.execution_mode,
                entry_signal_time=trade.entry_signal_time,
                entry_signal_price=trade.entry_signal_price,
                entry_reference_price=trade.entry_reference_price,
                entry_time=trade.entry_time,
                entry_price=trade.entry_price,
                entry_size=trade.entry_size,
                exit_time=trade.exit_time,
                exit_price=trade.exit_price,
                exit_reason=trade.exit_reason,
                exit_signal_time=trade.exit_signal_time,
                exit_signal_price=trade.exit_signal_price,
                exit_reference_price=trade.exit_reference_price,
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
