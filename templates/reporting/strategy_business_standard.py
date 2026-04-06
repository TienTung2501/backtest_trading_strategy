from __future__ import annotations

from typing import Any, Dict

from quantsystem.reporting.base import BaseReport, ReportContext
from quantsystem.reporting.helpers import (
    build_execution_quality,
    build_signal_timeline,
    build_standard_sections,
    build_strategy_overview,
)


class StrategyBusinessStandardReport(BaseReport):
    """Template report for one strategy run."""

    report_name = "strategy_business_standard"
    default_params = {
        "include_monthly": True,
        "include_yearly": True,
        "monthly_frequency": "M",
        "yearly_frequency": "Y",
        "execution_quality_include_trade_rows": False,
    }

    def generate(self, context: ReportContext) -> Dict[str, Any]:
        result = context.result
        metrics = context.metrics

        out: Dict[str, Any] = {
            "overview": build_strategy_overview(metrics=metrics, run_metadata=context.run_metadata),
            "signal_timeline": build_signal_timeline(result.trades),
        }

        out.update(
            build_standard_sections(
                trades=result.trades,
                equity_curve=result.equity_curve,
                initial_capital=result.initial_capital,
                include_monthly=bool(self.params.get("include_monthly", True)),
                include_yearly=bool(self.params.get("include_yearly", True)),
                monthly_frequency=str(self.params.get("monthly_frequency", "M")),
                yearly_frequency=str(self.params.get("yearly_frequency", "Y")),
            )
        )

        out["execution_quality"] = build_execution_quality(
            result.trades,
            include_trade_rows=bool(self.params.get("execution_quality_include_trade_rows", False)),
        )

        return out
