import unittest
from datetime import datetime, timedelta, timezone

import pandas as pd

from quantsystem.domain.services import BacktestResult
from quantsystem.reporting import ReportContext, run_report


class PortfolioInstitutionalReportTests(unittest.TestCase):
    def test_portfolio_report_contains_leg_sections(self):
        start = datetime(2024, 1, 1, tzinfo=timezone.utc)
        end = datetime(2024, 4, 1, tzinfo=timezone.utc)

        index = pd.date_range(start, periods=80, freq="D", tz="UTC")
        equity = pd.Series([100000 + i * 40 for i in range(80)], index=index)
        drawdown = (equity / equity.cummax()) - 1.0

        result = BacktestResult(
            strategy_name="PortfolioBacktest",
            symbol="MULTI_ASSET",
            timeframe="mixed",
            start_date=start,
            end_date=end,
            initial_capital=100000.0,
            final_capital=float(equity.iloc[-1]),
            trades=[],
            equity_curve=equity,
            drawdown_curve=drawdown,
        )

        context = ReportContext(
            mode="portfolio",
            result=result,
            metrics={
                "total_return": 0.18,
                "max_drawdown": -0.06,
                "sharpe_ratio": 0.7,
                "sortino_ratio": 0.8,
                "calmar_ratio": 0.4,
                "profit_factor": 1.9,
                "win_rate": 0.51,
                "total_trades": 80,
                "final_capital": float(equity.iloc[-1]),
            },
            run_metadata={
                "strategy": "trend_following_multi",
                "symbol": "MULTI_ASSET",
                "timeframe": "mixed",
                "start": start.isoformat(),
                "end": end.isoformat(),
            },
            extras={
                "rebalance_frequency": "M",
                "rebalance_cost_bps": 5.0,
                "portfolio_legs": [
                    {
                        "leg_id": "leg_1",
                        "strategy": "trend_following",
                        "symbol": "SP500_X",
                        "timeframe": "1d",
                        "weight": 0.6,
                        "metrics": {
                            "total_return": 0.2,
                            "max_drawdown": -0.05,
                            "sharpe_ratio": 0.8,
                            "total_trades": 30,
                            "final_capital": 60000.0,
                        },
                    },
                    {
                        "leg_id": "leg_2",
                        "strategy": "trend_following",
                        "symbol": "GLD",
                        "timeframe": "1d",
                        "weight": 0.4,
                        "metrics": {
                            "total_return": 0.1,
                            "max_drawdown": -0.03,
                            "sharpe_ratio": 0.5,
                            "total_trades": 20,
                            "final_capital": 40000.0,
                        },
                    },
                ],
            },
        )

        report = run_report("portfolio_institutional_standard", context=context, params={})

        self.assertIn("portfolio_construction", report)
        self.assertIn("portfolio_legs", report)
        self.assertIn("portfolio_risk_review", report)
        self.assertEqual(len(report["portfolio_legs"]), 2)
        self.assertEqual(report["portfolio_construction"]["top_leg"]["leg_id"], "leg_1")


if __name__ == "__main__":
    unittest.main()
