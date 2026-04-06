import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pandas as pd

from quantsystem.config import load_runtime_config
from quantsystem.domain.entities import TradeRecord
from quantsystem.domain.services import BacktestResult
from quantsystem.reporting import ReportContext, run_report


class ModularReportingTests(unittest.TestCase):
    def test_runtime_defaults_to_standard_report(self):
        with tempfile.NamedTemporaryFile("w", suffix=".yaml", delete=False, encoding="utf-8") as f:
            f.write("mode: single\n")
            cfg_path = Path(f.name)

        try:
            cfg = load_runtime_config(cfg_path)
            self.assertEqual(cfg.report.name, "strategy_run_standard")
        finally:
            cfg_path.unlink(missing_ok=True)

    def test_runtime_loads_report_name_and_params(self):
        with tempfile.NamedTemporaryFile("w", suffix=".yaml", delete=False, encoding="utf-8") as f:
            f.write(
                """
mode: single
reporting:
  report: strategy_run_standard
  params:
    include_yearly: false
"""
            )
            cfg_path = Path(f.name)

        try:
            cfg = load_runtime_config(cfg_path)
            self.assertEqual(cfg.report.name, "strategy_run_standard")
            self.assertEqual(cfg.report.params["include_yearly"], False)
        finally:
            cfg_path.unlink(missing_ok=True)

    def test_standard_report_contains_signal_and_execution_sections(self):
        start = datetime(2024, 1, 1, tzinfo=timezone.utc)
        end = datetime(2024, 1, 31, tzinfo=timezone.utc)
        index = pd.date_range(start, periods=10, freq="D", tz="UTC")
        equity_curve = pd.Series([10000 + i * 20 for i in range(10)], index=index)

        trade = TradeRecord(
            trade_id=1,
            symbol="TEST",
            direction="long",
            entry_time=start + timedelta(days=2),
            entry_price=101.0,
            entry_size=1.0,
            entry_signal_time=start + timedelta(days=1),
            entry_signal_price=100.0,
            exit_time=start + timedelta(days=5),
            exit_price=106.0,
            exit_signal_time=start + timedelta(days=5),
            exit_signal_price=105.0,
            pnl=5.0,
            pnl_percent=0.05,
        )

        result = BacktestResult(
            strategy_name="DemoStrategy",
            symbol="TEST",
            timeframe="1d",
            start_date=start,
            end_date=end,
            initial_capital=10000.0,
            final_capital=10200.0,
            trades=[trade],
            equity_curve=equity_curve,
            drawdown_curve=None,
        )

        context = ReportContext(
            mode="single",
            result=result,
            metrics={"total_trades": 1},
            run_metadata={"strategy": "demo"},
        )

        reports = run_report(
            name="strategy_run_standard",
            params={"include_yearly": False},
            context=context,
        )
        self.assertIn("signal_timeline", reports)
        self.assertIn("execution_quality", reports)
        self.assertIsInstance(reports["signal_timeline"], list)
        self.assertEqual(reports["execution_quality"]["trade_count"], 1)

    def test_report_name_not_found_raises(self):
        start = datetime(2024, 1, 1, tzinfo=timezone.utc)
        end = datetime(2024, 1, 15, tzinfo=timezone.utc)
        index = pd.date_range(start, periods=8, freq="D", tz="UTC")
        equity_curve = pd.Series([10000 + i * 10 for i in range(8)], index=index)

        result = BacktestResult(
            strategy_name="DemoStrategy",
            symbol="TEST",
            timeframe="1d",
            start_date=start,
            end_date=end,
            initial_capital=10000.0,
            final_capital=10070.0,
            trades=[],
            equity_curve=equity_curve,
            drawdown_curve=None,
        )
        context = ReportContext(mode="single", result=result, metrics={})

        with self.assertRaises(ValueError):
            run_report(name="unknown_report_name", params={}, context=context)


if __name__ == "__main__":
    unittest.main()
