"""Runtime config loader for single-entrypoint backtests."""

from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List

import yaml

from quantsystem.domain.services.reporting import normalize_period_mode


@dataclass
class OutputSettings:
    results_dir: str = "results"
    save_summary_json: bool = True
    save_trades_csv: bool = True
    save_charts: bool = True
    chart_format: str = "png"
    chart_dpi: int = 140
    organize_by_run: bool = True
    write_run_readme: bool = True
    print_summary: bool = True


@dataclass
class PaperSettings:
    save_execution_receipts: bool = True


@dataclass
class LiveSettings:
    lookback_bars: int = 800
    dry_run: bool = True
    order_log_path: str = "results/live_orders.jsonl"


@dataclass
class PortfolioLegConfig:
    leg_id: str
    strategy: str
    symbol: str
    timeframe: str
    weight: float = 1.0
    params: Dict[str, Any] = field(default_factory=dict)


@dataclass
class ReportConfig:
    name: str = "strategy_run_standard"
    params: Dict[str, Any] = field(default_factory=dict)
    period_mode: str = "monthly"
    period_display_style: str = "table"


@dataclass
class RuntimeConfig:
    mode: str = "single"
    strategy: str = "trend_rider"
    symbol: str = "BTCUSD"
    timeframe: str = "1d"
    start_date: datetime = field(default_factory=lambda: datetime.fromisoformat("2020-01-01"))
    end_date: datetime = field(default_factory=lambda: datetime.fromisoformat("2024-01-01"))

    initial_capital: float = 100_000.0
    risk_per_trade: float = 0.01
    max_position_size: float = 0.2
    max_positions: int = 1
    max_leverage: float = 1.0

    commission_rate: float = 0.001
    min_commission: float = 0.0
    slippage_rate: float = 0.0005
    spread_rate: float = 0.0
    slippage_model: str = "fixed"
    slippage_volatility_multiplier: float = 0.0
    slippage_max_rate: float = 0.01

    execution_mode: str = "next_bar_open"

    max_drawdown: float = 0.2
    daily_loss_limit: float = 0.05

    warmup_bars: int = 200
    strategy_params: Dict[str, Any] = field(default_factory=dict)

    storage_dir: str = "storage/candles"
    data_auto_adjust: bool = False

    portfolio_rebalance_frequency: str = "M"
    portfolio_rebalance_cost_bps: float = 0.0

    report: ReportConfig = field(default_factory=ReportConfig)
    report_plugin_dirs: List[str] = field(default_factory=list)

    portfolio_legs: List[PortfolioLegConfig] = field(default_factory=list)
    output: OutputSettings = field(default_factory=OutputSettings)
    paper: PaperSettings = field(default_factory=PaperSettings)
    live: LiveSettings = field(default_factory=LiveSettings)


def load_runtime_config(config_path: str | Path) -> RuntimeConfig:
    path = Path(config_path)
    if not path.exists():
        raise FileNotFoundError(f"Config file not found: {path}")

    with path.open("r", encoding="utf-8") as f:
        raw = yaml.safe_load(f) or {}

    run_cfg = raw.get("run") or raw.get("atomic") or {}
    portfolio_cfg = raw.get("portfolio") or {}
    paper_cfg = raw.get("paper") or {}
    live_cfg = raw.get("live") or {}
    data_cfg = raw.get("data") or {}
    reporting_cfg = raw.get("reporting") or {}
    output_cfg = raw.get("output") or {}

    mode = str(raw.get("mode", "")).strip().lower()
    if not mode:
        mode = "portfolio" if portfolio_cfg.get("instances") else "single"

    output = OutputSettings(
        results_dir=output_cfg.get("results_dir", "results"),
        save_summary_json=bool(output_cfg.get("save_summary_json", True)),
        save_trades_csv=bool(output_cfg.get("save_trades", True)),
        save_charts=bool(output_cfg.get("save_charts", True)),
        chart_format=str(output_cfg.get("chart_format", "png")),
        chart_dpi=int(output_cfg.get("chart_dpi", 140)),
        organize_by_run=bool(output_cfg.get("organize_by_run", True)),
        write_run_readme=bool(output_cfg.get("write_run_readme", True)),
        print_summary=bool(output_cfg.get("print_summary", True)),
    )

    paper = PaperSettings(
        save_execution_receipts=bool(paper_cfg.get("save_execution_receipts", True)),
    )

    live_default_order_log = str(Path(output.results_dir) / "live_orders.jsonl")
    live = LiveSettings(
        lookback_bars=int(live_cfg.get("lookback_bars", 800)),
        dry_run=bool(live_cfg.get("dry_run", True)),
        order_log_path=str(live_cfg.get("order_log_path", live_default_order_log)),
    )

    portfolio_legs: List[PortfolioLegConfig] = []
    for i, leg in enumerate(portfolio_cfg.get("instances", []), start=1):
        portfolio_legs.append(
            PortfolioLegConfig(
                leg_id=str(leg.get("id", f"leg_{i}")),
                strategy=str(leg.get("strategy", "trend_rider")),
                symbol=str(leg.get("symbol", "")),
                timeframe=str(leg.get("timeframe", "1d")),
                weight=float(leg.get("weight", 1.0)),
                params=dict(leg.get("params", {})),
            )
        )

    report = _parse_report_config(reporting_cfg)

    if mode == "portfolio":
        selected_cfg = portfolio_cfg
    elif mode == "paper":
        selected_cfg = paper_cfg or run_cfg
    elif mode == "live":
        selected_cfg = live_cfg or run_cfg
    else:
        selected_cfg = run_cfg

    strategy_params = selected_cfg.get("strategy_params")
    if strategy_params is None:
        strategy_params = selected_cfg.get("params")
    if strategy_params is None:
        strategy_params = run_cfg.get("strategy_params")
    if strategy_params is None:
        strategy_params = run_cfg.get("params")
    if strategy_params is None:
        strategy_params = {}

    return RuntimeConfig(
        mode=mode,
        strategy=selected_cfg.get("strategy", run_cfg.get("strategy", "trend_rider")),
        symbol=selected_cfg.get("symbol", run_cfg.get("symbol", "BTCUSD")),
        timeframe=str(selected_cfg.get("timeframe", run_cfg.get("timeframe", "1d"))),
        start_date=_to_datetime(selected_cfg.get("start", run_cfg.get("start", "2020-01-01"))),
        end_date=_to_datetime(selected_cfg.get("end", run_cfg.get("end", "2024-01-01"))),
        initial_capital=float(
            selected_cfg.get("initial_capital", selected_cfg.get("capital", run_cfg.get("capital", 100_000.0)))
        ),
        risk_per_trade=float(selected_cfg.get("risk_per_trade", run_cfg.get("risk_per_trade", 0.01))),
        max_position_size=float(
            selected_cfg.get("max_position_size", selected_cfg.get("max_position_pct", run_cfg.get("max_position_pct", 0.2)))
        ),
        max_positions=int(selected_cfg.get("max_positions", run_cfg.get("max_positions", 1))),
        max_leverage=float(selected_cfg.get("max_leverage", run_cfg.get("max_leverage", 1.0))),
        commission_rate=float(selected_cfg.get("commission_rate", selected_cfg.get("commission", run_cfg.get("commission", 0.001)))),
        min_commission=float(selected_cfg.get("min_commission", run_cfg.get("min_commission", 0.0))),
        slippage_rate=float(selected_cfg.get("slippage_rate", selected_cfg.get("slippage", run_cfg.get("slippage", 0.0005)))),
        spread_rate=float(selected_cfg.get("spread_rate", selected_cfg.get("spread", run_cfg.get("spread_rate", run_cfg.get("spread", 0.0))))),
        slippage_model=str(selected_cfg.get("slippage_model", run_cfg.get("slippage_model", "fixed"))),
        slippage_volatility_multiplier=float(
            selected_cfg.get("slippage_volatility_multiplier", run_cfg.get("slippage_volatility_multiplier", 0.0))
        ),
        slippage_max_rate=float(selected_cfg.get("slippage_max_rate", run_cfg.get("slippage_max_rate", 0.01))),
        execution_mode=str(selected_cfg.get("execution_mode", run_cfg.get("execution_mode", "next_bar_open"))),
        max_drawdown=float(selected_cfg.get("max_drawdown", run_cfg.get("max_drawdown", 0.2))),
        daily_loss_limit=float(selected_cfg.get("daily_loss_limit", run_cfg.get("daily_loss_limit", 0.05))),
        warmup_bars=int(selected_cfg.get("warmup_bars", run_cfg.get("warmup_bars", 200))),
        strategy_params=dict(strategy_params),
        storage_dir=str(data_cfg.get("storage_dir", "storage/candles")),
        data_auto_adjust=bool(data_cfg.get("yf_auto_adjust", False)),
        portfolio_rebalance_frequency=str(
            portfolio_cfg.get("rebalance_frequency", run_cfg.get("portfolio_rebalance_frequency", "M"))
        ),
        portfolio_rebalance_cost_bps=float(
            portfolio_cfg.get("rebalance_cost_bps", run_cfg.get("portfolio_rebalance_cost_bps", 0.0))
        ),
        report=report,
        report_plugin_dirs=[
            str(item) for item in reporting_cfg.get("plugin_dirs", ["report_plugins"])
        ],
        portfolio_legs=portfolio_legs,
        output=output,
        paper=paper,
        live=live,
    )


def _to_datetime(value: Any) -> datetime:
    if isinstance(value, datetime):
        return value
    if isinstance(value, str):
        return datetime.fromisoformat(value)
    raise ValueError(f"Unsupported datetime value: {value}")


def _parse_report_config(reporting_cfg: Dict[str, Any]) -> ReportConfig:
    if "modules" in reporting_cfg:
        raise ValueError(
            "reporting.modules is no longer supported. Use reporting.report + reporting.params instead."
        )

    raw_report = reporting_cfg.get("report")

    report_name = ""
    report_params: Dict[str, Any] = {}

    if isinstance(raw_report, str):
        report_name = raw_report.strip()
    elif isinstance(raw_report, dict):
        report_name = str(raw_report.get("name", raw_report.get("id", ""))).strip()
        report_params = dict(raw_report.get("params", {}) or {})
    elif raw_report is not None:
        raise ValueError(
            f"Invalid reporting.report type: expected string or mapping, got {type(raw_report)}"
        )

    if not report_name and "profile" in reporting_cfg:
        raw_profile = reporting_cfg.get("profile")
        if isinstance(raw_profile, str):
            report_name = raw_profile.strip()
        elif isinstance(raw_profile, dict):
            report_name = str(raw_profile.get("name", raw_profile.get("id", ""))).strip()
            report_params = {**dict(raw_profile.get("params", {}) or {}), **report_params}

    top_level_params = reporting_cfg.get("params")
    if top_level_params is None:
        top_level_params = reporting_cfg.get("report_params")
    if top_level_params is None:
        top_level_params = reporting_cfg.get("profile_params")

    if top_level_params is not None:
        if not isinstance(top_level_params, dict):
            raise ValueError(
                f"Invalid reporting.params type: expected mapping, got {type(top_level_params)}"
            )
        report_params = {**report_params, **dict(top_level_params)}

    if not report_name:
        report_name = "strategy_run_standard"

    raw_period_mode = report_params.get("period_mode")
    if raw_period_mode is None:
        raw_period_mode = reporting_cfg.get("period_mode")
    period_mode = normalize_period_mode(raw_period_mode, default="monthly")
    if "period_mode" in report_params:
        report_params["period_mode"] = period_mode

    raw_display_style = report_params.get("period_display_style")
    if raw_display_style is None:
        raw_display_style = reporting_cfg.get("period_display_style", "table")
    period_display_style = _normalize_period_display_style(raw_display_style)
    if "period_display_style" in report_params:
        report_params["period_display_style"] = period_display_style

    return ReportConfig(
        name=report_name,
        params=report_params,
        period_mode=period_mode,
        period_display_style=period_display_style,
    )


def _normalize_period_display_style(value: Any) -> str:
    if value is None:
        return "table"
    if not isinstance(value, str):
        raise ValueError(
            f"Unsupported period_display_style: {value!r}. Expected 'table' or 'detailed'."
        )
    cleaned = value.strip().lower()
    if cleaned not in {"table", "detailed"}:
        raise ValueError(
            f"Unsupported period_display_style: {value!r}. Expected 'table' or 'detailed'."
        )
    return cleaned
