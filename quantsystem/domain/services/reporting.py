"""Reporting services for detailed backtest outputs."""

from __future__ import annotations

import calendar
import math
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np
import pandas as pd

from quantsystem.domain.entities import TradeRecord
from quantsystem.domain.services.performance_metrics import infer_periods_per_year

_PERIOD_MODE_ALIASES: Dict[str, str] = {
    "monthly": "monthly",
    "month": "monthly",
    "m": "monthly",
    "quarterly": "quarterly",
    "quarter": "quarterly",
    "q": "quarterly",
    "full": "full",
    "all": "full",
    "none": "full",
}

_FREQUENCY_ALIASES: Dict[str, str] = {
    "M": "M",
    "ME": "M",
    "MS": "M",
    "MONTH": "M",
    "MONTHLY": "M",
    "Q": "Q",
    "QE": "Q",
    "QS": "Q",
    "QUARTER": "Q",
    "QUARTERLY": "Q",
    "Y": "Y",
    "YE": "Y",
    "YS": "Y",
    "A": "Y",
    "YEAR": "Y",
    "YEARLY": "Y",
}

_RECONCILIATION_TOLERANCE = 1e-6


def normalize_period_mode(value: Optional[str], default: str = "monthly") -> str:
    """Normalize reporting period_mode alias into 'monthly', 'quarterly', or 'full'."""
    raw = default if value is None else value
    if not isinstance(raw, str):
        raise ValueError(
            f"Unsupported period_mode: {raw!r}. Expected one of 'monthly', 'quarterly', 'full'."
        )
    cleaned = raw.strip().lower()
    if not cleaned:
        if value is not None:
            raise ValueError(
                f"Unsupported period_mode: {value!r}. Expected one of 'monthly', 'quarterly', 'full'."
            )
        cleaned = default.strip().lower()
    if cleaned not in _PERIOD_MODE_ALIASES:
        raise ValueError(
            f"Unsupported period_mode: {raw!r}. Expected one of 'monthly', 'quarterly', 'full'."
        )
    return _PERIOD_MODE_ALIASES[cleaned]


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
    """Build monthly/quarterly/yearly summary with carry-over equity and UTC alignment."""
    eq = _normalize_utc_series(equity_curve)
    if eq is None or len(eq) == 0:
        return []

    freq = _normalize_frequency(frequency)
    freq_label = _freq_label(freq)

    groups = _group_series_by_period(eq, freq)
    if not groups:
        return []

    closed_by_period: Dict[str, List[TradeRecord]] = {}
    for trade in trades:
        if not trade.is_closed:
            continue
        exit_ts = _to_utc_timestamp(trade.exit_time)
        if exit_ts is None:
            continue
        key = _period_key_from_timestamp(exit_ts, freq)
        closed_by_period.setdefault(key, []).append(trade)

    prev_end_eq = (
        float(initial_capital)
        if _is_finite_positive(initial_capital)
        else float(groups[0][1].iloc[0])
    )
    out: List[Dict[str, Any]] = []

    for period_key, eq_slice in groups:
        start_eq = float(prev_end_eq)
        end_eq = float(eq_slice.iloc[-1])
        period_return = (end_eq - start_eq) / start_eq if start_eq > 0.0 else 0.0
        period_dd = _compute_anchored_drawdown(start_eq, eq_slice)

        trade_slice = closed_by_period.get(period_key, [])
        wins = [t for t in trade_slice if t.pnl > 0]
        losses = [t for t in trade_slice if t.pnl < 0]
        total_trades = len(trade_slice)

        out.append(
            {
                freq_label: period_key,
                "start_equity": _safe_float(start_eq, 0.0),
                "end_equity": _safe_float(end_eq, 0.0),
                "period_return": _safe_float(period_return, 0.0),
                "max_drawdown": _safe_float(period_dd, 0.0),
                "total_trades": total_trades,
                "winning_trades": len(wins),
                "losing_trades": len(losses),
                "win_rate": len(wins) / total_trades if total_trades else 0.0,
                "total_pnl": _safe_float(sum(t.pnl for t in trade_slice), 0.0),
                "avg_r_multiple": _safe_float(
                    sum(t.r_multiple for t in trade_slice) / total_trades if total_trades else 0.0,
                    0.0,
                ),
            }
        )
        prev_end_eq = end_eq

    return out


def build_periodic_breakdown(
    trades: List[TradeRecord],
    equity_curve: Optional[pd.Series],
    drawdown_curve: Optional[pd.Series],
    initial_capital: float,
    final_capital: float,
    frequency: str = "M",
    timeframe: Optional[str] = None,
    periods_per_year: Optional[int] = None,
    min_bars_for_sharpe: int = 5,
    full_metrics: Optional[Dict[str, Any]] = None,
    bar_rebalance_costs: Optional[pd.Series] = None,
) -> Dict[str, Any]:
    """Build full periodic breakdown, aggregates, consolidated summary, and reconciliation."""
    freq = _normalize_frequency(frequency)
    mode = _freq_mode(freq)

    init_cap = _safe_float(initial_capital, 0.0) or 0.0
    eq = _normalize_utc_series(equity_curve)

    if eq is None or len(eq) == 0:
        actual_final = _safe_float(final_capital, init_cap)
        if actual_final is None:
            actual_final = init_cap
        full_summary = _build_full_summary(
            trades=trades,
            eq=None,
            dd_global=None,
            initial_capital=init_cap,
            final_capital=actual_final,
            periods_per_year=periods_per_year or 252,
            full_metrics=full_metrics,
        )
        return {
            "mode": mode,
            "frequency": freq,
            "period_count": 0,
            "periods": [],
            "period_aggregates": _empty_period_aggregates(),
            "full_summary": full_summary,
            "reconciliation": {
                "passed": False,
                "reason": "Empty or missing equity curve",
                "compounded_return_from_periods": None,
                "full_total_return": full_summary["total_return"],
                "return_diff": None,
                "sum_equity_changes": 0.0,
                "full_equity_change": full_summary["equity_change"],
                "equity_diff": abs(full_summary["equity_change"]),
                "sum_period_closed_trades": 0,
                "full_closed_trades": full_summary["total_trades"],
                "unattributed_trades": full_summary["total_trades"],
                "min_global_drawdown_from_periods": 0.0,
                "full_max_drawdown": full_summary["max_drawdown"],
                "drawdown_diff": abs(full_summary["max_drawdown"]),
            },
        }

    actual_final = (
        float(final_capital)
        if final_capital is not None and math.isfinite(float(final_capital))
        else float(eq.iloc[-1])
    )
    ppy = (
        int(periods_per_year)
        if periods_per_year is not None and int(periods_per_year) > 0
        else infer_periods_per_year(timeframe=timeframe, equity_curve=eq)
    )
    dd_global = _resolve_global_drawdown_series(eq, drawdown_curve, initial_capital=init_cap)
    rebal_series = _normalize_utc_series(bar_rebalance_costs) if bar_rebalance_costs is not None else None

    groups = _group_series_by_period(eq, freq)
    dd_period_keys = pd.Index([_period_key_from_timestamp(ts, freq) for ts in dd_global.index])
    rebal_period_keys = (
        pd.Index([_period_key_from_timestamp(ts, freq) for ts in rebal_series.index])
        if rebal_series is not None and len(rebal_series) > 0
        else None
    )

    normalized_trades: List[Tuple[TradeRecord, Optional[pd.Timestamp], Optional[pd.Timestamp], Optional[str], Optional[str]]] = []
    for trade in trades:
        entry_ts = _to_utc_timestamp(trade.entry_time)
        exit_ts = _to_utc_timestamp(trade.exit_time) if trade.is_closed else None
        entry_period = _period_key_from_timestamp(entry_ts, freq) if entry_ts is not None else None
        exit_period = _period_key_from_timestamp(exit_ts, freq) if exit_ts is not None else None
        normalized_trades.append((trade, entry_ts, exit_ts, entry_period, exit_period))

    prev_end_equity = init_cap if init_cap > 0.0 else float(eq.iloc[0])
    min_sharpe_samples = max(2, int(min_bars_for_sharpe))
    has_bankruptcy = False
    period_rows: List[Dict[str, Any]] = []

    for period_key, eq_slice in groups:
        period_start_ts = eq_slice.index[0]
        period_end_ts = eq_slice.index[-1]
        bars_count = int(len(eq_slice))
        is_partial = _is_partial_period(period_key, freq, period_start_ts, period_end_ts)

        start_equity = float(prev_end_equity)
        end_equity = float(eq_slice.iloc[-1])
        equity_change = end_equity - start_equity

        period_bankrupt = (
            start_equity <= 0.0
            or end_equity <= 0.0
            or bool((eq_slice <= 0.0).any())
        )
        if period_bankrupt:
            has_bankruptcy = True

        period_return = (equity_change / start_equity) if start_equity > 0.0 else 0.0
        cumulative_return = ((end_equity / init_cap) - 1.0) if init_cap > 0.0 else 0.0

        period_max_dd = _compute_anchored_drawdown(start_equity, eq_slice)

        dd_mask = dd_period_keys == period_key
        dd_slice = dd_global.loc[dd_mask]
        if len(dd_slice) > 0:
            raw_global_dd = float(dd_slice.min())
            global_max_dd = min(0.0, raw_global_dd) if math.isfinite(raw_global_dd) else 0.0
        else:
            global_max_dd = 0.0

        sharpe_ratio = _compute_period_sharpe(
            start_equity=start_equity,
            eq_slice=eq_slice,
            periods_per_year=ppy,
            min_samples=min_sharpe_samples,
            is_bankrupt=period_bankrupt,
        )

        closed_in_period = [
            trade
            for trade, _, _, _, exit_p in normalized_trades
            if trade.is_closed and exit_p == period_key
        ]
        opened_count = sum(
            1 for _, _, _, entry_p, _ in normalized_trades if entry_p == period_key
        )
        carried_open_count = sum(
            1
            for _, entry_ts, exit_ts, _, _ in normalized_trades
            if entry_ts is not None
            and entry_ts <= period_end_ts
            and (exit_ts is None or exit_ts > period_end_ts)
        )

        total_trades = len(closed_in_period)
        winners = [t for t in closed_in_period if t.pnl > 0]
        losers = [t for t in closed_in_period if t.pnl < 0]
        winning_trades = len(winners)
        losing_trades = len(losers)
        win_rate = (winning_trades / total_trades) if total_trades > 0 else 0.0

        realized_pnl = float(sum(t.pnl for t in closed_in_period))
        unrealized_pnl_delta = float(equity_change - realized_pnl)
        gross_profit = float(sum(t.pnl for t in winners))
        gross_loss = float(abs(sum(t.pnl for t in losers)))
        profit_factor, profit_factor_infinite = _safe_profit_factor(gross_profit, gross_loss)

        expectancy = (realized_pnl / total_trades) if total_trades > 0 else 0.0
        avg_r_multiple = (
            float(sum(t.r_multiple for t in closed_in_period)) / total_trades
            if total_trades > 0
            else 0.0
        )
        commission = float(sum(t.commission for t in closed_in_period))

        row: Dict[str, Any] = {
            "period": period_key,
            "period_start": period_start_ts.isoformat(),
            "period_end": period_end_ts.isoformat(),
            "bars_count": bars_count,
            "is_partial": is_partial,
            "start_equity": _safe_float(start_equity, 0.0),
            "end_equity": _safe_float(end_equity, 0.0),
            "equity_change": _safe_float(equity_change, 0.0),
            "period_return": _safe_float(period_return, 0.0),
            "cumulative_return": _safe_float(cumulative_return, 0.0),
            "period_max_drawdown": _safe_float(period_max_dd, 0.0),
            "global_max_drawdown": _safe_float(global_max_dd, 0.0),
            "sharpe_ratio": sharpe_ratio,
            "total_trades": total_trades,
            "opened_trades": opened_count,
            "carried_open_trades": carried_open_count,
            "winning_trades": winning_trades,
            "losing_trades": losing_trades,
            "win_rate": _safe_float(win_rate, 0.0),
            "realized_pnl": _safe_float(realized_pnl, 0.0),
            "unrealized_pnl_delta": _safe_float(unrealized_pnl_delta, 0.0),
            "gross_profit": _safe_float(gross_profit, 0.0),
            "gross_loss": _safe_float(gross_loss, 0.0),
            "profit_factor": profit_factor,
            "profit_factor_infinite": profit_factor_infinite,
            "expectancy": _safe_float(expectancy, 0.0),
            "avg_r_multiple": _safe_float(avg_r_multiple, 0.0),
            "commission": _safe_float(commission, 0.0),
        }

        if bar_rebalance_costs is not None:
            if rebal_series is not None and rebal_period_keys is not None:
                r_mask = rebal_period_keys == period_key
                rebal_val = float(rebal_series.loc[r_mask].sum()) if bool(r_mask.any()) else 0.0
            else:
                rebal_val = 0.0
            row["rebalance_cost"] = _safe_float(rebal_val, 0.0)

        if period_bankrupt:
            row["bankrupt"] = True

        period_rows.append(row)
        prev_end_equity = end_equity

    period_aggregates = _compute_period_aggregates(period_rows)
    full_summary = _build_full_summary(
        trades=trades,
        eq=eq,
        dd_global=dd_global,
        initial_capital=init_cap,
        final_capital=actual_final,
        periods_per_year=ppy,
        full_metrics=full_metrics,
    )
    reconciliation = _build_reconciliation(
        period_rows=period_rows,
        normalized_trades=normalized_trades,
        initial_capital=init_cap,
        final_capital=actual_final,
        full_summary=full_summary,
        has_bankruptcy=has_bankruptcy,
    )

    return {
        "mode": mode,
        "frequency": freq,
        "period_count": len(period_rows),
        "periods": period_rows,
        "period_aggregates": period_aggregates,
        "full_summary": full_summary,
        "reconciliation": reconciliation,
    }


def build_portfolio_leg_periodic_breakdown(
    period_rows: List[Dict[str, Any]],
    frequency: str = "M",
    leg_results: Optional[Sequence[Any]] = None,
    attribution_data: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Build Level-2 per-leg periodic attribution with graceful fallback."""
    if not period_rows or not leg_results:
        return {
            "leg_attribution_method": "unavailable",
            "leg_periods": [],
            "leg_attribution_reconciled": None,
            "max_leg_attribution_pnl_diff": None,
        }

    freq = _normalize_frequency(frequency)
    parsed_legs = [_extract_leg_context(leg) for leg in leg_results]
    parsed_legs = [item for item in parsed_legs if item is not None]
    if not parsed_legs:
        return {
            "leg_attribution_method": "unavailable",
            "leg_periods": [],
            "leg_attribution_reconciled": None,
            "max_leg_attribution_pnl_diff": None,
        }

    contrib_df = _normalize_utc_dataframe(
        attribution_data.get("leg_bar_pnl_contributions")
        if isinstance(attribution_data, dict)
        else None
    )
    weights_df = _normalize_utc_dataframe(
        attribution_data.get("leg_bar_weights")
        if isinstance(attribution_data, dict)
        else None
    )
    rebal_series = _normalize_utc_series(
        attribution_data.get("bar_rebalance_costs")
        if isinstance(attribution_data, dict)
        else None
    )

    use_exact = (
        contrib_df is not None
        and len(contrib_df) > 0
        and weights_df is not None
        and len(weights_df) > 0
    )
    method = "exact_drifted_weight" if use_exact else "target_weight_estimate"

    contrib_period_keys = (
        pd.Index([_period_key_from_timestamp(ts, freq) for ts in contrib_df.index])
        if use_exact and contrib_df is not None
        else None
    )
    weights_period_keys = (
        pd.Index([_period_key_from_timestamp(ts, freq) for ts in weights_df.index])
        if use_exact and weights_df is not None
        else None
    )
    rebal_period_keys = (
        pd.Index([_period_key_from_timestamp(ts, freq) for ts in rebal_series.index])
        if rebal_series is not None and len(rebal_series) > 0
        else None
    )

    leg_state: Dict[str, Dict[str, Any]] = {}
    for leg_ctx in parsed_legs:
        leg_id = leg_ctx["leg_id"]
        leg_eq = _normalize_utc_series(leg_ctx["equity_curve"])
        leg_groups = dict(_group_series_by_period(leg_eq, freq)) if leg_eq is not None and len(leg_eq) > 0 else {}
        leg_init_cap = _safe_float(leg_ctx["initial_capital"], 0.0) or 0.0
        if leg_init_cap <= 0.0 and leg_eq is not None and len(leg_eq) > 0:
            leg_init_cap = float(leg_eq.iloc[0])

        closed_by_period: Dict[str, List[TradeRecord]] = {}
        for trade in leg_ctx["trades"]:
            if not trade.is_closed:
                continue
            exit_ts = _to_utc_timestamp(trade.exit_time)
            if exit_ts is None:
                continue
            p_key = _period_key_from_timestamp(exit_ts, freq)
            closed_by_period.setdefault(p_key, []).append(trade)

        leg_state[leg_id] = {
            "ctx": leg_ctx,
            "groups": leg_groups,
            "prev_end_equity": leg_init_cap,
            "closed_by_period": closed_by_period,
        }

    leg_periods: List[Dict[str, Any]] = []
    period_pnl_diffs: List[float] = []

    for p_row in period_rows:
        period_key = str(p_row["period"])
        port_start_eq = float(p_row.get("start_equity", 0.0) or 0.0)
        port_eq_change = float(p_row.get("equity_change", 0.0) or 0.0)

        rows_in_period: List[Dict[str, Any]] = []
        contrib_mask = (contrib_period_keys == period_key) if contrib_period_keys is not None else None
        weights_mask = (weights_period_keys == period_key) if weights_period_keys is not None else None

        for leg_ctx in parsed_legs:
            leg_id = leg_ctx["leg_id"]
            state = leg_state[leg_id]
            leg_eq_slice = state["groups"].get(period_key)

            leg_start_eq = float(state["prev_end_equity"])
            if leg_eq_slice is not None and len(leg_eq_slice) > 0:
                leg_end_eq = float(leg_eq_slice.iloc[-1])
                leg_period_return = (
                    (leg_end_eq - leg_start_eq) / leg_start_eq
                    if leg_start_eq > 0.0
                    else 0.0
                )
                leg_period_dd = _compute_anchored_drawdown(leg_start_eq, leg_eq_slice)
                state["prev_end_equity"] = leg_end_eq
            else:
                leg_end_eq = leg_start_eq
                leg_period_return = 0.0
                leg_period_dd = 0.0

            closed_trades = state["closed_by_period"].get(period_key, [])
            leg_total_trades = len(closed_trades)
            leg_winning_trades = sum(1 for t in closed_trades if t.pnl > 0)
            leg_losing_trades = sum(1 for t in closed_trades if t.pnl < 0)
            leg_win_rate = (
                leg_winning_trades / leg_total_trades if leg_total_trades > 0 else 0.0
            )
            leg_realized_pnl = float(sum(t.pnl for t in closed_trades))

            target_weight = float(leg_ctx["target_weight"])
            if use_exact and contrib_df is not None and weights_df is not None:
                if (
                    contrib_mask is not None
                    and bool(contrib_mask.any())
                    and leg_id in contrib_df.columns
                ):
                    pnl_contrib = float(contrib_df.loc[contrib_mask, leg_id].sum())
                else:
                    pnl_contrib = 0.0

                if (
                    weights_mask is not None
                    and bool(weights_mask.any())
                    and leg_id in weights_df.columns
                ):
                    avg_eff_weight = float(weights_df.loc[weights_mask, leg_id].mean())
                else:
                    avg_eff_weight = target_weight

                ret_contrib = (pnl_contrib / port_start_eq) if port_start_eq > 0.0 else 0.0
            else:
                avg_eff_weight = target_weight
                ret_contrib = target_weight * leg_period_return
                pnl_contrib = ret_contrib * port_start_eq

            rows_in_period.append(
                {
                    "period": period_key,
                    "leg_id": leg_id,
                    "symbol": leg_ctx["symbol"],
                    "strategy": leg_ctx["strategy"],
                    "timeframe": leg_ctx["timeframe"],
                    "asset_class": leg_ctx["asset_class"],
                    "target_weight": _safe_float(target_weight, 0.0),
                    "avg_effective_weight": _safe_float(avg_eff_weight, 0.0),
                    "leg_start_equity": _safe_float(leg_start_eq, 0.0),
                    "leg_end_equity": _safe_float(leg_end_eq, 0.0),
                    "leg_period_return": _safe_float(leg_period_return, 0.0),
                    "leg_period_max_drawdown": _safe_float(leg_period_dd, 0.0),
                    "leg_total_trades": leg_total_trades,
                    "leg_winning_trades": leg_winning_trades,
                    "leg_losing_trades": leg_losing_trades,
                    "leg_win_rate": _safe_float(leg_win_rate, 0.0),
                    "leg_realized_pnl": _safe_float(leg_realized_pnl, 0.0),
                    "portfolio_pnl_contribution": _safe_float(pnl_contrib, 0.0),
                    "portfolio_return_contribution": _safe_float(ret_contrib, 0.0),
                }
            )

        rows_in_period.sort(
            key=lambda item: float(item["portfolio_pnl_contribution"]),
            reverse=True,
        )
        leg_periods.extend(rows_in_period)

        if use_exact:
            sum_contrib = sum(float(item["portfolio_pnl_contribution"]) for item in rows_in_period)
            if rebal_series is not None and rebal_period_keys is not None:
                r_mask = rebal_period_keys == period_key
                rebal_k = float(rebal_series.loc[r_mask].sum()) if bool(r_mask.any()) else 0.0
            else:
                rebal_k = float(p_row.get("rebalance_cost", 0.0) or 0.0)
            period_pnl_diffs.append(abs((sum_contrib - rebal_k) - port_eq_change))

    if use_exact:
        max_diff = max(period_pnl_diffs) if period_pnl_diffs else 0.0
        leg_reconciled: Optional[bool] = bool(max_diff <= _RECONCILIATION_TOLERANCE)
        max_diff_out: Optional[float] = _safe_float(max_diff, 0.0)
    else:
        leg_reconciled = None
        max_diff_out = None

    return {
        "leg_attribution_method": method,
        "leg_periods": leg_periods,
        "leg_attribution_reconciled": leg_reconciled,
        "max_leg_attribution_pnl_diff": max_diff_out,
    }


def _normalize_frequency(freq: str) -> str:
    if not isinstance(freq, str) or not freq.strip():
        raise ValueError(f"Unsupported periodic frequency: {freq!r}")
    upper = freq.strip().upper()
    if upper in _FREQUENCY_ALIASES:
        return _FREQUENCY_ALIASES[upper]
    raise ValueError(f"Unsupported periodic frequency: {freq!r}. Expected 'M', 'Q', or 'Y'.")


def _freq_label(freq: str) -> str:
    normalized = _normalize_frequency(freq)
    if normalized == "M":
        return "month"
    if normalized == "Q":
        return "quarter"
    return "year"


def _freq_mode(freq: str) -> str:
    normalized = _normalize_frequency(freq)
    if normalized == "M":
        return "monthly"
    if normalized == "Q":
        return "quarterly"
    return "yearly"


def _to_utc_timestamp(value: Any) -> Optional[pd.Timestamp]:
    if value is None:
        return None
    try:
        ts = pd.Timestamp(value)
    except (TypeError, ValueError):
        return None
    if pd.isna(ts):
        return None
    if ts.tzinfo is None:
        return ts.tz_localize("UTC")
    return ts.tz_convert("UTC")


def _to_utc_datetime_index(index: pd.Index) -> pd.DatetimeIndex:
    try:
        dt_index = pd.to_datetime(index, utc=True)
        if isinstance(dt_index, pd.DatetimeIndex):
            return dt_index
    except (TypeError, ValueError):
        pass
    converted = [_to_utc_timestamp(item) for item in index]
    return pd.DatetimeIndex(converted, tz="UTC")


def _normalize_utc_series(series: Optional[pd.Series]) -> Optional[pd.Series]:
    if series is None or len(series) == 0:
        return None
    utc_index = _to_utc_datetime_index(series.index)
    valid_idx = ~pd.isna(utc_index)
    values = pd.to_numeric(series.to_numpy(), errors="coerce")
    cleaned = pd.Series(values[valid_idx], index=utc_index[valid_idx], dtype=float)
    cleaned = cleaned.dropna()
    if len(cleaned) == 0:
        return None
    return cleaned.sort_index(kind="mergesort")


def _normalize_utc_dataframe(df: Optional[pd.DataFrame]) -> Optional[pd.DataFrame]:
    if df is None or not isinstance(df, pd.DataFrame) or len(df) == 0:
        return None
    utc_index = _to_utc_datetime_index(df.index)
    valid_idx = ~pd.isna(utc_index)
    cleaned = df.iloc[valid_idx].copy()
    cleaned.index = utc_index[valid_idx]
    for col in cleaned.columns:
        cleaned[col] = pd.to_numeric(cleaned[col], errors="coerce").fillna(0.0)
    return cleaned.sort_index(kind="mergesort")


def _period_key_from_timestamp(ts: pd.Timestamp, freq: str) -> str:
    if freq == "M":
        return f"{ts.year:04d}-{ts.month:02d}"
    if freq == "Q":
        quarter = ((ts.month - 1) // 3) + 1
        return f"{ts.year:04d}-Q{quarter}"
    return f"{ts.year:04d}"


def _group_series_by_period(series: pd.Series, freq: str) -> List[Tuple[str, pd.Series]]:
    keys = [_period_key_from_timestamp(ts, freq) for ts in series.index]
    key_series = pd.Series(keys, index=series.index)
    ordered_keys = list(dict.fromkeys(keys))
    groups: List[Tuple[str, pd.Series]] = []
    for key in ordered_keys:
        eq_slice = series[key_series == key]
        if len(eq_slice) > 0:
            groups.append((key, eq_slice))
    return groups


def _is_partial_period(
    period_key: str,
    freq: str,
    period_start_ts: pd.Timestamp,
    period_end_ts: pd.Timestamp,
) -> bool:
    if freq == "M":
        year_str, month_str = period_key.split("-")
        year, month = int(year_str), int(month_str)
        last_day = calendar.monthrange(year, month)[1]
        cal_start = pd.Timestamp(year=year, month=month, day=1, tz="UTC")
        cal_end = pd.Timestamp(year=year, month=month, day=last_day, tz="UTC")
    elif freq == "Q":
        year_str, q_str = period_key.split("-Q")
        year, quarter = int(year_str), int(q_str)
        start_month = (quarter - 1) * 3 + 1
        end_month = start_month + 2
        last_day = calendar.monthrange(year, end_month)[1]
        cal_start = pd.Timestamp(year=year, month=start_month, day=1, tz="UTC")
        cal_end = pd.Timestamp(year=year, month=end_month, day=last_day, tz="UTC")
    else:
        year = int(period_key)
        cal_start = pd.Timestamp(year=year, month=1, day=1, tz="UTC")
        cal_end = pd.Timestamp(year=year, month=12, day=31, tz="UTC")

    start_gap_days = (period_start_ts.normalize() - cal_start).days
    end_gap_days = (cal_end - period_end_ts.normalize()).days
    return bool(start_gap_days > 4 or end_gap_days > 4)


def _compute_anchored_drawdown(start_eq: float, eq_slice: pd.Series) -> float:
    vals = eq_slice.dropna().to_numpy(dtype=float)
    if vals.size == 0:
        return 0.0
    if _is_finite_positive(start_eq):
        series_vals = np.concatenate(([float(start_eq)], vals))
    else:
        series_vals = vals
    if series_vals.size < 2:
        return 0.0
    peak = np.maximum.accumulate(series_vals)
    valid = peak > 0.0
    if not np.any(valid):
        return 0.0
    dd = np.zeros_like(series_vals, dtype=float)
    dd[valid] = (series_vals[valid] - peak[valid]) / peak[valid]
    min_dd = float(np.min(dd[valid]))
    return min(0.0, min_dd) if math.isfinite(min_dd) else 0.0


def _resolve_global_drawdown_series(
    eq: pd.Series,
    drawdown_curve: Optional[pd.Series],
    initial_capital: float = 0.0,
) -> pd.Series:
    if drawdown_curve is not None and len(drawdown_curve) > 0:
        norm_dd = _normalize_utc_series(drawdown_curve)
        if norm_dd is not None and len(norm_dd) > 0:
            aligned = norm_dd.reindex(eq.index)
            if not aligned.isna().any():
                cleaned = aligned.replace([np.inf, -np.inf], np.nan).fillna(0.0)
                return cleaned.clip(upper=0.0)

    vals = eq.to_numpy(dtype=float)
    peak = np.maximum.accumulate(vals)
    if _is_finite_positive(initial_capital):
        peak = np.maximum(peak, float(initial_capital))
    dd = np.zeros_like(vals, dtype=float)
    valid = peak > 0.0
    dd[valid] = (vals[valid] - peak[valid]) / peak[valid]
    dd = np.where(np.isfinite(dd), np.minimum(dd, 0.0), 0.0)
    return pd.Series(dd, index=eq.index, dtype=float)


def _compute_period_sharpe(
    start_equity: float,
    eq_slice: pd.Series,
    periods_per_year: int,
    min_samples: int,
    is_bankrupt: bool,
) -> Optional[float]:
    if is_bankrupt or not _is_finite_positive(start_equity) or periods_per_year <= 0:
        return None
    vals = eq_slice.dropna().to_numpy(dtype=float)
    if vals.size == 0:
        return None
    anchored = np.concatenate(([float(start_equity)], vals))
    prev = anchored[:-1]
    curr = anchored[1:]
    if np.any(prev <= 0.0):
        return None
    returns = (curr - prev) / prev
    returns = returns[np.isfinite(returns)]
    if returns.size < min_samples:
        return None
    std = float(np.std(returns, ddof=1))
    if not math.isfinite(std) or std <= 1e-12:
        return None
    sharpe = float((np.mean(returns) / std) * math.sqrt(periods_per_year))
    return sharpe if math.isfinite(sharpe) else None


def _safe_profit_factor(gross_profit: float, gross_loss: float) -> Tuple[Optional[float], bool]:
    if gross_loss > 0.0:
        pf = gross_profit / gross_loss
        return (_safe_float(pf, 0.0), False)
    if gross_profit > 0.0:
        return (None, True)
    return (0.0, False)


def _empty_period_aggregates() -> Dict[str, Any]:
    return {
        "positive_periods": 0,
        "negative_periods": 0,
        "flat_periods": 0,
        "positive_period_rate": 0.0,
        "avg_period_return": 0.0,
        "median_period_return": 0.0,
        "std_period_return": 0.0,
        "best_period": None,
        "worst_period": None,
        "max_consecutive_winning_periods": 0,
        "max_consecutive_losing_periods": 0,
    }


def _compute_period_aggregates(period_rows: List[Dict[str, Any]]) -> Dict[str, Any]:
    if not period_rows:
        return _empty_period_aggregates()

    returns = [float(r["period_return"]) for r in period_rows]
    pos = sum(1 for r in returns if r > 0.0)
    neg = sum(1 for r in returns if r < 0.0)
    flat = sum(1 for r in returns if r == 0.0)

    best_row = max(period_rows, key=lambda r: float(r["period_return"]))
    worst_row = min(period_rows, key=lambda r: float(r["period_return"]))

    max_win_streak = 0
    max_loss_streak = 0
    cur_win = 0
    cur_loss = 0
    for r in returns:
        if r > 0.0:
            cur_win += 1
            cur_loss = 0
            max_win_streak = max(max_win_streak, cur_win)
        elif r < 0.0:
            cur_loss += 1
            cur_win = 0
            max_loss_streak = max(max_loss_streak, cur_loss)
        else:
            cur_win = 0
            cur_loss = 0

    std_ret = float(np.std(returns, ddof=1)) if len(returns) > 1 else 0.0

    return {
        "positive_periods": pos,
        "negative_periods": neg,
        "flat_periods": flat,
        "positive_period_rate": _safe_float(pos / len(returns), 0.0),
        "avg_period_return": _safe_float(float(np.mean(returns)), 0.0),
        "median_period_return": _safe_float(float(np.median(returns)), 0.0),
        "std_period_return": _safe_float(std_ret, 0.0),
        "best_period": {
            "period": best_row["period"],
            "period_return": best_row["period_return"],
        },
        "worst_period": {
            "period": worst_row["period"],
            "period_return": worst_row["period_return"],
        },
        "max_consecutive_winning_periods": max_win_streak,
        "max_consecutive_losing_periods": max_loss_streak,
    }


def _build_full_summary(
    trades: List[TradeRecord],
    eq: Optional[pd.Series],
    dd_global: Optional[pd.Series],
    initial_capital: float,
    final_capital: float,
    periods_per_year: int,
    full_metrics: Optional[Dict[str, Any]],
) -> Dict[str, Any]:
    closed = [t for t in trades if t.is_closed]
    total_trades = len(closed)
    winners = [t for t in closed if t.pnl > 0]
    losers = [t for t in closed if t.pnl < 0]
    winning_trades = len(winners)
    losing_trades = len(losers)
    win_rate = (winning_trades / total_trades) if total_trades > 0 else 0.0

    realized_total_pnl = float(sum(t.pnl for t in closed))
    gross_profit = float(sum(t.pnl for t in winners))
    gross_loss = float(abs(sum(t.pnl for t in losers)))
    pf_val, pf_inf = _safe_profit_factor(gross_profit, gross_loss)

    expectancy = (realized_total_pnl / total_trades) if total_trades > 0 else 0.0
    avg_r = (
        float(sum(t.r_multiple for t in closed)) / total_trades
        if total_trades > 0
        else 0.0
    )

    equity_change = float(final_capital - initial_capital)
    total_return = (equity_change / initial_capital) if initial_capital > 0.0 else 0.0

    if dd_global is not None and len(dd_global) > 0:
        max_dd = min(0.0, float(dd_global.min()))
    elif full_metrics is not None:
        max_dd = _safe_float(full_metrics.get("max_drawdown"), 0.0) or 0.0
    else:
        max_dd = 0.0

    cagr = 0.0
    sharpe = 0.0
    sortino = 0.0
    calmar = 0.0

    use_provided_metrics = full_metrics is not None and total_trades > 0
    if use_provided_metrics and full_metrics is not None:
        cagr = _safe_float(full_metrics.get("cagr"), 0.0) or 0.0
        sharpe = _safe_float(full_metrics.get("sharpe_ratio"), 0.0) or 0.0
        sortino = _safe_float(full_metrics.get("sortino_ratio"), 0.0) or 0.0
        calmar = _safe_float(full_metrics.get("calmar_ratio"), 0.0) or 0.0
    elif eq is not None and len(eq) > 1 and periods_per_year > 0:
        if initial_capital > 0.0 and final_capital > 0.0:
            years = len(eq) / periods_per_year
            if years > 0.0:
                cagr_raw = (final_capital / initial_capital) ** (1.0 / years) - 1.0
                cagr = _safe_float(cagr_raw, 0.0) or 0.0
                if max_dd != 0.0:
                    calmar = _safe_float(cagr / abs(max_dd), 0.0) or 0.0
        if len(eq) > 2:
            rets = eq.pct_change().replace([np.inf, -np.inf], np.nan).dropna()
            if len(rets) > 1:
                std = float(rets.std())
                if math.isfinite(std) and std > 1e-12:
                    sharpe = _safe_float(float(rets.mean()) / std * math.sqrt(periods_per_year), 0.0) or 0.0
                    downside = rets[rets < 0.0]
                    if len(downside) > 1:
                        d_std = float(downside.std())
                        if math.isfinite(d_std) and d_std > 1e-12:
                            sortino = _safe_float(
                                float(rets.mean()) / d_std * math.sqrt(periods_per_year),
                                0.0,
                            ) or 0.0

    return {
        "start": eq.index[0].isoformat() if eq is not None and len(eq) > 0 else None,
        "end": eq.index[-1].isoformat() if eq is not None and len(eq) > 0 else None,
        "initial_capital": _safe_float(initial_capital, 0.0),
        "final_capital": _safe_float(final_capital, 0.0),
        "equity_change": _safe_float(equity_change, 0.0),
        "total_return": _safe_float(total_return, 0.0),
        "cagr": _safe_float(cagr, 0.0),
        "max_drawdown": _safe_float(max_dd, 0.0),
        "sharpe_ratio": _safe_float(sharpe, 0.0),
        "sortino_ratio": _safe_float(sortino, 0.0),
        "calmar_ratio": _safe_float(calmar, 0.0),
        "total_trades": total_trades,
        "winning_trades": winning_trades,
        "losing_trades": losing_trades,
        "win_rate": _safe_float(win_rate, 0.0),
        "total_pnl": _safe_float(realized_total_pnl, 0.0),
        "profit_factor": pf_val,
        "profit_factor_infinite": pf_inf,
        "expectancy": _safe_float(expectancy, 0.0),
        "avg_r_multiple": _safe_float(avg_r, 0.0),
    }


def _build_reconciliation(
    period_rows: List[Dict[str, Any]],
    normalized_trades: List[
        Tuple[TradeRecord, Optional[pd.Timestamp], Optional[pd.Timestamp], Optional[str], Optional[str]]
    ],
    initial_capital: float,
    final_capital: float,
    full_summary: Dict[str, Any],
    has_bankruptcy: bool,
) -> Dict[str, Any]:
    full_total_return = float(full_summary["total_return"])

    if has_bankruptcy:
        compounded_return: Optional[float] = None
        return_diff: Optional[float] = None
        compounding_ok = True
    else:
        compounded_factor = 1.0
        for row in period_rows:
            compounded_factor *= 1.0 + float(row["period_return"])
        compounded_return = _safe_float(compounded_factor - 1.0, 0.0)
        return_diff = _safe_float(abs((compounded_return or 0.0) - full_total_return), 0.0)
        compounding_ok = (return_diff is not None) and (return_diff <= _RECONCILIATION_TOLERANCE)

    sum_equity_changes = float(sum(float(r["equity_change"]) for r in period_rows))
    full_equity_change = float(full_summary["equity_change"])
    equity_diff = abs((initial_capital + sum_equity_changes) - final_capital)
    equity_ok = equity_diff <= _RECONCILIATION_TOLERANCE

    period_key_set = {str(r["period"]) for r in period_rows}
    closed_entries = [item for item in normalized_trades if item[0].is_closed]
    full_closed_trades = len(closed_entries)
    sum_period_closed_trades = sum(int(r["total_trades"]) for r in period_rows)

    unattributed_list = [
        item[0] for item in closed_entries if item[4] not in period_key_set
    ]
    unattributed_trades = len(unattributed_list)
    unattributed_realized_pnl = float(sum(t.pnl for t in unattributed_list))
    sum_period_realized_pnl = float(sum(float(r["realized_pnl"]) for r in period_rows))
    full_realized_pnl = float(sum(item[0].pnl for item in closed_entries))
    realized_pnl_diff = abs(
        (sum_period_realized_pnl + unattributed_realized_pnl) - full_realized_pnl
    )
    trades_ok = (
        (sum_period_closed_trades + unattributed_trades == full_closed_trades)
        and (realized_pnl_diff <= _RECONCILIATION_TOLERANCE)
    )

    min_global_dd = (
        float(min(float(r["global_max_drawdown"]) for r in period_rows))
        if period_rows
        else 0.0
    )
    full_max_dd = float(full_summary["max_drawdown"])
    drawdown_diff = abs(min_global_dd - full_max_dd)
    drawdown_ok = drawdown_diff <= _RECONCILIATION_TOLERANCE

    reconciliation: Dict[str, Any] = {
        "passed": bool(compounding_ok and equity_ok and trades_ok and drawdown_ok),
        "compounded_return_from_periods": compounded_return,
        "full_total_return": _safe_float(full_total_return, 0.0),
        "return_diff": return_diff,
        "sum_equity_changes": _safe_float(sum_equity_changes, 0.0),
        "full_equity_change": _safe_float(full_equity_change, 0.0),
        "equity_diff": _safe_float(equity_diff, 0.0),
        "sum_period_closed_trades": sum_period_closed_trades,
        "full_closed_trades": full_closed_trades,
        "unattributed_trades": unattributed_trades,
        "sum_period_realized_pnl": _safe_float(sum_period_realized_pnl, 0.0),
        "unattributed_realized_pnl": _safe_float(unattributed_realized_pnl, 0.0),
        "full_realized_pnl": _safe_float(full_realized_pnl, 0.0),
        "realized_pnl_diff": _safe_float(realized_pnl_diff, 0.0),
        "min_global_drawdown_from_periods": _safe_float(min_global_dd, 0.0),
        "full_max_drawdown": _safe_float(full_max_dd, 0.0),
        "drawdown_diff": _safe_float(drawdown_diff, 0.0),
    }
    if has_bankruptcy:
        reconciliation["bankruptcy_detected"] = True
    return reconciliation


def _extract_leg_context(leg: Any) -> Optional[Dict[str, Any]]:
    if isinstance(leg, dict):
        result_obj = leg.get("result")
        if result_obj is None and isinstance(leg.get("response"), dict):
            result_obj = leg["response"].get("result")
        elif result_obj is None and leg.get("response") is not None:
            result_obj = getattr(leg["response"], "result", None)
        if result_obj is None and leg.get("equity_curve") is None:
            return None
        equity_curve = (
            getattr(result_obj, "equity_curve", None)
            if result_obj is not None
            else leg.get("equity_curve")
        )
        trades = (
            getattr(result_obj, "trades", None)
            if result_obj is not None
            else leg.get("trades")
        )
        init_cap = (
            getattr(result_obj, "initial_capital", 0.0)
            if result_obj is not None
            else leg.get("initial_capital", 0.0)
        )
        symbol = str(leg.get("symbol") or getattr(result_obj, "symbol", "") or "")
        strategy = str(
            leg.get("strategy")
            or leg.get("strategy_name")
            or getattr(result_obj, "strategy_name", "")
            or ""
        )
        timeframe = str(leg.get("timeframe") or getattr(result_obj, "timeframe", "") or "")
        asset_class = str(leg.get("asset_class") or _infer_asset_class(symbol))
        leg_id = str(leg.get("leg_id") or leg.get("id") or symbol or "leg")
        target_weight = float(leg.get("weight", leg.get("target_weight", 0.0)) or 0.0)
        return {
            "leg_id": leg_id,
            "target_weight": target_weight,
            "symbol": symbol,
            "strategy": strategy,
            "timeframe": timeframe,
            "asset_class": asset_class,
            "initial_capital": float(init_cap or 0.0),
            "equity_curve": equity_curve,
            "trades": list(trades or []),
        }

    response = getattr(leg, "response", None)
    result_obj = getattr(response, "result", None) if response is not None else getattr(leg, "result", None)
    if result_obj is None:
        return None
    req = getattr(leg, "request", None)
    symbol = str(getattr(req, "symbol", None) or getattr(result_obj, "symbol", "") or "")
    strategy = str(
        getattr(req, "strategy_name", None)
        or getattr(result_obj, "strategy_name", "")
        or ""
    )
    timeframe = str(
        getattr(req, "timeframe", None)
        or getattr(result_obj, "timeframe", "")
        or ""
    )
    strategy_params = getattr(req, "strategy_params", None)
    explicit_asset_class = (
        strategy_params.get("asset_class")
        if isinstance(strategy_params, dict)
        else None
    )
    asset_class = str(
        getattr(leg, "asset_class", None)
        or explicit_asset_class
        or _infer_asset_class(symbol)
    )
    leg_id = str(getattr(leg, "leg_id", None) or symbol or "leg")
    target_weight = float(getattr(leg, "weight", 0.0) or 0.0)
    return {
        "leg_id": leg_id,
        "target_weight": target_weight,
        "symbol": symbol,
        "strategy": strategy,
        "timeframe": timeframe,
        "asset_class": asset_class,
        "initial_capital": float(getattr(result_obj, "initial_capital", 0.0) or 0.0),
        "equity_curve": getattr(result_obj, "equity_curve", None),
        "trades": list(getattr(result_obj, "trades", None) or []),
    }


def _infer_asset_class(symbol: str) -> str:
    sym = (symbol or "").strip().upper()
    if not sym:
        return "other"
    if any(token in sym for token in ("BTC", "ETH", "SOL", "BNB", "XRP", "ADA", "DOGE", "USDT", "USDC")):
        return "crypto"
    if sym in {"GLD", "SLV", "USO", "UNG", "DBC", "IAU", "XAUUSD", "XAGUSD"}:
        return "commodity"
    if sym in {"TLT", "IEF", "SHY", "BND", "AGG", "LQD", "HYG", "TIP"}:
        return "fixed_income"
    if sym in {"EURUSD", "GBPUSD", "USDJPY", "AUDUSD", "USDCAD", "USDCHF", "NZDUSD", "UUP", "FXE", "FXY"}:
        return "fx"
    return "equity"


def _is_finite_positive(value: Any) -> bool:
    try:
        num = float(value)
    except (TypeError, ValueError):
        return False
    return math.isfinite(num) and num > 0.0


def _safe_float(value: Any, default: Optional[float] = 0.0) -> Optional[float]:
    if value is None:
        return default
    try:
        num = float(value)
    except (TypeError, ValueError):
        return default
    if not math.isfinite(num):
        return default
    return num
