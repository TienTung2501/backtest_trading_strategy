from __future__ import annotations

from typing import Any, Dict, List, Optional

from quantsystem.domain.entities import TradeRecord
from quantsystem.domain.services import (
    BacktestResult,
    build_periodic_breakdown,
    build_periodic_summary,
    build_portfolio_leg_periodic_breakdown,
    build_symbol_summary,
    build_trade_details,
    normalize_period_mode,
)


def build_strategy_overview(
    metrics: Dict[str, Any],
    run_metadata: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    run = dict(run_metadata or {})
    return {
        "strategy": run.get("strategy"),
        "symbol": run.get("symbol"),
        "timeframe": run.get("timeframe"),
        "start": run.get("start"),
        "end": run.get("end"),
        "final_capital": metrics.get("final_capital"),
        "total_return": metrics.get("total_return", 0.0),
        "max_drawdown": metrics.get("max_drawdown", 0.0),
        "sharpe_ratio": metrics.get("sharpe_ratio", 0.0),
        "sortino_ratio": metrics.get("sortino_ratio", 0.0),
        "calmar_ratio": metrics.get("calmar_ratio", 0.0),
        "profit_factor": metrics.get("profit_factor", 0.0),
        "win_rate": metrics.get("win_rate", 0.0),
        "expectancy": metrics.get("expectancy", 0.0),
        "total_trades": metrics.get("total_trades", 0),
    }


def build_signal_timeline(trades: List[TradeRecord]) -> List[Dict[str, Any]]:
    timeline: List[Dict[str, Any]] = []
    for trade in trades:
        timeline.append(
            {
                "trade_id": trade.trade_id,
                "symbol": trade.symbol,
                "direction": trade.direction,
                "entry_signal_time": trade.entry_signal_time.isoformat() if trade.entry_signal_time else None,
                "entry_signal_price": trade.entry_signal_price,
                "entry_time": trade.entry_time.isoformat() if trade.entry_time else None,
                "entry_price": trade.entry_price,
                "exit_signal_time": trade.exit_signal_time.isoformat() if trade.exit_signal_time else None,
                "exit_signal_price": trade.exit_signal_price,
                "exit_time": trade.exit_time.isoformat() if trade.exit_time else None,
                "exit_price": trade.exit_price,
                "exit_reason": trade.exit_reason,
                "position_id": trade.position_id,
                "execution_mode": trade.execution_mode,
            }
        )

    return sorted(
        timeline,
        key=lambda row: (row.get("entry_signal_time") is None, row.get("entry_signal_time") or "", row.get("trade_id") or 0),
    )


def build_execution_quality(
    trades: List[TradeRecord],
    include_trade_rows: bool = False,
) -> Dict[str, Any]:
    if not trades:
        return {
            "trade_count": 0,
            "entry_signal_coverage": 0.0,
            "exit_signal_coverage": 0.0,
            "avg_entry_slippage_cost_pct": 0.0,
            "avg_exit_slippage_cost_pct": 0.0,
            "median_signal_to_entry_seconds": 0.0,
            "median_signal_to_exit_seconds": 0.0,
            "by_symbol": [],
        }

    rows: List[Dict[str, Any]] = []
    for trade in trades:
        rows.append(_trade_execution_row(trade))

    entry_costs = [r["entry_slippage_cost_pct"] for r in rows if r["entry_slippage_cost_pct"] is not None]
    exit_costs = [r["exit_slippage_cost_pct"] for r in rows if r["exit_slippage_cost_pct"] is not None]
    entry_delays = [r["signal_to_entry_seconds"] for r in rows if r["signal_to_entry_seconds"] is not None]
    exit_delays = [r["signal_to_exit_seconds"] for r in rows if r["signal_to_exit_seconds"] is not None]

    out: Dict[str, Any] = {
        "trade_count": len(rows),
        "entry_signal_coverage": len(entry_costs) / len(rows),
        "exit_signal_coverage": len(exit_costs) / len(rows),
        "avg_entry_slippage_cost_pct": _avg(entry_costs),
        "avg_exit_slippage_cost_pct": _avg(exit_costs),
        "median_entry_slippage_cost_pct": _median(entry_costs),
        "median_exit_slippage_cost_pct": _median(exit_costs),
        "median_signal_to_entry_seconds": _median(entry_delays),
        "median_signal_to_exit_seconds": _median(exit_delays),
        "by_symbol": _symbol_execution_summary(rows),
    }

    if include_trade_rows:
        out["trade_rows"] = rows

    return out


def build_standard_sections(
    trades: List[TradeRecord],
    equity_curve,
    initial_capital: float,
    include_monthly: bool,
    include_yearly: bool,
    monthly_frequency: str,
    yearly_frequency: str,
    include_quarterly: bool = False,
    quarterly_frequency: str = "Q",
) -> Dict[str, Any]:
    sections: Dict[str, Any] = {
        "trade_details": build_trade_details(trades),
        "symbol_summary": build_symbol_summary(trades),
    }

    if include_monthly:
        sections["monthly"] = build_periodic_summary(
            trades=trades,
            equity_curve=equity_curve,
            initial_capital=initial_capital,
            frequency=monthly_frequency,
        )

    if include_quarterly:
        sections["quarterly"] = build_periodic_summary(
            trades=trades,
            equity_curve=equity_curve,
            initial_capital=initial_capital,
            frequency=quarterly_frequency,
        )

    if include_yearly:
        sections["yearly"] = build_periodic_summary(
            trades=trades,
            equity_curve=equity_curve,
            initial_capital=initial_capital,
            frequency=yearly_frequency,
        )

    return sections


def build_periodic_report_section(
    result: BacktestResult,
    metrics: Dict[str, Any],
    period_mode: Optional[str] = "monthly",
    min_bars_for_sharpe: int = 5,
    extras: Optional[Dict[str, Any]] = None,
    include_portfolio_legs: bool = False,
) -> Optional[Dict[str, Any]]:
    """Build standardized periodic breakdown section (Monthly / Quarterly -> Full Summary)."""
    normalized_mode = normalize_period_mode(period_mode, default="monthly")
    if normalized_mode == "full":
        return None

    frequency = "M" if normalized_mode == "monthly" else "Q"

    try:
        clean_min_bars = int(min_bars_for_sharpe)
    except (TypeError, ValueError):
        clean_min_bars = 5
    if clean_min_bars < 1:
        clean_min_bars = 1

    extras_dict = extras if isinstance(extras, dict) else {}
    has_portfolio_extras = any(
        key in extras_dict
        for key in ("portfolio_leg_results", "portfolio_attribution_data", "portfolio_legs")
    )
    is_portfolio = bool(include_portfolio_legs or has_portfolio_extras)

    raw_attribution = extras_dict.get("portfolio_attribution_data") if is_portfolio else None
    attribution_data = raw_attribution if isinstance(raw_attribution, dict) else None
    bar_rebalance_costs = (
        attribution_data.get("bar_rebalance_costs")
        if (is_portfolio and attribution_data is not None)
        else None
    )

    periodic_report = build_periodic_breakdown(
        trades=result.trades,
        equity_curve=result.equity_curve,
        drawdown_curve=result.drawdown_curve,
        initial_capital=result.initial_capital,
        final_capital=result.final_capital,
        frequency=frequency,
        timeframe=result.timeframe,
        min_bars_for_sharpe=clean_min_bars,
        full_metrics=metrics,
        bar_rebalance_costs=bar_rebalance_costs,
    )

    if is_portfolio:
        leg_results = extras_dict.get("portfolio_leg_results")
        leg_breakdown = build_portfolio_leg_periodic_breakdown(
            period_rows=periodic_report.get("periods", []),
            frequency=frequency,
            leg_results=leg_results,
            attribution_data=attribution_data,
        )
        method = str(leg_breakdown.get("leg_attribution_method", "unavailable"))
        periodic_report["leg_attribution_method"] = method
        periodic_report["leg_periods"] = list(leg_breakdown.get("leg_periods", []))

        if method == "exact_drifted_weight":
            reconciliation = periodic_report.get("reconciliation")
            if isinstance(reconciliation, dict):
                leg_reconciled = bool(leg_breakdown.get("leg_attribution_reconciled", False))
                reconciliation["leg_attribution_reconciled"] = leg_reconciled
                reconciliation["max_leg_attribution_pnl_diff"] = leg_breakdown.get(
                    "max_leg_attribution_pnl_diff"
                )
                reconciliation["passed"] = bool(
                    reconciliation.get("passed", False) and leg_reconciled
                )

    return periodic_report


def _trade_execution_row(trade: TradeRecord) -> Dict[str, Any]:
    entry_cost = _entry_slippage_cost_pct(trade)
    exit_cost = _exit_slippage_cost_pct(trade)

    entry_delay = None
    if trade.entry_time is not None and trade.entry_signal_time is not None:
        entry_delay = float((trade.entry_time - trade.entry_signal_time).total_seconds())

    exit_delay = None
    if trade.exit_time is not None and trade.exit_signal_time is not None:
        exit_delay = float((trade.exit_time - trade.exit_signal_time).total_seconds())

    return {
        "trade_id": trade.trade_id,
        "symbol": trade.symbol,
        "direction": trade.direction,
        "entry_slippage_cost_pct": entry_cost,
        "exit_slippage_cost_pct": exit_cost,
        "signal_to_entry_seconds": entry_delay,
        "signal_to_exit_seconds": exit_delay,
    }


def _entry_slippage_cost_pct(trade: TradeRecord) -> float | None:
    if trade.entry_signal_price is None or trade.entry_price is None or trade.entry_signal_price <= 0:
        return None

    side = (trade.direction or "").lower()
    if side == "short":
        return (trade.entry_signal_price - trade.entry_price) / trade.entry_signal_price
    return (trade.entry_price - trade.entry_signal_price) / trade.entry_signal_price


def _exit_slippage_cost_pct(trade: TradeRecord) -> float | None:
    if trade.exit_signal_price is None or trade.exit_price is None or trade.exit_signal_price <= 0:
        return None

    side = (trade.direction or "").lower()
    if side == "short":
        return (trade.exit_price - trade.exit_signal_price) / trade.exit_signal_price
    return (trade.exit_signal_price - trade.exit_price) / trade.exit_signal_price


def _symbol_execution_summary(rows: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    grouped: Dict[str, List[Dict[str, Any]]] = {}
    for row in rows:
        grouped.setdefault(str(row.get("symbol", "")), []).append(row)

    out: List[Dict[str, Any]] = []
    for symbol in sorted(grouped.keys()):
        sym_rows = grouped[symbol]
        entry_costs = [r["entry_slippage_cost_pct"] for r in sym_rows if r["entry_slippage_cost_pct"] is not None]
        exit_costs = [r["exit_slippage_cost_pct"] for r in sym_rows if r["exit_slippage_cost_pct"] is not None]

        out.append(
            {
                "symbol": symbol,
                "trade_count": len(sym_rows),
                "avg_entry_slippage_cost_pct": _avg(entry_costs),
                "avg_exit_slippage_cost_pct": _avg(exit_costs),
                "median_entry_slippage_cost_pct": _median(entry_costs),
                "median_exit_slippage_cost_pct": _median(exit_costs),
            }
        )

    return out


def _avg(values: List[float]) -> float:
    if not values:
        return 0.0
    return float(sum(values) / len(values))


def _median(values: List[float]) -> float:
    if not values:
        return 0.0

    sorted_vals = sorted(values)
    n = len(sorted_vals)
    mid = n // 2

    if n % 2 == 1:
        return float(sorted_vals[mid])

    return float((sorted_vals[mid - 1] + sorted_vals[mid]) / 2.0)
