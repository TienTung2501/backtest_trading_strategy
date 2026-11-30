from __future__ import annotations

from typing import Any, Dict, List

from quantsystem.domain.services import normalize_period_mode
from quantsystem.reporting.base import BaseReport, ReportContext
from quantsystem.reporting.helpers import (
    build_execution_quality,
    build_periodic_report_section,
    build_standard_sections,
    build_strategy_overview,
)


class PortfolioInstitutionalStandardReport(BaseReport):
    """Institutional-style portfolio report with leg diagnostics."""

    report_name = "portfolio_institutional_standard"
    default_params = {
        "include_trade_details": False,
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

        legs_raw = context.extras.get("portfolio_legs", [])
        legs = _normalize_legs(legs_raw)

        overview = build_strategy_overview(metrics=metrics, run_metadata=context.run_metadata)
        overview.update(
            {
                "mode": context.mode,
                "portfolio_leg_count": len(legs),
                "rebalance_frequency": context.extras.get("rebalance_frequency", "M"),
                "rebalance_cost_bps": _as_float(context.extras.get("rebalance_cost_bps"), default=0.0),
            }
        )

        out: Dict[str, Any] = {
            "overview": overview,
            "portfolio_construction": _portfolio_construction(legs),
            "portfolio_legs": _portfolio_legs_table(legs),
            "portfolio_risk_review": _portfolio_risk_review(legs),
        }

        include_quarterly = bool(self.params.get("include_quarterly", False)) or period_mode == "quarterly"

        sections = build_standard_sections(
            trades=result.trades,
            equity_curve=result.equity_curve,
            initial_capital=result.initial_capital,
            include_monthly=bool(self.params.get("include_monthly", True)),
            include_yearly=bool(self.params.get("include_yearly", True)),
            monthly_frequency=str(self.params.get("monthly_frequency", "M")),
            yearly_frequency=str(self.params.get("yearly_frequency", "Y")),
            include_quarterly=include_quarterly,
            quarterly_frequency=str(self.params.get("quarterly_frequency", "Q")),
        )

        if not bool(self.params.get("include_trade_details", False)):
            sections.pop("trade_details", None)

        if not bool(self.params.get("include_symbol_summary", True)):
            sections.pop("symbol_summary", None)

        out.update(sections)

        periodic_report = build_periodic_report_section(
            result=result,
            metrics=metrics,
            period_mode=period_mode,
            min_bars_for_sharpe=self.params.get("min_bars_for_period_sharpe", 5),
            extras=context.extras,
            include_portfolio_legs=True,
        )
        if periodic_report is not None:
            out["periodic_report"] = periodic_report

        if bool(self.params.get("include_execution_quality", True)):
            out["execution_quality"] = build_execution_quality(
                result.trades,
                include_trade_rows=bool(self.params.get("execution_quality_include_trade_rows", False)),
            )

        return out


def _normalize_legs(legs_raw: Any) -> List[Dict[str, Any]]:
    if not isinstance(legs_raw, list):
        return []

    out: List[Dict[str, Any]] = []
    for row in legs_raw:
        if not isinstance(row, dict):
            continue

        metrics = row.get("metrics") if isinstance(row.get("metrics"), dict) else {}
        symbol = str(row.get("symbol", "")).upper()

        out.append(
            {
                "leg_id": str(row.get("leg_id", "")),
                "strategy": str(row.get("strategy", "")),
                "symbol": symbol,
                "timeframe": str(row.get("timeframe", "")),
                "weight": _as_float(row.get("weight"), default=0.0),
                "total_return": _as_float(metrics.get("total_return"), default=0.0),
                "max_drawdown": _as_float(metrics.get("max_drawdown"), default=0.0),
                "sharpe_ratio": _as_float(metrics.get("sharpe_ratio"), default=0.0),
                "total_trades": _as_int(metrics.get("total_trades"), default=0),
                "final_capital": _as_float(metrics.get("final_capital"), default=0.0),
                "asset_class": _asset_class(symbol),
            }
        )

    return sorted(out, key=lambda x: x["weight"], reverse=True)


def _portfolio_construction(legs: List[Dict[str, Any]]) -> Dict[str, Any]:
    if not legs:
        return {
            "total_weight": 0.0,
            "herfindahl_index": 0.0,
            "effective_number_of_bets": 0.0,
            "estimated_weighted_return": 0.0,
            "asset_class_weights": [],
            "top_leg": None,
        }

    total_weight = float(sum(leg["weight"] for leg in legs))
    hhi = float(sum((leg["weight"] ** 2) for leg in legs))
    effective_bets = float((1.0 / hhi) if hhi > 0 else 0.0)
    weighted_return = float(sum(leg["weight"] * leg["total_return"] for leg in legs))

    by_class: Dict[str, float] = {}
    for leg in legs:
        by_class[leg["asset_class"]] = by_class.get(leg["asset_class"], 0.0) + leg["weight"]

    asset_class_weights = [
        {"asset_class": k, "weight": float(v)}
        for k, v in sorted(by_class.items(), key=lambda x: x[1], reverse=True)
    ]

    top_leg = {
        "leg_id": legs[0]["leg_id"],
        "symbol": legs[0]["symbol"],
        "weight": legs[0]["weight"],
    }

    return {
        "total_weight": total_weight,
        "herfindahl_index": hhi,
        "effective_number_of_bets": effective_bets,
        "estimated_weighted_return": weighted_return,
        "asset_class_weights": asset_class_weights,
        "top_leg": top_leg,
    }


def _portfolio_legs_table(legs: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    for leg in legs:
        out.append(
            {
                "leg_id": leg["leg_id"],
                "strategy": leg["strategy"],
                "symbol": leg["symbol"],
                "timeframe": leg["timeframe"],
                "asset_class": leg["asset_class"],
                "weight": leg["weight"],
                "total_return": leg["total_return"],
                "max_drawdown": leg["max_drawdown"],
                "sharpe_ratio": leg["sharpe_ratio"],
                "total_trades": leg["total_trades"],
                "final_capital": leg["final_capital"],
                "weighted_return_contribution_estimate": leg["weight"] * leg["total_return"],
            }
        )
    return out


def _portfolio_risk_review(legs: List[Dict[str, Any]]) -> Dict[str, Any]:
    if not legs:
        return {
            "negative_return_legs": 0,
            "max_leg_drawdown": 0.0,
            "warnings": ["No portfolio legs provided."],
        }

    warnings: List[str] = []
    top_weight = max((leg["weight"] for leg in legs), default=0.0)
    if top_weight > 0.35:
        warnings.append("Top leg weight exceeds 35%; concentration risk is elevated.")

    hhi = float(sum((leg["weight"] ** 2) for leg in legs))
    effective_bets = float((1.0 / hhi) if hhi > 0 else 0.0)
    if effective_bets < 4.0:
        warnings.append("Effective number of bets is below 4; diversification may be limited.")

    equity_weight = float(sum(leg["weight"] for leg in legs if leg["asset_class"] == "equity"))
    if equity_weight > 0.60:
        warnings.append("Equity bucket exceeds 60%; review cross-equity beta concentration.")

    negative_legs = int(sum(1 for leg in legs if leg["total_return"] < 0.0))
    if negative_legs > (len(legs) // 2):
        warnings.append("More than half of legs have negative return in sample period.")

    if not warnings:
        warnings.append("No immediate structural risk flag from allocation diagnostics.")

    return {
        "negative_return_legs": negative_legs,
        "max_leg_drawdown": float(min((leg["max_drawdown"] for leg in legs), default=0.0)),
        "warnings": warnings,
    }


def _asset_class(symbol: str) -> str:
    s = symbol.upper()

    equity = {
        "SP500_X",
        "NASDAQ_X",
        "DOW_X",
        "RUSSELL_X",
        "NYSE_X",
        "SPY",
        "QQQ",
        "DIA",
        "IWM",
        "XLE",
        "XLF",
        "XLK",
    }
    commodity = {"GC_F", "CL_F", "USO", "GLD", "XLE"}
    rates = {"TNX", "TLT"}
    fx = {"EURUSD_X"}
    crypto = {"BTCUSD", "ETHUSD", "ADAUSD", "BNBUSD", "DOGEUSD"}

    if s in commodity:
        return "commodity"
    if s in rates:
        return "rates"
    if s in fx:
        return "fx"
    if s in crypto:
        return "crypto"
    if s in equity:
        return "equity"
    return "other"


def _as_float(value: Any, default: float = 0.0) -> float:
    if isinstance(value, bool):
        return default
    if isinstance(value, (int, float)):
        return float(value)

    text = str(value or "").strip()
    if not text:
        return default

    text = text.replace(",", "")
    if text.startswith("$"):
        text = text[1:]
    if text.endswith("%"):
        text = text[:-1]
        try:
            return float(text) / 100.0
        except ValueError:
            return default

    try:
        return float(text)
    except ValueError:
        return default


def _as_int(value: Any, default: int = 0) -> int:
    if isinstance(value, bool):
        return default
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        return int(value)

    text = str(value or "").strip().replace(",", "")
    if not text:
        return default

    try:
        return int(float(text))
    except ValueError:
        return default
