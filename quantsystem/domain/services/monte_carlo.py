"""Monte Carlo simulation for trade sequence analysis."""

from typing import Any, Dict, List

import numpy as np

from quantsystem.domain.entities import TradeRecord


def monte_carlo_simulation(
    trades: List[TradeRecord],
    initial_capital: float = 10_000.0,
    n_simulations: int = 1000,
    confidence_levels: tuple = (0.05, 0.25, 0.50, 0.75, 0.95),
    seed: int | None = None,
) -> Dict[str, Any]:
    """Run Monte Carlo simulation by shuffling trade order."""
    closed = [t for t in trades if t.is_closed]
    if not closed:
        return {
            "n_trades": 0,
            "n_simulations": n_simulations,
            "final_capital_distribution": {},
            "max_drawdown_distribution": {},
            "return_distribution": {},
        }

    if seed is not None:
        np.random.seed(seed)

    pnls = np.array([t.pnl for t in closed])
    n = len(pnls)

    final_capitals = []
    max_drawdowns = []
    total_returns = []

    for _ in range(n_simulations):
        shuffled = np.random.permutation(pnls)
        equity = initial_capital + np.cumsum(shuffled)
        peak = np.maximum.accumulate(equity)
        dd = (equity - peak) / peak

        final_capital = float(equity[-1])
        max_dd = float(dd.min())
        total_return = (final_capital - initial_capital) / initial_capital

        final_capitals.append(final_capital)
        max_drawdowns.append(max_dd)
        total_returns.append(total_return)

    return {
        "n_trades": n,
        "n_simulations": n_simulations,
        "final_capital_distribution": _quantiles(final_capitals, confidence_levels),
        "max_drawdown_distribution": _quantiles(max_drawdowns, confidence_levels),
        "return_distribution": _quantiles(total_returns, confidence_levels),
        "worst_case": {
            "final_capital": float(np.min(final_capitals)),
            "max_drawdown": float(np.min(max_drawdowns)),
            "return": float(np.min(total_returns)),
        },
        "best_case": {
            "final_capital": float(np.max(final_capitals)),
            "max_drawdown": float(np.max(max_drawdowns)),
            "return": float(np.max(total_returns)),
        },
        "mean": {
            "final_capital": float(np.mean(final_capitals)),
            "max_drawdown": float(np.mean(max_drawdowns)),
            "return": float(np.mean(total_returns)),
        },
    }


def _quantiles(values: List[float], levels: tuple) -> Dict[str, float]:
    arr = np.array(values)
    out: Dict[str, float] = {}
    for q in levels:
        out[f"q{int(q*100):02d}"] = float(np.quantile(arr, q))
    return out
