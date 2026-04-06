"""CLI interface adapter for backtest and market-data workflows."""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

from quantsystem.application.use_cases import (
    BacktestRunRequest,
    LiveTradingRunRequest,
    PortfolioLegRequest,
    PortfolioRunRequest,
    PaperTradingRunRequest,
    RunBacktestUseCase,
    RunLiveTradingUseCase,
    RunPaperTradingUseCase,
    RunPortfolioBacktestUseCase,
    SyncMarketDataRequest,
    SyncMarketDataUseCase,
)
from quantsystem.config import RuntimeConfig, load_runtime_config
from quantsystem.domain.services import build_periodic_summary, build_symbol_summary, build_trade_details
from quantsystem.infrastructure.execution import DryRunLiveExecutionAdapter, PaperExecutionAdapter
from quantsystem.infrastructure.market_data import HistoricalDataFeed, YFinanceFetcher
from quantsystem.infrastructure.strategy import StrategyRegistryAdapter


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="QuantSystem enterprise runner")
    parser.add_argument("--config", default="run.yaml", help="Path to runtime YAML config")
    parser.add_argument("--mode", choices=["single", "portfolio", "paper", "live"], help="Execution mode override")
    parser.add_argument("--list-strategies", action="store_true", help="List available strategy names")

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

    parser.add_argument("--strategy", help="Override strategy name (single mode)")
    parser.add_argument("--symbol", help="Override symbol")
    parser.add_argument("--timeframe", help="Override timeframe (e.g. 1d, 1m)")
    parser.add_argument("--start", help="Override start date (YYYY-MM-DD)")
    parser.add_argument("--end", help="Override end date (YYYY-MM-DD)")

    parser.add_argument("--capital", type=float, help="Override initial capital")
    parser.add_argument("--commission", type=float, help="Override commission rate")
    parser.add_argument("--slippage", type=float, help="Override slippage rate")
    parser.add_argument("--risk", type=float, help="Override risk_per_trade")
    parser.add_argument("--max-position", type=float, help="Override max_position_size")
    parser.add_argument("--warmup", type=int, help="Override warmup bars")
    parser.add_argument("--live-lookback", type=int, help="Override live mode lookback bars")
    parser.add_argument("--live-order-log", help="Override live mode order log file path")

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
    if args.slippage is not None:
        config.slippage_rate = args.slippage
    if args.risk is not None:
        config.risk_per_trade = args.risk
    if args.max_position is not None:
        config.max_position_size = args.max_position
    if args.warmup is not None:
        config.warmup_bars = args.warmup
    if args.live_lookback is not None:
        config.live.lookback_bars = int(args.live_lookback)
    if args.live_order_log:
        config.live.order_log_path = args.live_order_log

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
        slippage_rate=config.slippage_rate,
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
        slippage_rate=config.slippage_rate,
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
        slippage_rate=config.slippage_rate,
        risk_per_trade=config.risk_per_trade,
        max_position_size=config.max_position_size,
        max_positions=config.max_positions,
        max_leverage=config.max_leverage,
        max_drawdown=config.max_drawdown,
        daily_loss_limit=config.daily_loss_limit,
        warmup_bars=config.warmup_bars,
        legs=legs,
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


def build_reports(result, initial_capital: float) -> Dict[str, Any]:
    return {
        "trade_details": build_trade_details(result.trades),
        "symbol_summary": build_symbol_summary(result.trades),
        "monthly": build_periodic_summary(
            trades=result.trades,
            equity_curve=result.equity_curve,
            initial_capital=initial_capital,
            frequency="M",
        ),
        "yearly": build_periodic_summary(
            trades=result.trades,
            equity_curve=result.equity_curve,
            initial_capital=initial_capital,
            frequency="Y",
        ),
    }


def persist_outputs(config: RuntimeConfig, payload: Dict[str, Any], result) -> None:
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    run_slug = (
        f"{timestamp}_{payload['run']['mode']}_{payload['run'].get('strategy','portfolio')}"
        f"_{payload['run'].get('symbol','multi')}_{payload['run'].get('timeframe','mixed')}"
    ).replace("/", "_")
    out_dir = Path(config.output.results_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    if config.output.save_summary_json:
        summary_path = out_dir / f"{run_slug}_summary.json"
        with summary_path.open("w", encoding="utf-8") as f:
            json.dump(payload, f, indent=2, default=_json_default)
        print(f"Saved summary: {summary_path}")

    if config.output.save_trades_csv:
        trades_path = out_dir / f"{run_slug}_trades.csv"
        result.save_trades_csv(str(trades_path))
        print(f"Saved trades : {trades_path}")


def persist_summary_only(config: RuntimeConfig, payload: Dict[str, Any], run_slug: str) -> None:
    out_dir = Path(config.output.results_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    if config.output.save_summary_json:
        summary_path = out_dir / f"{run_slug}_summary.json"
        with summary_path.open("w", encoding="utf-8") as f:
            json.dump(payload, f, indent=2, default=_json_default)
        print(f"Saved summary: {summary_path}")


def _single_payload(config: RuntimeConfig, response) -> Dict[str, Any]:
    return {
        "report_schema_version": "1.0.0",
        "run": {
            "mode": "single",
            "strategy": config.strategy,
            "symbol": config.symbol,
            "timeframe": config.timeframe,
            "start": config.start_date.isoformat(),
            "end": config.end_date.isoformat(),
            "storage_dir": config.storage_dir,
            "strategy_params": config.strategy_params,
        },
        "summary": response.result.summary(),
        "metrics": response.metrics,
        "reports": build_reports(response.result, response.result.initial_capital),
        "trades": [trade.to_dict() for trade in response.result.trades],
    }


def _portfolio_payload(config: RuntimeConfig, response) -> Dict[str, Any]:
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
            "start": config.start_date.isoformat(),
            "end": config.end_date.isoformat(),
            "storage_dir": config.storage_dir,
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
        "reports": build_reports(response.result, response.result.initial_capital),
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
            "strategy_params": config.strategy_params,
        },
        "summary": response.backtest.result.summary(),
        "metrics": response.backtest.metrics,
        "reports": build_reports(response.backtest.result, response.backtest.result.initial_capital),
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


def _json_default(value: Any) -> Any:
    if isinstance(value, datetime):
        return value.isoformat()
    if hasattr(value, "item"):
        return value.item()
    return str(value)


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


def run_cli() -> None:
    args = parse_args()

    registry = StrategyRegistryAdapter()
    if args.list_strategies:
        list_strategies(registry)
        return

    config = load_runtime_config(args.config)
    config = apply_overrides(config, args)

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

    single_use_case = RunBacktestUseCase(market_data=market_data, strategy_factory=registry)

    if config.mode == "portfolio":
        if not config.portfolio_legs:
            raise ValueError("Portfolio mode requires `portfolio.instances` in config")

        portfolio_use_case = RunPortfolioBacktestUseCase(single_run_use_case=single_use_case)
        portfolio_request = build_portfolio_request(config)
        portfolio_response = portfolio_use_case.execute(portfolio_request)

        if config.output.print_summary:
            print(json.dumps(portfolio_response.result.summary(), indent=2, default=_json_default))

        payload = _portfolio_payload(config, portfolio_response)
        persist_outputs(config, payload, portfolio_response.result)
        return

    if config.mode == "paper":
        paper_use_case = RunPaperTradingUseCase(
            backtest_use_case=single_use_case,
            execution_adapter=PaperExecutionAdapter(
                commission_rate=config.commission_rate,
                slippage_rate=config.slippage_rate,
            ),
        )
        paper_request = build_paper_request(config)
        paper_response = paper_use_case.execute(paper_request)

        if config.output.print_summary:
            print(json.dumps(paper_response.backtest.result.summary(), indent=2, default=_json_default))

        payload = _paper_payload(config, paper_response)
        persist_outputs(config, payload, paper_response.backtest.result)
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

    if config.output.print_summary:
        print(json.dumps(single_response.result.summary(), indent=2, default=_json_default))

    payload = _single_payload(config, single_response)
    persist_outputs(config, payload, single_response.result)
