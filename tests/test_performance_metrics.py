import unittest
from datetime import datetime, timezone

import numpy as np
import pandas as pd

from quantsystem.domain.entities import TradeRecord
from quantsystem.domain.services.performance_metrics import compute_metrics, infer_periods_per_year


class PerformanceMetricsTests(unittest.TestCase):
    def test_infer_periods_per_year_from_timeframe(self):
        self.assertEqual(infer_periods_per_year("1h"), 365 * 24)
        self.assertEqual(infer_periods_per_year("1d"), 252)
        self.assertEqual(infer_periods_per_year("1M"), 12)

    def test_calmar_uses_cagr_scaling(self):
        index = pd.date_range("2020-01-01", periods=504, freq="D", tz="UTC")
        equity_vals = np.linspace(100.0, 121.0, num=504)
        equity_vals[200] = 90.0
        equity_curve = pd.Series(equity_vals, index=index)

        trade = TradeRecord(
            trade_id=1,
            symbol="TEST",
            direction="long",
            entry_time=datetime(2020, 1, 1, tzinfo=timezone.utc),
            entry_price=100.0,
            entry_size=1.0,
            exit_time=datetime(2020, 2, 1, tzinfo=timezone.utc),
            exit_price=110.0,
            pnl=10.0,
            pnl_percent=0.1,
            r_multiple=1.0,
        )

        metrics = compute_metrics(
            trades=[trade],
            equity_curve=equity_curve,
            initial_capital=100.0,
            final_capital=121.0,
            timeframe="1d",
        )

        years = len(equity_curve) / 252
        expected_cagr = (121.0 / 100.0) ** (1.0 / years) - 1.0
        reconstructed = metrics["calmar_ratio"] * abs(metrics["max_drawdown"])

        self.assertAlmostEqual(reconstructed, expected_cagr, places=8)


if __name__ == "__main__":
    unittest.main()
