import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pandas as pd

from quantsystem.domain.entities import TradeRecord
from quantsystem.domain.services import BacktestResult
from quantsystem.reporting.visualization import save_backtest_visualizations


class ReportingVisualizationTests(unittest.TestCase):
    def test_save_backtest_visualizations_generates_expected_files(self):
        start = datetime(2024, 1, 1, tzinfo=timezone.utc)
        index = pd.date_range(start, periods=90, freq="D", tz="UTC")
        equity_curve = pd.Series([10000 + i * 25 for i in range(90)], index=index)
        drawdown_curve = (equity_curve / equity_curve.cummax()) - 1.0

        trade = TradeRecord(
            trade_id=1,
            symbol="TEST",
            direction="long",
            entry_time=start + timedelta(days=5),
            entry_price=101.0,
            entry_size=1.0,
            exit_time=start + timedelta(days=20),
            exit_price=108.0,
            pnl=7.0,
            pnl_percent=0.07,
        )

        result = BacktestResult(
            strategy_name="DemoStrategy",
            symbol="TEST",
            timeframe="1d",
            start_date=start,
            end_date=start + timedelta(days=89),
            initial_capital=10000.0,
            final_capital=float(equity_curve.iloc[-1]),
            trades=[trade],
            equity_curve=equity_curve,
            drawdown_curve=drawdown_curve,
        )

        with tempfile.TemporaryDirectory() as tmp_dir:
            paths = save_backtest_visualizations(
                result=result,
                metrics={"total_return": 0.1, "total_trades": 1, "win_rate": 1.0},
                out_dir=Path(tmp_dir),
                run_slug="demo_run",
                chart_format="png",
                dpi=110,
            )

            self.assertGreaterEqual(len(paths), 3)
            for path in paths:
                self.assertTrue(path.exists())

    def test_save_backtest_visualizations_returns_empty_without_equity(self):
        start = datetime(2024, 1, 1, tzinfo=timezone.utc)
        result = BacktestResult(
            strategy_name="DemoStrategy",
            symbol="TEST",
            timeframe="1d",
            start_date=start,
            end_date=start,
            initial_capital=10000.0,
            final_capital=10000.0,
            trades=[],
            equity_curve=None,
            drawdown_curve=None,
        )

        with tempfile.TemporaryDirectory() as tmp_dir:
            paths = save_backtest_visualizations(
                result=result,
                metrics={},
                out_dir=Path(tmp_dir),
                run_slug="demo_run",
            )

            self.assertEqual(paths, [])


if __name__ == "__main__":
    unittest.main()
