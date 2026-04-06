from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List

import numpy as np
import pandas as pd

from quantsystem.domain.entities import TradeRecord
from quantsystem.domain.services import BacktestResult
from quantsystem.domain.services.performance_metrics import infer_periods_per_year


def save_backtest_visualizations(
    result: BacktestResult,
    metrics: Dict[str, Any],
    out_dir: Path,
    run_slug: str,
    chart_format: str = "png",
    dpi: int = 140,
) -> List[Path]:
    """Generate professional chart artifacts for one backtest run."""
    if result.equity_curve is None or len(result.equity_curve) == 0:
        return []

    try:
        import matplotlib.pyplot as plt
    except Exception:
        return []

    style_name = _pick_style(plt)
    plt.style.use(style_name)

    fmt = str(chart_format or "png").lower()
    if fmt not in {"png", "svg", "pdf"}:
        fmt = "png"

    clean_dpi = int(dpi) if int(dpi) > 0 else 140

    charts: List[Path] = []

    equity_path = out_dir / f"{run_slug}_equity.{fmt}"
    if _save_equity_drawdown_chart(result, equity_path, clean_dpi):
        charts.append(equity_path)

    dashboard_path = out_dir / f"{run_slug}_dashboard.{fmt}"
    if _save_performance_dashboard(result, metrics, dashboard_path, clean_dpi):
        charts.append(dashboard_path)

    trade_path = out_dir / f"{run_slug}_trades_dashboard.{fmt}"
    if _save_trades_dashboard(result, trade_path, clean_dpi):
        charts.append(trade_path)

    return charts


def _save_equity_drawdown_chart(result: BacktestResult, file_path: Path, dpi: int) -> bool:
    import matplotlib.pyplot as plt

    eq = result.equity_curve.sort_index()
    dd = result.drawdown_curve.sort_index() if result.drawdown_curve is not None else None

    fig, axes = plt.subplots(nrows=2, ncols=1, figsize=(13, 8), sharex=True)

    axes[0].plot(eq.index, eq.values, color="#1f78b4", linewidth=2.0, label="Equity")
    axes[0].set_title(f"Equity Curve | {result.strategy_name} | {result.symbol}")
    axes[0].set_ylabel("Equity")
    axes[0].legend(loc="upper left")
    axes[0].grid(True, alpha=0.25)

    if dd is not None and len(dd) > 0:
        axes[1].fill_between(dd.index, dd.values * 100.0, 0, color="#d62728", alpha=0.35)
        axes[1].plot(dd.index, dd.values * 100.0, color="#d62728", linewidth=1.2)
    axes[1].set_title("Drawdown (%)")
    axes[1].set_ylabel("Drawdown %")
    axes[1].grid(True, alpha=0.25)
    _format_time_axis(axes[1])

    fig.tight_layout()
    fig.savefig(file_path, dpi=dpi)
    plt.close(fig)
    return True


def _save_performance_dashboard(
    result: BacktestResult,
    metrics: Dict[str, Any],
    file_path: Path,
    dpi: int,
) -> bool:
    import matplotlib.pyplot as plt

    eq = result.equity_curve.sort_index()
    returns = eq.pct_change().dropna()
    dd = result.drawdown_curve.sort_index() if result.drawdown_curve is not None else None

    monthly = _monthly_returns(eq)
    rolling = _rolling_sharpe(result.timeframe, eq, window=63)

    fig, axes = plt.subplots(nrows=2, ncols=2, figsize=(16, 10))

    # Equity curve
    ax_eq = axes[0, 0]
    ax_eq.plot(eq.index, eq.values, color="#1f78b4", linewidth=2.0)
    ax_eq.set_title("Equity Curve")
    ax_eq.grid(True, alpha=0.25)
    ax_eq.set_ylabel("Capital")
    _format_time_axis(ax_eq)

    # Drawdown
    ax_dd = axes[0, 1]
    if dd is not None and len(dd) > 0:
        ax_dd.fill_between(dd.index, dd.values * 100.0, 0, color="#d62728", alpha=0.35)
        ax_dd.plot(dd.index, dd.values * 100.0, color="#d62728", linewidth=1.2)
    ax_dd.set_title("Drawdown (%)")
    ax_dd.grid(True, alpha=0.25)
    ax_dd.set_ylabel("%")
    _format_time_axis(ax_dd)

    # Monthly returns
    ax_month = axes[1, 0]
    if len(monthly) > 0:
        colors = ["#2ca02c" if v >= 0 else "#d62728" for v in monthly.values]
        ax_month.bar(monthly.index, monthly.values * 100.0, width=18.0, color=colors, alpha=0.9)
        ax_month.axhline(0.0, color="#444444", linewidth=1.0)
        ax_month.set_ylabel("%")
        _format_time_axis(ax_month)
    else:
        ax_month.text(0.5, 0.5, "No monthly returns", ha="center", va="center")
    ax_month.set_title("Monthly Returns (%)")
    ax_month.grid(True, axis="y", alpha=0.25)

    # Rolling Sharpe + metrics summary text
    ax_roll = axes[1, 1]
    if len(rolling) > 0:
        ax_roll.plot(rolling.index, rolling.values, color="#9467bd", linewidth=1.8)
        ax_roll.axhline(0.0, color="#444444", linewidth=1.0)
        _format_time_axis(ax_roll)
    else:
        ax_roll.text(0.5, 0.5, "Insufficient data for rolling Sharpe", ha="center", va="center")
    ax_roll.set_title("Rolling Sharpe (63 periods)")
    ax_roll.grid(True, alpha=0.25)

    summary_text = (
        f"Return: {float(metrics.get('total_return', 0.0)) * 100.0:.2f}%\n"
        f"Max DD: {float(metrics.get('max_drawdown', 0.0)) * 100.0:.2f}%\n"
        f"Sharpe: {float(metrics.get('sharpe_ratio', 0.0)):.2f}\n"
        f"Sortino: {float(metrics.get('sortino_ratio', 0.0)):.2f}\n"
        f"Calmar: {float(metrics.get('calmar_ratio', 0.0)):.2f}\n"
        f"Trades: {int(metrics.get('total_trades', 0))}\n"
        f"Win rate: {float(metrics.get('win_rate', 0.0)) * 100.0:.1f}%"
    )

    ax_roll.text(
        0.02,
        0.98,
        summary_text,
        transform=ax_roll.transAxes,
        va="top",
        ha="left",
        bbox={"facecolor": "white", "alpha": 0.8, "edgecolor": "#cccccc"},
    )

    fig.suptitle(f"Performance Dashboard | {result.strategy_name} | {result.symbol}", fontsize=14)
    fig.tight_layout()
    fig.savefig(file_path, dpi=dpi)
    plt.close(fig)
    return True


def _save_trades_dashboard(result: BacktestResult, file_path: Path, dpi: int) -> bool:
    import matplotlib.pyplot as plt

    trades = [t for t in result.trades if t.is_closed]
    if not trades:
        fig, ax = plt.subplots(figsize=(10, 4))
        ax.text(0.5, 0.5, "No closed trades for trade analytics", ha="center", va="center")
        ax.set_axis_off()
        fig.tight_layout()
        fig.savefig(file_path, dpi=dpi)
        plt.close(fig)
        return True

    trade_df = _trade_dataframe(trades)

    fig, axes = plt.subplots(nrows=2, ncols=2, figsize=(16, 10))

    # Trade PnL timeline
    ax_tl = axes[0, 0]
    colors = ["#2ca02c" if v >= 0 else "#d62728" for v in trade_df["pnl"].values]
    ax_tl.bar(trade_df["exit_time"], trade_df["pnl"], color=colors, alpha=0.85)
    ax_tl.axhline(0.0, color="#444444", linewidth=1.0)
    ax_tl.set_title("Trade PnL Timeline")
    ax_tl.set_ylabel("PnL")
    ax_tl.grid(True, axis="y", alpha=0.25)
    _format_time_axis(ax_tl)

    # PnL distribution
    ax_hist = axes[0, 1]
    ax_hist.hist(trade_df["pnl"], bins=min(30, max(5, len(trade_df))), color="#1f78b4", alpha=0.8)
    ax_hist.axvline(0.0, color="#444444", linewidth=1.0)
    ax_hist.set_title("PnL Distribution")
    ax_hist.set_xlabel("PnL")
    ax_hist.grid(True, alpha=0.25)

    # Cumulative trade PnL
    ax_cum = axes[1, 0]
    cum = trade_df["pnl"].cumsum()
    ax_cum.plot(trade_df["exit_time"], cum, color="#ff7f0e", linewidth=2.0)
    ax_cum.axhline(0.0, color="#444444", linewidth=1.0)
    ax_cum.set_title("Cumulative Trade PnL")
    ax_cum.set_ylabel("PnL")
    ax_cum.grid(True, alpha=0.25)
    _format_time_axis(ax_cum)

    # Win/Loss summary
    ax_wl = axes[1, 1]
    win_count = int((trade_df["pnl"] > 0).sum())
    loss_count = int((trade_df["pnl"] < 0).sum())
    flat_count = int((trade_df["pnl"] == 0).sum())
    labels = ["Win", "Loss", "Flat"]
    values = [win_count, loss_count, flat_count]
    colors_pie = ["#2ca02c", "#d62728", "#bdbdbd"]

    if sum(values) > 0:
        ax_wl.pie(values, labels=labels, autopct="%1.1f%%", colors=colors_pie, startangle=90)
    else:
        ax_wl.text(0.5, 0.5, "No trades", ha="center", va="center")
    ax_wl.set_title("Trade Outcomes")

    fig.suptitle(f"Trade Analytics | {result.strategy_name} | {result.symbol}", fontsize=14)
    fig.tight_layout()
    fig.savefig(file_path, dpi=dpi)
    plt.close(fig)
    return True


def _monthly_returns(equity_curve: pd.Series) -> pd.Series:
    if equity_curve is None or len(equity_curve) < 2:
        return pd.Series(dtype=float)
    eq = equity_curve.sort_index()
    return eq.resample("ME").last().pct_change().dropna()


def _rolling_sharpe(timeframe: str, equity_curve: pd.Series, window: int = 63) -> pd.Series:
    if equity_curve is None or len(equity_curve) < max(5, window):
        return pd.Series(dtype=float)

    returns = equity_curve.sort_index().pct_change().dropna()
    if len(returns) < window:
        return pd.Series(dtype=float)

    periods = infer_periods_per_year(timeframe, equity_curve)
    roll_mean = returns.rolling(window=window).mean()
    roll_std = returns.rolling(window=window).std()
    sharpe = (roll_mean / roll_std) * np.sqrt(periods)
    return sharpe.replace([np.inf, -np.inf], np.nan).dropna()


def _trade_dataframe(trades: List[TradeRecord]) -> pd.DataFrame:
    rows: List[Dict[str, Any]] = []
    for trade in trades:
        ts = trade.exit_time or trade.entry_time
        rows.append(
            {
                "trade_id": trade.trade_id,
                "exit_time": pd.to_datetime(ts),
                "pnl": float(trade.pnl),
                "pnl_percent": float(trade.pnl_percent),
                "bars_held": int(trade.bars_held),
                "direction": trade.direction,
            }
        )

    df = pd.DataFrame(rows)
    if len(df) == 0:
        return df

    return df.sort_values(by="exit_time").reset_index(drop=True)


def _pick_style(plt_module) -> str:
    preferred = [
        "seaborn-v0_8-whitegrid",
        "seaborn-whitegrid",
        "ggplot",
        "default",
    ]
    available = set(plt_module.style.available)
    for style in preferred:
        if style in available:
            return style
    return "default"


def _format_time_axis(ax) -> None:
    """Apply concise date formatting to keep long backtests readable."""
    try:
        import matplotlib.dates as mdates
    except Exception:
        return

    locator = mdates.AutoDateLocator(minticks=4, maxticks=8)
    formatter = mdates.ConciseDateFormatter(locator)
    ax.xaxis.set_major_locator(locator)
    ax.xaxis.set_major_formatter(formatter)
    ax.tick_params(axis="x", labelrotation=0)
