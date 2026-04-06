"""Reporting services for detailed backtest outputs."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

import pandas as pd

from quantsystem.domain.entities import TradeRecord


def build_trade_details(trades: List[TradeRecord]) -> List[Dict[str, Any]]:
    """Return enriched trade-level details for reporting."""
    details: List[Dict[str, Any]] = []
    for t in trades:
        risk_amount = None
        rr_net = None
        if t.initial_stop_loss is not None:
            risk_per_unit = abs(t.entry_price - t.initial_stop_loss)
            risk_amount = risk_per_unit * t.entry_size
            if risk_amount > 0:
                rr_net = t.pnl / risk_amount

        details.append(
            {
                "trade_id": t.trade_id,
                "symbol": t.symbol,
                "direction": t.direction,
                "position_id": t.position_id,
                "execution_mode": t.execution_mode,
                "entry_signal_time": t.entry_signal_time.isoformat() if t.entry_signal_time else None,
                "entry_signal_price": t.entry_signal_price,
                "entry_reference_price": t.entry_reference_price,
                "entry_time": t.entry_time.isoformat() if t.entry_time else None,
                "exit_time": t.exit_time.isoformat() if t.exit_time else None,
                "entry_price": t.entry_price,
                "exit_price": t.exit_price,
                "exit_signal_time": t.exit_signal_time.isoformat() if t.exit_signal_time else None,
                "exit_signal_price": t.exit_signal_price,
                "exit_reference_price": t.exit_reference_price,
                "entry_size": t.entry_size,
                "initial_stop_loss": t.initial_stop_loss,
                "initial_take_profit": t.initial_take_profit,
                "final_stop_loss": t.final_stop_loss,
                "pnl": t.pnl,
                "pnl_percent": t.pnl_percent,
                "r_multiple": t.r_multiple,
                "rr_net": rr_net,
                "risk_amount": risk_amount,
                "mae": t.mae,
                "mfe": t.mfe,
                "commission": t.commission,
                "bars_held": t.bars_held,
                "exit_reason": t.exit_reason,
            }
        )

    return details


def build_symbol_summary(trades: List[TradeRecord]) -> List[Dict[str, Any]]:
    """Aggregate performance by symbol for single/multi-asset runs."""
    if not trades:
        return []

    rows = []
    grouped: Dict[str, List[TradeRecord]] = {}
    for trade in trades:
        grouped.setdefault(trade.symbol, []).append(trade)

    for symbol, symbol_trades in sorted(grouped.items()):
        total_trades = len(symbol_trades)
        winners = [t for t in symbol_trades if t.pnl > 0]
        losers = [t for t in symbol_trades if t.pnl < 0]
        gross_profit = sum(t.pnl for t in winners)
        gross_loss = abs(sum(t.pnl for t in losers))
        profit_factor = (gross_profit / gross_loss) if gross_loss > 0 else (float("inf") if gross_profit > 0 else 0.0)

        rows.append(
            {
                "symbol": symbol,
                "total_trades": total_trades,
                "winning_trades": len(winners),
                "losing_trades": len(losers),
                "win_rate": len(winners) / total_trades if total_trades else 0.0,
                "total_pnl": sum(t.pnl for t in symbol_trades),
                "avg_r_multiple": (
                    sum(t.r_multiple for t in symbol_trades) / total_trades if total_trades else 0.0
                ),
                "profit_factor": profit_factor,
            }
        )

    return rows


def build_periodic_summary(
    trades: List[TradeRecord],
    equity_curve: Optional[pd.Series],
    initial_capital: float,
    frequency: str,
) -> List[Dict[str, Any]]:
    """Build monthly/yearly summary with trade and equity metrics."""
    if equity_curve is None or len(equity_curve) == 0:
        return []

    freq_label = _freq_label(frequency)
    resample_frequency = _normalize_resample_frequency(frequency)

    eq = equity_curve.sort_index().copy()
    period_first = eq.resample(resample_frequency).first().dropna()
    period_last = eq.resample(resample_frequency).last().dropna()

    periods = period_last.index
    out: List[Dict[str, Any]] = []

    for p in periods:
        period_key = p.strftime("%Y-%m") if frequency.upper().startswith("M") else p.strftime("%Y")

        start_eq = float(period_first.loc[p]) if p in period_first.index else float(initial_capital)
        end_eq = float(period_last.loc[p])
        period_return = (end_eq - start_eq) / start_eq if start_eq > 0 else 0.0

        if frequency.upper().startswith("M"):
            mask = (eq.index.year == p.year) & (eq.index.month == p.month)
        else:
            mask = eq.index.year == p.year

        eq_slice = eq[mask]
        period_dd = 0.0
        if len(eq_slice) > 1:
            peak = eq_slice.cummax()
            dd = (eq_slice - peak) / peak
            period_dd = float(dd.min())

        if frequency.upper().startswith("M"):
            trade_slice = [
                t for t in trades if t.exit_time is not None and t.exit_time.year == p.year and t.exit_time.month == p.month
            ]
        else:
            trade_slice = [t for t in trades if t.exit_time is not None and t.exit_time.year == p.year]

        wins = [t for t in trade_slice if t.pnl > 0]
        losses = [t for t in trade_slice if t.pnl < 0]

        out.append(
            {
                freq_label: period_key,
                "start_equity": start_eq,
                "end_equity": end_eq,
                "period_return": period_return,
                "max_drawdown": period_dd,
                "total_trades": len(trade_slice),
                "winning_trades": len(wins),
                "losing_trades": len(losses),
                "win_rate": len(wins) / len(trade_slice) if trade_slice else 0.0,
                "total_pnl": sum(t.pnl for t in trade_slice),
                "avg_r_multiple": (
                    sum(t.r_multiple for t in trade_slice) / len(trade_slice) if trade_slice else 0.0
                ),
            }
        )

    return out


def _freq_label(freq: str) -> str:
    if freq.upper().startswith("M"):
        return "month"
    return "year"


def _normalize_resample_frequency(freq: str) -> str:
    upper = freq.upper()
    if upper == "M":
        return "ME"
    if upper == "Y":
        return "YE"
    return freq
