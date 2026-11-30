from __future__ import annotations

from typing import Any, Dict

from quantsystem.domain.services import normalize_period_mode
from quantsystem.reporting.base import BaseReport, ReportContext
from quantsystem.reporting.helpers import (
    build_execution_quality,
    build_periodic_report_section,
    build_signal_timeline,
    build_standard_sections,
    build_strategy_overview,
)


class StrategyRunStandardReport(BaseReport):
    """Standard report for one strategy run (single symbol or portfolio leg aggregate)."""

    report_name = "strategy_run_standard"
    default_params = {
        "include_signal_timeline": True,
        "include_trade_details": True,
        "include_symbol_summary": True,
        "include_monthly": True,
        "include_quarterly": False,
        "include_yearly": True,
        "monthly_frequency": "M",
        "quarterly_frequency": "Q",
        "yearly_frequency": "Y",
        "include_execution_quality": True,
        "execution_quality_include_trade_rows": False,
        "period_mode": "monthly",
        "min_bars_for_period_sharpe": 5,
    }

    def generate(self, context: ReportContext) -> Dict[str, Any]:
        result = context.result
        metrics = context.metrics
        period_mode = normalize_period_mode(self.params.get("period_mode"), default="monthly")

        out: Dict[str, Any] = {
            "overview": build_strategy_overview(metrics=metrics, run_metadata=context.run_metadata),
        }

        if bool(self.params.get("include_signal_timeline", True)):
            out["signal_timeline"] = build_signal_timeline(result.trades)

        include_monthly = bool(self.params.get("include_monthly", True))
        include_quarterly = bool(self.params.get("include_quarterly", False)) or period_mode == "quarterly"
        include_yearly = bool(self.params.get("include_yearly", True))

        sections = build_standard_sections(
            trades=result.trades,
            equity_curve=result.equity_curve,
            initial_capital=result.initial_capital,
            include_monthly=include_monthly,
            include_yearly=include_yearly,
            monthly_frequency=str(self.params.get("monthly_frequency", "M")),
            yearly_frequency=str(self.params.get("yearly_frequency", "Y")),
            include_quarterly=include_quarterly,
            quarterly_frequency=str(self.params.get("quarterly_frequency", "Q")),
        )

        if not bool(self.params.get("include_trade_details", True)):
            sections.pop("trade_details", None)

        if not bool(self.params.get("include_symbol_summary", True)):
            sections.pop("symbol_summary", None)

        out.update(sections)

        is_portfolio = str(context.mode or "").lower() == "portfolio"
        periodic_report = build_periodic_report_section(
            result=result,
            metrics=metrics,
            period_mode=period_mode,
            min_bars_for_sharpe=self.params.get("min_bars_for_period_sharpe", 5),
            extras=context.extras if is_portfolio else None,
            include_portfolio_legs=is_portfolio,
        )
        if periodic_report is not None:
            out["periodic_report"] = periodic_report

        if bool(self.params.get("include_execution_quality", True)):
            out["execution_quality"] = build_execution_quality(
                result.trades,
                include_trade_rows=bool(self.params.get("execution_quality_include_trade_rows", False)),
            )

        return out
