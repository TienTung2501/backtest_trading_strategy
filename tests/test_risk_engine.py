"""Acceptance tests for the 3-Layer Kelly Risk Engine (Spec Section 4 & 6.3)."""

from __future__ import annotations

import unittest
from datetime import datetime, timedelta, timezone

import pandas as pd

from quantsystem.config import BacktestConfig, RiskEngineConfig, RiskMode
from quantsystem.domain.entities import Signal, SignalType, Timeframe
from quantsystem.domain.services import BacktestEngine, ThreeLayerRiskEngine


class _PlannedSignalStrategy:
    def __init__(self, plan):
        self.plan = plan

    def calculate_indicators(self, data: pd.DataFrame):
        return {}

    def generate_signals(self, data: pd.DataFrame, idx: int):
        spec = self.plan.get(idx)
        if spec is None:
            return None
        return Signal(
            signal_type=spec["type"],
            symbol="TEST",
            timestamp=data.index[idx],
            price=float(data["close"].iloc[idx]),
            stop_loss=spec.get("sl"),
            take_profit=spec.get("tp"),
        )


class RiskEngineTests(unittest.TestCase):
    def test_fixed_mode_returns_base_risk_clamped(self):
        cfg = RiskEngineConfig(mode=RiskMode.FIXED, base_risk_pct=0.01)
        engine = ThreeLayerRiskEngine(cfg, initial_capital=100_000.0)
        engine.on_new_bar(datetime(2024, 1, 1, 0, 0, tzinfo=timezone.utc), 100_000.0)
        self.assertAlmostEqual(engine.compute_risk_pct(100_000.0), 0.01, places=8)

        high_cfg = RiskEngineConfig(mode=RiskMode.FIXED, base_risk_pct=0.05)
        high_engine = ThreeLayerRiskEngine(high_cfg, initial_capital=100_000.0)
        self.assertAlmostEqual(high_engine.compute_risk_pct(100_000.0), 0.0125, places=8)

        low_cfg = RiskEngineConfig(mode=RiskMode.FIXED, base_risk_pct=0.001)
        low_engine = ThreeLayerRiskEngine(low_cfg, initial_capital=100_000.0)
        self.assertAlmostEqual(low_engine.compute_risk_pct(100_000.0), 0.0025, places=8)

    def test_quarter_kelly_cold_start_below_25_trades(self):
        cfg = RiskEngineConfig(mode=RiskMode.QUARTER_KELLY)
        engine = ThreeLayerRiskEngine(cfg, initial_capital=100_000.0)

        # 0 to 24 closed trades must stay at cold start risk 0.5%.
        for i in range(24):
            self.assertAlmostEqual(engine.compute_layer1_risk_pct(), 0.005, places=8)
            r_val = 2.0 if i % 2 == 0 else -1.0
            engine.on_trade_closed(r_net=r_val, current_equity=100_000.0)

        self.assertEqual(len(engine.r_net_history), 24)
        self.assertAlmostEqual(engine.compute_layer1_risk_pct(), 0.005, places=8)

    def test_quarter_kelly_rolling_50_formula_and_clamping(self):
        cfg = RiskEngineConfig(mode=RiskMode.QUARTER_KELLY)
        engine = ThreeLayerRiskEngine(cfg, initial_capital=100_000.0)

        # Push 10 old big losses that should fall out of the 50-trade rolling window.
        for _ in range(10):
            engine.on_trade_closed(r_net=-5.0, current_equity=100_000.0)

        # Push 50 trades: 26 wins of +1.0R and 24 losses of -1.0R
        # p = 26/50 = 0.52, b = 1.0/1.0 = 1.0 => f* = 0.52 - 0.48 = 0.04
        # quarter_kelly = 0.25 * 0.04 = 0.01 (1.0%, strictly inside [0.25%, 1.25%]).
        for i in range(50):
            r_val = 1.0 if i < 26 else -1.0
            engine.on_trade_closed(r_net=r_val, current_equity=100_000.0)

        self.assertAlmostEqual(engine.compute_layer1_risk_pct(), 0.01, places=8)

        # Now test upper clamp at 1.25% with strong positive edge.
        strong_engine = ThreeLayerRiskEngine(cfg, initial_capital=100_000.0)
        for i in range(30):
            strong_engine.on_trade_closed(r_net=2.5 if i < 20 else -1.0, current_equity=100_000.0)
        self.assertAlmostEqual(strong_engine.compute_layer1_risk_pct(), 0.0125, places=8)

    def test_quarter_kelly_negative_edge_or_missing_side_hits_floor(self):
        cfg = RiskEngineConfig(mode=RiskMode.QUARTER_KELLY)

        # Negative expectancy (f* <= 0) => floor 0.25%.
        neg_engine = ThreeLayerRiskEngine(cfg, initial_capital=100_000.0)
        for i in range(30):
            neg_engine.on_trade_closed(r_net=1.0 if i < 10 else -1.0, current_equity=100_000.0)
        self.assertAlmostEqual(neg_engine.compute_layer1_risk_pct(), 0.0025, places=8)

        # All wins (missing losses) => floor 0.25%.
        all_win_engine = ThreeLayerRiskEngine(cfg, initial_capital=100_000.0)
        for _ in range(30):
            all_win_engine.on_trade_closed(r_net=1.5, current_equity=100_000.0)
        self.assertAlmostEqual(all_win_engine.compute_layer1_risk_pct(), 0.0025, places=8)

    def test_layer2_drawdown_throttling_5pct_and_10pct_latch(self):
        cfg = RiskEngineConfig(mode=RiskMode.FIXED, base_risk_pct=0.01)
        engine = ThreeLayerRiskEngine(cfg, initial_capital=100_000.0)
        t0 = datetime(2024, 1, 1, 0, 0, tzinfo=timezone.utc)
        engine.on_new_bar(t0, 100_000.0)

        # DD = 4% (< 5%): full 1.0% risk.
        self.assertAlmostEqual(engine.compute_risk_pct(96_000.0), 0.01, places=8)

        # DD = 5% (5% <= DD < 10%): halved to 0.5%.
        self.assertAlmostEqual(engine.compute_risk_pct(95_000.0), 0.005, places=8)

        # DD = 10%: forced to floor 0.25% and latched.
        self.assertAlmostEqual(engine.compute_risk_pct(90_000.0), 0.0025, places=8)
        self.assertTrue(engine.dd_tier2_locked)

        # Recovery to DD = 6% (94,000) or even 1% (99,000): MUST stay locked at 0.25%!
        self.assertAlmostEqual(engine.compute_risk_pct(94_000.0), 0.0025, places=8)
        self.assertAlmostEqual(engine.compute_risk_pct(99_000.0), 0.0025, places=8)
        self.assertTrue(engine.dd_tier2_locked)

        # New Peak_Equity (100,100 > 100,000): unlocks latch and restores 1.0%.
        self.assertAlmostEqual(engine.compute_risk_pct(100_100.0), 0.01, places=8)
        self.assertFalse(engine.dd_tier2_locked)

    def test_layer3_daily_circuit_breaker_and_utc_reset(self):
        cfg = RiskEngineConfig(mode=RiskMode.FIXED, base_risk_pct=0.01, daily_loss_limit_pct=0.025)
        engine = ThreeLayerRiskEngine(cfg, initial_capital=100_000.0)

        day1_t0 = datetime(2024, 1, 1, 0, 0, tzinfo=timezone.utc)
        engine.on_new_bar(day1_t0, 100_000.0)

        allowed, reason = engine.can_open_position(98_000.0)  # -2.0%
        self.assertTrue(allowed)
        self.assertIsNone(reason)

        # Hit -2.5% daily loss => blocked for the rest of UTC day 1.
        allowed, reason = engine.can_open_position(97_500.0)
        self.assertFalse(allowed)
        self.assertEqual(reason, "daily_circuit_breaker")

        # Even later on same UTC day, remains blocked.
        engine.on_new_bar(datetime(2024, 1, 1, 18, 0, tzinfo=timezone.utc), 97_600.0)
        allowed, _ = engine.can_open_position(97_600.0)
        self.assertFalse(allowed)

        # Next UTC day resets day_start_equity and re-enables new entries.
        engine.on_new_bar(datetime(2024, 1, 2, 0, 0, tzinfo=timezone.utc), 97_600.0)
        allowed, reason = engine.can_open_position(97_600.0)
        self.assertTrue(allowed)
        self.assertIsNone(reason)

    def test_backtest_engine_daily_cb_blocks_new_entry_without_force_closing_open_trade(self):
        # Construct 15m bars across Day 1 and Day 2.
        # Bar 1: signal LONG -> opens at Bar 2 open = 100 with SL = 98, TP = 110.
        # Bar 2: huge loss on open position? Actually let's take 1 big realized loss of >= 2.5%
        # (using 3% risk_pct override in config) then verify a 2nd signal same day is blocked,
        # while a 3rd signal on Day 2 is allowed!
        start = datetime(2024, 1, 1, 0, 0, tzinfo=timezone.utc)
        times = [start + timedelta(hours=4 * i) for i in range(10)]
        rows = [
            # Bar 0 (warmup)
            {"open": 100.0, "high": 100.5, "low": 99.5, "close": 100.0, "volume": 1000.0},
            # Bar 1 (04:00 Day 1): emit LONG (SL=99, TP=105)
            {"open": 100.0, "high": 100.5, "low": 99.5, "close": 100.0, "volume": 1000.0},
            # Bar 2 (08:00 Day 1): opens at 100, immediately gaps/drops to 97 hitting SL at 97 (-3% equity loss!)
            {"open": 100.0, "high": 100.2, "low": 99.0, "close": 99.0, "volume": 1000.0},
            # Bar 3 (12:00 Day 1): emit 2nd LONG on same UTC day -> MUST BE BLOCKED by Daily CB!
            {"open": 100.0, "high": 100.5, "low": 99.5, "close": 100.0, "volume": 1000.0},
            # Bar 4 (16:00 Day 1): execution bar for blocked 2nd LONG
            {"open": 100.0, "high": 100.5, "low": 99.5, "close": 100.0, "volume": 1000.0},
            # Bar 5 (20:00 Day 1)
            {"open": 100.0, "high": 100.5, "low": 99.5, "close": 100.0, "volume": 1000.0},
            # Bar 6 (00:00 Day 2): emit 3rd LONG on Day 2 -> MUST BE ALLOWED!
            {"open": 100.0, "high": 100.5, "low": 99.5, "close": 100.0, "volume": 1000.0},
            # Bar 7 (04:00 Day 2): fills 3rd LONG at 100
            {"open": 100.0, "high": 101.0, "low": 99.5, "close": 100.5, "volume": 1000.0},
            # Bar 8 (08:00 Day 2): hits TP = 105
            {"open": 100.5, "high": 105.5, "low": 100.0, "close": 105.0, "volume": 1000.0},
            # Bar 9 (12:00 Day 2)
            {"open": 105.0, "high": 105.5, "low": 104.5, "close": 105.0, "volume": 1000.0},
        ]
        df = pd.DataFrame(rows, index=pd.DatetimeIndex(times, tz="UTC"))

        # Allow 3% base risk so 1 stop-out breaches the 2.5% daily circuit breaker.
        risk_cfg = RiskEngineConfig(
            mode=RiskMode.FIXED,
            base_risk_pct=0.03,
            max_risk_pct=0.03,
            daily_loss_limit_pct=0.025,
        )
        cfg = BacktestConfig(
            symbol="TEST",
            timeframe=Timeframe.H4,
            start_date=times[0],
            end_date=times[-1],
            initial_capital=100_000.0,
            max_leverage=5.0,
            commission_rate=0.0,
            slippage_rate=0.0,
            execution_mode="next_bar_open",
            enable_gap_protection=True,
            use_net_r_multiple=True,
            risk_engine_config=risk_cfg,
            warmup_bars=1,
        )
        strategy = _PlannedSignalStrategy(
            {
                1: {"type": SignalType.LONG, "sl": 99.0, "tp": 105.0},
                3: {"type": SignalType.LONG, "sl": 99.0, "tp": 105.0},  # Blocked on Day 1
                6: {"type": SignalType.LONG, "sl": 99.0, "tp": 105.0},  # Allowed on Day 2
            }
        )

        engine = BacktestEngine(cfg)
        result = engine.run(strategy, df)

        # Only trade #1 (Day 1 stop_loss) and trade #3 (Day 2 take_profit) executed.
        self.assertEqual(len(result.trades), 2)
        self.assertEqual(result.trades[0].exit_reason, "stop_loss")
        self.assertEqual(result.trades[1].exit_reason, "take_profit")
        self.assertEqual(engine._risk_rejected_signals, 1)


if __name__ == "__main__":
    unittest.main()
