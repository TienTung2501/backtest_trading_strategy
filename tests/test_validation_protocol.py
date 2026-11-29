"""Tests for Monte Carlo R-bootstrap and Validation Protocol orchestration."""

from __future__ import annotations

import unittest
from datetime import datetime, timezone
from typing import Optional

import numpy as np
import pandas as pd

from quantsystem.application.ports import MarketDataPort
from quantsystem.application.use_cases import (
    RunValidationProtocolUseCase,
    ValidationProtocolRequest,
)
from quantsystem.domain.services import monte_carlo_r_bootstrap
from quantsystem.infrastructure.strategy import StrategyRegistryAdapter


class _StubMarketData(MarketDataPort):
    def __init__(self, frame: pd.DataFrame):
        self._frame = frame

    def get_candles(
        self,
        symbol: str,
        timeframe: str,
        start: Optional[datetime] = None,
        end: Optional[datetime] = None,
        limit: Optional[int] = None,
    ) -> pd.DataFrame:
        return self._frame.copy()

    def get_latest(self, symbol: str, timeframe: str) -> Optional[pd.Series]:
        return self._frame.iloc[-1] if not self._frame.empty else None


def _build_m15_dataset(n_bars: int = 1200) -> pd.DataFrame:
    rng = np.random.default_rng(2024)
    index = pd.date_range("2024-01-01 00:00:00", periods=n_bars, freq="15min", tz="UTC")
    close = np.empty(n_bars, dtype=float)
    open_ = np.empty(n_bars, dtype=float)
    high = np.empty(n_bars, dtype=float)
    low = np.empty(n_bars, dtype=float)
    volume = rng.uniform(500.0, 5000.0, size=n_bars)

    price = 200.0
    for i in range(n_bars):
        drift = 0.05 if (i // 300) % 2 == 0 else -0.04
        vol = 0.08 if 220 <= (i % 400) <= 340 else 0.5
        step = rng.normal(drift, vol)
        open_[i] = price
        close[i] = max(10.0, price + step)
        wick = abs(rng.normal(0.35, 0.2))
        high[i] = max(open_[i], close[i]) + wick
        low[i] = max(5.0, min(open_[i], close[i]) - wick)
        price = close[i]

    return pd.DataFrame(
        {"open": open_, "high": high, "low": low, "close": close, "volume": volume},
        index=index,
    )


class ValidationProtocolTests(unittest.TestCase):
    def test_monte_carlo_r_bootstrap_is_deterministic_with_seed(self):
        r_vals = [1.8, -1.0, -1.0, 2.1, -1.0, 0.9, -1.0, 2.2, -1.0, 1.5] * 5

        res1 = monte_carlo_r_bootstrap(r_vals, n_simulations=1000, risk_per_trade=0.01, dd_threshold=0.15, seed=42)
        res2 = monte_carlo_r_bootstrap(r_vals, n_simulations=1000, risk_per_trade=0.01, dd_threshold=0.15, seed=42)

        self.assertEqual(res1["mc_95_dd"], res2["mc_95_dd"])
        self.assertEqual(res1["prob_dd_ge_threshold"], res2["prob_dd_ge_threshold"])
        self.assertEqual(res1["mean_max_dd"], res2["mean_max_dd"])
        self.assertGreaterEqual(res1["mc_95_dd"], 0.0)
        self.assertGreaterEqual(res1["prob_dd_ge_threshold"], 0.0)
        self.assertLessEqual(res1["prob_dd_ge_threshold"], 1.0)

        empty = monte_carlo_r_bootstrap([], n_simulations=1000, seed=42)
        self.assertEqual(empty["n_trades"], 0)
        self.assertEqual(empty["mc_95_dd"], 0.0)

    def test_validation_protocol_end_to_end_structure(self):
        df = _build_m15_dataset(n_bars=1000)
        use_case = RunValidationProtocolUseCase(
            market_data=_StubMarketData(df),
            strategy_factory=StrategyRegistryAdapter(),
        )
        req = ValidationProtocolRequest(
            symbol="TEST",
            timeframe="15m",
            start_date=datetime(2024, 1, 1, tzinfo=timezone.utc),
            end_date=datetime(2024, 1, 20, tzinfo=timezone.utc),
            warmup_bars=210,
            mc_simulations=200,
            mc_seed=42,
            sweep_buf_grid=(0.10, 0.20),
            sl_buf_grid=(0.15, 0.25),
        )
        resp = use_case.execute(req)

        # 3 strategies x 2 risk modes = 6 rows.
        self.assertEqual(len(resp.matrix), 6)
        required_kpi_keys = {"trades", "win_rate", "expectancy_r", "profit_factor", "cagr", "sharpe", "max_drawdown"}
        for row in resp.matrix:
            self.assertTrue(required_kpi_keys.issubset(row["is"].keys()))
            self.assertTrue(required_kpi_keys.issubset(row["oos"].keys()))
            self.assertIn("mc_95_dd", row["monte_carlo_full"])
            self.assertIn("prob_dd_ge_15pct", row["monte_carlo_full"])

        # Plateau 2x2 grid present.
        self.assertEqual(len(resp.parameter_plateau["rows"]), 4)
        self.assertIn("0.10", resp.parameter_plateau["expectancy_r_grid"])
        self.assertIn("0.25", resp.parameter_plateau["expectancy_r_grid"]["0.10"])

        # Portfolio correlation & parallel metrics present for both risk modes.
        self.assertIn("fixed", resp.portfolio)
        self.assertIn("quarter_kelly", resp.portfolio)
        self.assertIn("parallel_full", resp.portfolio["fixed"])


if __name__ == "__main__":
    unittest.main()
