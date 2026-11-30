"""Acceptance and integration tests for periodic (monthly/quarterly) backtest reporting."""

from __future__ import annotations

import argparse
import json
import math
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional
from unittest import mock

import numpy as np
import pandas as pd

from quantsystem.application.use_cases.run_backtest import BacktestRunRequest, BacktestRunResponse
from quantsystem.application.use_cases.run_portfolio_backtest import (
    PortfolioLegRequest,
    PortfolioLegResult,
    _combine_equity_curves_with_attribution,
    _drawdown_curve,
    _merge_trades,
)
from quantsystem.config import BacktestConfig, OutputSettings, ReportConfig, RuntimeConfig, load_runtime_config
from quantsystem.domain.entities import Signal, Timeframe, TradeRecord
from quantsystem.domain.services import (
    BacktestEngine,
    BacktestResult,
    build_periodic_breakdown,
    build_periodic_summary,
    build_portfolio_leg_periodic_breakdown,
    compute_metrics,
    normalize_period_mode,
)
from quantsystem.interfaces.cli.backtest_cli import (
    _build_backtest_readme,
    _resolve_report_display_style,
    _resolve_report_period_mode,
    apply_overrides,
    build_reports,
    persist_outputs,
)
from quantsystem.interfaces.cli.report_formatter import (
    LEG_PERIOD_COLUMNS,
    build_periodic_readme,
    format_periodic_console_report,
    leg_periodic_rows_to_dataframe,
    normalize_period_display_style,
    periodic_rows_to_dataframe,
)
from quantsystem.reporting import ReportContext, run_report
from quantsystem.reporting.visualization import _periodic_returns, save_backtest_visualizations


def _make_trade(
    trade_id: int,
    symbol: str,
    entry_time: datetime,
    exit_time: Optional[datetime],
    pnl: float,
    commission: float = 10.0,
    r_multiple: float = 1.0,
    direction: str = "long",
) -> TradeRecord:
    return TradeRecord(
        trade_id=trade_id,
        symbol=symbol,
        direction=direction,
        entry_time=entry_time,
        entry_price=100.0,
        entry_size=1.0,
        exit_time=exit_time,
        exit_price=100.0 + pnl if exit_time is not None else None,
        pnl=pnl if exit_time is not None else 0.0,
        pnl_percent=(pnl / 100.0) if exit_time is not None else 0.0,
        r_multiple=r_multiple if exit_time is not None else 0.0,
        commission=commission if exit_time is not None else 0.0,
        bars_held=5 if exit_time is not None else 0,
        exit_reason="signal" if exit_time is not None else "",
    )


def _make_cli_args(**overrides: Any) -> argparse.Namespace:
    defaults: Dict[str, Any] = {
        "mode": None,
        "strategy": None,
        "symbol": None,
        "timeframe": None,
        "start": None,
        "end": None,
        "capital": None,
        "commission": None,
        "min_commission": None,
        "slippage": None,
        "spread": None,
        "execution_mode": None,
        "slippage_model": None,
        "slippage_vol_mult": None,
        "slippage_max_rate": None,
        "risk": None,
        "max_position": None,
        "rebalance_frequency": None,
        "rebalance_cost_bps": None,
        "warmup": None,
        "live_lookback": None,
        "live_order_log": None,
        "yf_auto_adjust": False,
        "yf_raw": False,
        "report_plugin_dir": [],
        "report": None,
        "report_period": None,
        "report_style": None,
        "set_report_param": [],
        "set_param": [],
    }
    defaults.update(overrides)
    return argparse.Namespace(**defaults)


def _build_15_month_fixture() -> tuple[BacktestResult, Dict[str, Any]]:
    """Build a volatile 15-month equity series (2023-01-01 to 2024-03-31) with closed trades."""
    index = pd.date_range("2023-01-01", "2024-03-31", freq="D", tz="UTC")
    rng = np.random.default_rng(20261130)
    daily_rets = rng.normal(loc=0.0007, scale=0.014, size=len(index))
    # Force an initial bar move away from initial_capital and sharp drawdowns at period boundaries
    daily_rets[0] = -0.025
    daily_rets[31] = -0.06  # First day of 2023-02 drops sharply from 2023-01 end equity
    daily_rets[120:135] = -0.015  # Deep global drawdown window in Q2 2023

    initial_capital = 100_000.0
    equity_vals = initial_capital * np.cumprod(1.0 + daily_rets)
    equity_curve = pd.Series(equity_vals, index=index, dtype=float)
    drawdown_curve = _drawdown_curve(equity_curve)

    trades: List[TradeRecord] = []
    # Two closed trades per month across all 15 months
    for m_idx in range(15):
        year = 2023 + (m_idx // 12)
        month = (m_idx % 12) + 1
        entry_win = datetime(year, month, 3, tzinfo=timezone.utc)
        exit_win = datetime(year, month, 12, tzinfo=timezone.utc)
        entry_loss = datetime(year, month, 15, tzinfo=timezone.utc)
        exit_loss = datetime(year, month, 24, tzinfo=timezone.utc)
        trades.append(
            _make_trade(
                trade_id=m_idx * 2 + 1,
                symbol="BTCUSD",
                entry_time=entry_win,
                exit_time=exit_win,
                pnl=1800.0 + m_idx * 75.0,
                commission=18.5,
                r_multiple=1.4,
            )
        )
        trades.append(
            _make_trade(
                trade_id=m_idx * 2 + 2,
                symbol="BTCUSD",
                entry_time=entry_loss,
                exit_time=exit_loss,
                pnl=-(900.0 + m_idx * 35.0),
                commission=15.0,
                r_multiple=-0.8,
            )
        )

    final_capital = float(equity_curve.iloc[-1])
    result = BacktestResult(
        strategy_name="TrendTest",
        symbol="BTCUSD",
        timeframe="1d",
        start_date=index[0].to_pydatetime(),
        end_date=index[-1].to_pydatetime(),
        initial_capital=initial_capital,
        final_capital=final_capital,
        trades=trades,
        equity_curve=equity_curve,
        drawdown_curve=drawdown_curve,
    )
    metrics = compute_metrics(
        trades=trades,
        equity_curve=equity_curve,
        initial_capital=initial_capital,
        final_capital=final_capital,
        timeframe="1d",
    )
    return result, metrics


def _build_three_leg_portfolio_fixture(
    rebalance_cost_bps: float = 15.0,
    rebalance_frequency: str = "M",
) -> tuple[BacktestResult, Dict[str, Any], List[PortfolioLegResult], Dict[str, Any], List[Dict[str, Any]]]:
    """Create a 3-leg portfolio across mixed trading calendars (24/7 crypto + business-day ETFs)."""
    start_dt = datetime(2024, 1, 1, tzinfo=timezone.utc)
    end_dt = datetime(2024, 9, 30, tzinfo=timezone.utc)

    idx_btc = pd.date_range("2024-01-01", "2024-09-30", freq="D", tz="UTC")
    idx_etf = pd.date_range("2024-01-02", "2024-09-30", freq="B", tz="UTC")

    rng = np.random.default_rng(777)
    leg_specs = [
        ("leg_btc", "BTCUSD", "trend_rider", 0.50, idx_btc, 0.0012, 0.022),
        ("leg_gld", "GLD", "trend_following", 0.30, idx_etf, 0.0005, 0.009),
        ("leg_spy", "SPY", "trend_following", 0.20, idx_etf, 0.0004, 0.011),
    ]

    initial_capital = 100_000.0
    leg_results: List[PortfolioLegResult] = []
    leg_summary_dicts: List[Dict[str, Any]] = []
    trade_counter = 1

    for leg_id, symbol, strategy_name, weight, idx, drift, vol in leg_specs:
        leg_init = initial_capital * weight
        rets = rng.normal(loc=drift, scale=vol, size=len(idx))
        eq_vals = leg_init * np.cumprod(1.0 + rets)
        leg_eq = pd.Series(eq_vals, index=idx, dtype=float)
        leg_dd = _drawdown_curve(leg_eq)

        leg_trades: List[TradeRecord] = []
        for month in range(1, 10):
            t_entry = datetime(2024, month, 4, tzinfo=timezone.utc)
            t_exit = datetime(2024, month, 20, tzinfo=timezone.utc)
            pnl_val = (650.0 if (month + trade_counter) % 2 == 0 else -310.0) * weight * 2.0
            leg_trades.append(
                _make_trade(
                    trade_id=trade_counter,
                    symbol=symbol,
                    entry_time=t_entry,
                    exit_time=t_exit,
                    pnl=pnl_val,
                    commission=5.0,
                    r_multiple=1.1 if pnl_val > 0 else -0.7,
                )
            )
            trade_counter += 1

        leg_result = BacktestResult(
            strategy_name=strategy_name,
            symbol=symbol,
            timeframe="1d",
            start_date=start_dt,
            end_date=end_dt,
            initial_capital=leg_init,
            final_capital=float(leg_eq.iloc[-1]),
            trades=leg_trades,
            equity_curve=leg_eq,
            drawdown_curve=leg_dd,
        )
        leg_metrics = compute_metrics(
            trades=leg_trades,
            equity_curve=leg_eq,
            initial_capital=leg_init,
            final_capital=float(leg_eq.iloc[-1]),
            timeframe="1d",
        )
        leg_req = PortfolioLegRequest(
            leg_id=leg_id,
            strategy_name=strategy_name,
            symbol=symbol,
            timeframe="1d",
            weight=weight,
        )
        backtest_req = BacktestRunRequest(
            strategy_name=strategy_name,
            symbol=symbol,
            timeframe="1d",
            start_date=start_dt,
            end_date=end_dt,
            initial_capital=leg_init,
        )
        leg_cfg = BacktestConfig(
            symbol=symbol,
            timeframe=Timeframe.from_string("1d"),
            start_date=start_dt,
            end_date=end_dt,
            initial_capital=leg_init,
        )
        leg_resp = BacktestRunResponse(
            request=backtest_req,
            config=leg_cfg,
            result=leg_result,
            metrics=leg_metrics,
        )
        leg_results.append(
            PortfolioLegResult(
                leg_id=leg_id,
                weight=weight,
                request=leg_req,
                response=leg_resp,
            )
        )
        leg_summary_dicts.append(
            {
                "leg_id": leg_id,
                "weight": weight,
                "strategy": strategy_name,
                "symbol": symbol,
                "timeframe": "1d",
                "summary": leg_result.summary(),
                "metrics": leg_metrics,
            }
        )

    portfolio_eq, attribution_data = _combine_equity_curves_with_attribution(
        legs=leg_results,
        initial_capital=initial_capital,
        rebalance_frequency=rebalance_frequency,
        rebalance_cost_bps=rebalance_cost_bps,
    )
    portfolio_dd = _drawdown_curve(portfolio_eq)
    merged_trades = _merge_trades(leg_results)
    final_capital = float(portfolio_eq.iloc[-1])

    portfolio_result = BacktestResult(
        strategy_name="PortfolioBacktest",
        symbol="MULTI_ASSET",
        timeframe="mixed",
        start_date=start_dt,
        end_date=end_dt,
        initial_capital=initial_capital,
        final_capital=final_capital,
        trades=merged_trades,
        equity_curve=portfolio_eq,
        drawdown_curve=portfolio_dd,
    )
    portfolio_metrics = compute_metrics(
        trades=merged_trades,
        equity_curve=portfolio_eq,
        initial_capital=initial_capital,
        final_capital=final_capital,
        timeframe=None,
    )
    return portfolio_result, portfolio_metrics, leg_results, attribution_data, leg_summary_dicts


class CompoundingAndAccountingConservationTests(unittest.TestCase):
    """Group 1: Compounding return, equity delta, trade count, realized PnL, global DD conservation."""

    def test_monthly_and_quarterly_conservation_15_months(self) -> None:
        result, metrics = _build_15_month_fixture()

        for freq, expected_mode, expected_count in (
            ("M", "monthly", 15),
            ("Q", "quarterly", 5),
        ):
            with self.subTest(frequency=freq):
                report = build_periodic_breakdown(
                    trades=result.trades,
                    equity_curve=result.equity_curve,
                    drawdown_curve=result.drawdown_curve,
                    initial_capital=result.initial_capital,
                    final_capital=result.final_capital,
                    frequency=freq,
                    timeframe="1d",
                    full_metrics=metrics,
                )

                self.assertEqual(report["mode"], expected_mode)
                self.assertEqual(report["frequency"], freq)
                self.assertEqual(report["period_count"], expected_count)

                periods = report["periods"]
                full_summary = report["full_summary"]
                recon = report["reconciliation"]

                # Carry-over invariant: start_equity[0] == initial_capital and start[k] == end[k-1]
                self.assertAlmostEqual(periods[0]["start_equity"], result.initial_capital, places=6)
                for idx in range(1, len(periods)):
                    self.assertAlmostEqual(
                        periods[idx]["start_equity"],
                        periods[idx - 1]["end_equity"],
                        places=9,
                    )

                # 1. Compounding return conservation
                compounded_return = math.prod(1.0 + row["period_return"] for row in periods) - 1.0
                self.assertLess(abs(compounded_return - full_summary["total_return"]), 1e-6)

                # 2. Equity conservation
                sum_delta = sum(row["equity_change"] for row in periods)
                self.assertLess(
                    abs((result.initial_capital + sum_delta) - result.final_capital),
                    1e-6,
                )

                # 3. Closed trades & realized PnL conservation
                sum_closed = sum(row["total_trades"] for row in periods)
                sum_realized = sum(row["realized_pnl"] for row in periods)
                expected_realized = sum(t.pnl for t in result.trades if t.is_closed)
                self.assertEqual(sum_closed, len(result.trades))
                self.assertEqual(sum_closed, full_summary["total_trades"])
                self.assertLess(abs(sum_realized - expected_realized), 1e-6)

                # 4. Global drawdown identity
                min_global_dd = min(row["global_max_drawdown"] for row in periods)
                self.assertLess(abs(min_global_dd - full_summary["max_drawdown"]), 1e-6)

                # Reconciliation block must pass cleanly
                self.assertTrue(recon["passed"])
                self.assertLess(recon["return_diff"], 1e-6)
                self.assertLess(recon["equity_diff"], 1e-6)
                self.assertLess(recon["realized_pnl_diff"], 1e-6)
                self.assertLess(recon["drawdown_diff"], 1e-6)
                self.assertEqual(recon["unattributed_trades"], 0)

    def test_anchored_intra_period_drawdown_captures_first_bar_gap(self) -> None:
        # Month 1 ends at 110,000; Month 2 first bar gaps down to 99,000 (-10%) and stays flat
        idx = pd.DatetimeIndex(
            [
                pd.Timestamp("2024-01-15", tz="UTC"),
                pd.Timestamp("2024-01-31", tz="UTC"),
                pd.Timestamp("2024-02-01", tz="UTC"),
                pd.Timestamp("2024-02-15", tz="UTC"),
                pd.Timestamp("2024-02-28", tz="UTC"),
            ]
        )
        eq = pd.Series([105_000.0, 110_000.0, 99_000.0, 99_000.0, 99_000.0], index=idx, dtype=float)
        report = build_periodic_breakdown(
            trades=[],
            equity_curve=eq,
            drawdown_curve=_drawdown_curve(eq),
            initial_capital=100_000.0,
            final_capital=99_000.0,
            frequency="M",
            timeframe="1d",
        )
        feb = report["periods"][1]
        self.assertEqual(feb["period"], "2024-02")
        self.assertAlmostEqual(feb["start_equity"], 110_000.0, places=6)
        self.assertAlmostEqual(feb["period_max_drawdown"], -0.10, places=6)
        self.assertAlmostEqual(feb["period_return"], -0.10, places=6)

        # Legacy build_periodic_summary also supports Q and carry-over start_equity
        q_legacy = build_periodic_summary(trades=[], equity_curve=eq, initial_capital=100_000.0, frequency="Q")
        self.assertEqual(len(q_legacy), 1)
        self.assertEqual(q_legacy[0]["quarter"], "2024-Q1")
        self.assertAlmostEqual(q_legacy[0]["start_equity"], 100_000.0, places=6)
        self.assertAlmostEqual(q_legacy[0]["period_return"], -0.01, places=6)

    def test_end_of_backtest_forced_close_reconciliation_conservation(self) -> None:
        """Repro real-data bug: open position closed at end_of_backtest with exit commission/slippage."""

        class _BuyAndHoldStrategy:
            def generate_signals(self, data: pd.DataFrame, idx: int):
                if idx == 5:
                    return Signal(
                        symbol="BTCUSD",
                        signal_type="LONG",
                        timestamp=data.index[idx].to_pydatetime(),
                        price=float(data["close"].iloc[idx]),
                        stop_loss=float(data["close"].iloc[idx]) * 0.5,
                    )
                return None

        idx = pd.date_range("2024-01-01", "2024-03-31", freq="D", tz="UTC")
        closes = np.linspace(100.0, 120.0, len(idx))
        df = pd.DataFrame(
            {
                "open": closes,
                "high": closes * 1.01,
                "low": closes * 0.99,
                "close": closes,
                "volume": np.full(len(idx), 1000.0),
            },
            index=idx,
        )
        cfg = BacktestConfig(
            symbol="BTCUSD",
            timeframe=Timeframe.from_string("1d"),
            start_date=idx[0].to_pydatetime(),
            end_date=idx[-1].to_pydatetime(),
            initial_capital=100_000.0,
            commission_rate=0.001,
            slippage_rate=0.0005,
            warmup_bars=0,
        )
        engine = BacktestEngine(cfg)
        result = engine.run(_BuyAndHoldStrategy(), df)
        metrics = compute_metrics(
            trades=result.trades,
            equity_curve=result.equity_curve,
            initial_capital=result.initial_capital,
            final_capital=result.final_capital,
            timeframe="1d",
        )
        self.assertEqual(len(result.trades), 1)
        self.assertEqual(result.trades[0].exit_reason, "end_of_backtest")

        for freq in ("M", "Q"):
            with self.subTest(frequency=freq):
                report = build_periodic_breakdown(
                    trades=result.trades,
                    equity_curve=result.equity_curve,
                    drawdown_curve=result.drawdown_curve,
                    initial_capital=result.initial_capital,
                    final_capital=result.final_capital,
                    frequency=freq,
                    timeframe="1d",
                    full_metrics=metrics,
                )
                recon = report["reconciliation"]
                self.assertTrue(recon["passed"], msg=f"Reconciliation failed: {recon}")
                self.assertLess(recon["equity_diff"], 1e-6)
                self.assertLess(recon["return_diff"], 1e-6)


class CrossBoundaryTradeAttributionTests(unittest.TestCase):
    """Group 2: Trade opened in period A, held across period B (MTM), closed in period C."""

    def test_cross_boundary_trade_counts_and_unrealized_delta(self) -> None:
        idx = pd.date_range("2024-01-01", "2024-03-31", freq="D", tz="UTC")
        vals = np.full(len(idx), 100_000.0, dtype=float)
        # Jan 10 -> Jan 31: MTM rises to 101,000 (+1,000 unrealized)
        vals[(idx >= "2024-01-10") & (idx <= "2024-01-31")] = 101_000.0
        # Feb 1 -> Feb 29: MTM dips to 99,500 (-1,500 delta in Feb)
        vals[(idx >= "2024-02-01") & (idx <= "2024-02-29")] = 99_500.0
        # Mar 1 -> Mar 19: MTM rebounds to 101,200; Mar 20 trade 1 closes (+1,500 realized) + open trade 2 MTM (+200) -> 101,700
        vals[(idx >= "2024-03-01") & (idx <= "2024-03-19")] = 101_200.0
        vals[idx >= "2024-03-20"] = 101_700.0

        eq = pd.Series(vals, index=idx, dtype=float)
        trades = [
            # Opened Jan 10, closed Mar 20 with +1,500 realized PnL
            _make_trade(
                trade_id=1,
                symbol="BTCUSD",
                entry_time=datetime(2024, 1, 10, tzinfo=timezone.utc),
                exit_time=datetime(2024, 3, 20, tzinfo=timezone.utc),
                pnl=1500.0,
                commission=12.0,
                r_multiple=2.0,
            ),
            # Opened Feb 20, still open at Mar 31 (exit_time=None)
            _make_trade(
                trade_id=2,
                symbol="BTCUSD",
                entry_time=datetime(2024, 2, 20, tzinfo=timezone.utc),
                exit_time=None,
                pnl=0.0,
            ),
        ]

        report = build_periodic_breakdown(
            trades=trades,
            equity_curve=eq,
            drawdown_curve=_drawdown_curve(eq),
            initial_capital=100_000.0,
            final_capital=101_700.0,
            frequency="M",
            timeframe="1d",
        )
        by_period = {row["period"]: row for row in report["periods"]}

        jan = by_period["2024-01"]
        self.assertEqual(jan["opened_trades"], 1)
        self.assertEqual(jan["carried_open_trades"], 1)
        self.assertEqual(jan["total_trades"], 0)
        self.assertAlmostEqual(jan["realized_pnl"], 0.0, places=6)
        self.assertAlmostEqual(jan["equity_change"], 1000.0, places=6)
        self.assertAlmostEqual(jan["unrealized_pnl_delta"], 1000.0, places=6)
        self.assertAlmostEqual(jan["period_return"], 0.01, places=6)

        feb = by_period["2024-02"]
        self.assertEqual(feb["opened_trades"], 1)
        self.assertEqual(feb["carried_open_trades"], 2)
        self.assertEqual(feb["total_trades"], 0)
        self.assertAlmostEqual(feb["realized_pnl"], 0.0, places=6)
        self.assertAlmostEqual(feb["equity_change"], -1500.0, places=6)
        self.assertAlmostEqual(feb["unrealized_pnl_delta"], -1500.0, places=6)

        mar = by_period["2024-03"]
        self.assertEqual(mar["opened_trades"], 0)
        self.assertEqual(mar["carried_open_trades"], 1)
        self.assertEqual(mar["total_trades"], 1)
        self.assertAlmostEqual(mar["realized_pnl"], 1500.0, places=6)
        self.assertAlmostEqual(mar["equity_change"], 2200.0, places=6)
        self.assertAlmostEqual(mar["unrealized_pnl_delta"], 700.0, places=6)

        self.assertTrue(report["reconciliation"]["passed"])
        self.assertAlmostEqual(
            jan["equity_change"] + feb["equity_change"] + mar["equity_change"],
            1700.0,
            places=6,
        )


class PortfolioLevel2AttributionTests(unittest.TestCase):
    """Group 3: Portfolio Level-2 conservation, fallbacks, legs CSV, and compact Level-1 display."""

    def test_exact_drifted_weight_conservation_monthly_and_quarterly(self) -> None:
        p_result, p_metrics, leg_results, attribution_data, leg_dicts = _build_three_leg_portfolio_fixture(
            rebalance_cost_bps=20.0,
            rebalance_frequency="M",
        )

        for mode in ("monthly", "quarterly"):
            with self.subTest(period_mode=mode):
                context = ReportContext(
                    mode="portfolio",
                    result=p_result,
                    metrics=p_metrics,
                    run_metadata={
                        "strategy": "multi_strategy",
                        "symbol": "MULTI_ASSET",
                        "timeframe": "mixed",
                        "start": p_result.start_date.isoformat(),
                        "end": p_result.end_date.isoformat(),
                    },
                    extras={
                        "portfolio_legs": leg_dicts,
                        "portfolio_leg_results": leg_results,
                        "portfolio_attribution_data": attribution_data,
                        "rebalance_frequency": "M",
                        "rebalance_cost_bps": 20.0,
                    },
                )
                reports = run_report(
                    name="portfolio_institutional_standard",
                    params={"period_mode": mode},
                    context=context,
                )

                periodic = reports["periodic_report"]
                self.assertEqual(periodic["leg_attribution_method"], "exact_drifted_weight")
                self.assertTrue(periodic["reconciliation"]["passed"])
                self.assertTrue(periodic["reconciliation"]["leg_attribution_reconciled"])
                self.assertLess(periodic["reconciliation"]["max_leg_attribution_pnl_diff"], 1e-6)

                # Verify per-period exact PnL & return conservation across all periods
                leg_by_period: Dict[str, List[Dict[str, Any]]] = {}
                for row in periodic["leg_periods"]:
                    leg_by_period.setdefault(row["period"], []).append(row)

                total_rebal_cost = 0.0
                for p_row in periodic["periods"]:
                    p_key = p_row["period"]
                    rows_k = leg_by_period[p_key]
                    self.assertEqual(len(rows_k), 3)

                    sum_pnl_contrib = sum(r["portfolio_pnl_contribution"] for r in rows_k)
                    rebal_cost = p_row.get("rebalance_cost", 0.0)
                    total_rebal_cost += rebal_cost
                    self.assertLess(
                        abs((sum_pnl_contrib - rebal_cost) - p_row["equity_change"]),
                        1e-6,
                    )

                    sum_ret_contrib = sum(r["portfolio_return_contribution"] for r in rows_k)
                    expected_ret = p_row["period_return"]
                    self.assertLess(
                        abs((sum_ret_contrib - rebal_cost / p_row["start_equity"]) - expected_ret),
                        1e-6,
                    )

                self.assertGreater(total_rebal_cost, 0.0)

    def test_portfolio_fallback_modes_target_weight_and_unavailable(self) -> None:
        p_result, p_metrics, leg_results, _, leg_dicts = _build_three_leg_portfolio_fixture()

        # Fallback 1: target_weight_estimate (has leg_results, no bar-level attribution_data)
        ctx_est = ReportContext(
            mode="portfolio",
            result=p_result,
            metrics=p_metrics,
            extras={
                "portfolio_legs": leg_dicts,
                "portfolio_leg_results": leg_results,
            },
        )
        rep_est = run_report(
            name="portfolio_institutional_standard",
            params={"period_mode": "quarterly"},
            context=ctx_est,
        )["periodic_report"]
        self.assertEqual(rep_est["leg_attribution_method"], "target_weight_estimate")
        self.assertGreater(len(rep_est["leg_periods"]), 0)
        self.assertTrue(rep_est["reconciliation"]["passed"])
        self.assertNotIn("leg_attribution_reconciled", rep_est["reconciliation"])
        for leg_row in rep_est["leg_periods"]:
            expected_ret_contrib = leg_row["target_weight"] * leg_row["leg_period_return"]
            self.assertAlmostEqual(leg_row["portfolio_return_contribution"], expected_ret_contrib, places=9)

        # Fallback 2: unavailable (only legacy summary dict list in portfolio_legs)
        ctx_unavail = ReportContext(
            mode="portfolio",
            result=p_result,
            metrics=p_metrics,
            extras={"portfolio_legs": leg_dicts},
        )
        rep_unavail = run_report(
            name="portfolio_institutional_standard",
            params={"period_mode": "quarterly"},
            context=ctx_unavail,
        )["periodic_report"]
        self.assertEqual(rep_unavail["leg_attribution_method"], "unavailable")
        self.assertEqual(rep_unavail["leg_periods"], [])
        self.assertTrue(rep_unavail["reconciliation"]["passed"])

        # Direct domain function check with empty leg_results
        direct_unavail = build_portfolio_leg_periodic_breakdown(
            period_rows=rep_unavail["periods"],
            frequency="Q",
            leg_results=None,
            attribution_data=None,
        )
        self.assertEqual(direct_unavail["leg_attribution_method"], "unavailable")
        self.assertEqual(direct_unavail["leg_periods"], [])

    def test_portfolio_csv_export_and_compact_level1_terminal_and_readme(self) -> None:
        p_result, p_metrics, leg_results, attribution_data, leg_dicts = _build_three_leg_portfolio_fixture()

        with tempfile.TemporaryDirectory() as tmp_dir:
            config = RuntimeConfig(
                mode="portfolio",
                start_date=p_result.start_date,
                end_date=p_result.end_date,
                initial_capital=p_result.initial_capital,
                report=ReportConfig(
                    name="portfolio_institutional_standard",
                    period_mode="quarterly",
                    period_display_style="table",
                ),
                output=OutputSettings(
                    results_dir=tmp_dir,
                    save_summary_json=True,
                    save_trades_csv=True,
                    save_charts=False,
                    organize_by_run=True,
                    write_run_readme=True,
                ),
            )
            reports = build_reports(
                config=config,
                mode="portfolio",
                result=p_result,
                metrics=p_metrics,
                extras={
                    "portfolio_legs": leg_dicts,
                    "portfolio_leg_results": leg_results,
                    "portfolio_attribution_data": attribution_data,
                    "rebalance_frequency": "M",
                    "rebalance_cost_bps": 15.0,
                },
            )
            payload: Dict[str, Any] = {
                "report_schema_version": "1.0.0",
                "run": {
                    "mode": "portfolio",
                    "strategy": "multi_strategy",
                    "symbol": "MULTI_ASSET",
                    "timeframe": "mixed",
                    "start": p_result.start_date.isoformat(),
                    "end": p_result.end_date.isoformat(),
                    "execution_mode": "next_bar_open",
                    "report": {
                        "name": "portfolio_institutional_standard",
                        "period_mode": "quarterly",
                        "period_display_style": "table",
                        "params": {},
                    },
                },
                "summary": p_result.summary(),
                "metrics": p_metrics,
                "reports": reports,
                "legs": leg_dicts,
            }

            persist_outputs(config, payload, p_result)

            periodic_csv = Path(payload["artifacts"]["periodic_csv"])
            legs_csv = Path(payload["artifacts"]["periodic_legs_csv"])
            self.assertTrue(periodic_csv.exists())
            self.assertTrue(legs_csv.exists())
            self.assertTrue(periodic_csv.name.endswith("_periods_quarterly.csv"))
            self.assertTrue(legs_csv.name.endswith("_periods_quarterly_legs.csv"))

            # Verify Level-1 CSV ends with TOTAL
            df_l1 = pd.read_csv(periodic_csv)
            self.assertEqual(df_l1.iloc[-1]["period"], "TOTAL")
            self.assertEqual(len(df_l1), len(reports["periodic_report"]["periods"]) + 1)

            # Verify Level-2 legs CSV columns and sorting (period ASC, portfolio_pnl_contribution DESC)
            df_l2 = pd.read_csv(legs_csv)
            for col in LEG_PERIOD_COLUMNS:
                self.assertIn(col, df_l2.columns)
            self.assertEqual(len(df_l2), len(reports["periodic_report"]["periods"]) * 3)
            for _, group in df_l2.groupby("period", sort=False):
                contribs = list(group["portfolio_pnl_contribution"])
                self.assertEqual(contribs, sorted(contribs, reverse=True))

            # Verify Terminal output and README stay strictly Level-1 (no per-leg table sprawl)
            console_out = format_periodic_console_report(payload, style="table")
            readme_path = periodic_csv.parent / "README.md"
            self.assertTrue(readme_path.exists())
            readme_text = readme_path.read_text(encoding="utf-8")

            for text in (console_out, readme_text):
                self.assertIn(legs_csv.name, text)
                self.assertNotIn("leg_btc", text)
                self.assertNotIn("leg_gld", text)
                self.assertNotIn("leg_spy", text)
                self.assertNotIn("portfolio_pnl_contribution", text)


class PeriodicEdgeCasesTests(unittest.TestCase):
    """Group 4: 0 trades, 100% win INF, flat equity, short partial, bankruptcy, mixed tz, strict JSON."""

    def test_zero_trades_reflects_mtm_equity_and_drawdown(self) -> None:
        idx = pd.date_range("2024-01-01", "2024-02-29", freq="D", tz="UTC")
        vals = np.linspace(100_000.0, 108_000.0, len(idx))
        vals[10:20] = 95_000.0  # Intra-period MTM drawdown in Jan
        eq = pd.Series(vals, index=idx, dtype=float)

        report = build_periodic_breakdown(
            trades=[],
            equity_curve=eq,
            drawdown_curve=_drawdown_curve(eq),
            initial_capital=100_000.0,
            final_capital=float(eq.iloc[-1]),
            frequency="M",
            timeframe="1d",
        )
        self.assertTrue(report["reconciliation"]["passed"])
        jan = report["periods"][0]
        self.assertEqual(jan["total_trades"], 0)
        self.assertEqual(jan["win_rate"], 0.0)
        self.assertEqual(jan["profit_factor"], 0.0)
        self.assertFalse(jan["profit_factor_infinite"])
        self.assertNotEqual(jan["period_return"], 0.0)
        self.assertLess(jan["period_max_drawdown"], 0.0)
        json.dumps(report, allow_nan=False)

    def test_all_winning_trades_profit_factor_infinite_json_safe(self) -> None:
        idx = pd.date_range("2024-01-01", "2024-01-31", freq="D", tz="UTC")
        eq = pd.Series(np.linspace(100_000.0, 105_000.0, len(idx)), index=idx, dtype=float)
        trades = [
            _make_trade(1, "BTCUSD", datetime(2024, 1, 5, tzinfo=timezone.utc), datetime(2024, 1, 10, tzinfo=timezone.utc), 2000.0),
            _make_trade(2, "BTCUSD", datetime(2024, 1, 15, tzinfo=timezone.utc), datetime(2024, 1, 25, tzinfo=timezone.utc), 3000.0),
        ]
        report = build_periodic_breakdown(
            trades=trades,
            equity_curve=eq,
            drawdown_curve=_drawdown_curve(eq),
            initial_capital=100_000.0,
            final_capital=105_000.0,
            frequency="M",
            timeframe="1d",
        )
        row = report["periods"][0]
        self.assertIsNone(row["profit_factor"])
        self.assertTrue(row["profit_factor_infinite"])
        self.assertIsNone(report["full_summary"]["profit_factor"])
        self.assertTrue(report["full_summary"]["profit_factor_infinite"])

        # Strict JSON serialization must succeed with no Infinity/NaN tokens
        raw_json = json.dumps(report, allow_nan=False)
        self.assertNotIn("Infinity", raw_json)
        self.assertNotIn("NaN", raw_json)

        payload = {
            "run": {"mode": "single", "strategy": "s", "symbol": "BTCUSD", "timeframe": "1d"},
            "reports": {"periodic_report": report},
        }
        self.assertIn("INF", format_periodic_console_report(payload, style="table"))
        self.assertIn("INF", format_periodic_console_report(payload, style="detailed"))
        self.assertIn("INF", build_periodic_readme(payload))
        df = periodic_rows_to_dataframe(report)
        self.assertEqual(df.iloc[0]["profit_factor"], "INF")
        self.assertEqual(df.iloc[-1]["profit_factor"], "INF")

    def test_flat_equity_and_short_partial_period_sharpe_is_none(self) -> None:
        # 1. Flat equity across full month -> std == 0 -> sharpe_ratio is None ("n/a")
        idx_flat = pd.date_range("2024-01-01", "2024-01-31", freq="D", tz="UTC")
        eq_flat = pd.Series(np.full(len(idx_flat), 100_000.0), index=idx_flat, dtype=float)
        rep_flat = build_periodic_breakdown(
            trades=[],
            equity_curve=eq_flat,
            drawdown_curve=_drawdown_curve(eq_flat),
            initial_capital=100_000.0,
            final_capital=100_000.0,
            frequency="M",
            timeframe="1d",
        )
        self.assertIsNone(rep_flat["periods"][0]["sharpe_ratio"])
        self.assertEqual(rep_flat["period_aggregates"]["flat_periods"], 1)

        # 2. Short partial period (< 5 bars: 3 days)
        idx_short = pd.date_range("2024-01-10", periods=3, freq="D", tz="UTC")
        eq_short = pd.Series([100_500.0, 101_200.0, 102_000.0], index=idx_short, dtype=float)
        rep_short = build_periodic_breakdown(
            trades=[],
            equity_curve=eq_short,
            drawdown_curve=_drawdown_curve(eq_short),
            initial_capital=100_000.0,
            final_capital=102_000.0,
            frequency="M",
            timeframe="1d",
            min_bars_for_sharpe=5,
        )
        self.assertEqual(rep_short["period_count"], 1)
        p0 = rep_short["periods"][0]
        self.assertTrue(p0["is_partial"])
        self.assertEqual(p0["bars_count"], 3)
        self.assertIsNone(p0["sharpe_ratio"])
        self.assertAlmostEqual(p0["period_return"], rep_short["full_summary"]["total_return"], places=9)
        self.assertTrue(rep_short["reconciliation"]["passed"])

        payload = {
            "run": {"mode": "single", "strategy": "s", "symbol": "BTCUSD", "timeframe": "1d"},
            "reports": {"periodic_report": rep_short},
        }
        self.assertIn("n/a", format_periodic_console_report(payload, style="table"))
        self.assertIn("n/a", build_periodic_readme(payload))

    def test_bankruptcy_handling_no_crash_and_strict_json(self) -> None:
        idx = pd.date_range("2024-01-01", "2024-03-31", freq="D", tz="UTC")
        vals = np.full(len(idx), 100_000.0, dtype=float)
        # Month 1 drops to 50k, Month 2 drops to 0 (bankrupt), Month 3 stays at 0
        vals[(idx >= "2024-01-15") & (idx <= "2024-01-31")] = 50_000.0
        vals[idx >= "2024-02-10"] = 0.0
        eq = pd.Series(vals, index=idx, dtype=float)

        report = build_periodic_breakdown(
            trades=[],
            equity_curve=eq,
            drawdown_curve=_drawdown_curve(eq),
            initial_capital=100_000.0,
            final_capital=0.0,
            frequency="M",
            timeframe="1d",
        )
        feb = report["periods"][1]
        mar = report["periods"][2]
        self.assertTrue(feb.get("bankrupt", False))
        self.assertTrue(mar.get("bankrupt", False))
        self.assertEqual(mar["period_return"], 0.0)
        self.assertIsNone(feb["sharpe_ratio"])
        self.assertIsNone(mar["sharpe_ratio"])
        self.assertTrue(report["reconciliation"].get("bankruptcy_detected", False))
        json.dumps(report, allow_nan=False)

    def test_empty_equity_curve_returns_graceful_failure(self) -> None:
        for empty_eq in (None, pd.Series(dtype=float)):
            report = build_periodic_breakdown(
                trades=[],
                equity_curve=empty_eq,
                drawdown_curve=None,
                initial_capital=100_000.0,
                final_capital=100_000.0,
                frequency="M",
            )
            self.assertEqual(report["period_count"], 0)
            self.assertEqual(report["periods"], [])
            self.assertFalse(report["reconciliation"]["passed"])
            self.assertIn("reason", report["reconciliation"])
            json.dumps(report, allow_nan=False)

    def test_mixed_tz_naive_and_offset_utc_alignment(self) -> None:
        # Equity curve has tz-naive timestamps (interpreted as UTC)
        idx_naive = pd.date_range("2024-01-28", "2024-02-05", freq="D")
        eq_naive = pd.Series(np.linspace(100_000.0, 102_000.0, len(idx_naive)), index=idx_naive, dtype=float)

        # Trade 1 exits 2024-02-01 06:30+07:00 == 2024-01-31 23:30 UTC -> MUST bucket to 2024-01
        tz_plus7 = timezone(timedelta(hours=7))
        t1 = _make_trade(
            trade_id=1,
            symbol="BTCUSD",
            entry_time=datetime(2024, 1, 29, 12, 0),  # tz-naive
            exit_time=datetime(2024, 2, 1, 6, 30, tzinfo=tz_plus7),
            pnl=500.0,
        )
        # Trade 2 exits 2024-02-02 10:00 UTC -> MUST bucket to 2024-02
        t2 = _make_trade(
            trade_id=2,
            symbol="BTCUSD",
            entry_time=datetime(2024, 2, 1, 1, 0, tzinfo=timezone.utc),
            exit_time=datetime(2024, 2, 2, 10, 0, tzinfo=timezone.utc),
            pnl=700.0,
        )

        report = build_periodic_breakdown(
            trades=[t1, t2],
            equity_curve=eq_naive,
            drawdown_curve=None,
            initial_capital=100_000.0,
            final_capital=102_000.0,
            frequency="M",
            timeframe="1d",
        )
        by_period = {r["period"]: r for r in report["periods"]}
        self.assertEqual(by_period["2024-01"]["total_trades"], 1)
        self.assertAlmostEqual(by_period["2024-01"]["realized_pnl"], 500.0, places=6)
        self.assertEqual(by_period["2024-02"]["total_trades"], 1)
        self.assertAlmostEqual(by_period["2024-02"]["realized_pnl"], 700.0, places=6)
        self.assertTrue(report["reconciliation"]["passed"])

    def test_persist_outputs_strict_json_sanitizes_inf_without_mutating_payload(self) -> None:
        idx = pd.date_range("2024-01-01", "2024-01-31", freq="D", tz="UTC")
        eq = pd.Series(np.linspace(100_000.0, 103_000.0, len(idx)), index=idx, dtype=float)
        result = BacktestResult(
            strategy_name="WinOnly",
            symbol="BTCUSD",
            timeframe="1d",
            start_date=idx[0].to_pydatetime(),
            end_date=idx[-1].to_pydatetime(),
            initial_capital=100_000.0,
            final_capital=103_000.0,
            trades=[
                _make_trade(1, "BTCUSD", datetime(2024, 1, 5, tzinfo=timezone.utc), datetime(2024, 1, 20, tzinfo=timezone.utc), 3000.0)
            ],
            equity_curve=eq,
            drawdown_curve=_drawdown_curve(eq),
        )
        metrics = compute_metrics(result.trades, eq, 100_000.0, 103_000.0, timeframe="1d")
        self.assertTrue(math.isinf(metrics["profit_factor"]))

        with tempfile.TemporaryDirectory() as tmp_dir:
            config = RuntimeConfig(
                mode="single",
                strategy="WinOnly",
                symbol="BTCUSD",
                timeframe="1d",
                start_date=result.start_date,
                end_date=result.end_date,
                report=ReportConfig(name="strategy_run_standard", period_mode="monthly"),
                output=OutputSettings(
                    results_dir=tmp_dir,
                    save_summary_json=True,
                    save_trades_csv=True,
                    save_charts=False,
                    organize_by_run=True,
                    write_run_readme=True,
                ),
            )
            reports = build_reports(config, "single", result, metrics)
            payload: Dict[str, Any] = {
                "report_schema_version": "1.0.0",
                "run": {
                    "mode": "single",
                    "strategy": "WinOnly",
                    "symbol": "BTCUSD",
                    "timeframe": "1d",
                    "start": result.start_date.isoformat(),
                    "end": result.end_date.isoformat(),
                    "report": {"name": "strategy_run_standard", "period_mode": "monthly", "params": {}},
                },
                "summary": result.summary(),
                "metrics": metrics,
                "reports": reports,
            }

            persist_outputs(config, payload, result)
            # In-memory payload is NOT mutated
            self.assertTrue(math.isinf(payload["metrics"]["profit_factor"]))

            # On-disk JSON is strictly valid JSON (no NaN/Infinity tokens)
            summary_files = list(Path(tmp_dir).rglob("*_summary.json"))
            self.assertEqual(len(summary_files), 1)
            raw_text = summary_files[0].read_text(encoding="utf-8")
            self.assertNotIn("Infinity", raw_text)
            self.assertNotIn("NaN", raw_text)
            loaded = json.loads(raw_text)
            self.assertIsNone(loaded["metrics"]["profit_factor"])
            self.assertTrue(loaded["reports"]["periodic_report"]["reconciliation"]["passed"])


class ConfigCliReadmeCsvVisualizationIntegrationTests(unittest.TestCase):
    """Group 5: Config aliases/fail-fast, CLI precedence, Terminal/README ordering, CSV TOTAL, Viz."""

    def test_config_defaults_aliases_and_fail_fast(self) -> None:
        # Default period_mode is 'monthly' and period_display_style is 'table'
        with tempfile.NamedTemporaryFile("w", suffix=".yaml", delete=False, encoding="utf-8") as f:
            f.write("mode: single\n")
            default_path = Path(f.name)
        try:
            cfg = load_runtime_config(default_path)
            self.assertEqual(cfg.report.period_mode, "monthly")
            self.assertEqual(cfg.report.period_display_style, "table")
        finally:
            default_path.unlink(missing_ok=True)

        # Valid aliases
        for raw_mode, expected in (
            ("monthly", "monthly"),
            ("month", "monthly"),
            ("M", "monthly"),
            ("quarterly", "quarterly"),
            ("quarter", "quarterly"),
            ("q", "quarterly"),
            ("full", "full"),
            ("all", "full"),
            ("none", "full"),
        ):
            self.assertEqual(normalize_period_mode(raw_mode), expected)

        # Fail-fast on invalid period_mode & display style in YAML and helpers
        for invalid_yaml in (
            "mode: single\nreporting:\n  period_mode: weekly\n",
            "mode: single\nreporting:\n  period_display_style: compact\n",
        ):
            with tempfile.NamedTemporaryFile("w", suffix=".yaml", delete=False, encoding="utf-8") as f:
                f.write(invalid_yaml)
                bad_path = Path(f.name)
            try:
                with self.assertRaises(ValueError):
                    load_runtime_config(bad_path)
            finally:
                bad_path.unlink(missing_ok=True)

        with self.assertRaises(ValueError):
            normalize_period_mode("biweekly")
        with self.assertRaises(ValueError):
            normalize_period_display_style("cards")

    def test_cli_override_precedence(self) -> None:
        # YAML has reporting.period_mode: full, reporting.params.period_mode: monthly
        with tempfile.NamedTemporaryFile("w", suffix=".yaml", delete=False, encoding="utf-8") as f:
            f.write(
                """
mode: single
reporting:
  period_mode: full
  period_display_style: table
  params:
    period_mode: monthly
    period_display_style: detailed
"""
            )
            cfg_path = Path(f.name)

        try:
            # 1. reporting.params > reporting config when no CLI flag
            cfg1 = load_runtime_config(cfg_path)
            self.assertEqual(_resolve_report_period_mode(cfg1), "monthly")
            self.assertEqual(_resolve_report_display_style(cfg1), "detailed")

            # 2. --set-report-param overrides YAML params
            cfg2 = apply_overrides(
                load_runtime_config(cfg_path),
                _make_cli_args(set_report_param=["period_mode=q", "period_display_style=table"]),
            )
            self.assertEqual(_resolve_report_period_mode(cfg2), "quarterly")
            self.assertEqual(_resolve_report_display_style(cfg2), "table")

            # 3. --report-period and --report-style override everything (including --set-report-param)
            cfg3 = apply_overrides(
                load_runtime_config(cfg_path),
                _make_cli_args(
                    set_report_param=["period_mode=full", "period_display_style=table"],
                    report_period="quarterly",
                    report_style="detailed",
                ),
            )
            self.assertEqual(cfg3.report.period_mode, "quarterly")
            self.assertEqual(_resolve_report_period_mode(cfg3), "quarterly")
            self.assertEqual(cfg3.report.period_display_style, "detailed")
            self.assertEqual(_resolve_report_display_style(cfg3), "detailed")

            # 4. Invalid CLI --report-period raises ValueError immediately
            with self.assertRaises(ValueError):
                apply_overrides(load_runtime_config(cfg_path), _make_cli_args(report_period="invalid_mode"))
        finally:
            cfg_path.unlink(missing_ok=True)

    def test_terminal_and_readme_ordering_plus_csv_total_row(self) -> None:
        result, metrics = _build_15_month_fixture()

        with tempfile.TemporaryDirectory() as tmp_dir:
            for period_mode in ("monthly", "quarterly"):
                with self.subTest(period_mode=period_mode):
                    config = RuntimeConfig(
                        mode="single",
                        strategy="TrendTest",
                        symbol="BTCUSD",
                        timeframe="1d",
                        start_date=result.start_date,
                        end_date=result.end_date,
                        initial_capital=result.initial_capital,
                        report=ReportConfig(name="strategy_run_standard", period_mode=period_mode),
                        output=OutputSettings(
                            results_dir=tmp_dir,
                            save_summary_json=True,
                            save_trades_csv=True,
                            save_charts=False,
                            organize_by_run=True,
                            write_run_readme=True,
                        ),
                    )
                    reports = build_reports(config, "single", result, metrics)
                    payload: Dict[str, Any] = {
                        "report_schema_version": "1.0.0",
                        "run": {
                            "mode": "single",
                            "strategy": "TrendTest",
                            "symbol": "BTCUSD",
                            "timeframe": "1d",
                            "start": result.start_date.isoformat(),
                            "end": result.end_date.isoformat(),
                            "execution_mode": "next_bar_open",
                            "report": {
                                "name": "strategy_run_standard",
                                "period_mode": period_mode,
                                "period_display_style": "table",
                                "params": {},
                            },
                        },
                        "summary": result.summary(),
                        "metrics": metrics,
                        "reports": reports,
                    }

                    persist_outputs(config, payload, result)

                    # Terminal ordering (both table and detailed styles): Period-by-Period BEFORE Full Summary
                    for style in ("table", "detailed"):
                        out = format_periodic_console_report(payload, style=style)
                        idx_per = out.index("PERIOD-BY-PERIOD RESULTS")
                        idx_dist = out.index("PERIOD DISTRIBUTION")
                        idx_full = out.index("FULL BACKTEST CONSOLIDATED SUMMARY")
                        idx_recon = out.index("Reconciliation: PASS")
                        self.assertLess(idx_per, idx_dist)
                        self.assertLess(idx_dist, idx_full)
                        self.assertLess(idx_full, idx_recon)
                        if style == "detailed":
                            self.assertIn("Unrealized Delta", out)
                            self.assertIn("Carried Open:", out)

                    # README ordering: 1) Run Profile -> 2) Periodic Breakdown -> 3) Period Distribution -> 4) Full Summary
                    csv_path = Path(payload["artifacts"]["periodic_csv"])
                    readme_text = (csv_path.parent / "README.md").read_text(encoding="utf-8")
                    self.assertLess(
                        readme_text.index("## 1) Run Profile"),
                        readme_text.index("## 2) Periodic Breakdown"),
                    )
                    self.assertLess(
                        readme_text.index("## 2) Periodic Breakdown"),
                        readme_text.index("## 3) Period Distribution Diagnostics"),
                    )
                    self.assertLess(
                        readme_text.index("## 3) Period Distribution Diagnostics"),
                        readme_text.index("## 4) Full Backtest Consolidated Summary"),
                    )
                    self.assertLess(
                        readme_text.index("## 4) Full Backtest Consolidated Summary"),
                        readme_text.index("## 5) Execution Quality"),
                    )
                    self.assertIn("Reconciliation: PASS", readme_text)

                    # CSV Mức 1 ends with TOTAL row and matches sum of equity deltas
                    self.assertTrue(csv_path.name.endswith(f"_periods_{period_mode}.csv"))
                    df = pd.read_csv(csv_path)
                    self.assertEqual(df.iloc[-1]["period"], "TOTAL")
                    period_only = df.iloc[:-1]
                    self.assertEqual(len(period_only), reports["periodic_report"]["period_count"])
                    self.assertAlmostEqual(
                        float(period_only["equity_change"].sum()),
                        float(df.iloc[-1]["equity_change"]),
                        places=6,
                    )

    def test_visualization_monthly_and_quarterly_keep_first_period(self) -> None:
        result, metrics = _build_15_month_fixture()

        # Verify _periodic_returns preserves the first period for both monthly (15) and quarterly (5)
        m_rets = _periodic_returns(result.equity_curve, initial_capital=result.initial_capital, period_mode="monthly")
        q_rets = _periodic_returns(result.equity_curve, initial_capital=result.initial_capital, period_mode="quarterly")
        self.assertEqual(len(m_rets), 15)
        self.assertEqual(m_rets.index[0], "2023-01")
        self.assertEqual(len(q_rets), 5)
        self.assertEqual(list(q_rets.index), ["2023-Q1", "2023-Q2", "2023-Q3", "2023-Q4", "2024-Q1"])

        # Exact match with domain build_periodic_breakdown returns (including period 1!)
        m_breakdown = build_periodic_breakdown(
            result.trades, result.equity_curve, result.drawdown_curve,
            result.initial_capital, result.final_capital, frequency="M",
        )
        q_breakdown = build_periodic_breakdown(
            result.trades, result.equity_curve, result.drawdown_curve,
            result.initial_capital, result.final_capital, frequency="Q",
        )
        for row in m_breakdown["periods"]:
            self.assertAlmostEqual(float(m_rets[row["period"]]), row["period_return"], places=9)
        for row in q_breakdown["periods"]:
            self.assertAlmostEqual(float(q_rets[row["period"]]), row["period_return"], places=9)

        # Verify dashboard renders both modes and switches panel [1, 0] title to Quarterly Returns (%)
        import matplotlib.pyplot as plt

        captured_titles: List[str] = []
        orig_subplots = plt.subplots

        def _spy_subplots(*args: Any, **kwargs: Any):
            fig, axes = orig_subplots(*args, **kwargs)
            if kwargs.get("nrows") == 2 and kwargs.get("ncols") == 2:
                orig_set_title = axes[1, 0].set_title

                def _record_title(label: str, *a: Any, **kw: Any):
                    captured_titles.append(label)
                    return orig_set_title(label, *a, **kw)

                axes[1, 0].set_title = _record_title
            return fig, axes

        with tempfile.TemporaryDirectory() as tmp_dir:
            out_dir = Path(tmp_dir)
            with mock.patch("matplotlib.pyplot.subplots", side_effect=_spy_subplots):
                m_charts = save_backtest_visualizations(
                    result, metrics, out_dir, "run_m", chart_format="png", dpi=80, period_mode="monthly"
                )
                q_charts = save_backtest_visualizations(
                    result, metrics, out_dir, "run_q", chart_format="png", dpi=80, period_mode="quarterly"
                )
            self.assertEqual(len(m_charts), 3)
            self.assertEqual(len(q_charts), 3)
            for p in m_charts + q_charts:
                self.assertTrue(p.exists())
                self.assertGreater(p.stat().st_size, 0)

        self.assertIn("Monthly Returns (%)", captured_titles)
        self.assertIn("Quarterly Returns (%)", captured_titles)


class BackwardCompatibilityTests(unittest.TestCase):
    """Group 6: period_mode='full' omits periodic_report & preserves legacy keys and README layout."""

    def test_full_mode_omits_periodic_report_and_keeps_legacy_sections(self) -> None:
        result, metrics = _build_15_month_fixture()
        context = ReportContext(
            mode="single",
            result=result,
            metrics=metrics,
            run_metadata={"strategy": "TrendTest", "symbol": "BTCUSD", "timeframe": "1d"},
        )
        reports_full = run_report(
            name="strategy_run_standard",
            params={"period_mode": "full"},
            context=context,
        )
        self.assertNotIn("periodic_report", reports_full)
        self.assertNotIn("quarterly", reports_full)
        for legacy_key in (
            "overview",
            "signal_timeline",
            "trade_details",
            "symbol_summary",
            "monthly",
            "yearly",
            "execution_quality",
        ):
            self.assertIn(legacy_key, reports_full)

        # Quarterly mode includes both periodic_report and quarterly summary
        reports_q = run_report(
            name="strategy_run_standard",
            params={"period_mode": "quarterly"},
            context=context,
        )
        self.assertIn("periodic_report", reports_q)
        self.assertIn("quarterly", reports_q)
        self.assertEqual(len(reports_q["quarterly"]), 5)

        # Legacy README layout preserved when period_mode='full' (no periodic_report)
        payload_full = {
            "run": {
                "mode": "single",
                "strategy": "TrendTest",
                "symbol": "BTCUSD",
                "timeframe": "1d",
                "start": result.start_date.isoformat(),
                "end": result.end_date.isoformat(),
                "execution_mode": "next_bar_open",
                "report": {"name": "strategy_run_standard", "period_mode": "full", "params": {}},
            },
            "summary": result.summary(),
            "metrics": metrics,
            "reports": reports_full,
        }
        readme_full = _build_backtest_readme(payload_full)
        self.assertIn("## 2) KPI Snapshot", readme_full)
        self.assertIn("## 3) Period Diagnostics", readme_full)
        self.assertNotIn("## 2) Periodic Breakdown", readme_full)

        # Console formatter in full mode prints Consolidated Summary cleanly without periodic table
        console_full = format_periodic_console_report(payload_full, style="table")
        self.assertIn("MODE: FULL", console_full)
        self.assertIn("FULL BACKTEST CONSOLIDATED SUMMARY", console_full)
        self.assertNotIn("PERIOD-BY-PERIOD RESULTS", console_full)

    def test_portfolio_full_mode_omits_periodic_report(self) -> None:
        p_result, p_metrics, leg_results, attribution_data, leg_dicts = _build_three_leg_portfolio_fixture()
        context = ReportContext(
            mode="portfolio",
            result=p_result,
            metrics=p_metrics,
            extras={
                "portfolio_legs": leg_dicts,
                "portfolio_leg_results": leg_results,
                "portfolio_attribution_data": attribution_data,
            },
        )
        reports_full = run_report(
            name="portfolio_institutional_standard",
            params={"period_mode": "full"},
            context=context,
        )
        self.assertNotIn("periodic_report", reports_full)
        for legacy_key in (
            "overview",
            "portfolio_construction",
            "portfolio_legs",
            "portfolio_risk_review",
            "monthly",
            "yearly",
        ):
            self.assertIn(legacy_key, reports_full)


if __name__ == "__main__":
    unittest.main()
