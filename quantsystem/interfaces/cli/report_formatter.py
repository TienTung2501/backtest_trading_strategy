"""Terminal, Markdown README, and CSV formatters for periodic backtest reports."""

from __future__ import annotations

import math
from typing import Any, Dict, List, Optional, Sequence

import pandas as pd

try:
    from tabulate import tabulate as _tabulate
except ImportError:  # pragma: no cover - fallback when tabulate is unavailable
    _tabulate = None


BASE_PERIOD_COLUMNS: List[str] = [
    "period",
    "period_start",
    "period_end",
    "bars_count",
    "is_partial",
    "start_equity",
    "end_equity",
    "equity_change",
    "period_return",
    "cumulative_return",
    "period_max_drawdown",
    "global_max_drawdown",
    "sharpe_ratio",
    "total_trades",
    "opened_trades",
    "carried_open_trades",
    "winning_trades",
    "losing_trades",
    "win_rate",
    "realized_pnl",
    "unrealized_pnl_delta",
    "gross_profit",
    "gross_loss",
    "profit_factor",
    "profit_factor_infinite",
    "expectancy",
    "avg_r_multiple",
    "commission",
]

LEG_PERIOD_COLUMNS: List[str] = [
    "period",
    "leg_id",
    "symbol",
    "strategy",
    "timeframe",
    "asset_class",
    "target_weight",
    "avg_effective_weight",
    "leg_start_equity",
    "leg_end_equity",
    "leg_period_return",
    "leg_period_max_drawdown",
    "leg_total_trades",
    "leg_winning_trades",
    "leg_losing_trades",
    "leg_win_rate",
    "leg_realized_pnl",
    "portfolio_pnl_contribution",
    "portfolio_return_contribution",
]

_VALID_DISPLAY_STYLES = {"table", "detailed"}


def normalize_period_display_style(value: Optional[str], default: str = "table") -> str:
    """Normalize and validate periodic console display style ('table' or 'detailed')."""
    if value is None:
        cleaned = str(default or "table").strip().lower()
    elif isinstance(value, str):
        cleaned = value.strip().lower()
    else:
        raise ValueError(
            f"Unsupported period_display_style: {value!r}. Expected 'table' or 'detailed'."
        )
    if not cleaned:
        cleaned = str(default or "table").strip().lower()
    if cleaned not in _VALID_DISPLAY_STYLES:
        raise ValueError(
            f"Unsupported period_display_style: {value!r}. Expected 'table' or 'detailed'."
        )
    return cleaned


def format_periodic_console_report(payload: Dict[str, Any], style: str = "table") -> str:
    """Format Level-1 periodic breakdown followed by Full Backtest Consolidated Summary."""
    display_style = normalize_period_display_style(style, default="table")

    run = payload.get("run") if isinstance(payload, dict) and isinstance(payload.get("run"), dict) else {}
    reports = (
        payload.get("reports")
        if isinstance(payload, dict) and isinstance(payload.get("reports"), dict)
        else {}
    )
    artifacts = (
        payload.get("artifacts")
        if isinstance(payload, dict) and isinstance(payload.get("artifacts"), dict)
        else {}
    )
    periodic_report = (
        reports.get("periodic_report")
        if isinstance(reports.get("periodic_report"), dict)
        else None
    )

    full = _resolve_full_summary(payload, periodic_report)
    run_mode = str(run.get("mode", "single")).strip().lower()
    strategy = str(run.get("strategy", "n/a"))
    symbol = str(run.get("symbol", "n/a"))
    timeframe = str(run.get("timeframe", "n/a"))
    start_str = _short_date(full.get("start") or run.get("start"))
    end_str = _short_date(full.get("end") or run.get("end"))
    initial_capital = _safe_float(full.get("initial_capital"), default=0.0)

    has_periodic = (
        isinstance(periodic_report, dict)
        and str(periodic_report.get("mode", "")).strip().lower() in {"monthly", "quarterly"}
    )
    if has_periodic and periodic_report is not None:
        period_mode = str(periodic_report.get("mode", "monthly")).strip().lower()
        freq = str(
            periodic_report.get("frequency", "M" if period_mode == "monthly" else "Q")
        ).strip().upper()
        header_mode = f"{period_mode.upper()} ({freq})"
    else:
        period_mode = "full"
        header_mode = "FULL"

    bar = "=" * 80
    lines: List[str] = [
        bar,
        f"QUANT SYSTEM BACKTEST REPORT | MODE: {header_mode}",
        f"Strategy: {strategy} | Symbol: {symbol} | Timeframe: {timeframe}",
        f"Range: {start_str} -> {end_str} | Initial Capital: {_format_money(initial_capital)}",
        bar,
    ]

    if has_periodic and periodic_report is not None:
        periods = (
            periodic_report.get("periods")
            if isinstance(periodic_report.get("periods"), list)
            else []
        )
        lines.append("")
        lines.append(f"--- PERIOD-BY-PERIOD RESULTS ({period_mode.upper()}) ---")
        if not periods:
            lines.append("No periodic records available.")
        elif display_style == "detailed":
            lines.extend(_format_detailed_period_blocks(periods))
        else:
            lines.append(_format_period_table(periods))

        aggregates = (
            periodic_report.get("period_aggregates")
            if isinstance(periodic_report.get("period_aggregates"), dict)
            else {}
        )
        lines.append("")
        lines.append("--- PERIOD DISTRIBUTION ---")
        lines.extend(_format_period_distribution_lines(aggregates, period_count=len(periods)))

    lines.append("")
    lines.append(bar)
    lines.append(f"FULL BACKTEST CONSOLIDATED SUMMARY ({start_str} -> {end_str})")
    lines.append(bar)
    lines.extend(_format_full_summary_lines(full))

    if has_periodic and periodic_report is not None:
        reconciliation = (
            periodic_report.get("reconciliation")
            if isinstance(periodic_report.get("reconciliation"), dict)
            else None
        )
        if reconciliation is not None:
            lines.append(_format_reconciliation_line(reconciliation))

        if run_mode == "portfolio":
            leg_note = _format_portfolio_level2_note(periodic_report, artifacts)
            if leg_note:
                lines.append(leg_note)

    lines.append(bar)
    return "\n".join(lines)


def build_periodic_readme(payload: Dict[str, Any]) -> str:
    """Build Markdown README following strict order: periods -> distribution -> full summary."""
    run = payload.get("run") if isinstance(payload, dict) and isinstance(payload.get("run"), dict) else {}
    reports = (
        payload.get("reports")
        if isinstance(payload, dict) and isinstance(payload.get("reports"), dict)
        else {}
    )
    artifacts = (
        payload.get("artifacts")
        if isinstance(payload, dict) and isinstance(payload.get("artifacts"), dict)
        else {}
    )
    periodic_report = (
        reports.get("periodic_report")
        if isinstance(reports.get("periodic_report"), dict)
        else None
    )
    execution_quality = (
        reports.get("execution_quality")
        if isinstance(reports.get("execution_quality"), dict)
        else {}
    )

    full = _resolve_full_summary(payload, periodic_report)
    run_mode = str(run.get("mode", "single")).strip().lower()
    report_meta = run.get("report") if isinstance(run.get("report"), dict) else {}
    report_template = str(report_meta.get("name", "n/a"))

    has_periodic = (
        isinstance(periodic_report, dict)
        and str(periodic_report.get("mode", "")).strip().lower() in {"monthly", "quarterly"}
    )
    period_mode = (
        str(periodic_report.get("mode", "full")).strip().lower()
        if has_periodic and periodic_report is not None
        else str(report_meta.get("period_mode", "full")).strip().lower()
    )
    mode_title = "Quarterly" if period_mode == "quarterly" else "Monthly"

    lines: List[str] = [
        "# Backtest Investment Memo",
        "",
        "## 1) Run Profile",
        "",
        f"- Mode: {run.get('mode', 'single')}",
        f"- Strategy: {run.get('strategy', 'n/a')}",
        f"- Symbol: {run.get('symbol', 'n/a')}",
        f"- Timeframe: {run.get('timeframe', 'n/a')}",
        f"- Period: {run.get('start', 'n/a')} -> {run.get('end', 'n/a')}",
        f"- Execution mode: {run.get('execution_mode', 'n/a')}",
        f"- Report template: {report_template}",
        f"- Report Period Mode: {period_mode}",
        "",
    ]

    section_idx = 2
    if has_periodic and periodic_report is not None:
        periods = (
            periodic_report.get("periods")
            if isinstance(periodic_report.get("periods"), list)
            else []
        )
        lines.append(f"## {section_idx}) Periodic Breakdown ({mode_title})")
        lines.append("")
        if not periods:
            lines.append("No periodic records available.")
        else:
            lines.append(
                "| Period | Start Equity | End Equity | Return | Cumulative | Period DD | Global DD | Trades (Open) | Win Rate | PF | Realized PnL | Sharpe |"
            )
            lines.append(
                "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |"
            )
            for row in periods:
                if not isinstance(row, dict):
                    continue
                trades_str = f"{_safe_int(row.get('total_trades'))} ({_safe_int(row.get('carried_open_trades'))})"
                pf_str = _format_profit_factor(
                    row.get("profit_factor"),
                    bool(row.get("profit_factor_infinite", False)),
                )
                sharpe_str = _format_sharpe(row.get("sharpe_ratio"))
                lines.append(
                    "| "
                    + " | ".join(
                        [
                            str(row.get("period", "n/a")),
                            _format_money(_safe_float(row.get("start_equity"))),
                            _format_money(_safe_float(row.get("end_equity"))),
                            _format_pct(row.get("period_return"), signed=True),
                            _format_pct(row.get("cumulative_return"), signed=True),
                            _format_pct(row.get("period_max_drawdown"), signed=False),
                            _format_pct(row.get("global_max_drawdown"), signed=False),
                            trades_str,
                            _format_pct(row.get("win_rate"), signed=False, decimals=1),
                            pf_str,
                            _format_money(_safe_float(row.get("realized_pnl")), signed=True),
                            sharpe_str,
                        ]
                    )
                    + " |"
                )
        lines.append("")
        section_idx += 1

        aggregates = (
            periodic_report.get("period_aggregates")
            if isinstance(periodic_report.get("period_aggregates"), dict)
            else {}
        )
        lines.append(f"## {section_idx}) Period Distribution Diagnostics")
        lines.append("")
        lines.extend(_build_markdown_distribution_bullets(aggregates, period_count=len(periods)))
        lines.append("")
        section_idx += 1

    lines.append(f"## {section_idx}) Full Backtest Consolidated Summary")
    lines.append("")
    lines.append("| Metric | Value |")
    lines.append("| --- | --- |")
    lines.append(f"| Initial capital | {_format_money(_safe_float(full.get('initial_capital')))} |")
    lines.append(f"| Final capital | {_format_money(_safe_float(full.get('final_capital')))} |")
    lines.append(f"| Equity change | {_format_money(_safe_float(full.get('equity_change')), signed=True)} |")
    lines.append(f"| Total return | {_format_pct(full.get('total_return'), signed=True)} |")
    lines.append(f"| CAGR | {_format_pct(full.get('cagr'), signed=True)} |")
    lines.append(f"| Max drawdown | {_format_pct(full.get('max_drawdown'), signed=False)} |")
    lines.append(f"| Sharpe ratio | {_format_sharpe(full.get('sharpe_ratio'))} |")
    lines.append(f"| Sortino ratio | {_format_sharpe(full.get('sortino_ratio'))} |")
    lines.append(f"| Calmar ratio | {_format_sharpe(full.get('calmar_ratio'))} |")
    lines.append(
        f"| Profit factor | {_format_profit_factor(full.get('profit_factor'), bool(full.get('profit_factor_infinite', False)))} |"
    )
    lines.append(f"| Win rate | {_format_pct(full.get('win_rate'), signed=False, decimals=1)} |")
    lines.append(
        f"| Total trades | {_safe_int(full.get('total_trades'))} ({_safe_int(full.get('winning_trades'))}W / {_safe_int(full.get('losing_trades'))}L) |"
    )
    lines.append(f"| Expectancy | {_format_money(_safe_float(full.get('expectancy')), signed=True)} |")
    lines.append(f"| Avg R-multiple | {_safe_float(full.get('avg_r_multiple')):.2f}R |")
    lines.append("")

    if has_periodic and periodic_report is not None:
        reconciliation = (
            periodic_report.get("reconciliation")
            if isinstance(periodic_report.get("reconciliation"), dict)
            else None
        )
        if reconciliation is not None:
            lines.append(f"- {_format_reconciliation_line(reconciliation)}")

        periodic_csv = artifacts.get("periodic_csv")
        if periodic_csv:
            lines.append(f"- Periodic summary CSV (Level 1): `{periodic_csv}`")

        if run_mode == "portfolio":
            leg_method = str(periodic_report.get("leg_attribution_method", "unavailable"))
            periodic_legs_csv = artifacts.get("periodic_legs_csv")
            if periodic_legs_csv:
                lines.append(
                    f"- Per-leg periodic attribution CSV (Level 2, method `{leg_method}`): `{periodic_legs_csv}`"
                )
            elif periodic_report.get("leg_periods"):
                lines.append(
                    f"- Per-leg periodic attribution (Level 2, method `{leg_method}`): stored in `periodic_report.leg_periods` inside summary JSON."
                )
        lines.append("")

    section_idx += 1

    entry_delay = _safe_float(execution_quality.get("median_signal_to_entry_seconds"))
    exit_delay = _safe_float(execution_quality.get("median_signal_to_exit_seconds"))
    avg_entry_slippage = _safe_float(execution_quality.get("avg_entry_slippage_cost_pct"))
    avg_exit_slippage = _safe_float(execution_quality.get("avg_exit_slippage_cost_pct"))

    lines.append(f"## {section_idx}) Execution Quality")
    lines.append("")
    lines.append(f"- Median signal-to-entry delay (seconds): {entry_delay:.1f}")
    lines.append(f"- Median signal-to-exit delay (seconds): {exit_delay:.1f}")
    lines.append(f"- Average entry slippage cost: {_format_pct(avg_entry_slippage, signed=False)}")
    lines.append(f"- Average exit slippage cost: {_format_pct(avg_exit_slippage, signed=False)}")
    lines.append("")
    section_idx += 1

    risk_flags = _build_risk_flags(full, periodic_report)
    lines.append(f"## {section_idx}) Institutional Risk Notes & Suggested Next Checks")
    lines.append("")
    for note in risk_flags:
        lines.append(f"- {note}")
    lines.append("- Validate robustness with rolling out-of-sample or walk-forward windows.")
    lines.append("- Compare against benchmark and passive baseline over the same period.")
    lines.append("- Run sensitivity tests on core parameters and execution assumptions.")

    return "\n".join(lines) + "\n"


def periodic_rows_to_dataframe(periodic_report: Optional[Dict[str, Any]]) -> pd.DataFrame:
    """Convert Level-1 periodic rows to DataFrame with a final TOTAL summary row."""
    if not isinstance(periodic_report, dict):
        return pd.DataFrame(columns=list(BASE_PERIOD_COLUMNS))

    raw_periods = periodic_report.get("periods")
    periods = [row for row in raw_periods if isinstance(row, dict)] if isinstance(raw_periods, list) else []
    full_summary = (
        periodic_report.get("full_summary")
        if isinstance(periodic_report.get("full_summary"), dict)
        else {}
    )

    columns = list(BASE_PERIOD_COLUMNS)
    has_rebalance_cost = any("rebalance_cost" in row for row in periods)
    has_bankrupt = any("bankrupt" in row for row in periods)
    if has_rebalance_cost:
        columns.append("rebalance_cost")
    if has_bankrupt:
        columns.append("bankrupt")

    if not periods and not full_summary:
        return pd.DataFrame(columns=columns)

    rows: List[Dict[str, Any]] = []
    for row in periods:
        record: Dict[str, Any] = {}
        pf_inf = bool(row.get("profit_factor_infinite", False))
        pf_val = row.get("profit_factor")
        if pf_inf or (isinstance(pf_val, (int, float)) and not isinstance(pf_val, bool) and math.isinf(float(pf_val))):
            pf_inf = True
            pf_export: Any = "INF"
        else:
            pf_export = _safe_optional_float(pf_val)
            if pf_export is None:
                pf_export = 0.0

        for col in columns:
            if col == "profit_factor":
                record[col] = pf_export
            elif col == "profit_factor_infinite":
                record[col] = pf_inf
            elif col == "sharpe_ratio":
                record[col] = _safe_optional_float(row.get("sharpe_ratio"))
            elif col in {"bars_count", "total_trades", "opened_trades", "carried_open_trades", "winning_trades", "losing_trades"}:
                record[col] = _safe_int(row.get(col))
            elif col in {"is_partial", "bankrupt"}:
                record[col] = bool(row.get(col, False))
            elif col in {"period", "period_start", "period_end"}:
                record[col] = row.get(col)
            else:
                record[col] = _safe_float(row.get(col))
        rows.append(record)

    total_row = _build_total_csv_row(
        periods=periods,
        full_summary=full_summary,
        include_rebalance_cost=has_rebalance_cost,
        include_bankrupt=has_bankrupt,
    )
    rows.append(total_row)

    df = pd.DataFrame(rows)
    return df.reindex(columns=columns)


def leg_periodic_rows_to_dataframe(periodic_report: Optional[Dict[str, Any]]) -> pd.DataFrame:
    """Convert Level-2 portfolio leg_periods rows to a sorted DataFrame."""
    if not isinstance(periodic_report, dict):
        return pd.DataFrame(columns=list(LEG_PERIOD_COLUMNS))

    raw_legs = periodic_report.get("leg_periods")
    leg_rows = [row for row in raw_legs if isinstance(row, dict)] if isinstance(raw_legs, list) else []
    if not leg_rows:
        return pd.DataFrame(columns=list(LEG_PERIOD_COLUMNS))

    sorted_rows = sorted(
        leg_rows,
        key=lambda row: (
            str(row.get("period", "")),
            -_safe_float(row.get("portfolio_pnl_contribution"), default=0.0),
            str(row.get("leg_id", "")),
        ),
    )

    columns = list(LEG_PERIOD_COLUMNS)
    for row in sorted_rows:
        for key in row.keys():
            if key not in columns:
                columns.append(str(key))

    df = pd.DataFrame(sorted_rows)
    return df.reindex(columns=columns)


def _build_total_csv_row(
    periods: List[Dict[str, Any]],
    full_summary: Dict[str, Any],
    include_rebalance_cost: bool,
    include_bankrupt: bool,
) -> Dict[str, Any]:
    start_eq = _safe_float(
        full_summary.get("initial_capital"),
        default=_safe_float(periods[0].get("start_equity")) if periods else 0.0,
    )
    end_eq = _safe_float(
        full_summary.get("final_capital"),
        default=_safe_float(periods[-1].get("end_equity")) if periods else start_eq,
    )
    equity_change = _safe_float(
        full_summary.get("equity_change"),
        default=end_eq - start_eq,
    )
    total_return = _safe_float(
        full_summary.get("total_return"),
        default=((end_eq / start_eq) - 1.0) if start_eq > 0.0 else 0.0,
    )
    max_dd = _safe_float(
        full_summary.get("max_drawdown"),
        default=min((_safe_float(r.get("global_max_drawdown")) for r in periods), default=0.0),
    )

    sum_closed = sum(_safe_int(r.get("total_trades")) for r in periods)
    sum_wins = sum(_safe_int(r.get("winning_trades")) for r in periods)
    sum_losses = sum(_safe_int(r.get("losing_trades")) for r in periods)
    total_trades = _safe_int(full_summary.get("total_trades"), default=sum_closed)
    winning_trades = _safe_int(full_summary.get("winning_trades"), default=sum_wins)
    losing_trades = _safe_int(full_summary.get("losing_trades"), default=sum_losses)
    win_rate = _safe_float(
        full_summary.get("win_rate"),
        default=(winning_trades / total_trades) if total_trades > 0 else 0.0,
    )

    sum_realized = sum(_safe_float(r.get("realized_pnl")) for r in periods)
    realized_pnl = _safe_float(full_summary.get("total_pnl"), default=sum_realized)
    gross_profit = sum(_safe_float(r.get("gross_profit")) for r in periods)
    gross_loss = sum(_safe_float(r.get("gross_loss")) for r in periods)

    raw_pf = full_summary.get("profit_factor")
    pf_inf = bool(full_summary.get("profit_factor_infinite", False))
    if isinstance(raw_pf, (int, float)) and not isinstance(raw_pf, bool) and math.isinf(float(raw_pf)):
        pf_inf = True
    if not pf_inf and raw_pf is None and gross_loss == 0.0 and gross_profit > 0.0:
        pf_inf = True

    if pf_inf:
        pf_value: Any = "INF"
    else:
        parsed_pf = _safe_optional_float(raw_pf)
        if parsed_pf is not None:
            pf_value = parsed_pf
        elif gross_loss > 0.0:
            pf_value = gross_profit / gross_loss
        else:
            pf_value = 0.0

    total_row: Dict[str, Any] = {
        "period": "TOTAL",
        "period_start": full_summary.get("start") or (periods[0].get("period_start") if periods else None),
        "period_end": full_summary.get("end") or (periods[-1].get("period_end") if periods else None),
        "bars_count": sum(_safe_int(r.get("bars_count")) for r in periods),
        "is_partial": False,
        "start_equity": start_eq,
        "end_equity": end_eq,
        "equity_change": equity_change,
        "period_return": total_return,
        "cumulative_return": total_return,
        "period_max_drawdown": max_dd,
        "global_max_drawdown": max_dd,
        "sharpe_ratio": _safe_optional_float(full_summary.get("sharpe_ratio")),
        "total_trades": total_trades,
        "opened_trades": sum(_safe_int(r.get("opened_trades")) for r in periods),
        "carried_open_trades": _safe_int(periods[-1].get("carried_open_trades")) if periods else 0,
        "winning_trades": winning_trades,
        "losing_trades": losing_trades,
        "win_rate": win_rate,
        "realized_pnl": realized_pnl,
        "unrealized_pnl_delta": equity_change - realized_pnl,
        "gross_profit": gross_profit,
        "gross_loss": gross_loss,
        "profit_factor": pf_value,
        "profit_factor_infinite": pf_inf,
        "expectancy": _safe_float(full_summary.get("expectancy")),
        "avg_r_multiple": _safe_float(full_summary.get("avg_r_multiple")),
        "commission": sum(_safe_float(r.get("commission")) for r in periods),
    }

    if include_rebalance_cost:
        total_row["rebalance_cost"] = sum(_safe_float(r.get("rebalance_cost")) for r in periods)
    if include_bankrupt:
        total_row["bankrupt"] = any(bool(r.get("bankrupt", False)) for r in periods)
    return total_row


def _format_period_table(periods: List[Dict[str, Any]]) -> str:
    headers = [
        "Period",
        "Start Eq",
        "End Eq",
        "Ret %",
        "Cum %",
        "Per DD",
        "Glb DD",
        "Trades (Open)",
        "Win%",
        "PF",
        "Realized PnL",
        "Sharpe",
    ]
    alignments = [
        "left",
        "right",
        "right",
        "right",
        "right",
        "right",
        "right",
        "right",
        "right",
        "right",
        "right",
        "right",
    ]
    rows: List[List[str]] = []
    for row in periods:
        if not isinstance(row, dict):
            continue
        trades_str = f"{_safe_int(row.get('total_trades'))} ({_safe_int(row.get('carried_open_trades'))})"
        rows.append(
            [
                str(row.get("period", "n/a")),
                _format_money(_safe_float(row.get("start_equity"))),
                _format_money(_safe_float(row.get("end_equity"))),
                _format_pct(row.get("period_return"), signed=True),
                _format_pct(row.get("cumulative_return"), signed=True),
                _format_pct(row.get("period_max_drawdown"), signed=False),
                _format_pct(row.get("global_max_drawdown"), signed=False),
                trades_str,
                _format_pct(row.get("win_rate"), signed=False, decimals=1),
                _format_profit_factor(
                    row.get("profit_factor"),
                    bool(row.get("profit_factor_infinite", False)),
                ),
                _format_money(_safe_float(row.get("realized_pnl")), signed=True),
                _format_sharpe(row.get("sharpe_ratio")),
            ]
        )
    return _render_ascii_table(headers=headers, rows=rows, alignments=alignments)


def _format_detailed_period_blocks(periods: List[Dict[str, Any]]) -> List[str]:
    lines: List[str] = []
    for idx, row in enumerate(periods):
        if not isinstance(row, dict):
            continue
        if idx > 0:
            lines.append("-" * 80)
        period_key = str(row.get("period", "n/a"))
        p_start = _short_date(row.get("period_start"))
        p_end = _short_date(row.get("period_end"))
        bars = _safe_int(row.get("bars_count"))
        partial_str = "Yes" if bool(row.get("is_partial", False)) else "No"
        header_line = f"[{period_key}] {p_start} -> {p_end} | Bars: {bars} | Partial: {partial_str}"
        if bool(row.get("bankrupt", False)):
            header_line += " | BANKRUPT"
        lines.append(header_line)

        lines.append(
            "  Equity : "
            f"Start {_format_money(_safe_float(row.get('start_equity')))} -> "
            f"End {_format_money(_safe_float(row.get('end_equity')))} "
            f"(Delta {_format_money(_safe_float(row.get('equity_change')), signed=True)}) | "
            f"Ret: {_format_pct(row.get('period_return'), signed=True)} | "
            f"Cum: {_format_pct(row.get('cumulative_return'), signed=True)}"
        )
        lines.append(
            "  Risk   : "
            f"Period DD: {_format_pct(row.get('period_max_drawdown'), signed=False)} | "
            f"Global DD: {_format_pct(row.get('global_max_drawdown'), signed=False)} | "
            f"Sharpe: {_format_sharpe(row.get('sharpe_ratio'))}"
        )
        lines.append(
            "  Trades : "
            f"Closed {_safe_int(row.get('total_trades'))} "
            f"({_safe_int(row.get('winning_trades'))}W / {_safe_int(row.get('losing_trades'))}L) | "
            f"Opened: {_safe_int(row.get('opened_trades'))} | "
            f"Carried Open: {_safe_int(row.get('carried_open_trades'))} | "
            f"Win%: {_format_pct(row.get('win_rate'), signed=False, decimals=1)} | "
            f"PF: {_format_profit_factor(row.get('profit_factor'), bool(row.get('profit_factor_infinite', False)))}"
        )
        pnl_line = (
            "  PnL    : "
            f"Realized {_format_money(_safe_float(row.get('realized_pnl')), signed=True)} | "
            f"Unrealized Delta {_format_money(_safe_float(row.get('unrealized_pnl_delta')), signed=True)} | "
            f"Gross Profit {_format_money(_safe_float(row.get('gross_profit')))} | "
            f"Gross Loss {_format_money(_safe_float(row.get('gross_loss')))} | "
            f"Commission {_format_money(_safe_float(row.get('commission')))}"
        )
        if "rebalance_cost" in row:
            pnl_line += f" | Rebalance Cost {_format_money(_safe_float(row.get('rebalance_cost')))}"
        lines.append(pnl_line)
        lines.append(
            "  Quality: "
            f"Expectancy {_format_money(_safe_float(row.get('expectancy')), signed=True)} | "
            f"Avg R-Mult {_safe_float(row.get('avg_r_multiple')):.2f}R"
        )
    return lines


def _format_period_distribution_lines(aggregates: Dict[str, Any], period_count: int) -> List[str]:
    pos = _safe_int(aggregates.get("positive_periods"))
    neg = _safe_int(aggregates.get("negative_periods"))
    flat = _safe_int(aggregates.get("flat_periods"))
    total = period_count if period_count > 0 else (pos + neg + flat)
    pos_rate = _safe_float(aggregates.get("positive_period_rate"), default=(pos / total) if total > 0 else 0.0)
    neg_rate = (neg / total) if total > 0 else 0.0

    best_str = _format_period_extremum(aggregates.get("best_period"))
    worst_str = _format_period_extremum(aggregates.get("worst_period"))

    avg_ret = _format_pct(aggregates.get("avg_period_return"), signed=True)
    med_ret = _format_pct(aggregates.get("median_period_return"), signed=True)
    std_ret = _format_pct(aggregates.get("std_period_return"), signed=False)
    max_win = _safe_int(aggregates.get("max_consecutive_winning_periods"))
    max_loss = _safe_int(aggregates.get("max_consecutive_losing_periods"))

    line1 = (
        f"Periods: {total} | "
        f"Positive: {pos} ({_format_pct(pos_rate, signed=False, decimals=1)}) | "
        f"Negative: {neg} ({_format_pct(neg_rate, signed=False, decimals=1)})"
    )
    if flat > 0:
        line1 += f" | Flat: {flat}"
    line1 += f" | Best: {best_str} | Worst: {worst_str}"

    line2 = (
        f"Avg Return: {avg_ret} | Median Return: {med_ret} | Std Return: {std_ret} | "
        f"Max Win Streak: {max_win} | Max Loss Streak: {max_loss}"
    )
    return [line1, line2]


def _build_markdown_distribution_bullets(aggregates: Dict[str, Any], period_count: int) -> List[str]:
    pos = _safe_int(aggregates.get("positive_periods"))
    neg = _safe_int(aggregates.get("negative_periods"))
    flat = _safe_int(aggregates.get("flat_periods"))
    total = period_count if period_count > 0 else (pos + neg + flat)
    pos_rate = _safe_float(aggregates.get("positive_period_rate"), default=(pos / total) if total > 0 else 0.0)
    neg_rate = (neg / total) if total > 0 else 0.0

    return [
        f"- Total periods: {total} (Positive: {pos} [{_format_pct(pos_rate, signed=False, decimals=1)}], Negative: {neg} [{_format_pct(neg_rate, signed=False, decimals=1)}], Flat: {flat})",
        f"- Best period: {_format_period_extremum(aggregates.get('best_period'))}",
        f"- Worst period: {_format_period_extremum(aggregates.get('worst_period'))}",
        f"- Average period return: {_format_pct(aggregates.get('avg_period_return'), signed=True)} | Median: {_format_pct(aggregates.get('median_period_return'), signed=True)} | Std: {_format_pct(aggregates.get('std_period_return'), signed=False)}",
        f"- Max consecutive winning periods: {_safe_int(aggregates.get('max_consecutive_winning_periods'))} | Max consecutive losing periods: {_safe_int(aggregates.get('max_consecutive_losing_periods'))}",
    ]


def _format_full_summary_lines(full: Dict[str, Any]) -> List[str]:
    final_cap = _format_money(_safe_float(full.get("final_capital")))
    total_ret = _format_pct(full.get("total_return"), signed=True)
    cagr = _format_pct(full.get("cagr"), signed=True)
    max_dd = _format_pct(full.get("max_drawdown"), signed=False)
    sharpe = _format_sharpe(full.get("sharpe_ratio"))
    sortino = _format_sharpe(full.get("sortino_ratio"))
    calmar = _format_sharpe(full.get("calmar_ratio"))
    pf = _format_profit_factor(
        full.get("profit_factor"),
        bool(full.get("profit_factor_infinite", False)),
    )
    win_rate = _format_pct(full.get("win_rate"), signed=False, decimals=1)
    trades_str = (
        f"{_safe_int(full.get('total_trades'))} "
        f"({_safe_int(full.get('winning_trades'))}W / {_safe_int(full.get('losing_trades'))}L)"
    )
    expectancy = _format_money(_safe_float(full.get("expectancy")), signed=True)
    avg_r = f"{_safe_float(full.get('avg_r_multiple')):.2f}R"

    return [
        f"Final Capital : {final_cap:<16} | Total Return  : {total_ret:<12} | CAGR          : {cagr}",
        f"Max Drawdown  : {max_dd:<16} | Sharpe Ratio  : {sharpe:<12} | Sortino Ratio : {sortino}",
        f"Calmar Ratio  : {calmar:<16} | Profit Factor : {pf:<12} | Win Rate      : {win_rate}",
        f"Total Trades  : {trades_str:<16} | Expectancy    : {expectancy:<12} | Avg R-Mult    : {avg_r}",
    ]


def _format_reconciliation_line(reconciliation: Dict[str, Any]) -> str:
    passed = bool(reconciliation.get("passed", False))
    status = "PASS" if passed else "FAIL"
    compounded = _format_pct(reconciliation.get("compounded_return_from_periods"), signed=True)
    full_ret = _format_pct(reconciliation.get("full_total_return"), signed=True)
    sum_trades = _safe_int(reconciliation.get("sum_period_closed_trades"))
    full_trades = _safe_int(reconciliation.get("full_closed_trades"))
    unattributed = _safe_int(reconciliation.get("unattributed_trades"))

    parts = [
        f"Compounded {compounded} == Full {full_ret}",
        f"Trades {sum_trades} == {full_trades}"
        + (f" (+{unattributed} unattributed)" if unattributed > 0 else ""),
    ]
    if "leg_attribution_reconciled" in reconciliation:
        leg_ok = "PASS" if bool(reconciliation.get("leg_attribution_reconciled")) else "FAIL"
        max_diff = _safe_float(reconciliation.get("max_leg_attribution_pnl_diff"))
        parts.append(f"Leg Attribution {leg_ok} (max diff ${max_diff:.6f})")
    reason = reconciliation.get("reason")
    if not passed and reason:
        parts.append(f"Reason: {reason}")
    return f"Reconciliation: {status} ({' | '.join(parts)})"


def _format_portfolio_level2_note(
    periodic_report: Dict[str, Any],
    artifacts: Dict[str, Any],
) -> Optional[str]:
    leg_method = str(periodic_report.get("leg_attribution_method", "")).strip()
    periodic_legs_csv = artifacts.get("periodic_legs_csv")
    if periodic_legs_csv:
        method_tag = f" [{leg_method}]" if leg_method else ""
        return f"Portfolio Level-2 Per-Leg Attribution{method_tag}: {periodic_legs_csv}"
    if periodic_report.get("leg_periods"):
        method_tag = f" [{leg_method}]" if leg_method else ""
        return (
            f"Portfolio Level-2 Per-Leg Attribution{method_tag}: "
            "stored in summary JSON (reports.periodic_report.leg_periods)"
        )
    return None


def _resolve_full_summary(
    payload: Dict[str, Any],
    periodic_report: Optional[Dict[str, Any]],
) -> Dict[str, Any]:
    summary = payload.get("summary") if isinstance(payload, dict) and isinstance(payload.get("summary"), dict) else {}
    metrics = payload.get("metrics") if isinstance(payload, dict) and isinstance(payload.get("metrics"), dict) else {}
    run = payload.get("run") if isinstance(payload, dict) and isinstance(payload.get("run"), dict) else {}
    fs = (
        periodic_report.get("full_summary")
        if isinstance(periodic_report, dict) and isinstance(periodic_report.get("full_summary"), dict)
        else {}
    )

    def _pick(*values: Any) -> Any:
        for val in values:
            if val is not None:
                return val
        return None

    initial_capital = _safe_float(_pick(fs.get("initial_capital"), metrics.get("initial_capital"), summary.get("initial_capital")))
    final_capital = _safe_float(_pick(fs.get("final_capital"), metrics.get("final_capital"), summary.get("final_capital")))
    equity_change = _safe_float(
        _pick(fs.get("equity_change"), metrics.get("total_pnl")),
        default=final_capital - initial_capital,
    )

    raw_pf = _pick(fs.get("profit_factor"), metrics.get("profit_factor"), summary.get("profit_factor"))
    pf_inf = bool(fs.get("profit_factor_infinite", False))
    if isinstance(raw_pf, (int, float)) and not isinstance(raw_pf, bool) and math.isinf(float(raw_pf)):
        pf_inf = True
        pf_val: Optional[float] = None
    elif isinstance(raw_pf, str) and raw_pf.strip().lower() in {"inf", "+inf", "infinity"}:
        pf_inf = True
        pf_val = None
    else:
        pf_val = _safe_optional_float(raw_pf)

    return {
        "start": _pick(fs.get("start"), run.get("start")),
        "end": _pick(fs.get("end"), run.get("end")),
        "initial_capital": initial_capital,
        "final_capital": final_capital,
        "equity_change": equity_change,
        "total_return": _safe_float(_pick(fs.get("total_return"), metrics.get("total_return"), summary.get("total_return"))),
        "cagr": _safe_float(_pick(fs.get("cagr"), metrics.get("cagr"), summary.get("cagr"))),
        "max_drawdown": _safe_float(_pick(fs.get("max_drawdown"), metrics.get("max_drawdown"), summary.get("max_drawdown"))),
        "sharpe_ratio": _safe_optional_float(_pick(fs.get("sharpe_ratio"), metrics.get("sharpe_ratio"), summary.get("sharpe_ratio"))),
        "sortino_ratio": _safe_optional_float(_pick(fs.get("sortino_ratio"), metrics.get("sortino_ratio"), summary.get("sortino_ratio"))),
        "calmar_ratio": _safe_optional_float(_pick(fs.get("calmar_ratio"), metrics.get("calmar_ratio"), summary.get("calmar_ratio"))),
        "total_trades": _safe_int(_pick(fs.get("total_trades"), metrics.get("total_trades"), summary.get("total_trades"))),
        "winning_trades": _safe_int(_pick(fs.get("winning_trades"), metrics.get("winning_trades"), summary.get("winning_trades"))),
        "losing_trades": _safe_int(_pick(fs.get("losing_trades"), metrics.get("losing_trades"), summary.get("losing_trades"))),
        "win_rate": _safe_float(_pick(fs.get("win_rate"), metrics.get("win_rate"), summary.get("win_rate"))),
        "total_pnl": _safe_float(_pick(fs.get("total_pnl"), metrics.get("total_pnl"), summary.get("total_pnl"))),
        "profit_factor": pf_val,
        "profit_factor_infinite": pf_inf,
        "expectancy": _safe_float(_pick(fs.get("expectancy"), metrics.get("expectancy"), summary.get("expectancy"))),
        "avg_r_multiple": _safe_float(_pick(fs.get("avg_r_multiple"), metrics.get("avg_r_multiple"), summary.get("avg_r_multiple"))),
    }


def _build_risk_flags(full: Dict[str, Any], periodic_report: Optional[Dict[str, Any]]) -> List[str]:
    total_trades = _safe_int(full.get("total_trades"))
    max_drawdown = _safe_float(full.get("max_drawdown"))
    sharpe = full.get("sharpe_ratio")
    pf = full.get("profit_factor")
    pf_inf = bool(full.get("profit_factor_infinite", False))

    risk_flags: List[str] = []
    if total_trades < 20:
        risk_flags.append("Sample size is small (<20 closed trades); stability of statistics is limited.")
    if abs(max_drawdown) >= 0.20:
        risk_flags.append("Max drawdown is elevated for many institutional risk mandates.")
    if sharpe is None or float(sharpe) < 0.75:
        risk_flags.append("Risk-adjusted return is modest (Sharpe < 0.75 or insufficient sample).")
    if total_trades < 40 and ((pf_inf and total_trades > 0) or (pf is not None and float(pf) > 5.0)):
        risk_flags.append("High profit factor with low trade count may indicate concentration risk.")
    if isinstance(periodic_report, dict):
        reconciliation = periodic_report.get("reconciliation")
        if isinstance(reconciliation, dict) and not bool(reconciliation.get("passed", True)):
            risk_flags.append("Periodic reconciliation failed; audit boundary equity and trade attribution before trusting results.")
    if not risk_flags:
        risk_flags.append("No immediate critical red flags from top-line metrics; validate with out-of-sample tests.")
    return risk_flags


def _format_period_extremum(item: Any) -> str:
    if not isinstance(item, dict):
        return "n/a"
    period_name = str(item.get("period", "")).strip()
    if not period_name:
        return "n/a"
    return f"{period_name} ({_format_pct(item.get('period_return'), signed=True)})"


def _render_ascii_table(
    headers: Sequence[str],
    rows: Sequence[Sequence[str]],
    alignments: Optional[Sequence[str]] = None,
) -> str:
    if _tabulate is not None:
        return str(
            _tabulate(
                rows,
                headers=headers,
                tablefmt="presto",
                colalign=tuple(alignments) if alignments is not None else None,
                disable_numparse=True,
            )
        )

    widths = [len(str(h)) for h in headers]
    for row in rows:
        for idx, cell in enumerate(row):
            widths[idx] = max(widths[idx], len(str(cell)))

    aligns = list(alignments) if alignments is not None else ["left"] * len(headers)

    def _fmt_row(values: Sequence[str]) -> str:
        formatted: List[str] = []
        for idx, val in enumerate(values):
            text = str(val)
            w = widths[idx]
            formatted.append(text.rjust(w) if aligns[idx] == "right" else text.ljust(w))
        return " " + " | ".join(formatted)

    header_line = _fmt_row(headers)
    sep_line = "-+-".join("-" * (w + (1 if idx == 0 else 0)) for idx, w in enumerate(widths))
    body_lines = [_fmt_row(row) for row in rows]
    return "\n".join([header_line, sep_line, *body_lines])


def _safe_float(value: Any, default: float = 0.0) -> float:
    parsed = _safe_optional_float(value)
    return default if parsed is None else parsed


def _safe_optional_float(value: Any) -> Optional[float]:
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        num = float(value)
        return num if math.isfinite(num) else None

    if hasattr(value, "item"):
        try:
            return _safe_optional_float(value.item())
        except Exception:
            return None

    text = str(value).strip()
    if not text:
        return None
    lower = text.lower()
    if lower in {"n/a", "na", "none", "nan", "inf", "+inf", "-inf", "infinity", "-infinity"}:
        return None

    text = text.replace(",", "")
    if text.startswith("+$"):
        text = text[2:]
    elif text.startswith("-$"):
        text = "-" + text[2:]
    elif text.startswith("$"):
        text = text[1:]

    is_pct = text.endswith("%")
    if is_pct:
        text = text[:-1]
    try:
        num = float(text)
    except ValueError:
        return None
    if not math.isfinite(num):
        return None
    return num / 100.0 if is_pct else num


def _safe_int(value: Any, default: int = 0) -> int:
    if value is None or isinstance(value, bool):
        return default
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        return int(value) if math.isfinite(value) else default
    if hasattr(value, "item"):
        try:
            return _safe_int(value.item(), default=default)
        except Exception:
            return default
    text = str(value).strip().replace(",", "")
    if not text:
        return default
    try:
        num = float(text)
        return int(num) if math.isfinite(num) else default
    except ValueError:
        return default


def _format_money(value: float, signed: bool = False) -> str:
    num = value if math.isfinite(value) else 0.0
    if signed:
        sign = "+" if num >= 0.0 else "-"
        return f"{sign}${abs(num):,.2f}"
    if num < 0.0:
        return f"-${abs(num):,.2f}"
    return f"${num:,.2f}"


def _format_pct(value: Any, signed: bool = False, decimals: int = 2) -> str:
    parsed = _safe_optional_float(value)
    if parsed is None:
        return "n/a"
    pct = parsed * 100.0
    if signed:
        return f"{pct:+.{decimals}f}%"
    return f"{pct:.{decimals}f}%"


def _format_sharpe(value: Any) -> str:
    parsed = _safe_optional_float(value)
    if parsed is None:
        return "n/a"
    return f"{parsed:.2f}"


def _format_profit_factor(value: Any, is_infinite: bool = False) -> str:
    if is_infinite:
        return "INF"
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        num = float(value)
        if math.isinf(num):
            return "INF"
        if math.isnan(num):
            return "n/a"
        return f"{num:.2f}"
    if isinstance(value, str) and value.strip().lower() in {"inf", "+inf", "infinity"}:
        return "INF"
    parsed = _safe_optional_float(value)
    if parsed is None:
        return "n/a"
    return f"{parsed:.2f}"


def _short_date(value: Any) -> str:
    text = str(value or "").strip()
    if not text:
        return "n/a"
    if len(text) >= 10 and text[4] == "-" and text[7] == "-":
        return text[:10]
    return text
