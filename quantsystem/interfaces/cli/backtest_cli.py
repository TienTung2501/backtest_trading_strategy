"""CLI interface adapter for backtest and market-data workflows."""

from __future__ import annotations

import argparse
import json
import math
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

import pandas as pd

from quantsystem.application.use_cases import (
    BacktestRunRequest,
    CorrelationAnalysisRequest,
    LiveTradingRunRequest,
    PortfolioLegRequest,
    PortfolioRunRequest,
    PaperTradingRunRequest,
    RunBacktestUseCase,
    RunCorrelationAnalysisUseCase,
    RunLiveTradingUseCase,
    RunPaperTradingUseCase,
    RunPortfolioBacktestUseCase,
    RunValidationProtocolUseCase,
    SyncMarketDataRequest,
    SyncMarketDataUseCase,
    ValidationProtocolRequest,
)
from quantsystem.config import RuntimeConfig, load_runtime_config
from quantsystem.domain.services.reporting import normalize_period_mode
from quantsystem.infrastructure.execution import DryRunLiveExecutionAdapter, PaperExecutionAdapter
from quantsystem.infrastructure.market_data import HistoricalDataFeed, YFinanceFetcher
from quantsystem.infrastructure.strategy import StrategyRegistryAdapter
from quantsystem.interfaces.cli.report_formatter import (
    build_periodic_readme,
    format_periodic_console_report,
    leg_periodic_rows_to_dataframe,
    normalize_period_display_style,
    periodic_rows_to_dataframe,
)
from quantsystem.reporting import ReportContext, ReportRegistry, run_report
from quantsystem.reporting.visualization import save_backtest_visualizations


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="QuantSystem enterprise runner")
    parser.add_argument("--config", default="run.yaml", help="Path to runtime YAML config")
    parser.add_argument("--mode", choices=["single", "portfolio", "paper", "live"], help="Execution mode override")
    parser.add_argument("--list-strategies", action="store_true", help="List available strategy names")
    parser.add_argument("--list-reports", action="store_true", help="List available report names")
    parser.add_argument(
        "--report-plugin-dir",
        action="append",
        default=[],
        help="Add report plugin directory (can be used multiple times)",
    )
    parser.add_argument("--report", help="Override report name")
    parser.add_argument(
        "--report-period",
        metavar="{monthly,quarterly,full}",
        help="Override report period mode: monthly (default), quarterly, or full (aliases: month/m, quarter/q, all/none)",
    )
    parser.add_argument(
        "--report-style",
        choices=["table", "detailed"],
        help="Override periodic console display style: table (default) or detailed",
    )
    parser.add_argument(
        "--set-report-param",
        action="append",
        default=[],
        help="Set report param as key=value (can be used multiple times)",
    )

    parser.add_argument("--data-status", action="store_true", help="Show market-data storage status and exit")
    parser.add_argument("--data-audit", action="store_true", help="Audit duplicate timestamps in storage")
    parser.add_argument(
        "--data-clean-duplicates",
        action="store_true",
        help="Clean duplicate timestamps in storage and rewrite affected partitions",
    )
    parser.add_argument(
        "--data-prune-derived-from-1m",
        action="store_true",
        help="Prune higher timeframe data overlapped by available 1m history",
    )
    parser.add_argument("--fetch-yf", action="store_true", help="Fetch market data from Yahoo Finance and store")
    parser.add_argument("--source-symbol", help="Source symbol for provider (e.g. BTC-USD) when fetching")
    parser.add_argument("--overwrite-data", action="store_true", help="Overwrite stored data during fetch")

    parser.add_argument("--correlation", action="store_true", help="Run correlation analysis and exit")
    parser.add_argument("--corr-symbols", help="Comma-separated symbols for correlation analysis")
    parser.add_argument("--corr-base", help="Base symbol for pairwise/rolling correlation")
    parser.add_argument(
        "--corr-return",
        choices=["log", "simple"],
        default="log",
        help="Return type used for correlation",
    )
    parser.add_argument(
        "--corr-method",
        choices=["pearson", "spearman"],
        default="pearson",
        help="Correlation method",
    )
    parser.add_argument("--corr-price-field", default="close", help="Price field (close/open/high/low)")
    parser.add_argument("--corr-rolling-window", type=int, help="Rolling window size in bars")
    parser.add_argument("--corr-min-overlap", type=int, default=60, help="Minimum overlapping bars required")

    parser.add_argument("--strategy", help="Override strategy name (single mode)")
    parser.add_argument("--symbol", help="Override symbol")
    parser.add_argument("--timeframe", help="Override timeframe (e.g. 1d, 1m)")
    parser.add_argument("--start", help="Override start date (YYYY-MM-DD)")
    parser.add_argument("--end", help="Override end date (YYYY-MM-DD)")

    parser.add_argument("--capital", type=float, help="Override initial capital")
    parser.add_argument("--commission", type=float, help="Override commission rate")
    parser.add_argument("--min-commission", type=float, help="Override minimum commission per order")
    parser.add_argument("--slippage", type=float, help="Override slippage rate")
    parser.add_argument("--spread", type=float, help="Override full bid-ask spread rate")
    parser.add_argument(
        "--validation-protocol",
        action="store_true",
        help="Run the 3x2 microstructure + Kelly validation protocol and exit",
    )
    parser.add_argument("--validation-seed", type=int, default=42, help="Deterministic seed for validation Monte Carlo")
    parser.add_argument("--validation-mc-sims", type=int, default=1000, help="Bootstrap simulations for validation protocol")
    parser.add_argument("--validation-skip-plateau", action="store_true", help="Skip Strategy A 5x5 parameter plateau scan")
    parser.add_argument(
        "--execution-mode",
        choices=["next_bar_open", "next_bar_vwap", "on_close"],
        help="Override execution mode",
    )
    parser.add_argument(
        "--slippage-model",
        choices=["fixed", "volatility_scaled"],
        help="Override slippage model",
    )
    parser.add_argument("--slippage-vol-mult", type=float, help="Override slippage volatility multiplier")
    parser.add_argument("--slippage-max-rate", type=float, help="Override max effective slippage rate")
    parser.add_argument("--risk", type=float, help="Override risk_per_trade")
    parser.add_argument("--max-position", type=float, help="Override max_position_size")
    parser.add_argument("--rebalance-frequency", help="Override portfolio rebalance frequency (M/Q/Y/W)")
    parser.add_argument("--rebalance-cost-bps", type=float, help="Override portfolio rebalance turnover cost in bps")
    parser.add_argument("--warmup", type=int, help="Override warmup bars")
    parser.add_argument("--live-lookback", type=int, help="Override live mode lookback bars")
    parser.add_argument("--live-order-log", help="Override live mode order log file path")
    parser.add_argument("--yf-auto-adjust", action="store_true", help="Fetch yfinance data with auto-adjust")
    parser.add_argument("--yf-raw", action="store_true", help="Fetch yfinance raw prices without auto-adjust")

    parser.add_argument(
        "--set-param",
        action="append",
        default=[],
        help="Set strategy param as key=value (can be used multiple times)",
    )
    return parser.parse_args()


def list_strategies(registry: StrategyRegistryAdapter) -> None:
    print("Available strategies:")
    for name in registry.names():
        print(f"- {name}")


def list_reports() -> None:
    print("Available reports:")
    for spec in ReportRegistry.list_specs():
        print(f"- {spec.name} ({spec.source})")


def apply_overrides(config: RuntimeConfig, args: argparse.Namespace) -> RuntimeConfig:
    if args.mode:
        config.mode = args.mode

    if args.strategy:
        config.strategy = args.strategy
    if args.symbol:
        config.symbol = args.symbol
    if args.timeframe:
        config.timeframe = args.timeframe
    if args.start:
        config.start_date = datetime.fromisoformat(args.start)
    if args.end:
        config.end_date = datetime.fromisoformat(args.end)

    if args.capital is not None:
        config.initial_capital = args.capital
    if args.commission is not None:
        config.commission_rate = args.commission
    if args.min_commission is not None:
        config.min_commission = args.min_commission
    if args.slippage is not None:
        config.slippage_rate = args.slippage
    if args.spread is not None:
        config.spread_rate = args.spread
    if args.execution_mode:
        config.execution_mode = args.execution_mode
    if args.slippage_model:
        config.slippage_model = args.slippage_model
    if args.slippage_vol_mult is not None:
        config.slippage_volatility_multiplier = args.slippage_vol_mult
    if args.slippage_max_rate is not None:
        config.slippage_max_rate = args.slippage_max_rate
    if args.risk is not None:
        config.risk_per_trade = args.risk
    if args.max_position is not None:
        config.max_position_size = args.max_position
    if args.rebalance_frequency:
        config.portfolio_rebalance_frequency = args.rebalance_frequency
    if args.rebalance_cost_bps is not None:
        config.portfolio_rebalance_cost_bps = args.rebalance_cost_bps
    if args.warmup is not None:
        config.warmup_bars = args.warmup
    if args.live_lookback is not None:
        config.live.lookback_bars = int(args.live_lookback)
    if args.live_order_log:
        config.live.order_log_path = args.live_order_log

    if args.yf_auto_adjust and args.yf_raw:
        raise ValueError("--yf-auto-adjust and --yf-raw cannot be used together")
    if args.yf_auto_adjust:
        config.data_auto_adjust = True
    if args.yf_raw:
        config.data_auto_adjust = False

    if args.report_plugin_dir:
        for item in args.report_plugin_dir:
            plugin_dir = str(item).strip()
            if plugin_dir:
                config.report_plugin_dirs.append(plugin_dir)

    if args.report:
        config.report.name = str(args.report).strip()

    for raw in args.set_report_param:
        if "=" not in raw:
            raise ValueError(f"Invalid --set-report-param value '{raw}'. Expected key=value")
        key, value = raw.split("=", 1)
        config.report.params[key.strip()] = _coerce_scalar(value.strip())

    raw_cli_period = getattr(args, "report_period", None)
    if raw_cli_period is not None:
        resolved_period_mode = normalize_period_mode(raw_cli_period)
        config.report.period_mode = resolved_period_mode
        config.report.params["period_mode"] = resolved_period_mode
    else:
        resolved_period_mode = _resolve_report_period_mode(config)
        config.report.period_mode = resolved_period_mode
        if "period_mode" in config.report.params:
            config.report.params["period_mode"] = resolved_period_mode

    raw_cli_style = getattr(args, "report_style", None)
    if raw_cli_style is not None:
        resolved_style = normalize_period_display_style(raw_cli_style)
        config.report.period_display_style = resolved_style
        config.report.params["period_display_style"] = resolved_style
    else:
        resolved_style = _resolve_report_display_style(config)
        config.report.period_display_style = resolved_style
        if "period_display_style" in config.report.params:
            config.report.params["period_display_style"] = resolved_style

    for raw in args.set_param:
        if "=" not in raw:
            raise ValueError(f"Invalid --set-param value '{raw}'. Expected key=value")
        key, value = raw.split("=", 1)
        config.strategy_params[key.strip()] = _coerce_scalar(value.strip())

    return config


def build_single_request(config: RuntimeConfig) -> BacktestRunRequest:
    return BacktestRunRequest(
        strategy_name=config.strategy,
        symbol=config.symbol,
        timeframe=config.timeframe,
        start_date=config.start_date,
        end_date=config.end_date,
        initial_capital=config.initial_capital,
        risk_per_trade=config.risk_per_trade,
        max_position_size=config.max_position_size,
        max_positions=config.max_positions,
        max_leverage=config.max_leverage,
        commission_rate=config.commission_rate,
        min_commission=config.min_commission,
        slippage_rate=config.slippage_rate,
        spread_rate=config.spread_rate,
        slippage_model=config.slippage_model,
        slippage_volatility_multiplier=config.slippage_volatility_multiplier,
        slippage_max_rate=config.slippage_max_rate,
        execution_mode=config.execution_mode,
        max_drawdown=config.max_drawdown,
        daily_loss_limit=config.daily_loss_limit,
        warmup_bars=config.warmup_bars,
        strategy_params=config.strategy_params,
    )


def build_paper_request(config: RuntimeConfig) -> PaperTradingRunRequest:
    return PaperTradingRunRequest(
        strategy_name=config.strategy,
        symbol=config.symbol,
        timeframe=config.timeframe,
        start_date=config.start_date,
        end_date=config.end_date,
        initial_capital=config.initial_capital,
        risk_per_trade=config.risk_per_trade,
        max_position_size=config.max_position_size,
        max_positions=config.max_positions,
        max_leverage=config.max_leverage,
        commission_rate=config.commission_rate,
        min_commission=config.min_commission,
        slippage_rate=config.slippage_rate,
        spread_rate=config.spread_rate,
        slippage_model=config.slippage_model,
        slippage_volatility_multiplier=config.slippage_volatility_multiplier,
        slippage_max_rate=config.slippage_max_rate,
        execution_mode=config.execution_mode,
        max_drawdown=config.max_drawdown,
        daily_loss_limit=config.daily_loss_limit,
        warmup_bars=config.warmup_bars,
        strategy_params=config.strategy_params,
    )


def build_live_request(config: RuntimeConfig) -> LiveTradingRunRequest:
    return LiveTradingRunRequest(
        strategy_name=config.strategy,
        symbol=config.symbol,
        timeframe=config.timeframe,
        initial_capital=config.initial_capital,
        risk_per_trade=config.risk_per_trade,
        max_position_size=config.max_position_size,
        max_leverage=config.max_leverage,
        warmup_bars=config.warmup_bars,
        lookback_bars=config.live.lookback_bars,
        strategy_params=config.strategy_params,
    )


def build_portfolio_request(config: RuntimeConfig) -> PortfolioRunRequest:
    legs = [
        PortfolioLegRequest(
            leg_id=leg.leg_id,
            strategy_name=leg.strategy,
            symbol=leg.symbol,
            timeframe=leg.timeframe,
            weight=leg.weight,
            strategy_params=leg.params,
        )
        for leg in config.portfolio_legs
    ]

    return PortfolioRunRequest(
        start_date=config.start_date,
        end_date=config.end_date,
        initial_capital=config.initial_capital,
        commission_rate=config.commission_rate,
        min_commission=config.min_commission,
        slippage_rate=config.slippage_rate,
        spread_rate=config.spread_rate,
        slippage_model=config.slippage_model,
        slippage_volatility_multiplier=config.slippage_volatility_multiplier,
        slippage_max_rate=config.slippage_max_rate,
        execution_mode=config.execution_mode,
        risk_per_trade=config.risk_per_trade,
        max_position_size=config.max_position_size,
        max_positions=config.max_positions,
        max_leverage=config.max_leverage,
        max_drawdown=config.max_drawdown,
        daily_loss_limit=config.daily_loss_limit,
        warmup_bars=config.warmup_bars,
        rebalance_frequency=config.portfolio_rebalance_frequency,
        rebalance_cost_bps=config.portfolio_rebalance_cost_bps,
        legs=legs,
    )


def build_correlation_request(config: RuntimeConfig, args: argparse.Namespace) -> CorrelationAnalysisRequest:
    if not args.corr_symbols:
        raise ValueError("--corr-symbols is required for --correlation")

    symbols = _parse_symbol_list(args.corr_symbols)
    if len(symbols) < 2:
        raise ValueError("--corr-symbols must include at least two symbols")

    return CorrelationAnalysisRequest(
        symbols=symbols,
        timeframe=config.timeframe,
        start_date=config.start_date,
        end_date=config.end_date,
        price_field=str(args.corr_price_field or "close").strip(),
        return_type=str(args.corr_return or "log").strip(),
        method=str(args.corr_method or "pearson").strip(),
        base_symbol=str(args.corr_base).strip() if args.corr_base else None,
        rolling_window=args.corr_rolling_window,
        min_overlap=int(args.corr_min_overlap or 0),
    )


def run_data_fetch(config: RuntimeConfig, args: argparse.Namespace, market_data: HistoricalDataFeed) -> None:
    source_symbol = args.source_symbol or config.symbol

    request = SyncMarketDataRequest(
        target_symbol=config.symbol,
        source_symbol=source_symbol,
        timeframe=config.timeframe,
        start_date=config.start_date,
        end_date=config.end_date,
        overwrite=args.overwrite_data,
        auto_adjust=config.data_auto_adjust,
    )
    use_case = SyncMarketDataUseCase(fetcher=YFinanceFetcher(), store=market_data.store)
    response = use_case.execute(request)

    print(
        json.dumps(
            {
                "message": "Market data sync completed",
                "target_symbol": response.target_symbol,
                "timeframe": response.timeframe,
                "rows_fetched": response.rows_fetched,
                "rows_written": response.rows_written,
                "skipped": response.skipped,
                "fetched_windows": response.fetched_windows,
                "auto_adjust": request.auto_adjust,
                "status": response.status,
            },
            indent=2,
            default=_json_default,
        )
    )


def print_data_status(config: RuntimeConfig, market_data: HistoricalDataFeed) -> None:
    status = market_data.store.get_status(config.symbol if config.symbol else None)
    print(json.dumps(status, indent=2, default=_json_default))


def print_data_audit(market_data: HistoricalDataFeed) -> None:
    audit = market_data.store.audit_duplicates()
    print(json.dumps(audit, indent=2, default=_json_default))


def clean_data_duplicates(market_data: HistoricalDataFeed) -> None:
    result = market_data.store.clean_duplicates()
    print(json.dumps(result, indent=2, default=_json_default))


def prune_data_derived_from_1m(market_data: HistoricalDataFeed) -> None:
    result = market_data.store.prune_redundant_derived_from_1m()
    print(json.dumps(result, indent=2, default=_json_default))


def build_reports(
    config: RuntimeConfig,
    mode: str,
    result: Any,
    metrics: Dict[str, Any],
    extras: Dict[str, Any] | None = None,
) -> Dict[str, Any]:
    if mode == "portfolio":
        strategy_name = _portfolio_strategy_label(config)
        symbol_name = "MULTI_ASSET"
        timeframe_name = "mixed"
    else:
        strategy_name = config.strategy
        symbol_name = config.symbol
        timeframe_name = config.timeframe

    context = ReportContext(
        mode=mode,
        result=result,
        metrics=metrics,
        run_metadata={
            "strategy": strategy_name,
            "symbol": symbol_name,
            "timeframe": timeframe_name,
            "start": config.start_date.isoformat(),
            "end": config.end_date.isoformat(),
        },
        extras=dict(extras or {}),
    )
    report_params = dict(config.report.params)
    report_params["period_mode"] = _resolve_report_period_mode(config)
    return run_report(
        name=config.report.name,
        params=report_params,
        context=context,
    )


def persist_outputs(config: RuntimeConfig, payload: Dict[str, Any], result) -> None:
    run_slug = _build_run_slug(payload)
    out_dir = _resolve_run_output_dir(config, payload, run_slug)

    reports = payload.get("reports") if isinstance(payload.get("reports"), dict) else {}
    periodic_report = (
        reports.get("periodic_report")
        if isinstance(reports.get("periodic_report"), dict)
        else None
    )
    period_mode = (
        normalize_period_mode(periodic_report.get("mode"), default=_resolve_report_period_mode(config))
        if periodic_report is not None and periodic_report.get("mode") is not None
        else _resolve_report_period_mode(config)
    )

    chart_paths: List[Path] = []
    if config.output.save_charts:
        chart_paths = save_backtest_visualizations(
            result=result,
            metrics=payload.get("metrics", {}),
            out_dir=out_dir,
            run_slug=run_slug,
            chart_format=config.output.chart_format,
            dpi=config.output.chart_dpi,
            period_mode=period_mode,
        )

    if chart_paths:
        payload.setdefault("artifacts", {})["charts"] = [str(path) for path in chart_paths]

    trades_path: Path | None = None
    periodic_csv_path: Path | None = None
    periodic_legs_csv_path: Path | None = None
    save_periodic_csv = bool(config.report.params.get("save_periodic_csv", True))

    if config.output.save_trades_csv:
        trades_path = out_dir / f"{run_slug}_trades.csv"
        result.save_trades_csv(str(trades_path))

        if (
            save_periodic_csv
            and periodic_report is not None
            and str(periodic_report.get("mode", "")).strip().lower() in {"monthly", "quarterly"}
        ):
            p_mode = str(periodic_report["mode"]).strip().lower()
            periodic_df = periodic_rows_to_dataframe(periodic_report)
            periodic_csv_path = out_dir / f"{run_slug}_periods_{p_mode}.csv"
            periodic_df.to_csv(periodic_csv_path, index=False)
            payload.setdefault("artifacts", {})["periodic_csv"] = str(periodic_csv_path)

            leg_periods = periodic_report.get("leg_periods")
            if isinstance(leg_periods, list) and leg_periods:
                leg_periodic_df = leg_periodic_rows_to_dataframe(periodic_report)
                periodic_legs_csv_path = out_dir / f"{run_slug}_periods_{p_mode}_legs.csv"
                leg_periodic_df.to_csv(periodic_legs_csv_path, index=False)
                payload.setdefault("artifacts", {})["periodic_legs_csv"] = str(periodic_legs_csv_path)

    if config.output.save_summary_json:
        summary_path = out_dir / f"{run_slug}_summary.json"
        sanitized_payload = _sanitize_for_json(payload)
        with summary_path.open("w", encoding="utf-8") as f:
            json.dump(sanitized_payload, f, indent=2, default=_json_default, allow_nan=False)
        print(f"Saved summary: {summary_path}")

    if trades_path is not None:
        print(f"Saved trades : {trades_path}")

    if periodic_csv_path is not None:
        print(f"Saved periods: {periodic_csv_path}")

    if periodic_legs_csv_path is not None:
        print(f"Saved legs   : {periodic_legs_csv_path}")

    if config.output.write_run_readme:
        readme_path = out_dir / "README.md"
        readme_path.write_text(_build_backtest_readme(payload), encoding="utf-8")
        print(f"Saved readme : {readme_path}")

    for chart_path in chart_paths:
        print(f"Saved chart  : {chart_path}")


def persist_summary_only(config: RuntimeConfig, payload: Dict[str, Any], run_slug: str) -> None:
    out_dir = _resolve_run_output_dir(config, payload, run_slug)
    if config.output.save_summary_json:
        summary_path = out_dir / f"{run_slug}_summary.json"
        sanitized_payload = _sanitize_for_json(payload)
        with summary_path.open("w", encoding="utf-8") as f:
            json.dump(sanitized_payload, f, indent=2, default=_json_default, allow_nan=False)
        print(f"Saved summary: {summary_path}")


def persist_correlation_outputs(
    config: RuntimeConfig,
    payload: Dict[str, Any],
    response,
    run_slug: str,
) -> None:
    out_dir = _resolve_run_output_dir(config, payload, run_slug)
    artifacts: Dict[str, str] = {}

    if config.output.save_trades_csv:
        matrix_path = out_dir / f"{run_slug}_correlation_matrix.csv"
        response.correlation_matrix.to_csv(matrix_path)
        artifacts["correlation_matrix_csv"] = str(matrix_path)

        pairwise_path = out_dir / f"{run_slug}_correlation_pairwise.csv"
        pd.DataFrame(response.pairwise).to_csv(pairwise_path, index=False)
        artifacts["pairwise_csv"] = str(pairwise_path)

        if response.rolling is not None and not response.rolling.empty:
            rolling_path = out_dir / f"{run_slug}_rolling_correlation.csv"
            response.rolling.to_csv(rolling_path)
            artifacts["rolling_correlation_csv"] = str(rolling_path)

    if artifacts:
        payload.setdefault("artifacts", {})["analysis_csvs"] = artifacts

    if config.output.save_summary_json:
        summary_path = out_dir / f"{run_slug}_correlation_summary.json"
        sanitized_payload = _sanitize_for_json(payload)
        with summary_path.open("w", encoding="utf-8") as f:
            json.dump(sanitized_payload, f, indent=2, default=_json_default, allow_nan=False)
        print(f"Saved summary: {summary_path}")

    for label, path in artifacts.items():
        print(f"Saved {label.replace('_', ' ')}: {path}")


def _correlation_payload(config: RuntimeConfig, response) -> Dict[str, Any]:
    summary = response.summary
    base_symbol = summary.get("base_symbol") or "MULTI_ASSET"

    return {
        "report_schema_version": "1.0.0",
        "run": {
            "mode": "analysis",
            "strategy": "correlation",
            "symbol": base_symbol,
            "timeframe": summary.get("timeframe", config.timeframe),
            "start": summary.get("start"),
            "end": summary.get("end"),
            "storage_dir": config.storage_dir,
            "report": {
                "name": "correlation_analysis",
                "params": {
                    "method": summary.get("method"),
                    "return_type": summary.get("return_type"),
                    "price_field": summary.get("price_field"),
                },
            },
            "analysis": {
                "symbols": summary.get("symbols"),
                "base_symbol": summary.get("base_symbol"),
                "rolling_window": summary.get("rolling_window"),
                "min_overlap": summary.get("min_overlap"),
            },
        },
        "summary": summary,
        "correlation_matrix": response.correlation_matrix.to_dict(),
        "pairwise": response.pairwise,
    }


def _single_payload(config: RuntimeConfig, response) -> Dict[str, Any]:
    payload: Dict[str, Any] = {
        "report_schema_version": "1.0.0",
        "run": {
            "mode": "single",
            "strategy": config.strategy,
            "symbol": config.symbol,
            "timeframe": config.timeframe,
            "start": config.start_date.isoformat(),
            "end": config.end_date.isoformat(),
            "storage_dir": config.storage_dir,
            "execution_mode": config.execution_mode,
            "commission_rate": config.commission_rate,
            "min_commission": config.min_commission,
            "slippage_rate": config.slippage_rate,
            "slippage_model": config.slippage_model,
            "slippage_volatility_multiplier": config.slippage_volatility_multiplier,
            "slippage_max_rate": config.slippage_max_rate,
            "report": _serialize_report(config),
            "report_plugin_dirs": config.report_plugin_dirs,
            "strategy_params": config.strategy_params,
        },
        "summary": response.result.summary(),
        "metrics": response.metrics,
        "reports": build_reports(config, "single", response.result, response.metrics),
        "trades": [trade.to_dict() for trade in response.result.trades],
    }
    diagnostics = getattr(response.result, "strategy_diagnostics", None)
    if isinstance(diagnostics, dict) and diagnostics:
        payload["strategy_diagnostics"] = diagnostics
    return payload


def _portfolio_payload(config: RuntimeConfig, response) -> Dict[str, Any]:
    portfolio_strategy = _portfolio_strategy_label(config)

    legs = []
    for leg in response.legs:
        legs.append(
            {
                "leg_id": leg.leg_id,
                "weight": leg.weight,
                "strategy": leg.request.strategy_name,
                "symbol": leg.request.symbol,
                "timeframe": leg.request.timeframe,
                "summary": leg.response.result.summary(),
                "metrics": leg.response.metrics,
            }
        )

    return {
        "report_schema_version": "1.0.0",
        "run": {
            "mode": "portfolio",
            "strategy": portfolio_strategy,
            "symbol": "MULTI_ASSET",
            "timeframe": "mixed",
            "start": config.start_date.isoformat(),
            "end": config.end_date.isoformat(),
            "storage_dir": config.storage_dir,
            "execution_mode": config.execution_mode,
            "commission_rate": config.commission_rate,
            "min_commission": config.min_commission,
            "slippage_rate": config.slippage_rate,
            "slippage_model": config.slippage_model,
            "slippage_volatility_multiplier": config.slippage_volatility_multiplier,
            "slippage_max_rate": config.slippage_max_rate,
            "rebalance_frequency": config.portfolio_rebalance_frequency,
            "rebalance_cost_bps": config.portfolio_rebalance_cost_bps,
            "report": _serialize_report(config),
            "report_plugin_dirs": config.report_plugin_dirs,
            "legs": [
                {
                    "id": leg.leg_id,
                    "strategy": leg.strategy,
                    "symbol": leg.symbol,
                    "timeframe": leg.timeframe,
                    "weight": leg.weight,
                    "params": leg.params,
                }
                for leg in config.portfolio_legs
            ],
        },
        "summary": response.result.summary(),
        "metrics": response.metrics,
        "reports": build_reports(
            config,
            "portfolio",
            response.result,
            response.metrics,
            extras={
                "portfolio_legs": legs,
                "portfolio_leg_results": response.legs,
                "portfolio_attribution_data": getattr(response, "attribution_data", None),
                "rebalance_frequency": config.portfolio_rebalance_frequency,
                "rebalance_cost_bps": config.portfolio_rebalance_cost_bps,
            },
        ),
        "legs": legs,
        "trades": [trade.to_dict() for trade in response.result.trades],
    }


def _paper_payload(config: RuntimeConfig, response) -> Dict[str, Any]:
    receipts: List[Dict[str, Any]] = []
    if config.paper.save_execution_receipts:
        receipts = [_receipt_to_dict(r) for r in response.execution_receipts]

    return {
        "report_schema_version": "1.0.0",
        "run": {
            "mode": "paper",
            "strategy": config.strategy,
            "symbol": config.symbol,
            "timeframe": config.timeframe,
            "start": config.start_date.isoformat(),
            "end": config.end_date.isoformat(),
            "storage_dir": config.storage_dir,
            "execution_mode": config.execution_mode,
            "commission_rate": config.commission_rate,
            "min_commission": config.min_commission,
            "slippage_rate": config.slippage_rate,
            "slippage_model": config.slippage_model,
            "slippage_volatility_multiplier": config.slippage_volatility_multiplier,
            "slippage_max_rate": config.slippage_max_rate,
            "report": _serialize_report(config),
            "report_plugin_dirs": config.report_plugin_dirs,
            "strategy_params": config.strategy_params,
        },
        "summary": response.backtest.result.summary(),
        "metrics": response.backtest.metrics,
        "reports": build_reports(config, "paper", response.backtest.result, response.backtest.metrics),
        "execution": {
            "adapter": "paper",
            "summary": response.execution_summary,
            "receipts": receipts,
        },
        "trades": [trade.to_dict() for trade in response.backtest.result.trades],
    }


def _live_payload(config: RuntimeConfig, response) -> Dict[str, Any]:
    return {
        "report_schema_version": "1.0.0",
        "run": {
            "mode": "live",
            "strategy": config.strategy,
            "symbol": config.symbol,
            "timeframe": config.timeframe,
            "storage_dir": config.storage_dir,
            "strategy_params": config.strategy_params,
            "lookback_bars": config.live.lookback_bars,
            "dry_run": config.live.dry_run,
        },
        "status": response.status,
        "as_of": response.as_of.isoformat(),
        "bars_loaded": response.bars_loaded,
        "signal": response.signal,
        "execution_receipt": response.execution_receipt,
        "latest_bar": response.latest_bar,
    }


def _receipt_to_dict(receipt) -> Dict[str, Any]:
    return {
        "execution_id": receipt.execution_id,
        "status": receipt.status,
        "submitted_at": receipt.submitted_at.isoformat(),
        "filled_price": receipt.filled_price,
        "filled_quantity": receipt.filled_quantity,
        "commission": receipt.commission,
        "message": receipt.message,
        "metadata": receipt.metadata,
    }


def _build_run_slug(payload: Dict[str, Any]) -> str:
    run = payload.get("run", {}) if isinstance(payload, dict) else {}
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    mode = _slug_token(run.get("mode", "single"))
    strategy = _slug_token(run.get("strategy", "portfolio"))
    symbol = _slug_token(run.get("symbol", "multi"))
    timeframe = _slug_token(run.get("timeframe", "mixed"))
    return f"{timestamp}_{mode}_{strategy}_{symbol}_{timeframe}"


def _resolve_run_output_dir(config: RuntimeConfig, payload: Dict[str, Any], run_slug: str) -> Path:
    root = Path(config.output.results_dir)
    if not config.output.organize_by_run:
        root.mkdir(parents=True, exist_ok=True)
        return root

    run = payload.get("run", {}) if isinstance(payload, dict) else {}
    mode = _slug_token(run.get("mode", config.mode))
    strategy = _slug_token(run.get("strategy", config.strategy if config.strategy else "portfolio"))
    timeframe = _slug_token(run.get("timeframe", config.timeframe if config.timeframe else "mixed"))

    raw_report = run.get("report", {})
    if isinstance(raw_report, dict):
        report_name = _slug_token(raw_report.get("name", config.report.name))
    else:
        report_name = _slug_token(config.report.name)

    start_token = _date_token(run.get("start", config.start_date.isoformat()))
    end_token = _date_token(run.get("end", config.end_date.isoformat()))
    date_range = f"{start_token}_{end_token}"

    if mode == "portfolio":
        target = "multi_asset"
    else:
        target = _slug_token(run.get("symbol", config.symbol if config.symbol else "unknown"))

    run_id = _run_id_from_slug(run_slug)
    folder_name = "__".join([mode, strategy, timeframe, report_name, date_range, target, run_id])

    out_dir = root / folder_name
    out_dir.mkdir(parents=True, exist_ok=True)
    return out_dir


def _run_id_from_slug(run_slug: str) -> str:
    parts = str(run_slug).split("_")
    if len(parts) >= 2:
        return f"{parts[0]}_{parts[1]}"
    return _slug_token(run_slug)


def _date_token(value: Any) -> str:
    text = str(value or "").strip()
    if not text:
        return "na"

    normalized = text.replace("Z", "+00:00")
    try:
        return datetime.fromisoformat(normalized).strftime("%Y%m%d")
    except ValueError:
        if len(text) >= 10 and text[4] == "-" and text[7] == "-":
            return text[:10].replace("-", "")
    return _slug_token(text)


def _slug_token(value: Any) -> str:
    raw = str(value or "").strip().lower()
    clean = re.sub(r"[^a-z0-9]+", "_", raw).strip("_")
    return clean if clean else "na"


def _build_backtest_readme(payload: Dict[str, Any]) -> str:
    reports = payload.get("reports", {}) if isinstance(payload, dict) else {}
    periodic_report = (
        reports.get("periodic_report")
        if isinstance(reports, dict) and isinstance(reports.get("periodic_report"), dict)
        else None
    )
    if periodic_report is not None and str(periodic_report.get("mode", "")).strip().lower() in {"monthly", "quarterly"}:
        return build_periodic_readme(payload)

    run = payload.get("run", {}) if isinstance(payload, dict) else {}
    summary = payload.get("summary", {}) if isinstance(payload, dict) else {}
    metrics = payload.get("metrics", {}) if isinstance(payload, dict) else {}

    monthly = reports.get("monthly") if isinstance(reports, dict) and isinstance(reports.get("monthly"), list) else []
    yearly = reports.get("yearly") if isinstance(reports, dict) and isinstance(reports.get("yearly"), list) else []
    execution_quality = reports.get("execution_quality") if isinstance(reports, dict) else {}

    total_return = _as_float(metrics.get("total_return"), default=0.0)
    max_drawdown = _as_float(metrics.get("max_drawdown"), default=0.0)
    sharpe = _as_float(metrics.get("sharpe_ratio"), default=0.0)
    sortino = _as_float(metrics.get("sortino_ratio"), default=0.0)
    calmar = _as_float(metrics.get("calmar_ratio"), default=0.0)
    profit_factor = _as_float(metrics.get("profit_factor"), default=0.0)
    win_rate = _as_float(metrics.get("win_rate"), default=0.0)
    total_trades = _as_int(metrics.get("total_trades"), default=0)
    final_capital = _as_float(metrics.get("final_capital"), default=_as_float(summary.get("final_capital"), default=0.0))

    best_month = _best_period(monthly, "month")
    worst_month = _worst_period(monthly, "month")
    best_year = _best_period(yearly, "year")
    worst_year = _worst_period(yearly, "year")

    risk_flags: List[str] = []
    if total_trades < 20:
        risk_flags.append("Sample size is small (<20 closed trades); stability of statistics is limited.")
    if abs(max_drawdown) >= 0.20:
        risk_flags.append("Max drawdown is elevated for many institutional risk mandates.")
    if sharpe < 0.75:
        risk_flags.append("Risk-adjusted return is modest (Sharpe < 0.75).")
    if profit_factor > 5.0 and total_trades < 40:
        risk_flags.append("High profit factor with low trade count may indicate concentration risk.")
    if not risk_flags:
        risk_flags.append("No immediate critical red flags from top-line metrics; validate with out-of-sample tests.")

    entry_delay = _as_float(
        execution_quality.get("median_signal_to_entry_seconds") if isinstance(execution_quality, dict) else 0.0,
        default=0.0,
    )
    exit_delay = _as_float(
        execution_quality.get("median_signal_to_exit_seconds") if isinstance(execution_quality, dict) else 0.0,
        default=0.0,
    )
    avg_entry_slippage = _as_float(
        execution_quality.get("avg_entry_slippage_cost_pct") if isinstance(execution_quality, dict) else 0.0,
        default=0.0,
    )
    avg_exit_slippage = _as_float(
        execution_quality.get("avg_exit_slippage_cost_pct") if isinstance(execution_quality, dict) else 0.0,
        default=0.0,
    )

    lines: List[str] = []
    lines.append("# Backtest Investment Memo")
    lines.append("")
    lines.append("## 1) Run Profile")
    lines.append("")
    lines.append(f"- Mode: {run.get('mode', 'single')}")
    lines.append(f"- Strategy: {run.get('strategy', 'n/a')}")
    lines.append(f"- Symbol: {run.get('symbol', 'n/a')}")
    lines.append(f"- Timeframe: {run.get('timeframe', 'n/a')}")
    lines.append(f"- Period: {run.get('start', 'n/a')} -> {run.get('end', 'n/a')}")
    lines.append(f"- Execution mode: {run.get('execution_mode', 'n/a')}")
    lines.append(f"- Report template: {(run.get('report') or {}).get('name', 'n/a') if isinstance(run.get('report'), dict) else 'n/a'}")
    lines.append("")
    lines.append("## 2) KPI Snapshot")
    lines.append("")
    lines.append("| Metric | Value |")
    lines.append("| --- | --- |")
    lines.append(f"| Final capital | {_format_money(final_capital)} |")
    lines.append(f"| Total return | {_format_pct(total_return)} |")
    lines.append(f"| Max drawdown | {_format_pct(max_drawdown)} |")
    lines.append(f"| Sharpe | {sharpe:.2f} |")
    lines.append(f"| Sortino | {sortino:.2f} |")
    lines.append(f"| Calmar | {calmar:.2f} |")
    lines.append(f"| Profit factor | {profit_factor:.2f} |")
    lines.append(f"| Win rate | {_format_pct(win_rate)} |")
    lines.append(f"| Total trades | {total_trades} |")
    lines.append("")
    lines.append("## 3) Period Diagnostics")
    lines.append("")
    lines.append(f"- Best month: {best_month}")
    lines.append(f"- Worst month: {worst_month}")
    lines.append(f"- Best year: {best_year}")
    lines.append(f"- Worst year: {worst_year}")
    lines.append("")
    lines.append("## 4) Execution Quality")
    lines.append("")
    lines.append(f"- Median signal-to-entry delay (seconds): {entry_delay:.1f}")
    lines.append(f"- Median signal-to-exit delay (seconds): {exit_delay:.1f}")
    lines.append(f"- Average entry slippage cost: {_format_pct(avg_entry_slippage)}")
    lines.append(f"- Average exit slippage cost: {_format_pct(avg_exit_slippage)}")
    lines.append("")
    lines.append("## 5) Institutional Risk Notes")
    lines.append("")
    for note in risk_flags:
        lines.append(f"- {note}")
    lines.append("")
    lines.append("## 6) Suggested Next Checks")
    lines.append("")
    lines.append("- Validate robustness with rolling out-of-sample or walk-forward windows.")
    lines.append("- Compare against benchmark and passive baseline over the same period.")
    lines.append("- Run sensitivity tests on core parameters and execution assumptions.")

    return "\n".join(lines) + "\n"


def _best_period(rows: List[Dict[str, Any]], key_name: str) -> str:
    valid = [row for row in rows if isinstance(row, dict) and isinstance(row.get("period_return"), (int, float))]
    if not valid:
        return "n/a"
    best = max(valid, key=lambda row: float(row.get("period_return", 0.0)))
    period_name = str(best.get(key_name, "n/a"))
    return f"{period_name} ({_format_pct(_as_float(best.get('period_return'), default=0.0))})"


def _worst_period(rows: List[Dict[str, Any]], key_name: str) -> str:
    valid = [row for row in rows if isinstance(row, dict) and isinstance(row.get("period_return"), (int, float))]
    if not valid:
        return "n/a"
    worst = min(valid, key=lambda row: float(row.get("period_return", 0.0)))
    period_name = str(worst.get(key_name, "n/a"))
    return f"{period_name} ({_format_pct(_as_float(worst.get('period_return'), default=0.0))})"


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


def _format_pct(value: float) -> str:
    return f"{value * 100.0:.2f}%"


def _format_money(value: float) -> str:
    return f"${value:,.2f}"


def _json_default(value: Any) -> Any:
    if isinstance(value, datetime):
        return value.isoformat()
    if hasattr(value, "item"):
        scalar = value.item()
        if isinstance(scalar, float) and not math.isfinite(scalar):
            return None
        return scalar
    return str(value)


def _sanitize_for_json(value: Any) -> Any:
    """Recursively convert non-finite floats (NaN/Inf) to None for strict JSON output."""
    if value is None or isinstance(value, (bool, int, str)):
        return value
    if isinstance(value, float):
        return value if math.isfinite(value) else None
    if isinstance(value, datetime):
        return value.isoformat()
    if hasattr(value, "item"):
        try:
            return _sanitize_for_json(value.item())
        except Exception:
            return str(value)
    if isinstance(value, dict):
        return {str(k): _sanitize_for_json(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_sanitize_for_json(item) for item in value]
    return value


def _resolve_report_period_mode(config: RuntimeConfig) -> str:
    raw = config.report.params.get("period_mode")
    if raw is None:
        raw = getattr(config.report, "period_mode", "monthly")
    return normalize_period_mode(raw, default="monthly")


def _resolve_report_display_style(config: RuntimeConfig) -> str:
    raw = config.report.params.get("period_display_style")
    if raw is None:
        raw = getattr(config.report, "period_display_style", "table")
    return normalize_period_display_style(raw, default="table")


def _parse_symbol_list(value: str) -> List[str]:
    text = str(value or "").strip()
    if not text:
        return []
    parts = re.split(r"[\s,]+", text)
    return [part.strip() for part in parts if part.strip()]


def _coerce_scalar(value: str) -> Any:
    lower = value.lower()
    if lower in ("true", "false"):
        return lower == "true"

    try:
        if "." in value:
            return float(value)
        return int(value)
    except ValueError:
        return value


def _serialize_report(config: RuntimeConfig) -> Dict[str, Any]:
    period_mode = _resolve_report_period_mode(config)
    period_display_style = _resolve_report_display_style(config)
    return {
        "name": config.report.name,
        "period_mode": period_mode,
        "period_display_style": period_display_style,
        "params": dict(config.report.params),
    }


def _portfolio_strategy_label(config: RuntimeConfig) -> str:
    strategies = sorted({str(leg.strategy).strip() for leg in config.portfolio_legs if str(leg.strategy).strip()})
    if not strategies:
        return "portfolio"
    if len(strategies) == 1:
        return strategies[0]
    return "multi_strategy"


def run_cli() -> None:
    args = parse_args()

    registry = StrategyRegistryAdapter()
    if args.list_strategies:
        list_strategies(registry)
        return
    if args.list_reports:
        list_reports()
        return

    config = load_runtime_config(args.config)
    config = apply_overrides(config, args)

    ReportRegistry.load_plugin_dirs(config.report_plugin_dirs, fail_on_error=True)

    market_data = HistoricalDataFeed(storage_dir=config.storage_dir)

    if args.data_status:
        print_data_status(config, market_data)
        return

    if args.data_audit:
        print_data_audit(market_data)
        return

    if args.data_clean_duplicates:
        clean_data_duplicates(market_data)
        return

    if args.data_prune_derived_from_1m:
        prune_data_derived_from_1m(market_data)
        return

    if args.fetch_yf:
        run_data_fetch(config, args, market_data)
        return

    if args.correlation:
        correlation_request = build_correlation_request(config, args)
        correlation_use_case = RunCorrelationAnalysisUseCase(market_data=market_data)
        correlation_response = correlation_use_case.execute(correlation_request)

        if config.output.print_summary:
            print(
                json.dumps(
                    {
                        "summary": correlation_response.summary,
                        "pairwise": correlation_response.pairwise,
                    },
                    indent=2,
                    default=_json_default,
                )
            )

        payload = _correlation_payload(config, correlation_response)
        run_slug = _build_run_slug(payload)
        persist_correlation_outputs(config, payload, correlation_response, run_slug)
        return

    if args.validation_protocol:
        val_request = ValidationProtocolRequest(
            symbol=config.symbol,
            timeframe=config.timeframe,
            start_date=config.start_date,
            end_date=config.end_date,
            initial_capital=config.initial_capital,
            commission_rate=args.commission if args.commission is not None else 0.0004,
            slippage_rate=args.slippage if args.slippage is not None else 0.0002,
            spread_rate=config.spread_rate,
            max_leverage=max(5.0, config.max_leverage),
            warmup_bars=max(200, config.warmup_bars),
            mc_simulations=int(args.validation_mc_sims),
            mc_seed=int(args.validation_seed),
            run_plateau=not bool(args.validation_skip_plateau),
        )
        val_use_case = RunValidationProtocolUseCase(market_data=market_data, strategy_factory=registry)
        val_response = val_use_case.execute(val_request)

        payload = {
            "report_schema_version": "1.0.0",
            "run": {
                "mode": "validation",
                "strategy": "microstructure_kelly_protocol",
                "symbol": config.symbol,
                "timeframe": config.timeframe,
                "start": config.start_date.isoformat(),
                "end": config.end_date.isoformat(),
                "storage_dir": config.storage_dir,
                "report": {"name": "validation_protocol", "params": {}},
            },
            **val_response.to_dict(),
        }
        if config.output.print_summary:
            print(json.dumps(val_response.to_dict(), indent=2, default=_json_default))
        run_slug = _build_run_slug(payload)
        persist_summary_only(config, payload, run_slug)
        return

    single_use_case = RunBacktestUseCase(market_data=market_data, strategy_factory=registry)

    if config.mode == "portfolio":
        if not config.portfolio_legs:
            raise ValueError("Portfolio mode requires `portfolio.instances` in config")

        portfolio_use_case = RunPortfolioBacktestUseCase(single_run_use_case=single_use_case)
        portfolio_request = build_portfolio_request(config)
        portfolio_response = portfolio_use_case.execute(portfolio_request)

        payload = _portfolio_payload(config, portfolio_response)
        persist_outputs(config, payload, portfolio_response.result)
        if config.output.print_summary:
            print(format_periodic_console_report(payload, style=_resolve_report_display_style(config)))
        return

    if config.mode == "paper":
        paper_use_case = RunPaperTradingUseCase(
            backtest_use_case=single_use_case,
            execution_adapter=PaperExecutionAdapter(
                commission_rate=config.commission_rate,
                slippage_rate=config.slippage_rate,
                min_commission=config.min_commission,
            ),
        )
        paper_request = build_paper_request(config)
        paper_response = paper_use_case.execute(paper_request)

        payload = _paper_payload(config, paper_response)
        persist_outputs(config, payload, paper_response.backtest.result)
        if config.output.print_summary:
            print(format_periodic_console_report(payload, style=_resolve_report_display_style(config)))
        return

    if config.mode == "live":
        live_use_case = RunLiveTradingUseCase(
            market_data=market_data,
            strategy_factory=registry,
            execution_adapter=DryRunLiveExecutionAdapter(order_log_path=config.live.order_log_path),
        )
        live_request = build_live_request(config)
        live_response = live_use_case.execute(live_request)

        if config.output.print_summary:
            print(
                json.dumps(
                    {
                        "status": live_response.status,
                        "as_of": live_response.as_of,
                        "signal": live_response.signal,
                        "execution_receipt": live_response.execution_receipt,
                    },
                    indent=2,
                    default=_json_default,
                )
            )

        payload = _live_payload(config, live_response)
        timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
        run_slug = f"{timestamp}_live_{config.strategy}_{config.symbol}_{config.timeframe}".replace("/", "_")
        persist_summary_only(config, payload, run_slug)
        return

    single_request = build_single_request(config)
    single_response = single_use_case.execute(single_request)

    payload = _single_payload(config, single_response)
    persist_outputs(config, payload, single_response.result)
    if config.output.print_summary:
        print(format_periodic_console_report(payload, style=_resolve_report_display_style(config)))
