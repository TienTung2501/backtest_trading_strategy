from __future__ import annotations

from typing import Any, Dict, List, Optional

from quantsystem.domain.entities import TradeRecord
from quantsystem.domain.services import build_periodic_summary, build_symbol_summary, build_trade_details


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

    if include_yearly:
        sections["yearly"] = build_periodic_summary(
            trades=trades,
            equity_curve=equity_curve,
            initial_capital=initial_capital,
            frequency=yearly_frequency,
        )

    return sections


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
