"""Monte Carlo simulation for trade sequence analysis."""

from __future__ import annotations

from typing import Any, Dict, Iterable, List, Optional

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


def monte_carlo_r_bootstrap(
    r_values: Iterable[float],
    n_simulations: int = 1000,
    risk_per_trade: float = 0.01,
    dd_threshold: float = 0.15,
    confidence_levels: tuple = (0.05, 0.25, 0.50, 0.75, 0.95),
    seed: Optional[int] = 42,
) -> Dict[str, Any]:
    """Run deterministic bootstrap with replacement on net R-multiples.

    Returns 95th-percentile max drawdown magnitude (`mc_95_dd`) and probability
    of breaching `dd_threshold` (default 15%).
    """
    if n_simulations < 1:
        raise ValueError("n_simulations must be >= 1")
    if not 0 < risk_per_trade <= 1.0:
        raise ValueError("risk_per_trade must be in (0, 1]")
    if not 0 < dd_threshold < 1.0:
        raise ValueError("dd_threshold must be in (0, 1)")

    clean = [float(v) for v in r_values if np.isfinite(v)]
    n = len(clean)
    if n == 0:
        return {
            "n_trades": 0,
            "n_simulations": n_simulations,
            "risk_per_trade": float(risk_per_trade),
            "dd_threshold": float(dd_threshold),
            "seed": seed,
            "mc_95_dd": 0.0,
            "prob_dd_ge_threshold": 0.0,
            "mean_max_dd": 0.0,
            "median_max_dd": 0.0,
            "max_dd_distribution": {},
        }

    arr = np.asarray(clean, dtype=float)
    rng = np.random.default_rng(seed)

    # Draw n_simulations sequences of length n WITH replacement.
    sampled_r = rng.choice(arr, size=(n_simulations, n), replace=True)
    step_factors = np.clip(1.0 + risk_per_trade * sampled_r, 0.0, None)

    equity_paths = np.empty((n_simulations, n + 1), dtype=float)
    equity_paths[:, 0] = 1.0
    equity_paths[:, 1:] = np.cumprod(step_factors, axis=1)

    peaks = np.maximum.accumulate(equity_paths, axis=1)
    safe_peaks = np.where(peaks > 0.0, peaks, 1.0)
    drawdowns = (peaks - equity_paths) / safe_peaks
    max_dds = drawdowns.max(axis=1)

    return {
        "n_trades": n,
        "n_simulations": n_simulations,
        "risk_per_trade": float(risk_per_trade),
        "dd_threshold": float(dd_threshold),
        "seed": seed,
        "mc_95_dd": float(np.quantile(max_dds, 0.95)),
        "prob_dd_ge_threshold": float(np.mean(max_dds >= dd_threshold)),
        "mean_max_dd": float(np.mean(max_dds)),
        "median_max_dd": float(np.median(max_dds)),
        "max_dd_distribution": _quantiles(max_dds.tolist(), confidence_levels),
    }


def _quantiles(values: List[float], levels: tuple) -> Dict[str, float]:
    arr = np.array(values)
    out: Dict[str, float] = {}
    for q in levels:
        out[f"q{int(q*100):02d}"] = float(np.quantile(arr, q))
    return out
