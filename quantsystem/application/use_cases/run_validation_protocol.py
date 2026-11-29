"""Application use case: Microstructure Edge & 3-Layer Kelly Validation Protocol."""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Protocol, Tuple

import pandas as pd

from quantsystem.application.ports import MarketDataPort
from quantsystem.domain.entities import Timeframe, TradeRecord
from quantsystem.domain.services import (
    BacktestEngine,
    BacktestResult,
    build_aligned_returns,
    compute_correlation_matrix,
    compute_metrics,
    monte_carlo_r_bootstrap,
)
from quantsystem.config import BacktestConfig, RiskEngineConfig, RiskMode

logger = logging.getLogger(__name__)

DEFAULT_VALIDATION_STRATEGIES: Tuple[str, ...] = (
    "session_liquidity_sweep",
    "volatility_compression_breakout",
    "time_series_momentum",
)

DEFAULT_RISK_MODES: Tuple[RiskMode, ...] = (
    RiskMode.FIXED,
    RiskMode.QUARTER_KELLY,
)

DEFAULT_SWEEP_BUF_GRID: Tuple[float, ...] = (0.10, 0.15, 0.20, 0.25, 0.30)
DEFAULT_SL_BUF_GRID: Tuple[float, ...] = (0.15, 0.20, 0.25, 0.30, 0.35)


class StrategyFactoryPort(Protocol):
    def create(self, name: str, params: Dict[str, Any] | None = None) -> Any:
        ...


@dataclass
class ValidationProtocolRequest:
    """Parameters for running the full 5-part validation protocol."""

    symbol: str
    start_date: datetime
    end_date: datetime
    timeframe: str = "15m"

    initial_capital: float = 100_000.0
    commission_rate: float = 0.0004
    slippage_rate: float = 0.0002
    spread_rate: float = 0.0
    max_leverage: float = 5.0
    warmup_bars: int = 250

    is_ratio: float = 0.60
    mc_simulations: int = 1000
    mc_seed: int = 42
    mc_dd_threshold: float = 0.15
    mc_risk_per_trade: float = 0.01

    strategies: Tuple[str, ...] = DEFAULT_VALIDATION_STRATEGIES
    risk_modes: Tuple[RiskMode, ...] = DEFAULT_RISK_MODES
    strategy_params: Dict[str, Dict[str, Any]] = field(default_factory=dict)

    run_plateau: bool = True
    plateau_risk_mode: RiskMode = RiskMode.FIXED
    sweep_buf_grid: Tuple[float, ...] = DEFAULT_SWEEP_BUF_GRID
    sl_buf_grid: Tuple[float, ...] = DEFAULT_SL_BUF_GRID

    def __post_init__(self) -> None:
        if not 0.1 < self.is_ratio < 0.9:
            raise ValueError("is_ratio must be in (0.1, 0.9)")
        if self.initial_capital <= 0:
            raise ValueError("initial_capital must be positive")
        if self.mc_simulations < 1:
            raise ValueError("mc_simulations must be >= 1")
        if self.warmup_bars < 0:
            raise ValueError("warmup_bars must be >= 0")


@dataclass
class ValidationProtocolResponse:
    """Structured output of the validation protocol."""

    request: ValidationProtocolRequest
    summary: Dict[str, Any]
    matrix: List[Dict[str, Any]]
    parameter_plateau: Dict[str, Any]
    portfolio: Dict[str, Any]

    def to_dict(self) -> Dict[str, Any]:
        return {
            "summary": self.summary,
            "matrix": self.matrix,
            "parameter_plateau": self.parameter_plateau,
            "portfolio": self.portfolio,
        }


class RunValidationProtocolUseCase:
    """Orchestrate 3x2 matrix, 60/40 IS/OOS split, plateau scan, MC bootstrap & portfolio corr."""

    def __init__(self, market_data: MarketDataPort, strategy_factory: StrategyFactoryPort) -> None:
        self._market_data = market_data
        self._strategy_factory = strategy_factory

    def execute(
        self,
        request: ValidationProtocolRequest,
        preloaded_data: Optional[pd.DataFrame] = None,
    ) -> ValidationProtocolResponse:
        timeframe = Timeframe.from_string(request.timeframe)
        start_utc = _ensure_utc(request.start_date)
        end_utc = _ensure_utc(request.end_date)

        if preloaded_data is not None:
            data = preloaded_data.copy()
        else:
            data = self._market_data.get_candles(
                symbol=request.symbol,
                timeframe=timeframe.value,
                start=start_utc,
                end=end_utc,
            )

        if data.empty:
            raise ValueError(
                f"No market data found for {request.symbol} {timeframe.value} "
                f"between {start_utc.isoformat()} and {end_utc.isoformat()}"
            )

        data = _normalize_utc_frame(data, request.symbol)
        if len(data) <= request.warmup_bars + 20:
            raise ValueError(
                f"Insufficient bars ({len(data)}) for warmup_bars={request.warmup_bars} and IS/OOS split"
            )

        tradable_bars = len(data) - request.warmup_bars
        split_idx = request.warmup_bars + int(tradable_bars * request.is_ratio)
        split_idx = max(request.warmup_bars + 1, min(split_idx, len(data) - 1))
        split_ts = data.index[split_idx]

        is_data = data.iloc[:split_idx].copy()
        is_data.attrs["symbol"] = request.symbol

        oos_slice_start = max(0, split_idx - request.warmup_bars)
        oos_data = data.iloc[oos_slice_start:].copy()
        oos_data.attrs["symbol"] = request.symbol

        # 1) Matrix: 3 strategies x 2 risk modes across IS, OOS, and Full + Monte Carlo
        matrix_rows: List[Dict[str, Any]] = []
        equity_by_mode_split: Dict[str, Dict[str, Dict[str, pd.Series]]] = {
            mode.value: {"is": {}, "oos": {}, "full": {}} for mode in request.risk_modes
        }
        trades_by_mode_split: Dict[str, Dict[str, List[TradeRecord]]] = {
            mode.value: {"is": [], "oos": [], "full": []} for mode in request.risk_modes
        }

        for strat_idx, strat_name in enumerate(request.strategies):
            strat_params = dict(request.strategy_params.get(strat_name, {}))
            for mode_idx, risk_mode in enumerate(request.risk_modes):
                risk_cfg = RiskEngineConfig(mode=risk_mode)

                is_res, is_metrics = self._run_single_slice(
                    strategy_name=strat_name,
                    strategy_params=strat_params,
                    data=is_data,
                    timeframe=timeframe,
                    request=request,
                    risk_cfg=risk_cfg,
                    trade_start_date=None,
                )
                oos_res, oos_metrics = self._run_single_slice(
                    strategy_name=strat_name,
                    strategy_params=strat_params,
                    data=oos_data,
                    timeframe=timeframe,
                    request=request,
                    risk_cfg=risk_cfg,
                    trade_start_date=split_ts.to_pydatetime(),
                )
                full_res, full_metrics = self._run_single_slice(
                    strategy_name=strat_name,
                    strategy_params=strat_params,
                    data=data,
                    timeframe=timeframe,
                    request=request,
                    risk_cfg=risk_cfg,
                    trade_start_date=None,
                )

                cell_seed = request.mc_seed + (strat_idx * 100) + mode_idx
                oos_r = [t.r_multiple for t in oos_res.trades if t.is_closed]
                full_r = [t.r_multiple for t in full_res.trades if t.is_closed]

                mc_oos = monte_carlo_r_bootstrap(
                    r_values=oos_r,
                    n_simulations=request.mc_simulations,
                    risk_per_trade=request.mc_risk_per_trade,
                    dd_threshold=request.mc_dd_threshold,
                    seed=cell_seed,
                )
                mc_full = monte_carlo_r_bootstrap(
                    r_values=full_r,
                    n_simulations=request.mc_simulations,
                    risk_per_trade=request.mc_risk_per_trade,
                    dd_threshold=request.mc_dd_threshold,
                    seed=cell_seed,
                )

                matrix_rows.append(
                    {
                        "strategy": strat_name,
                        "risk_mode": risk_mode.value,
                        "is": _extract_report_kpis(is_metrics),
                        "oos": _extract_report_kpis(oos_metrics),
                        "full": _extract_report_kpis(full_metrics),
                        "monte_carlo_oos": {
                            "mc_95_dd": mc_oos["mc_95_dd"],
                            "prob_dd_ge_15pct": mc_oos["prob_dd_ge_threshold"],
                            "mean_max_dd": mc_oos["mean_max_dd"],
                            "n_trades": mc_oos["n_trades"],
                            "seed": cell_seed,
                        },
                        "monte_carlo_full": {
                            "mc_95_dd": mc_full["mc_95_dd"],
                            "prob_dd_ge_15pct": mc_full["prob_dd_ge_threshold"],
                            "mean_max_dd": mc_full["mean_max_dd"],
                            "n_trades": mc_full["n_trades"],
                            "seed": cell_seed,
                        },
                    }
                )

                if is_res.equity_curve is not None:
                    equity_by_mode_split[risk_mode.value]["is"][strat_name] = is_res.equity_curve
                if oos_res.equity_curve is not None:
                    equity_by_mode_split[risk_mode.value]["oos"][strat_name] = oos_res.equity_curve
                if full_res.equity_curve is not None:
                    equity_by_mode_split[risk_mode.value]["full"][strat_name] = full_res.equity_curve

                trades_by_mode_split[risk_mode.value]["is"].extend(is_res.trades)
                trades_by_mode_split[risk_mode.value]["oos"].extend(oos_res.trades)
                trades_by_mode_split[risk_mode.value]["full"].extend(full_res.trades)

        # 2) Parameter Plateau Sensitivity for Strategy A
        parameter_plateau: Dict[str, Any] = {}
        if request.run_plateau:
            parameter_plateau = self._run_strategy_a_plateau(
                data=data,
                timeframe=timeframe,
                request=request,
            )

        # 3) Portfolio Daily Return Correlation & Combined Parallel Performance
        portfolio_summary: Dict[str, Any] = {}
        for risk_mode in request.risk_modes:
            mode_key = risk_mode.value
            corr_matrix = _daily_return_correlation(equity_by_mode_split[mode_key]["full"])
            portfolio_summary[mode_key] = {
                "daily_return_correlation": corr_matrix,
                "parallel_is": _combined_equal_weight_metrics(
                    curves=equity_by_mode_split[mode_key]["is"],
                    trades=trades_by_mode_split[mode_key]["is"],
                    initial_capital=request.initial_capital,
                    timeframe=timeframe.value,
                ),
                "parallel_oos": _combined_equal_weight_metrics(
                    curves=equity_by_mode_split[mode_key]["oos"],
                    trades=trades_by_mode_split[mode_key]["oos"],
                    initial_capital=request.initial_capital,
                    timeframe=timeframe.value,
                ),
                "parallel_full": _combined_equal_weight_metrics(
                    curves=equity_by_mode_split[mode_key]["full"],
                    trades=trades_by_mode_split[mode_key]["full"],
                    initial_capital=request.initial_capital,
                    timeframe=timeframe.value,
                ),
            }

        summary = {
            "symbol": request.symbol,
            "timeframe": timeframe.value,
            "start": data.index[0].isoformat(),
            "end": data.index[-1].isoformat(),
            "split_timestamp": split_ts.isoformat(),
            "total_bars": int(len(data)),
            "warmup_bars": int(request.warmup_bars),
            "is_bars": int(split_idx - request.warmup_bars),
            "oos_bars": int(len(data) - split_idx),
            "is_ratio": float(request.is_ratio),
            "initial_capital": float(request.initial_capital),
            "commission_rate": float(request.commission_rate),
            "slippage_rate": float(request.slippage_rate),
            "spread_rate": float(request.spread_rate),
            "max_leverage": float(request.max_leverage),
            "mc_simulations": int(request.mc_simulations),
            "mc_seed": int(request.mc_seed),
            "mc_dd_threshold": float(request.mc_dd_threshold),
        }

        return ValidationProtocolResponse(
            request=request,
            summary=summary,
            matrix=matrix_rows,
            parameter_plateau=parameter_plateau,
            portfolio=portfolio_summary,
        )

    def _run_single_slice(
        self,
        strategy_name: str,
        strategy_params: Dict[str, Any],
        data: pd.DataFrame,
        timeframe: Timeframe,
        request: ValidationProtocolRequest,
        risk_cfg: RiskEngineConfig,
        trade_start_date: Optional[datetime],
    ) -> Tuple[BacktestResult, Dict[str, Any]]:
        config = BacktestConfig(
            symbol=request.symbol,
            timeframe=timeframe,
            start_date=data.index[0].to_pydatetime(),
            end_date=data.index[-1].to_pydatetime(),
            initial_capital=request.initial_capital,
            risk_per_trade=risk_cfg.base_risk_pct,
            max_position_size=1.0,
            max_positions=1,
            max_leverage=request.max_leverage,
            commission_rate=request.commission_rate,
            min_commission=0.0,
            slippage_rate=request.slippage_rate,
            spread_rate=request.spread_rate,
            slippage_model="fixed",
            slippage_max_rate=max(0.01, request.slippage_rate),
            execution_mode="next_bar_open",
            enable_gap_protection=True,
            use_net_r_multiple=True,
            trade_start_date=trade_start_date,
            risk_engine_config=risk_cfg,
            warmup_bars=request.warmup_bars,
            strategy_params=strategy_params,
        )
        strategy = self._strategy_factory.create(strategy_name, strategy_params)
        engine = BacktestEngine(config)
        result = engine.run(strategy, data)
        metrics = compute_metrics(
            trades=result.trades,
            equity_curve=result.equity_curve,
            initial_capital=result.initial_capital,
            final_capital=result.final_capital,
            timeframe=timeframe.value,
        )
        return result, metrics

    def _run_strategy_a_plateau(
        self,
        data: pd.DataFrame,
        timeframe: Timeframe,
        request: ValidationProtocolRequest,
    ) -> Dict[str, Any]:
        base_params = dict(request.strategy_params.get("session_liquidity_sweep", {}))
        risk_cfg = RiskEngineConfig(mode=request.plateau_risk_mode)

        expectancy_grid: Dict[str, Dict[str, float]] = {}
        trades_grid: Dict[str, Dict[str, int]] = {}
        flat_rows: List[Dict[str, Any]] = []

        for sweep_buf in request.sweep_buf_grid:
            sweep_key = f"{float(sweep_buf):.2f}"
            expectancy_grid[sweep_key] = {}
            trades_grid[sweep_key] = {}
            for sl_buf in request.sl_buf_grid:
                sl_key = f"{float(sl_buf):.2f}"
                params = {**base_params, "sweep_buf": float(sweep_buf), "sl_buf": float(sl_buf)}
                _, metrics = self._run_single_slice(
                    strategy_name="session_liquidity_sweep",
                    strategy_params=params,
                    data=data,
                    timeframe=timeframe,
                    request=request,
                    risk_cfg=risk_cfg,
                    trade_start_date=None,
                )
                exp_r = float(metrics.get("expectancy_r", 0.0))
                n_trades = int(metrics.get("total_trades", 0))
                expectancy_grid[sweep_key][sl_key] = exp_r
                trades_grid[sweep_key][sl_key] = n_trades
                flat_rows.append(
                    {
                        "sweep_buf": float(sweep_buf),
                        "sl_buf": float(sl_buf),
                        "trades": n_trades,
                        "win_rate": float(metrics.get("win_rate", 0.0)),
                        "expectancy_r": exp_r,
                        "profit_factor": float(metrics.get("profit_factor", 0.0)),
                        "max_drawdown": float(metrics.get("max_drawdown", 0.0)),
                    }
                )

        return {
            "strategy": "session_liquidity_sweep",
            "risk_mode": request.plateau_risk_mode.value,
            "sweep_buf_values": [float(v) for v in request.sweep_buf_grid],
            "sl_buf_values": [float(v) for v in request.sl_buf_grid],
            "expectancy_r_grid": expectancy_grid,
            "trades_grid": trades_grid,
            "rows": flat_rows,
        }


def _extract_report_kpis(metrics: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "trades": int(metrics.get("total_trades", 0)),
        "win_rate": float(metrics.get("win_rate", 0.0)),
        "expectancy_r": float(metrics.get("expectancy_r", metrics.get("avg_r_multiple", 0.0))),
        "profit_factor": float(metrics.get("profit_factor", 0.0)),
        "cagr": float(metrics.get("cagr", 0.0)),
        "sharpe": float(metrics.get("sharpe_ratio", 0.0)),
        "max_drawdown": float(metrics.get("max_drawdown", 0.0)),
        "total_return": float(metrics.get("total_return", 0.0)),
        "final_capital": float(metrics.get("final_capital", 0.0)),
    }


def _daily_return_correlation(curves: Dict[str, pd.Series]) -> Dict[str, Dict[str, Optional[float]]]:
    daily_returns: Dict[str, pd.Series] = {}
    for name, curve in curves.items():
        if curve is None or len(curve) < 2:
            continue
        series = curve.sort_index()
        if not isinstance(series.index, pd.DatetimeIndex):
            series.index = pd.to_datetime(series.index)
        if series.index.tz is None:
            series.index = series.index.tz_localize("UTC")
        daily = series.resample("1D").last().dropna().pct_change().dropna()
        if not daily.empty:
            daily_returns[name] = daily

    if len(daily_returns) < 2:
        return {}

    aligned = build_aligned_returns(daily_returns)
    if aligned.empty:
        return {}

    corr = compute_correlation_matrix(aligned, method="pearson")
    out: Dict[str, Dict[str, Optional[float]]] = {}
    for row_name in corr.index:
        out[str(row_name)] = {}
        for col_name in corr.columns:
            val = corr.loc[row_name, col_name]
            out[str(row_name)][str(col_name)] = None if pd.isna(val) else float(val)
    return out


def _combined_equal_weight_metrics(
    curves: Dict[str, pd.Series],
    trades: List[TradeRecord],
    initial_capital: float,
    timeframe: str,
) -> Dict[str, Any]:
    valid_curves = [c.sort_index() for c in curves.values() if c is not None and len(c) > 0]
    if not valid_curves:
        return _extract_report_kpis(
            compute_metrics(trades=[], equity_curve=None, initial_capital=initial_capital, timeframe=timeframe)
        )

    combined_index = valid_curves[0].index
    for curve in valid_curves[1:]:
        combined_index = combined_index.union(curve.index)
    combined_index = combined_index.sort_values()

    returns_df = pd.DataFrame(index=combined_index)
    for idx, curve in enumerate(valid_curves):
        aligned = curve.reindex(combined_index).ffill().fillna(initial_capital)
        ret = aligned.pct_change().replace([float("inf"), float("-inf")], 0.0).fillna(0.0)
        returns_df[f"s_{idx}"] = ret

    port_ret = returns_df.mean(axis=1)
    port_equity = initial_capital * (1.0 + port_ret).cumprod()
    final_capital = float(port_equity.iloc[-1]) if len(port_equity) > 0 else initial_capital

    metrics = compute_metrics(
        trades=trades,
        equity_curve=port_equity,
        initial_capital=initial_capital,
        final_capital=final_capital,
        timeframe=timeframe,
    )
    return _extract_report_kpis(metrics)


def _normalize_utc_frame(data: pd.DataFrame, symbol: str) -> pd.DataFrame:
    df = data.copy()
    if not isinstance(df.index, pd.DatetimeIndex):
        df.index = pd.to_datetime(df.index)
    if df.index.tz is None:
        df.index = df.index.tz_localize("UTC")
    else:
        df.index = df.index.tz_convert("UTC")
    df = df[~df.index.duplicated(keep="last")].sort_index()
    df.attrs["symbol"] = symbol
    return df


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)
