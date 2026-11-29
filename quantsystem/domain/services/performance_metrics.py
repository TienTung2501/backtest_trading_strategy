"""Performance metrics calculator from trades and equity curve."""

from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd

from quantsystem.domain.entities import TradeRecord


def compute_metrics(
    trades: List[TradeRecord],
    equity_curve: Optional[pd.Series] = None,
    initial_capital: float = 10_000.0,
    final_capital: Optional[float] = None,
    risk_free_rate: float = 0.0,
    periods_per_year: Optional[int] = None,
    timeframe: Optional[str] = None,
) -> Dict[str, Any]:
    """Compute comprehensive trading metrics."""
    if periods_per_year is None:
        periods_per_year = infer_periods_per_year(timeframe=timeframe, equity_curve=equity_curve)

    closed = [t for t in trades if t.is_closed]
    n = len(closed)

    if n == 0:
        return _empty_metrics(initial_capital)

    pnls = np.array([t.pnl for t in closed])
    pnl_pcts = np.array([t.pnl_percent for t in closed])
    r_multiples = np.array([t.r_multiple for t in closed])
    bars_held = np.array([t.bars_held for t in closed])

    winners = pnls[pnls > 0]
    losers = pnls[pnls < 0]

    total_pnl = float(pnls.sum())
    if final_capital is not None:
        actual_final = final_capital
    else:
        actual_final = initial_capital + total_pnl
    total_return = (actual_final - initial_capital) / initial_capital
    win_rate = len(winners) / n if n > 0 else 0.0

    gross_profit = float(winners.sum()) if len(winners) > 0 else 0.0
    gross_loss = float(abs(losers.sum())) if len(losers) > 0 else 0.0
    profit_factor = gross_profit / gross_loss if gross_loss > 0 else (float("inf") if gross_profit > 0 else 0.0)

    expectancy = float(pnls.mean())
    expectancy_pct = float(pnl_pcts.mean()) * 100

    avg_r = float(r_multiples.mean()) if len(r_multiples) > 0 else 0.0
    avg_winner_r = float(r_multiples[pnls > 0].mean()) if len(winners) > 0 else 0.0
    avg_loser_r = float(r_multiples[pnls < 0].mean()) if len(losers) > 0 else 0.0

    avg_win = float(winners.mean()) if len(winners) > 0 else 0.0
    avg_loss = float(losers.mean()) if len(losers) > 0 else 0.0

    max_win_streak, max_loss_streak = _streaks(pnls)

    max_dd = 0.0
    max_dd_duration = 0
    if equity_curve is not None and len(equity_curve) > 1:
        eq = equity_curve.values
        peak = np.maximum.accumulate(eq)
        dd = (eq - peak) / peak
        max_dd = float(dd.min())

        in_dd = peak > eq
        if in_dd.any():
            runs = np.diff(np.where(np.concatenate(([in_dd[0]], in_dd[:-1] != in_dd[1:], [True])))[0])[::2]
            max_dd_duration = int(runs.max()) if len(runs) > 0 else 0

    sharpe = sortino = calmar = cagr = 0.0
    if equity_curve is not None and len(equity_curve) > 1:
        if initial_capital > 0 and actual_final > 0 and periods_per_year > 0:
            years = len(equity_curve) / periods_per_year
            if years > 0:
                cagr = float((actual_final / initial_capital) ** (1.0 / years) - 1.0)
                if max_dd != 0:
                    calmar = float(cagr / abs(max_dd))

    if equity_curve is not None and len(equity_curve) > 2:
        returns = equity_curve.pct_change().dropna()
        if len(returns) > 0 and returns.std() > 0:
            excess = returns.mean() - risk_free_rate / periods_per_year
            sharpe = float(excess / returns.std() * np.sqrt(periods_per_year))

            downside = returns[returns < 0]
            if len(downside) > 0 and downside.std() > 0:
                sortino = float(excess / downside.std() * np.sqrt(periods_per_year))

    avg_bars = float(bars_held.mean()) if len(bars_held) > 0 else 0.0

    return {
        "total_trades": n,
        "winning_trades": len(winners),
        "losing_trades": len(losers),
        "win_rate": win_rate,
        "total_pnl": total_pnl,
        "total_return": total_return,
        "cagr": cagr,
        "final_capital": actual_final,
        "gross_profit": gross_profit,
        "gross_loss": gross_loss,
        "profit_factor": profit_factor,
        "expectancy": expectancy,
        "expectancy_pct": expectancy_pct,
        "expectancy_r": avg_r,
        "avg_win": avg_win,
        "avg_loss": avg_loss,
        "avg_r_multiple": avg_r,
        "avg_winner_r": avg_winner_r,
        "avg_loser_r": avg_loser_r,
        "max_drawdown": max_dd,
        "max_dd_duration_bars": max_dd_duration,
        "sharpe_ratio": sharpe,
        "sortino_ratio": sortino,
        "calmar_ratio": calmar,
        "max_win_streak": max_win_streak,
        "max_loss_streak": max_loss_streak,
        "avg_bars_held": avg_bars,
    }


def _streaks(pnls: np.ndarray):
    max_w = max_l = cur_w = cur_l = 0
    for p in pnls:
        if p > 0:
            cur_w += 1
            cur_l = 0
            max_w = max(max_w, cur_w)
        else:
            cur_l += 1
            cur_w = 0
            max_l = max(max_l, cur_l)
    return max_w, max_l


def _empty_metrics(initial_capital: float) -> Dict[str, Any]:
    return {
        "total_trades": 0,
        "winning_trades": 0,
        "losing_trades": 0,
        "win_rate": 0.0,
        "total_pnl": 0.0,
        "total_return": 0.0,
        "cagr": 0.0,
        "final_capital": initial_capital,
        "gross_profit": 0.0,
        "gross_loss": 0.0,
        "profit_factor": 0.0,
        "expectancy": 0.0,
        "expectancy_pct": 0.0,
        "expectancy_r": 0.0,
        "avg_win": 0.0,
        "avg_loss": 0.0,
        "avg_r_multiple": 0.0,
        "avg_winner_r": 0.0,
        "avg_loser_r": 0.0,
        "max_drawdown": 0.0,
        "max_dd_duration_bars": 0,
        "sharpe_ratio": 0.0,
        "sortino_ratio": 0.0,
        "calmar_ratio": 0.0,
        "max_win_streak": 0,
        "max_loss_streak": 0,
        "avg_bars_held": 0.0,
    }


def infer_periods_per_year(timeframe: Optional[str], equity_curve: Optional[pd.Series] = None) -> int:
    """Infer annualization periods from timeframe or, as fallback, equity index spacing."""
    if timeframe:
        tf = timeframe.strip()
        mapping = {
            "1m": 365 * 24 * 60,
            "5m": 365 * 24 * 12,
            "15m": 365 * 24 * 4,
            "30m": 365 * 24 * 2,
            "1h": 365 * 24,
            "4h": int(365 * 6),
            "1d": 252,
            "1w": 52,
            "1M": 12,
            "mixed": 252,
        }
        if tf in mapping:
            return int(mapping[tf])

    if equity_curve is not None and len(equity_curve) > 3 and isinstance(equity_curve.index, pd.DatetimeIndex):
        diffs = equity_curve.index.to_series().diff().dropna()
        if len(diffs) > 0:
            median_seconds = float(diffs.dt.total_seconds().median())
            if median_seconds > 0:
                estimated = int((365.25 * 24 * 3600) / median_seconds)
                return max(1, min(estimated, 365 * 24 * 60))

    return 252
