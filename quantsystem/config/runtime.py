"""Runtime config loader for single-entrypoint backtests."""

from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List

import yaml


@dataclass
class OutputSettings:
    results_dir: str = "results"
    save_summary_json: bool = True
    save_trades_csv: bool = True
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
    slippage_rate: float = 0.0005

    max_drawdown: float = 0.2
    daily_loss_limit: float = 0.05

    warmup_bars: int = 200
    strategy_params: Dict[str, Any] = field(default_factory=dict)

    storage_dir: str = "storage/candles"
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
    output_cfg = raw.get("output") or {}

    mode = str(raw.get("mode", "")).strip().lower()
    if not mode:
        mode = "portfolio" if portfolio_cfg.get("instances") else "single"

    output = OutputSettings(
        results_dir=output_cfg.get("results_dir", "results"),
        save_summary_json=bool(output_cfg.get("save_summary_json", True)),
        save_trades_csv=bool(output_cfg.get("save_trades", True)),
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
        slippage_rate=float(selected_cfg.get("slippage_rate", selected_cfg.get("slippage", run_cfg.get("slippage", 0.0005)))),
        max_drawdown=float(selected_cfg.get("max_drawdown", run_cfg.get("max_drawdown", 0.2))),
        daily_loss_limit=float(selected_cfg.get("daily_loss_limit", run_cfg.get("daily_loss_limit", 0.05))),
        warmup_bars=int(selected_cfg.get("warmup_bars", run_cfg.get("warmup_bars", 200))),
        strategy_params=dict(strategy_params),
        storage_dir=str(data_cfg.get("storage_dir", "storage/candles")),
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
