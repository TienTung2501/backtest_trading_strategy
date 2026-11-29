"""Acceptance tests for Microstructure Edge Strategies & Execution Invariants (Spec Section 2, 3, 6.1, 6.2)."""

from __future__ import annotations

import unittest
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Optional, Tuple

import numpy as np
import pandas as pd

from quantsystem.config import BacktestConfig, RiskEngineConfig, RiskMode
from quantsystem.domain.entities import Signal, SignalType, Timeframe
from quantsystem.domain.services import BacktestEngine
from quantsystem.strategy import StrategyRegistry
from quantsystem.strategy.builtin import (
    SessionLiquiditySweep,
    TimeSeriesMomentum,
    VolatilityCompressionBreakout,
)


def _synthetic_m15_ohlcv(n_bars: int = 700, seed: int = 123) -> pd.DataFrame:
    """Create deterministic 15m UTC OHLCV series spanning multiple UTC days."""
    rng = np.random.default_rng(seed)
    index = pd.date_range("2024-01-01 00:00:00", periods=n_bars, freq="15min", tz="UTC")

    # Combine trend drift, volatility compression regime, and random shocks.
    close = np.empty(n_bars, dtype=float)
    open_ = np.empty(n_bars, dtype=float)
    high = np.empty(n_bars, dtype=float)
    low = np.empty(n_bars, dtype=float)
    volume = rng.uniform(100.0, 2000.0, size=n_bars)

    price = 100.0
    for i in range(n_bars):
        # Create compression periods followed by expansion bursts.
        if 250 <= i <= 370:
            step = rng.normal(0.02, 0.05)
            wick = 0.08
        elif i == 371:
            step = 1.8
            wick = 0.3
        else:
            step = rng.normal(0.03 if i < 450 else -0.04, 0.35)
            wick = abs(rng.normal(0.25, 0.15))

        open_[i] = price
        close[i] = max(1.0, price + step)
        high[i] = max(open_[i], close[i]) + wick
        low[i] = max(0.5, min(open_[i], close[i]) - wick)
        price = close[i]

    df = pd.DataFrame(
        {"open": open_, "high": high, "low": low, "close": close, "volume": volume},
        index=index,
    )
    df.attrs["symbol"] = "TEST"
    return df


def _collect_signals_up_to(
    strategy_cls,
    data: pd.DataFrame,
    cutoff_idx: int,
) -> Tuple[Dict[str, pd.Series], List[Tuple[int, Optional[Tuple]]]]:
    strat = strategy_cls()
    df = data.copy()
    indicators = strat.calculate_indicators(df)
    for k, s in indicators.items():
        df[k] = s

    signals: List[Tuple[int, Optional[Tuple]]] = []
    for idx in range(cutoff_idx + 1):
        sig = strat.generate_signals(df, idx)
        if sig is None:
            signals.append((idx, None))
        else:
            signals.append(
                (
                    idx,
                    (
                        sig.signal_type,
                        sig.timestamp,
                        round(float(sig.price), 10),
                        None if sig.stop_loss is None else round(float(sig.stop_loss), 10),
                        None if sig.take_profit is None else round(float(sig.take_profit), 10),
                        sig.reason,
                    ),
                )
            )
    return indicators, signals


class _StaticSignalStrategy:
    def __init__(self, signals_by_idx: Dict[int, Signal]):
        self.signals_by_idx = signals_by_idx

    def calculate_indicators(self, data: pd.DataFrame):
        return {"atr_14": pd.Series(1.0, index=data.index)}

    def generate_signals(self, data: pd.DataFrame, idx: int):
        return self.signals_by_idx.get(idx)


class MicrostructureStrategiesAndInvariantsTests(unittest.TestCase):
    def test_strategies_are_registered_in_registry(self):
        names = StrategyRegistry.names()
        self.assertIn("session_liquidity_sweep", names)
        self.assertIn("volatility_compression_breakout", names)
        self.assertIn("time_series_momentum", names)

    def test_no_look_ahead_bias_all_three_strategies(self):
        """Spec 6.1: Mutating OHLCV from bar t + 1 onward must NOT change any indicator or signal <= t."""
        base_df = _synthetic_m15_ohlcv(n_bars=700, seed=7)
        cutoff = 420

        mutated_df = base_df.copy()
        mutated_df.iloc[cutoff + 1 :, mutated_df.columns.get_loc("open")] *= 9.5
        mutated_df.iloc[cutoff + 1 :, mutated_df.columns.get_loc("high")] *= 12.0
        mutated_df.iloc[cutoff + 1 :, mutated_df.columns.get_loc("low")] *= 0.2
        mutated_df.iloc[cutoff + 1 :, mutated_df.columns.get_loc("close")] *= 8.0
        mutated_df.iloc[cutoff + 1 :, mutated_df.columns.get_loc("volume")] *= 50.0

        for strat_cls in (
            SessionLiquiditySweep,
            VolatilityCompressionBreakout,
            TimeSeriesMomentum,
        ):
            with self.subTest(strategy=strat_cls.__name__):
                ind_base, sig_base = _collect_signals_up_to(strat_cls, base_df, cutoff)
                ind_mut, sig_mut = _collect_signals_up_to(strat_cls, mutated_df, cutoff)

                self.assertEqual(set(ind_base.keys()), set(ind_mut.keys()))
                for col in ind_base:
                    pd.testing.assert_series_equal(
                        ind_base[col].iloc[: cutoff + 1],
                        ind_mut[col].iloc[: cutoff + 1],
                        check_exact=False,
                        rtol=1e-12,
                        atol=1e-12,
                    )

                self.assertEqual(sig_base, sig_mut)

    def test_sl_before_tp_intrabar_long_short_and_partial_tp(self):
        """Spec 6.2: A bar whose [Low, High] touches both SL and TP must always close with SL."""
        index = pd.date_range("2024-01-01 00:00:00", periods=5, freq="15min", tz="UTC")
        df = pd.DataFrame(
            {
                "open": [100.0, 100.0, 100.0, 100.0, 100.0],
                "high": [100.5, 100.5, 100.5, 115.0, 100.5],  # Bar 3 touches both SL and TP
                "low": [99.5, 99.5, 99.5, 85.0, 99.5],
                "close": [100.0, 100.0, 100.0, 100.0, 100.0],
                "volume": [1000.0] * 5,
            },
            index=index,
        )

        base_cfg = BacktestConfig(
            symbol="TEST",
            timeframe=Timeframe.M15,
            start_date=index[0].to_pydatetime(),
            end_date=index[-1].to_pydatetime(),
            initial_capital=100_000.0,
            commission_rate=0.0,
            slippage_rate=0.0,
            execution_mode="next_bar_open",
            enable_gap_protection=True,
            use_net_r_multiple=True,
            warmup_bars=1,
        )

        # Case 1: Long (SL=95, TP=110), Bar 3 has Low=85 <= 95 and High=115 >= 110.
        long_sig = Signal(
            signal_type=SignalType.LONG,
            symbol="TEST",
            timestamp=index[1],
            price=100.0,
            stop_loss=95.0,
            take_profit=110.0,
            metadata={"partial_tp_r": 1.5, "partial_tp_fraction": 0.5, "move_sl_to_be_on_partial": True},
        )
        res_long = BacktestEngine(base_cfg).run(_StaticSignalStrategy({1: long_sig}), df)
        self.assertEqual(len(res_long.trades), 1)
        self.assertEqual(res_long.trades[0].exit_reason, "stop_loss")
        self.assertAlmostEqual(res_long.trades[0].r_multiple, -1.0, places=6)

        # Case 2: Short (SL=105, TP=90), Bar 3 has High=115 >= 105 and Low=85 <= 90.
        short_sig = Signal(
            signal_type=SignalType.SHORT,
            symbol="TEST",
            timestamp=index[1],
            price=100.0,
            stop_loss=105.0,
            take_profit=90.0,
        )
        res_short = BacktestEngine(base_cfg).run(_StaticSignalStrategy({1: short_sig}), df)
        self.assertEqual(len(res_short.trades), 1)
        self.assertEqual(res_short.trades[0].exit_reason, "stop_loss")
        self.assertAlmostEqual(res_short.trades[0].r_multiple, -1.0, places=6)

    def test_gap_protection_cancels_signal_when_next_open_breaches_sl(self):
        index = pd.date_range("2024-01-01 00:00:00", periods=5, freq="15min", tz="UTC")
        df = pd.DataFrame(
            {
                "open": [100.0, 100.0, 94.0, 100.0, 100.0],  # Bar 2 gaps below SL=95
                "high": [100.5, 100.5, 96.0, 101.0, 101.0],
                "low": [99.5, 99.5, 93.0, 99.0, 99.0],
                "close": [100.0, 100.0, 95.5, 100.0, 100.0],
                "volume": [1000.0] * 5,
            },
            index=index,
        )
        cfg = BacktestConfig(
            symbol="TEST",
            timeframe=Timeframe.M15,
            start_date=index[0].to_pydatetime(),
            end_date=index[-1].to_pydatetime(),
            initial_capital=100_000.0,
            commission_rate=0.0,
            slippage_rate=0.0,
            execution_mode="next_bar_open",
            enable_gap_protection=True,
            warmup_bars=1,
        )
        sig = Signal(
            signal_type=SignalType.LONG,
            symbol="TEST",
            timestamp=index[1],
            price=100.0,
            stop_loss=95.0,
            take_profit=110.0,
        )
        engine = BacktestEngine(cfg)
        result = engine.run(_StaticSignalStrategy({1: sig}), df)
        self.assertEqual(len(result.trades), 0)
        self.assertEqual(engine._gap_rejected_signals, 1)

    def test_net_r_multiple_deducts_spread_commission_and_slippage(self):
        index = pd.date_range("2024-01-01 00:00:00", periods=5, freq="15min", tz="UTC")
        df = pd.DataFrame(
            {
                "open": [100.0, 100.0, 100.0, 100.0, 100.0],
                "high": [100.2, 100.2, 100.2, 111.0, 100.2],  # Bar 3 hits TP=110
                "low": [99.8, 99.8, 99.8, 99.5, 99.8],
                "close": [100.0, 100.0, 100.0, 110.0, 100.0],
                "volume": [1000.0] * 5,
            },
            index=index,
        )
        cfg = BacktestConfig(
            symbol="TEST",
            timeframe=Timeframe.M15,
            start_date=index[0].to_pydatetime(),
            end_date=index[-1].to_pydatetime(),
            initial_capital=100_000.0,
            max_leverage=5.0,
            commission_rate=0.0004,
            slippage_rate=0.0002,
            spread_rate=0.0002,  # half_spread = 0.0001 => total adverse fill = 0.0003 per side
            execution_mode="next_bar_open",
            enable_gap_protection=True,
            use_net_r_multiple=True,
            risk_engine_config=RiskEngineConfig(mode=RiskMode.FIXED, base_risk_pct=0.01),
            warmup_bars=1,
        )
        sig = Signal(
            signal_type=SignalType.LONG,
            symbol="TEST",
            timestamp=index[1],
            price=100.0,
            stop_loss=95.0,
            take_profit=110.0,
        )
        result = BacktestEngine(cfg).run(_StaticSignalStrategy({1: sig}), df)
        self.assertEqual(len(result.trades), 1)
        trade = result.trades[0]

        expected_entry = 100.0 * (1.0 + 0.0003)
        expected_exit = 110.0 * (1.0 - 0.0003)
        expected_qty = 1000.0 / (expected_entry - 95.0)
        expected_comm = (expected_entry * expected_qty + expected_exit * expected_qty) * 0.0004
        expected_net_pnl = (expected_exit - expected_entry) * expected_qty - expected_comm
        expected_r_net = expected_net_pnl / 1000.0

        self.assertAlmostEqual(trade.entry_price, expected_entry, places=6)
        self.assertAlmostEqual(trade.exit_price, expected_exit, places=6)
        self.assertAlmostEqual(trade.pnl, expected_net_pnl, places=4)
        self.assertAlmostEqual(trade.r_multiple, expected_r_net, places=6)
        self.assertLess(trade.r_multiple, 2.0)  # Strictly lower than gross 2.0R due to friction

    def test_strategy_a_one_bullet_per_side_per_utc_day(self):
        # Create 2 UTC days of 15m data with EMA200 warmup (3 days total).
        index = pd.date_range("2024-01-01 00:00:00", periods=3 * 96, freq="15min", tz="UTC")
        df = pd.DataFrame(
            {
                "open": 100.0,
                "high": 101.0,
                "low": 99.0,
                "close": 100.0,
                "volume": 1000.0,
            },
            index=index,
        )
        # Keep prices drifting downward on Day 3 so Close < EMA200 for short sweeps.
        day3_start = 2 * 96
        df.iloc[day3_start:, df.columns.get_loc("open")] = 90.0
        df.iloc[day3_start:, df.columns.get_loc("high")] = 91.0
        df.iloc[day3_start:, df.columns.get_loc("low")] = 89.0
        df.iloc[day3_start:, df.columns.get_loc("close")] = 90.0

        # Two separate Asia_High sweep bars during 08:00-16:00 UTC on Day 3 (bar 09:00 and 11:00).
        sweep1 = day3_start + 36  # 09:00 UTC
        sweep2 = day3_start + 44  # 11:00 UTC
        for s_idx in (sweep1, sweep2):
            df.iloc[s_idx, df.columns.get_loc("high")] = 93.0  # > Asia_High (91) + 0.2 * ATR
            df.iloc[s_idx, df.columns.get_loc("close")] = 90.5  # < Asia_High (91) & < EMA200

        strat = SessionLiquiditySweep()
        indicators = strat.calculate_indicators(df)
        for k, v in indicators.items():
            df[k] = v

        emitted = []
        for i in range(day3_start, len(df)):
            sig = strat.generate_signals(df, i)
            if sig is not None:
                emitted.append((i, sig))

        self.assertEqual(len(emitted), 1)
        self.assertEqual(emitted[0][0], sweep1)
        self.assertEqual(emitted[0][1].signal_type, SignalType.SHORT)

    def test_strategy_a_partial_tp_and_breakeven_single_trade_record(self):
        index = pd.date_range("2024-01-01 00:00:00", periods=6, freq="15min", tz="UTC")
        df = pd.DataFrame(
            {
                "open": [100.0, 100.0, 100.0, 100.0, 104.0, 100.0],
                "high": [100.2, 100.2, 100.2, 107.6, 104.5, 100.5],  # Bar 3 hits partial TP 1.5R = 107.5
                "low": [99.8, 99.8, 99.8, 99.0, 99.5, 99.5],        # Bar 4 hits breakeven SL = 100.0
                "close": [100.0, 100.0, 100.0, 105.0, 100.0, 100.0],
                "volume": [1000.0] * 6,
            },
            index=index,
        )
        cfg = BacktestConfig(
            symbol="TEST",
            timeframe=Timeframe.M15,
            start_date=index[0].to_pydatetime(),
            end_date=index[-1].to_pydatetime(),
            initial_capital=100_000.0,
            max_leverage=5.0,
            commission_rate=0.0,
            slippage_rate=0.0,
            execution_mode="next_bar_open",
            enable_gap_protection=True,
            use_net_r_multiple=True,
            risk_engine_config=RiskEngineConfig(mode=RiskMode.FIXED, base_risk_pct=0.01),
            warmup_bars=1,
        )
        sig = Signal(
            signal_type=SignalType.LONG,
            symbol="TEST",
            timestamp=index[1],
            price=100.0,
            stop_loss=95.0,
            take_profit=111.0,  # 2.2R
            metadata={"partial_tp_r": 1.5, "partial_tp_fraction": 0.5, "move_sl_to_be_on_partial": True},
        )
        res = BacktestEngine(cfg).run(_StaticSignalStrategy({1: sig}), df)
        # Combined into ONE TradeRecord: 50% closed at +1.5R + 50% closed at 0R => +0.75R net.
        self.assertEqual(len(res.trades), 1)
        self.assertEqual(res.trades[0].exit_reason, "stop_loss")
        self.assertAlmostEqual(res.trades[0].final_stop_loss, 100.0, places=6)
        self.assertAlmostEqual(res.trades[0].r_multiple, 0.75, places=6)

    def test_strategy_c_monotonic_trailing_stop(self):
        index = pd.date_range("2024-01-01 00:00:00", periods=7, freq="15min", tz="UTC")
        df = pd.DataFrame(
            {
                "open": [100.0, 100.0, 100.0, 105.0, 110.0, 108.0, 108.0],
                "high": [100.5, 100.5, 106.0, 112.0, 110.5, 108.5, 108.5],  # Bar 3 high=112 => trail SL=112-2.5=109.5
                "low": [99.5, 99.5, 99.5, 104.0, 109.8, 107.0, 107.0],     # Bar 4 stays above 109.5; Bar 5 opens 108 <= 109.5
                "close": [100.0, 100.0, 105.0, 110.0, 110.0, 108.0, 108.0],
                "volume": [1000.0] * 7,
            },
            index=index,
        )
        cfg = BacktestConfig(
            symbol="TEST",
            timeframe=Timeframe.M15,
            start_date=index[0].to_pydatetime(),
            end_date=index[-1].to_pydatetime(),
            initial_capital=100_000.0,
            max_leverage=5.0,
            commission_rate=0.0,
            slippage_rate=0.0,
            execution_mode="next_bar_open",
            enable_gap_protection=True,
            use_net_r_multiple=True,
            warmup_bars=1,
        )
        sig = Signal(
            signal_type=SignalType.LONG,
            symbol="TEST",
            timestamp=index[1],
            price=100.0,
            stop_loss=97.5,
            take_profit=None,
            metadata={"trailing_atr_mult": 2.5, "atr_column": "atr_14"},
        )
        res = BacktestEngine(cfg).run(_StaticSignalStrategy({1: sig}), df)
        self.assertEqual(len(res.trades), 1)
        trade = res.trades[0]
        # Trailing stop moved from 97.5 -> 103.5 (after bar 2) -> 109.5 (after bar 3),
        # did NOT retreat on bar 4 (high=110.5 => 108.0 < 109.5), and exited at Bar 5 open (108.0) via stop_loss_gap!
        self.assertAlmostEqual(trade.final_stop_loss, 109.5, places=6)
        self.assertEqual(trade.exit_reason, "stop_loss_gap")
        self.assertGreater(trade.pnl, 0.0)


if __name__ == "__main__":
    unittest.main()
