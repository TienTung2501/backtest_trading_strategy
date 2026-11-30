"""Acceptance & verification tests for EMA Pivot Pullback strategy.

Covers all 6 acceptance test groups defined in Spec Section 10 and Master Plan:
1. Zero Look-Ahead & Pivot Causality
2. Pine Script Parity (`trend_state`, `pivot(5,5)`, reset, `use_wick_break`, warmup replay)
3. Structure Rollover & Invalidation (`ema50_and_level`, `strict_level`/`level_only`,
   `trend_only`, `ema20_ema50_cross`, `max_pullback_bars`)
4. Line-Body Constraint Boundaries (Long & Short, EMA20/EMA50/BOTH, reject reasons,
   `engulfing_touch_scope="signal_bar"` vs `"pattern_pair"`)
5. Price Action (Pinbar + Engulfing), SL/TP 3.5R (`candle_extreme` & `full_candle_range`),
   `BacktestEngine` SL-before-TP, Gap Protection, `on_signal_rejected` & One-Shot
6. Diagnostics Funnel Consistency, Near-Miss Audit, `bars_since_breakout_stats`,
   `TradeRecord.metadata`, `BacktestResult.strategy_diagnostics`, backward compatibility,
   and CLI `_single_payload()` conditional serialization.
"""

from __future__ import annotations

from datetime import datetime, timezone
import json
from types import SimpleNamespace
import unittest
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd

from quantsystem.config import BacktestConfig, RuntimeConfig
from quantsystem.domain.entities import Signal, SignalType, Timeframe, TradeRecord
from quantsystem.domain.services import BacktestEngine, BacktestResult
from quantsystem.interfaces.cli.backtest_cli import _single_payload
from quantsystem.strategy.builtin import EmaPivotPullback
from quantsystem.strategy.builtin._ema_pivot_pullback_helpers import (
    compute_causal_pivot_high,
    compute_causal_pivot_low,
    compute_ema,
    compute_sl_tp,
    compute_wilder_atr,
    detect_engulfing,
    detect_pinbar,
    evaluate_line_body_constraint,
)
from quantsystem.strategy.registry import StrategyRegistry


def _make_utc_index(n: int, start: str = "2024-01-01", freq: str = "D") -> pd.DatetimeIndex:
    return pd.date_range(start=start, periods=n, freq=freq, tz="UTC")


def _make_base_config(
    data: pd.DataFrame,
    *,
    warmup_bars: int = 10,
    execution_mode: str = "next_bar_open",
    enable_gap_protection: bool = True,
    max_positions: int = 1,
) -> BacktestConfig:
    return BacktestConfig(
        symbol="TESTUSD",
        timeframe=Timeframe.D1,
        start_date=data.index[0].to_pydatetime(),
        end_date=data.index[-1].to_pydatetime(),
        initial_capital=100_000.0,
        risk_per_trade=0.01,
        max_position_size=0.5,
        max_positions=max_positions,
        max_leverage=2.0,
        commission_rate=0.0,
        min_commission=0.0,
        slippage_rate=0.0,
        spread_rate=0.0,
        slippage_model="fixed",
        slippage_volatility_multiplier=0.0,
        slippage_max_rate=0.01,
        execution_mode=execution_mode,
        enable_gap_protection=enable_gap_protection,
        max_drawdown=0.95,
        daily_loss_limit=0.95,
        warmup_bars=warmup_bars,
    )


def _make_precomputed_df(
    rows: List[Dict[str, Any]],
    *,
    start: str = "2024-01-01",
    symbol: str = "TESTUSD",
) -> pd.DataFrame:
    """Create a deterministic DataFrame with pre-populated indicator columns."""
    idx = _make_utc_index(len(rows), start=start)
    frame = pd.DataFrame(rows, index=idx)
    defaults = {
        "volume": 1_000.0,
        "atr_14": 2.0,
        "confirmed_pivot_high": np.nan,
        "confirmed_pivot_low": np.nan,
    }
    for col, val in defaults.items():
        if col not in frame.columns:
            frame[col] = val
    frame.attrs["symbol"] = symbol
    return frame


def _build_realistic_uptrend_pullback_df(
    *,
    post_signal_bars: Optional[List[Tuple[float, float, float, float]]] = None,
) -> Tuple[pd.DataFrame, int]:
    """Build a purely OHLCV DataFrame that naturally produces via real indicators:

    1. Initial downtrend (`ema_10 < ema_89`) -> crossover to uptrend (`trend_state = +1`)
    2. Causal pivot high (5, 5) confirmed strictly at `p + 5`
    3. Close breakout above `candidate_level` -> `WAITING_PULLBACK`
    4. Bullish Pinbar pullback touching BOTH `broken_level` and `ema_20` (body strictly above)
    5. Deterministic post-signal bars for BacktestEngine execution tests.

    Returns ``(df, signal_bar_idx)``.
    """
    ohlc: List[Tuple[float, float, float, float]] = []

    # Phase 0 (bars 0..24): gentle decline so EMA10 < EMA89
    for i in range(25):
        c = 100.0 - 0.35 * i
        ohlc.append((c + 0.2, c + 0.6, c - 0.6, c))

    # Phase 1 (bars 25..49): rally to trigger EMA10 > EMA89 crossover
    for i in range(25):
        c = 92.0 + 0.85 * i
        ohlc.append((c - 0.3, c + 0.7, c - 0.7, c))

    # Phase 2 (bars 50..60): clean pivot high at bar 55 (high=120.0), 5 lower bars each side
    pivot_pattern = [
        (113.0, 114.5, 112.5, 114.0),  # 50
        (114.0, 115.5, 113.5, 115.0),  # 51
        (115.0, 116.5, 114.5, 116.0),  # 52
        (116.0, 117.5, 115.5, 117.0),  # 53
        (117.0, 118.5, 116.5, 118.0),  # 54
        (118.0, 120.0, 117.5, 119.0),  # 55 -> pivot high = 120.0
        (118.8, 119.2, 117.5, 118.0),  # 56
        (118.0, 118.4, 116.8, 117.2),  # 57
        (117.2, 117.6, 116.2, 116.8),  # 58
        (116.8, 117.4, 116.0, 116.5),  # 59
        (116.5, 117.5, 116.0, 117.2),  # 60 -> pivot confirmed here!
    ]
    ohlc.extend(pivot_pattern)

    # Phase 3 (bars 61..62): breakout above 120.0 on bar 62
    ohlc.append((117.2, 119.5, 117.0, 119.0))  # 61: close <= 120.0
    ohlc.append((119.2, 123.5, 119.0, 123.0))  # 62: close > 120.0 -> BREAKOUT!

    # Phase 4 (bars 63..66): hold above 120.0 so EMA20 rises above/near 120.0
    ohlc.append((123.0, 125.0, 122.0, 124.5))  # 63
    ohlc.append((124.5, 126.0, 123.5, 125.0))  # 64
    ohlc.append((125.0, 125.5, 123.5, 124.0))  # 65
    ohlc.append((124.0, 124.5, 122.5, 123.5))  # 66

    # Compute exact EMA20/EMA50 up to bar 66 to construct an exact Bullish Pinbar at bar 67
    closes_so_far = pd.Series([r[3] for r in ohlc], dtype=float)
    ema20_prev = float(compute_ema(closes_so_far, 20).iloc[-1])
    # Bar 67 close = 123.0 -> ema20_67 = (2/21)*123 + (19/21)*ema20_prev
    close_67 = 123.0
    ema20_67 = (2.0 / 21.0) * close_67 + (19.0 / 21.0) * ema20_prev
    # Ensure body_bottom >= max(120.0, ema20_67) and low <= min(120.0, ema20_67)
    anchor_high = max(120.0, ema20_67)
    anchor_low = min(120.0, ema20_67)
    open_67 = round(max(anchor_high + 0.8, 122.4), 4)
    close_67 = round(open_67 + 0.6, 4)
    # Recompute exact ema20_67 with final close_67
    ema20_67 = (2.0 / 21.0) * close_67 + (19.0 / 21.0) * ema20_prev
    assert open_67 >= 120.0 and open_67 >= ema20_67
    high_67 = round(close_67 + 0.3, 4)
    low_67 = round(min(anchor_low - 1.5, open_67 - 4.0), 4)
    # Verify pinbar geometry: lower_wick >= 0.60*range, body <= 0.30*range, opp_wick <= 0.20*range
    ohlc.append((open_67, high_67, low_67, close_67))
    signal_bar_idx = len(ohlc) - 1  # 67

    if post_signal_bars is not None:
        ohlc.extend(post_signal_bars)
    else:
        # Default: steady rise that hits 3.5R take-profit cleanly
        for i in range(15):
            base = close_67 + 2.5 * i
            ohlc.append((base, base + 3.0, base - 0.5, base + 2.0))

    idx = _make_utc_index(len(ohlc))
    df = pd.DataFrame(
        {
            "open": [r[0] for r in ohlc],
            "high": [r[1] for r in ohlc],
            "low": [r[2] for r in ohlc],
            "close": [r[3] for r in ohlc],
            "volume": [10_000.0] * len(ohlc),
        },
        index=idx,
    )
    df.attrs["symbol"] = "TESTUSD"
    return df, signal_bar_idx


# =============================================================================
# GROUP 1: Zero Look-Ahead & Pivot Causality Tests
# =============================================================================


class TestZeroLookAheadAndPivotCausality(unittest.TestCase):
    def test_pivot_high_and_low_confirmed_strictly_at_p_plus_right(self) -> None:
        highs = pd.Series([10.0 + i for i in range(10)] + [30.0] + [20.0 - i for i in range(10)])
        piv_h = compute_causal_pivot_high(highs, left=5, right=5)

        # Peak at p=10 MUST NOT appear before bar t = 10 + 5 = 15
        self.assertTrue(piv_h.iloc[:15].isna().all())
        self.assertAlmostEqual(float(piv_h.iloc[15]), 30.0)
        self.assertTrue(piv_h.iloc[16:].isna().all())

        lows = pd.Series([50.0 - i for i in range(10)] + [10.0] + [20.0 + i for i in range(10)])
        piv_l = compute_causal_pivot_low(lows, left=5, right=5)

        self.assertTrue(piv_l.iloc[:15].isna().all())
        self.assertAlmostEqual(float(piv_l.iloc[15]), 10.0)
        self.assertTrue(piv_l.iloc[16:].isna().all())

    def test_pivot_flat_top_and_flat_bottom_deduplication(self) -> None:
        # Equal consecutive peaks at index 5 and 6
        highs = pd.Series([10, 11, 12, 13, 14, 25, 25, 14, 13, 12, 11, 10, 9], dtype=float)
        piv_default = compute_causal_pivot_high(highs, left=5, right=5, strict_both_sides=False)
        valid_indices = list(np.flatnonzero(piv_default.notna().to_numpy()))
        self.assertEqual(valid_indices, [10])  # Only bar 5 confirmed at 5+5=10, NOT bar 6 at 11
        self.assertAlmostEqual(float(piv_default.iloc[10]), 25.0)

        piv_strict = compute_causal_pivot_high(highs, left=5, right=5, strict_both_sides=True)
        self.assertTrue(piv_strict.isna().all())

        # Symmetric flat bottom at index 5 and 6
        lows = pd.Series([30, 29, 28, 27, 26, 15, 15, 26, 27, 28, 29, 30, 31], dtype=float)
        piv_low_default = compute_causal_pivot_low(lows, left=5, right=5, strict_both_sides=False)
        valid_low_indices = list(np.flatnonzero(piv_low_default.notna().to_numpy()))
        self.assertEqual(valid_low_indices, [10])
        self.assertAlmostEqual(float(piv_low_default.iloc[10]), 15.0)

        piv_low_strict = compute_causal_pivot_low(lows, left=5, right=5, strict_both_sides=True)
        self.assertTrue(piv_low_strict.isna().all())

    def test_mutating_future_bars_does_not_alter_indicators_or_signals_up_to_t(self) -> None:
        df_orig, signal_idx = _build_realistic_uptrend_pullback_df()
        df_mutated = df_orig.copy()

        # Test two cutoffs: right before pivot confirmation (59) and right at signal bar (signal_idx)
        for cutoff_t in (59, signal_idx):
            df_mutated = df_orig.copy()
            # Violently mutate all bars strictly > cutoff_t
            df_mutated.iloc[cutoff_t + 1 :, df_mutated.columns.get_loc("open")] *= 5.0
            df_mutated.iloc[cutoff_t + 1 :, df_mutated.columns.get_loc("high")] *= 6.0
            df_mutated.iloc[cutoff_t + 1 :, df_mutated.columns.get_loc("low")] *= 0.2
            df_mutated.iloc[cutoff_t + 1 :, df_mutated.columns.get_loc("close")] *= 4.0

            strat_a = EmaPivotPullback()
            strat_b = EmaPivotPullback()
            ind_a = strat_a.calculate_indicators(df_orig)
            ind_b = strat_b.calculate_indicators(df_mutated)

            for key in ind_a:
                s_a = ind_a[key].iloc[: cutoff_t + 1]
                s_b = ind_b[key].iloc[: cutoff_t + 1]
                pd.testing.assert_series_equal(s_a, s_b, check_exact=False, rtol=1e-12, atol=1e-12)

            sigs_a: List[Tuple[int, str, float, Optional[float], Optional[float]]] = []
            sigs_b: List[Tuple[int, str, float, Optional[float], Optional[float]]] = []
            for i in range(cutoff_t + 1):
                sa = strat_a.generate_signals(df_orig, i)
                sb = strat_b.generate_signals(df_mutated, i)
                if sa is not None:
                    sigs_a.append((i, sa.signal_type.value, sa.price, sa.stop_loss, sa.take_profit))
                if sb is not None:
                    sigs_b.append((i, sb.signal_type.value, sb.price, sb.stop_loss, sb.take_profit))

            self.assertEqual(sigs_a, sigs_b)
            self.assertEqual(strat_a.state, strat_b.state)
            self.assertEqual(strat_a.trend_state, strat_b.trend_state)
            self.assertEqual(strat_a.candidate_level, strat_b.candidate_level)
            self.assertEqual(strat_a.broken_level, strat_b.broken_level)


# =============================================================================
# GROUP 2: Pine Script Parity Tests
# =============================================================================


class TestPineScriptParity(unittest.TestCase):
    def test_trend_state_crossover_crossunder_and_reset(self) -> None:
        # Construct precomputed EMAs to verify exact Pine crossover/crossunder & reset semantics
        rows = [
            {"open": 100, "high": 101, "low": 99, "close": 100, "ema_10": 99.0, "ema_20": 99.5, "ema_50": 100.0, "ema_89": 100.0},
            # Bar 1: crossover (ema10 > ema89, prev <=) -> trend_state = +1
            {"open": 101, "high": 102, "low": 100, "close": 101, "ema_10": 100.5, "ema_20": 100.0, "ema_50": 100.0, "ema_89": 100.0},
            # Bar 2: pivot confirmed -> ARMED, candidate_level = 105.0
            {"open": 102, "high": 103, "low": 101, "close": 102, "ema_10": 101.0, "ema_20": 100.5, "ema_50": 100.0, "ema_89": 100.0, "confirmed_pivot_high": 105.0},
            # Bar 3: breakout above 105.0 -> WAITING_PULLBACK
            {"open": 104, "high": 107, "low": 103, "close": 106, "ema_10": 102.0, "ema_20": 101.0, "ema_50": 100.0, "ema_89": 100.0},
            # Bar 4: crossunder (ema10 < ema89, prev >=) -> trend_state = -1, full reset to IDLE
            {"open": 99, "high": 100, "low": 97, "close": 98, "ema_10": 99.5, "ema_20": 100.5, "ema_50": 100.0, "ema_89": 100.0},
        ]
        df = _make_precomputed_df(rows)
        strat = EmaPivotPullback()

        strat.generate_signals(df, 0)
        self.assertEqual(strat.trend_state, 0)
        self.assertEqual(strat.state, "IDLE")

        strat.generate_signals(df, 1)
        self.assertEqual(strat.trend_state, 1)
        self.assertEqual(strat.state, "IDLE")

        strat.generate_signals(df, 2)
        self.assertEqual(strat.state, "ARMED")
        self.assertEqual(strat.candidate_level, 105.0)

        strat.generate_signals(df, 3)
        self.assertEqual(strat.state, "WAITING_PULLBACK")
        self.assertEqual(strat.broken_level, 105.0)

        strat.generate_signals(df, 4)
        self.assertEqual(strat.trend_state, -1)
        self.assertEqual(strat.state, "IDLE")
        self.assertIsNone(strat.candidate_level)
        self.assertIsNone(strat.broken_level)

        diag = strat.get_diagnostics()
        self.assertEqual(diag["trend_flips"], 2)
        self.assertEqual(diag["invalidated_trend"], 1)

    def test_use_wick_break_false_vs_true_long_and_short(self) -> None:
        # LONG: candidate_level = 105.0; bar 3 wicks to 106.0 (close 104.5); bar 4 closes at 106.0
        long_rows = [
            {"open": 100, "high": 101, "low": 99, "close": 100, "ema_10": 99.0, "ema_20": 99.5, "ema_50": 100.0, "ema_89": 100.0},
            {"open": 101, "high": 102, "low": 100, "close": 101, "ema_10": 101.0, "ema_20": 100.5, "ema_50": 100.0, "ema_89": 100.0},
            {"open": 102, "high": 104, "low": 101, "close": 104, "ema_10": 102.0, "ema_20": 101.0, "ema_50": 100.0, "ema_89": 100.0, "confirmed_pivot_high": 105.0},
            {"open": 104, "high": 106, "low": 103.5, "close": 104.5, "ema_10": 102.5, "ema_20": 101.5, "ema_50": 100.5, "ema_89": 100.0},
            {"open": 104.5, "high": 107, "low": 104.0, "close": 106.0, "ema_10": 103.0, "ema_20": 102.0, "ema_50": 100.8, "ema_89": 100.0},
        ]
        df_long = _make_precomputed_df(long_rows)

        s_close = EmaPivotPullback({"use_wick_break": False})
        s_wick = EmaPivotPullback({"use_wick_break": True})

        for i in range(4):
            s_close.generate_signals(df_long, i)
            s_wick.generate_signals(df_long, i)

        # At bar 3 (wick only): close-break stays ARMED; wick-break triggers WAITING_PULLBACK
        self.assertEqual(s_close.state, "ARMED")
        self.assertIsNone(s_close.broken_level)
        self.assertEqual(s_wick.state, "WAITING_PULLBACK")
        self.assertEqual(s_wick.broken_level, 105.0)
        self.assertEqual(s_wick.breakout_bar_idx, 3)

        # At bar 4 (close > 105): close-break now triggers
        s_close.generate_signals(df_long, 4)
        self.assertEqual(s_close.state, "WAITING_PULLBACK")
        self.assertEqual(s_close.broken_level, 105.0)
        self.assertEqual(s_close.breakout_bar_idx, 4)

        # SHORT symmetric: candidate_level = 95.0; bar 3 wicks to 94.0 (close 95.5); bar 4 closes at 94.0
        short_rows = [
            {"open": 100, "high": 101, "low": 99, "close": 100, "ema_10": 101.0, "ema_20": 100.5, "ema_50": 100.0, "ema_89": 100.0},
            {"open": 99, "high": 100, "low": 98, "close": 99, "ema_10": 99.0, "ema_20": 99.5, "ema_50": 100.0, "ema_89": 100.0},
            {"open": 98, "high": 99, "low": 96, "close": 96, "ema_10": 98.0, "ema_20": 99.0, "ema_50": 100.0, "ema_89": 100.0, "confirmed_pivot_low": 95.0},
            {"open": 96, "high": 96.5, "low": 94.0, "close": 95.5, "ema_10": 97.5, "ema_20": 98.5, "ema_50": 99.5, "ema_89": 100.0},
            {"open": 95.5, "high": 96.0, "low": 93.0, "close": 94.0, "ema_10": 97.0, "ema_20": 98.0, "ema_50": 99.2, "ema_89": 100.0},
        ]
        df_short = _make_precomputed_df(short_rows)
        ss_close = EmaPivotPullback({"use_wick_break": False})
        ss_wick = EmaPivotPullback({"use_wick_break": True})
        for i in range(4):
            ss_close.generate_signals(df_short, i)
            ss_wick.generate_signals(df_short, i)
        self.assertEqual(ss_close.state, "ARMED")
        self.assertEqual(ss_wick.state, "WAITING_PULLBACK")
        self.assertEqual(ss_wick.breakout_bar_idx, 3)

        ss_close.generate_signals(df_short, 4)
        self.assertEqual(ss_close.state, "WAITING_PULLBACK")
        self.assertEqual(ss_close.breakout_bar_idx, 4)

    def test_warmup_replay_parity_without_polluting_diagnostics(self) -> None:
        df, signal_idx = _build_realistic_uptrend_pullback_df()
        warmup = 50  # After crossover (around bar 36), before pivot confirmation (bar 60)

        s_full = EmaPivotPullback()
        s_full.calculate_indicators(df)
        sigs_full = []
        for i in range(len(df)):
            sig = s_full.generate_signals(df, i)
            if i >= warmup and sig is not None:
                sigs_full.append((i, sig.signal_type.value, sig.price, sig.stop_loss, sig.take_profit))

        s_warm = EmaPivotPullback()
        s_warm.calculate_indicators(df)
        sigs_warm = []
        for i in range(warmup, len(df)):
            sig = s_warm.generate_signals(df, i)
            if sig is not None:
                sigs_warm.append((i, sig.signal_type.value, sig.price, sig.stop_loss, sig.take_profit))

        self.assertEqual(len(sigs_warm), 1)
        self.assertEqual(sigs_warm[0][0], signal_idx)
        self.assertEqual(sigs_full, sigs_warm)
        self.assertEqual(s_full.state, s_warm.state)
        self.assertEqual(s_full.trend_state, s_warm.trend_state)
        self.assertEqual(s_full.broken_level, s_warm.broken_level)
        # Diagnostics only count bars from warmup onward
        self.assertEqual(s_warm.get_diagnostics()["total_bars"], len(df) - warmup)
        self.assertEqual(s_warm.get_diagnostics()["trend_flips"], 0)  # Flip happened during warmup

    def test_registry_canonical_aliases_and_param_aliases(self) -> None:
        for name in ("ema_pivot_pullback", "pivot_pullback", "ema_pullback"):
            strat = StrategyRegistry.create(name)
            self.assertIsInstance(strat, EmaPivotPullback)

        strat_alias = EmaPivotPullback({"enable_long": False, "enable_short": True})
        self.assertFalse(strat_alias.params["allow_long"])
        self.assertTrue(strat_alias.params["allow_short"])


# =============================================================================
# GROUP 3: Structure Rollover & Invalidation Tests
# =============================================================================


class TestStructureRolloverAndInvalidation(unittest.TestCase):
    def test_unbroken_new_pivot_preserves_broken_level_and_rollover_updates_it(self) -> None:
        rows = [
            # Bar 0..1: crossover -> +1
            {"open": 99, "high": 100, "low": 98, "close": 99, "ema_10": 99.0, "ema_20": 99.5, "ema_50": 100.0, "ema_89": 100.0},
            {"open": 101, "high": 102, "low": 100, "close": 101, "ema_10": 101.0, "ema_20": 100.5, "ema_50": 100.0, "ema_89": 100.0},
            # Bar 2: pivot L1 = 105.0
            {"open": 102, "high": 104, "low": 101, "close": 104, "ema_10": 102.0, "ema_20": 101.0, "ema_50": 100.0, "ema_89": 100.0, "confirmed_pivot_high": 105.0},
            # Bar 3: breakout L1 = 105.0
            {"open": 104, "high": 108, "low": 103.5, "close": 107, "ema_10": 103.0, "ema_20": 102.0, "ema_50": 100.5, "ema_89": 100.0},
            # Bar 4: new pivot L2 = 112.0 confirmed, NOT broken -> broken_level MUST stay 105.0
            {"open": 107, "high": 110, "low": 106.5, "close": 109, "ema_10": 104.0, "ema_20": 103.0, "ema_50": 101.0, "ema_89": 100.0, "confirmed_pivot_high": 112.0},
            # Bar 5: still below L2 = 112.0 -> broken_level MUST stay 105.0
            {"open": 109, "high": 111, "low": 108, "close": 110, "ema_10": 105.0, "ema_20": 103.5, "ema_50": 101.5, "ema_89": 100.0},
            # Bar 6: closes at 114.0 > L2 (112.0) -> ROLLOVER!
            {"open": 110, "high": 115, "low": 109.5, "close": 114, "ema_10": 106.0, "ema_20": 104.5, "ema_50": 102.0, "ema_89": 100.0},
        ]
        df = _make_precomputed_df(rows)
        strat = EmaPivotPullback()

        for i in range(6):
            strat.generate_signals(df, i)

        # After bar 5: candidate updated to 112, broken_level STILL 105
        self.assertEqual(strat.state, "WAITING_PULLBACK")
        self.assertEqual(strat.candidate_level, 112.0)
        self.assertEqual(strat.broken_level, 105.0)
        self.assertEqual(strat.breakout_bar_idx, 3)
        self.assertEqual(strat.get_diagnostics()["rollovers"], 0)

        # After bar 6: Rollover to 112.0
        strat.generate_signals(df, 6)
        self.assertEqual(strat.state, "WAITING_PULLBACK")
        self.assertEqual(strat.broken_level, 112.0)
        self.assertEqual(strat.breakout_bar_idx, 6)
        diag = strat.get_diagnostics()
        self.assertEqual(diag["rollovers"], 1)
        self.assertEqual(diag["breakouts_triggered"], 2)

    def test_all_invalidation_modes_long_and_short(self) -> None:
        # LONG setup: broken_level = 100.0 at bar 3
        # Bar 4: close = 99.0 (< level 100), ema_50 = 98.0 (close > ema_50), ema_20 = 99.5 (> ema_50)
        # Bar 5: close = 97.0 (< level 100 AND < ema_50 98.0), ema_20 = 98.5 (> ema_50)
        # Bar 6: close = 101.0, ema_20 = 97.5 < ema_50 = 98.0 (while ema_10 > ema_89)
        # Bar 7: Trend flip (ema_10 < ema_89)
        long_rows = [
            {"open": 95, "high": 96, "low": 94, "close": 95, "ema_10": 95.0, "ema_20": 95.5, "ema_50": 96.0, "ema_89": 96.0},
            {"open": 97, "high": 98, "low": 96, "close": 97, "ema_10": 97.0, "ema_20": 96.5, "ema_50": 96.0, "ema_89": 96.0},
            {"open": 98, "high": 99.5, "low": 97.5, "close": 99, "ema_10": 98.0, "ema_20": 97.5, "ema_50": 97.0, "ema_89": 96.0, "confirmed_pivot_high": 100.0},
            {"open": 99.5, "high": 103, "low": 99, "close": 102, "ema_10": 99.5, "ema_20": 99.0, "ema_50": 98.0, "ema_89": 96.0},
            {"open": 101, "high": 101.5, "low": 98.5, "close": 99.0, "ema_10": 99.5, "ema_20": 99.5, "ema_50": 98.0, "ema_89": 96.0},
            {"open": 98.5, "high": 99.0, "low": 96.5, "close": 97.0, "ema_10": 99.0, "ema_20": 98.5, "ema_50": 98.0, "ema_89": 96.0},
            {"open": 100.5, "high": 102.0, "low": 100.2, "close": 101.0, "ema_10": 99.0, "ema_20": 97.5, "ema_50": 98.0, "ema_89": 96.0},
            {"open": 95.0, "high": 95.5, "low": 94.0, "close": 94.5, "ema_10": 95.0, "ema_20": 96.5, "ema_50": 97.5, "ema_89": 96.0},
        ]
        df_long = _make_precomputed_df(long_rows)

        # 1) strict_level and alias level_only invalidate immediately on bar 4
        for mode in ("strict_level", "level_only"):
            s = EmaPivotPullback({"invalidation_mode": mode})
            for i in range(5):
                s.generate_signals(df_long, i)
            self.assertEqual(s.state, "IDLE", f"mode={mode} should invalidate on bar 4")
            self.assertEqual(s.get_diagnostics()["invalidated_structure"], 1)

        # 2) ema50_and_level survives bar 4, invalidates on bar 5
        s_ema50 = EmaPivotPullback({"invalidation_mode": "ema50_and_level"})
        for i in range(5):
            s_ema50.generate_signals(df_long, i)
        self.assertEqual(s_ema50.state, "WAITING_PULLBACK")
        s_ema50.generate_signals(df_long, 5)
        self.assertEqual(s_ema50.state, "IDLE")
        self.assertEqual(s_ema50.get_diagnostics()["invalidated_structure"], 1)

        # 3) ema20_ema50_cross survives bars 4 & 5, invalidates on bar 6
        s_cross = EmaPivotPullback({"invalidation_mode": "ema20_ema50_cross"})
        for i in range(6):
            s_cross.generate_signals(df_long, i)
        self.assertEqual(s_cross.state, "WAITING_PULLBACK")
        s_cross.generate_signals(df_long, 6)
        self.assertEqual(s_cross.state, "IDLE")
        self.assertEqual(s_cross.get_diagnostics()["invalidated_structure"], 1)

        # 4) trend_only survives bars 4, 5, 6 and invalidates ONLY on bar 7 (trend flip)
        s_trend = EmaPivotPullback({"invalidation_mode": "trend_only"})
        for i in range(7):
            s_trend.generate_signals(df_long, i)
        self.assertEqual(s_trend.state, "WAITING_PULLBACK")
        self.assertEqual(s_trend.get_diagnostics()["invalidated_structure"], 0)
        s_trend.generate_signals(df_long, 7)
        self.assertEqual(s_trend.state, "IDLE")
        self.assertEqual(s_trend.get_diagnostics()["invalidated_trend"], 1)

        # SHORT symmetric test for ema50_and_level vs strict_level
        short_rows = [
            {"open": 105, "high": 106, "low": 104, "close": 105, "ema_10": 105.0, "ema_20": 104.5, "ema_50": 104.0, "ema_89": 104.0},
            {"open": 103, "high": 104, "low": 102, "close": 103, "ema_10": 103.0, "ema_20": 103.5, "ema_50": 104.0, "ema_89": 104.0},
            {"open": 102, "high": 102.5, "low": 100.5, "close": 101, "ema_10": 102.0, "ema_20": 102.5, "ema_50": 103.0, "ema_89": 104.0, "confirmed_pivot_low": 100.0},
            {"open": 100.5, "high": 101.0, "low": 97.0, "close": 98.0, "ema_10": 100.5, "ema_20": 101.0, "ema_50": 102.0, "ema_89": 104.0},
            # Bar 4: close = 101.0 (> level 100), ema_50 = 102.0 (close < ema_50)
            {"open": 99.0, "high": 101.5, "low": 98.5, "close": 101.0, "ema_10": 100.5, "ema_20": 100.5, "ema_50": 102.0, "ema_89": 104.0},
            # Bar 5: close = 103.0 (> level 100 AND > ema_50 102.0)
            {"open": 101.5, "high": 103.5, "low": 101.0, "close": 103.0, "ema_10": 101.0, "ema_20": 101.5, "ema_50": 102.0, "ema_89": 104.0},
        ]
        df_short = _make_precomputed_df(short_rows)
        ss_strict = EmaPivotPullback({"invalidation_mode": "strict_level"})
        ss_ema50 = EmaPivotPullback({"invalidation_mode": "ema50_and_level"})
        for i in range(5):
            ss_strict.generate_signals(df_short, i)
            ss_ema50.generate_signals(df_short, i)
        self.assertEqual(ss_strict.state, "IDLE")
        self.assertEqual(ss_ema50.state, "WAITING_PULLBACK")
        ss_ema50.generate_signals(df_short, 5)
        self.assertEqual(ss_ema50.state, "IDLE")

    def test_max_pullback_bars_timeout_invalidation(self) -> None:
        rows = [
            {"open": 95, "high": 96, "low": 94, "close": 95, "ema_10": 95.0, "ema_20": 95.5, "ema_50": 96.0, "ema_89": 96.0},
            {"open": 97, "high": 98, "low": 96, "close": 97, "ema_10": 97.0, "ema_20": 96.5, "ema_50": 96.0, "ema_89": 96.0},
            {"open": 98, "high": 99.5, "low": 97.5, "close": 99, "ema_10": 98.0, "ema_20": 97.5, "ema_50": 97.0, "ema_89": 96.0, "confirmed_pivot_high": 100.0},
            {"open": 99.5, "high": 103, "low": 99, "close": 102, "ema_10": 99.5, "ema_20": 99.0, "ema_50": 98.0, "ema_89": 96.0},
        ]
        # Add 4 bars staying above 100.0 without pulling back (bars_since_breakout = 1, 2, 3, 4)
        for _ in range(4):
            rows.append(
                {"open": 103, "high": 104, "low": 102.5, "close": 103.5, "ema_10": 101.0, "ema_20": 100.0, "ema_50": 99.0, "ema_89": 96.0}
            )
        df = _make_precomputed_df(rows)
        strat = EmaPivotPullback({"max_pullback_bars": 3})

        for i in range(7):  # bar 6 is bars_since_breakout == 3
            strat.generate_signals(df, i)
        self.assertEqual(strat.state, "WAITING_PULLBACK")
        self.assertEqual(strat.get_diagnostics()["invalidated_timeout"], 0)

        strat.generate_signals(df, 7)  # bars_since_breakout == 4 > 3 -> timeout
        self.assertEqual(strat.state, "IDLE")
        self.assertEqual(strat.get_diagnostics()["invalidated_timeout"], 1)


# =============================================================================
# GROUP 4: Line-Body Constraint Boundary Tests
# =============================================================================


class TestLineBodyConstraintBoundaries(unittest.TestCase):
    def test_long_line_body_boundaries_and_reject_reasons(self) -> None:
        # Exact boundary touch on level=100 and EMA20=100 (body_bottom == 100, low == 100)
        res = evaluate_line_body_constraint(
            open_=100.0, high=105.0, low=100.0, close=104.0,
            level=100.0, ema_20=100.0, ema_50=95.0, direction="LONG",
        )
        self.assertTrue(res.passed)
        self.assertTrue(res.touched_level)
        self.assertEqual(res.ema_matched, "EMA20")
        self.assertIsNone(res.reject_reason)

        # EMA50 only match
        res_50 = evaluate_line_body_constraint(
            open_=103.0, high=105.0, low=98.0, close=104.0,
            level=100.0, ema_20=105.0, ema_50=99.0, direction="LONG",
        )
        self.assertTrue(res_50.passed)
        self.assertEqual(res_50.ema_matched, "EMA50")

        # BOTH EMA20 and EMA50 match
        res_both = evaluate_line_body_constraint(
            open_=103.0, high=105.0, low=98.0, close=104.0,
            level=100.0, ema_20=101.0, ema_50=99.0, direction="LONG",
        )
        self.assertTrue(res_both.passed)
        self.assertEqual(res_both.ema_matched, "BOTH")

        # Reject: no_level_touch
        res_no_lvl = evaluate_line_body_constraint(
            open_=103.0, high=105.0, low=100.1, close=104.0,
            level=100.0, ema_20=101.0, ema_50=99.0, direction="LONG",
        )
        self.assertFalse(res_no_lvl.passed)
        self.assertFalse(res_no_lvl.touched_level)
        self.assertEqual(res_no_lvl.reject_reason, "no_level_touch")

        # Tolerance rescues near-touch within epsilon
        res_tol = evaluate_line_body_constraint(
            open_=103.0, high=105.0, low=100.1, close=104.0,
            level=100.0, ema_20=101.0, ema_50=99.0, direction="LONG",
            touch_tolerance=0.2,
        )
        self.assertTrue(res_tol.passed)
        self.assertEqual(res_tol.ema_matched, "EMA20")

        # Reject: body_crossed_level (body_bottom < level)
        res_cross_lvl = evaluate_line_body_constraint(
            open_=99.9, high=105.0, low=98.0, close=104.0,
            level=100.0, ema_20=99.0, ema_50=98.5, direction="LONG",
        )
        self.assertFalse(res_cross_lvl.passed)
        self.assertTrue(res_cross_lvl.touched_level)
        self.assertEqual(res_cross_lvl.reject_reason, "body_crossed_level")

        # Reject: no_ema_touch (touches level, body above level, but wick misses both EMAs)
        res_no_ema = evaluate_line_body_constraint(
            open_=103.0, high=105.0, low=99.5, close=104.0,
            level=100.0, ema_20=98.0, ema_50=95.0, direction="LONG",
        )
        self.assertFalse(res_no_ema.passed)
        self.assertTrue(res_no_ema.touched_level)
        self.assertEqual(res_no_ema.reject_reason, "no_ema_touch")

        # Reject: body_crossed_ema (wick touches EMA20 but body drops below EMA20; EMA50 untouched)
        res_cross_ema = evaluate_line_body_constraint(
            open_=101.0, high=105.0, low=99.5, close=104.0,
            level=100.0, ema_20=102.0, ema_50=95.0, direction="LONG",
        )
        self.assertFalse(res_cross_ema.passed)
        self.assertTrue(res_cross_ema.touched_level)
        self.assertEqual(res_cross_ema.reject_reason, "body_crossed_ema")

        # Reject: invalid_bar (zero range / NaN)
        res_zero = evaluate_line_body_constraint(
            open_=100.0, high=100.0, low=100.0, close=100.0,
            level=100.0, ema_20=100.0, ema_50=100.0, direction="LONG",
        )
        self.assertFalse(res_zero.passed)
        self.assertEqual(res_zero.reject_reason, "invalid_bar")

        res_nan = evaluate_line_body_constraint(
            open_=np.nan, high=105.0, low=99.0, close=104.0,
            level=100.0, ema_20=100.0, ema_50=99.0, direction="LONG",
        )
        self.assertFalse(res_nan.passed)
        self.assertEqual(res_nan.reject_reason, "invalid_bar")

    def test_short_line_body_boundaries_and_reject_reasons(self) -> None:
        # Exact boundary pass on EMA20
        res = evaluate_line_body_constraint(
            open_=100.0, high=100.0, low=95.0, close=96.0,
            level=100.0, ema_20=100.0, ema_50=105.0, direction="SHORT",
        )
        self.assertTrue(res.passed)
        self.assertEqual(res.ema_matched, "EMA20")

        # EMA50 only pass
        res_50 = evaluate_line_body_constraint(
            open_=97.0, high=102.0, low=95.0, close=96.0,
            level=100.0, ema_20=95.0, ema_50=101.0, direction="SHORT",
        )
        self.assertTrue(res_50.passed)
        self.assertEqual(res_50.ema_matched, "EMA50")

        # BOTH match
        res_both = evaluate_line_body_constraint(
            open_=97.0, high=102.0, low=95.0, close=96.0,
            level=100.0, ema_20=99.0, ema_50=101.0, direction="SHORT",
        )
        self.assertTrue(res_both.passed)
        self.assertEqual(res_both.ema_matched, "BOTH")

        # Reject: no_level_touch
        res_no_lvl = evaluate_line_body_constraint(
            open_=97.0, high=99.9, low=95.0, close=96.0,
            level=100.0, ema_20=99.0, ema_50=101.0, direction="SHORT",
        )
        self.assertEqual(res_no_lvl.reject_reason, "no_level_touch")

        # Reject: body_crossed_level (body_top > level)
        res_cross_lvl = evaluate_line_body_constraint(
            open_=100.1, high=102.0, low=95.0, close=96.0,
            level=100.0, ema_20=101.0, ema_50=102.0, direction="SHORT",
        )
        self.assertEqual(res_cross_lvl.reject_reason, "body_crossed_level")

        # Reject: no_ema_touch
        res_no_ema = evaluate_line_body_constraint(
            open_=97.0, high=100.5, low=95.0, close=96.0,
            level=100.0, ema_20=102.0, ema_50=105.0, direction="SHORT",
        )
        self.assertEqual(res_no_ema.reject_reason, "no_ema_touch")

        # Reject: body_crossed_ema
        res_cross_ema = evaluate_line_body_constraint(
            open_=99.0, high=100.5, low=95.0, close=96.0,
            level=100.0, ema_20=98.0, ema_50=105.0, direction="SHORT",
        )
        self.assertEqual(res_cross_ema.reject_reason, "body_crossed_ema")

    def test_engulfing_touch_scope_signal_bar_vs_pattern_pair(self) -> None:
        # Setup: broken_level = 100.0, ema_20 = 100.5
        # Bar 4 (prev): bearish bar with low = 99.5 (touches level=100 & ema20=100.5), open=102.5, close=101.2
        # Bar 5 (signal): bullish engulfing (open=101.0, close=103.5, low=100.8, high=103.8)
        #   -> signal bar alone misses level=100 & ema20=100.5 (low=100.8 > 100.5)
        #   -> pattern_pair uses min(low_4, low_5) = 99.5 <= 100.0 & 100.5 while body_bottom_5 = 101.0 >= 100.5!
        rows = [
            {"open": 95, "high": 96, "low": 94, "close": 95, "ema_10": 95.0, "ema_20": 95.5, "ema_50": 96.0, "ema_89": 96.0},
            {"open": 97, "high": 98, "low": 96, "close": 97, "ema_10": 97.0, "ema_20": 96.5, "ema_50": 96.0, "ema_89": 96.0},
            {"open": 98, "high": 99.5, "low": 97.5, "close": 99, "ema_10": 98.0, "ema_20": 97.5, "ema_50": 97.0, "ema_89": 96.0, "confirmed_pivot_high": 100.0},
            {"open": 99.5, "high": 103.5, "low": 99.0, "close": 103.0, "ema_10": 100.5, "ema_20": 100.0, "ema_50": 98.0, "ema_89": 96.0},
            # Bar 4: bearish pullback candle (not pinbar, not engulfing)
            {"open": 102.5, "high": 102.8, "low": 99.5, "close": 101.2, "ema_10": 101.0, "ema_20": 100.5, "ema_50": 98.5, "ema_89": 96.0},
            # Bar 5: bullish engulfing whose own low=100.8 does NOT touch level=100.0
            {"open": 101.0, "high": 103.8, "low": 100.8, "close": 103.5, "ema_10": 101.5, "ema_20": 100.5, "ema_50": 98.5, "ema_89": 96.0},
        ]
        df = _make_precomputed_df(rows)

        s_strict = EmaPivotPullback({"engulfing_touch_scope": "signal_bar"})
        s_pair = EmaPivotPullback({"engulfing_touch_scope": "pattern_pair"})

        sig_strict = None
        sig_pair = None
        for i in range(len(df)):
            sig_strict = s_strict.generate_signals(df, i) or sig_strict
            sig_pair = s_pair.generate_signals(df, i) or sig_pair

        self.assertIsNone(sig_strict)
        self.assertIsNotNone(sig_pair)
        assert sig_pair is not None
        self.assertEqual(sig_pair.signal_type, SignalType.LONG)
        self.assertEqual(sig_pair.metadata["pattern"], "ENGULFING")
        self.assertEqual(sig_pair.metadata["engulfing_touch_scope"], "pattern_pair")

        # Verify body constraint remains strict on signal bar even in pattern_pair mode
        rows_bad_body = [dict(r) for r in rows]
        rows_bad_body[5]["open"] = 99.8  # body_bottom < level 100.0
        df_bad = _make_precomputed_df(rows_bad_body)
        s_pair_bad = EmaPivotPullback({"engulfing_touch_scope": "pattern_pair"})
        sigs_bad = [s_pair_bad.generate_signals(df_bad, i) for i in range(len(df_bad))]
        self.assertTrue(all(x is None for x in sigs_bad))


# =============================================================================
# GROUP 5: Price Action, SL/TP 3.5R & BacktestEngine Integration Tests
# =============================================================================


class TestPriceActionSlTpAndEngineIntegration(unittest.TestCase):
    def test_pinbar_and_engulfing_detection_long_and_short(self) -> None:
        # Bullish Pinbar: range=10, lower_wick=7 (0.7), body=2 (0.2), upper_wick=1 (0.1)
        self.assertTrue(detect_pinbar(open_=107.0, high=110.0, low=100.0, close=109.0, direction="LONG"))
        # Bearish close on Bullish Pinbar: allowed when require_directional_close=False, rejected when True
        self.assertTrue(
            detect_pinbar(open_=109.0, high=110.0, low=100.0, close=107.0, direction="LONG", require_directional_close=False)
        )
        self.assertFalse(
            detect_pinbar(open_=109.0, high=110.0, low=100.0, close=107.0, direction="LONG", require_directional_close=True)
        )
        # Reject small wick / large body / zero range / NaN
        self.assertFalse(detect_pinbar(open_=104.0, high=110.0, low=100.0, close=108.0, direction="LONG"))
        self.assertFalse(detect_pinbar(open_=100.0, high=100.0, low=100.0, close=100.0, direction="LONG"))
        self.assertFalse(detect_pinbar(open_=np.nan, high=110.0, low=100.0, close=109.0, direction="LONG"))

        # Bearish Pinbar: range=10, upper_wick=7 (0.7), body=2 (0.2), lower_wick=1 (0.1)
        self.assertTrue(detect_pinbar(open_=103.0, high=110.0, low=100.0, close=101.0, direction="SHORT"))
        self.assertFalse(
            detect_pinbar(open_=101.0, high=110.0, low=100.0, close=103.0, direction="SHORT", require_directional_close=True)
        )

        # Bullish Engulfing: prev bearish (102 -> 100.5, body=1.5), curr bullish (100.4 -> 103.0, body=2.6, range=3.0)
        self.assertTrue(
            detect_engulfing(prev_open=102.0, prev_close=100.5, open_=100.4, high=103.2, low=100.2, close=103.0, direction="LONG")
        )
        # Reject if prev not opposite when required
        self.assertFalse(
            detect_engulfing(prev_open=100.5, prev_close=102.0, open_=100.4, high=103.2, low=100.2, close=103.0, direction="LONG", require_opposite_prev=True)
        )
        # Reject if body ratio < 0.50
        self.assertFalse(
            detect_engulfing(prev_open=102.0, prev_close=100.5, open_=100.4, high=106.0, low=98.0, close=103.0, direction="LONG", min_body_ratio=0.50)
        )
        # Reject zero range
        self.assertFalse(
            detect_engulfing(prev_open=102.0, prev_close=100.5, open_=100.0, high=100.0, low=100.0, close=100.0, direction="LONG")
        )

        # Bearish Engulfing: prev bullish (100.5 -> 102.0), curr bearish (102.1 -> 99.5, range=3.0)
        self.assertTrue(
            detect_engulfing(prev_open=100.5, prev_close=102.0, open_=102.1, high=102.3, low=99.3, close=99.5, direction="SHORT")
        )

    def test_compute_sl_tp_35r_both_modes_and_guardrails(self) -> None:
        # LONG candle_extreme: low=95, high=105, close=102, buf=0.5 -> SL=94.5, R=7.5, TP=102+3.5*7.5=128.25
        sl_tp = compute_sl_tp(high=105.0, low=95.0, close=102.0, direction="LONG", sl_mode="candle_extreme", sl_buffer=0.5, rr_ratio=3.5)
        self.assertIsNotNone(sl_tp)
        assert sl_tp is not None
        self.assertAlmostEqual(sl_tp[0], 94.5)
        self.assertAlmostEqual(sl_tp[1], 128.25)
        self.assertAlmostEqual(sl_tp[2], 7.5)

        # SHORT candle_extreme: high=105, close=98, buf=0.5 -> SL=105.5, R=7.5, TP=98-3.5*7.5=71.75
        sl_tp_s = compute_sl_tp(high=105.0, low=95.0, close=98.0, direction="SHORT", sl_mode="candle_extreme", sl_buffer=0.5, rr_ratio=3.5)
        assert sl_tp_s is not None
        self.assertAlmostEqual(sl_tp_s[0], 105.5)
        self.assertAlmostEqual(sl_tp_s[1], 71.75)
        self.assertAlmostEqual(sl_tp_s[2], 7.5)

        # LONG full_candle_range: range=10, buf=0.5 -> R=10.5, SL=102-10.5=91.5, TP=102+3.5*10.5=138.75
        sl_tp_full = compute_sl_tp(high=105.0, low=95.0, close=102.0, direction="LONG", sl_mode="full_candle_range", sl_buffer=0.5, rr_ratio=3.5)
        assert sl_tp_full is not None
        self.assertAlmostEqual(sl_tp_full[0], 91.5)
        self.assertAlmostEqual(sl_tp_full[1], 138.75)
        self.assertAlmostEqual(sl_tp_full[2], 10.5)

        # SHORT full_candle_range: range=10, buf=0.5 -> R=10.5, SL=98+10.5=108.5, TP=98-3.5*10.5=61.25
        sl_tp_full_s = compute_sl_tp(high=105.0, low=95.0, close=98.0, direction="SHORT", sl_mode="full_candle_range", sl_buffer=0.5, rr_ratio=3.5)
        assert sl_tp_full_s is not None
        self.assertAlmostEqual(sl_tp_full_s[0], 108.5)
        self.assertAlmostEqual(sl_tp_full_s[1], 61.25)
        self.assertAlmostEqual(sl_tp_full_s[2], 10.5)

        # Guardrails: zero range, NaN, risk <= 0 (close == low in candle_extreme), min_risk
        self.assertIsNone(compute_sl_tp(high=100.0, low=100.0, close=100.0, direction="LONG"))
        self.assertIsNone(compute_sl_tp(high=np.nan, low=95.0, close=100.0, direction="LONG"))
        self.assertIsNone(compute_sl_tp(high=105.0, low=95.0, close=95.0, direction="LONG", sl_mode="candle_extreme"))
        self.assertIsNone(compute_sl_tp(high=105.0, low=95.0, close=102.0, direction="LONG", min_risk=20.0))

    def test_engine_sl_before_tp_on_same_bar(self) -> None:
        # Signal fires at bar 67 (close ~123.0, SL ~118.4, TP ~139.1)
        # Bar 68 (entry bar): opens cleanly at 123.5, stays inside (SL, TP)
        # Bar 69: huge volatile candle whose [low, high] hits BOTH SL (110.0) and TP (160.0)
        post_bars = [
            (123.5, 125.0, 122.0, 124.0),  # bar 68: entry open=123.5
            (124.0, 165.0, 105.0, 150.0),  # bar 69: touches BOTH SL and TP -> MUST hit SL first!
            (150.0, 155.0, 148.0, 152.0),
        ]
        df, _ = _build_realistic_uptrend_pullback_df(post_signal_bars=post_bars)
        strat = EmaPivotPullback({"sl_mode": "candle_extreme"})
        engine = BacktestEngine(_make_base_config(df, warmup_bars=10, enable_gap_protection=True))
        result = engine.run(strat, df)

        self.assertEqual(len(result.trades), 1)
        trade = result.trades[0]
        self.assertEqual(trade.exit_reason, "stop_loss")
        self.assertAlmostEqual(float(trade.exit_price), float(trade.initial_stop_loss), places=6)

    def test_engine_gap_protection_rejects_and_keeps_consumed(self) -> None:
        # Bar 68 opens at 110.0, well below signal SL (~118.4) -> Gap Protection must reject!
        # Keep only bar 68 (before bar 64's pivot confirms at bar 69) to assert state stays CONSUMED.
        post_bars = [
            (110.0, 125.0, 108.0, 124.0),
        ]
        df, _ = _build_realistic_uptrend_pullback_df(post_signal_bars=post_bars)
        # Even with restore_quota_on_reject=True, gap_protection MUST preserve CONSUMED
        strat = EmaPivotPullback({"restore_quota_on_reject": True})
        engine = BacktestEngine(_make_base_config(df, warmup_bars=10, enable_gap_protection=True))
        result = engine.run(strat, df)

        self.assertEqual(len(result.trades), 0)
        diag = result.strategy_diagnostics
        self.assertEqual(diag["signals_total"], 1)
        self.assertEqual(diag["signals_rejected_by_engine"].get("gap_protection"), 1)
        self.assertEqual(diag["signals_rejected_by_engine_total"], 1)
        self.assertEqual(strat.state, "CONSUMED")

    def test_one_shot_per_breakout_and_on_signal_rejected_quota(self) -> None:
        # Two consecutive valid Bullish Pinbar pullback bars on the same breakout (bars 4 & 5)
        rows = [
            {"open": 95, "high": 96, "low": 94, "close": 95, "ema_10": 95.0, "ema_20": 95.5, "ema_50": 96.0, "ema_89": 96.0},
            {"open": 97, "high": 98, "low": 96, "close": 97, "ema_10": 97.0, "ema_20": 96.5, "ema_50": 96.0, "ema_89": 96.0},
            {"open": 98, "high": 99.5, "low": 97.5, "close": 99, "ema_10": 98.0, "ema_20": 97.5, "ema_50": 97.0, "ema_89": 96.0, "confirmed_pivot_high": 100.0},
            {"open": 99.5, "high": 104, "low": 99, "close": 103.5, "ema_10": 101.0, "ema_20": 100.5, "ema_50": 98.5, "ema_89": 96.0},
            # Bar 4: Bullish Pinbar touching 100.0 & ema_20=100.5 (range=5, lower_wick=3.5, body=1.0, upper_wick=0.5)
            {"open": 102.5, "high": 104.0, "low": 99.0, "close": 103.5, "ema_10": 101.5, "ema_20": 100.5, "ema_50": 98.5, "ema_89": 96.0},
            # Bar 5: Another identical valid Bullish Pinbar on SAME breakout
            {"open": 102.5, "high": 104.0, "low": 99.0, "close": 103.5, "ema_10": 101.5, "ema_20": 100.5, "ema_50": 98.5, "ema_89": 96.0},
        ]
        df = _make_precomputed_df(rows)

        # Case A: Default One-Shot (no rejection) -> emits only at bar 4, ignores bar 5
        s_one_shot = EmaPivotPullback()
        sigs_a = [s_one_shot.generate_signals(df, i) for i in range(len(df))]
        self.assertIsNotNone(sigs_a[4])
        self.assertIsNone(sigs_a[5])
        self.assertEqual(s_one_shot.state, "CONSUMED")

        # Case B: Rejected by max_positions with restore_quota_on_reject=False -> stays CONSUMED
        s_no_restore = EmaPivotPullback({"restore_quota_on_reject": False})
        for i in range(5):
            sig = s_no_restore.generate_signals(df, i)
        assert sig is not None
        s_no_restore.on_signal_rejected(sig, "max_positions")
        self.assertEqual(s_no_restore.state, "CONSUMED")
        self.assertIsNone(s_no_restore.generate_signals(df, 5))

        # Case C: Rejected by max_positions with restore_quota_on_reject=True -> restores WAITING_PULLBACK
        s_restore = EmaPivotPullback({"restore_quota_on_reject": True})
        for i in range(5):
            sig_r = s_restore.generate_signals(df, i)
        assert sig_r is not None
        s_restore.on_signal_rejected(sig_r, "max_positions")
        self.assertEqual(s_restore.state, "WAITING_PULLBACK")
        sig_second = s_restore.generate_signals(df, 5)
        self.assertIsNotNone(sig_second)
        self.assertEqual(s_restore.get_diagnostics()["signals_rejected_by_engine"]["max_positions"], 1)


# =============================================================================
# GROUP 6: Diagnostics Funnel, Metadata, Backward Compat & CLI Tests
# =============================================================================


class TestDiagnosticsFunnelMetadataAndCli(unittest.TestCase):
    def test_diagnostics_funnel_near_miss_and_bars_since_breakout_stats(self) -> None:
        # Exercise every near-miss reason + valid signal within one run (invalidation_mode="trend_only"
        # so body_crossed_level bar doesn't invalidate the setup before subsequent bars run).
        rows = [
            {"open": 95, "high": 96, "low": 94, "close": 95, "ema_10": 95.0, "ema_20": 95.5, "ema_50": 96.0, "ema_89": 96.0},
            {"open": 97, "high": 98, "low": 96, "close": 97, "ema_10": 97.0, "ema_20": 96.5, "ema_50": 96.0, "ema_89": 96.0},
            {"open": 98, "high": 99.5, "low": 97.5, "close": 99, "ema_10": 98.0, "ema_20": 97.5, "ema_50": 97.0, "ema_89": 96.0, "confirmed_pivot_high": 100.0},
            # Bar 3: breakout above 100.0
            {"open": 99.5, "high": 104, "low": 99, "close": 103.5, "ema_10": 101.0, "ema_20": 100.5, "ema_50": 98.5, "ema_89": 96.0},
            # Bar 4: body_crossed_level (low=99, open=99.5 < 100)
            {"open": 99.5, "high": 103, "low": 99.0, "close": 102.0, "ema_10": 101.0, "ema_20": 100.5, "ema_50": 98.5, "ema_89": 96.0},
            # Bar 5: no_ema_touch (low=99.8 <= 100, body>=101, ema20=99.0, ema50=97.0 untouched)
            {"open": 101.5, "high": 103.5, "low": 99.8, "close": 103.0, "ema_10": 101.0, "ema_20": 99.0, "ema_50": 97.0, "ema_89": 96.0},
            # Bar 6: body_crossed_ema (low=99.5 <= 100, body_bottom=100.5 >= 100, but ema20=101.5 > body_bottom)
            {"open": 100.5, "high": 104.0, "low": 99.5, "close": 103.5, "ema_10": 101.5, "ema_20": 101.5, "ema_50": 97.0, "ema_89": 96.0},
            # Bar 7: line-body PASSED, but no_pa_pattern (big body bar, not pinbar, prev wasn't bearish)
            {"open": 101.5, "high": 103.5, "low": 99.5, "close": 102.5, "ema_10": 101.5, "ema_20": 100.5, "ema_50": 98.5, "ema_89": 96.0},
            # Bar 8: valid LONG PINBAR (bars_since_breakout = 8 - 3 = 5)
            {"open": 102.5, "high": 104.0, "low": 99.0, "close": 103.5, "ema_10": 101.5, "ema_20": 100.5, "ema_50": 98.5, "ema_89": 96.0},
        ]
        df = _make_precomputed_df(rows)
        strat = EmaPivotPullback({"invalidation_mode": "trend_only", "record_near_misses": True})

        signals = [strat.generate_signals(df, i) for i in range(len(df))]
        emitted = [s for s in signals if s is not None]
        self.assertEqual(len(emitted), 1)

        diag = strat.get_diagnostics()
        # JSON serializable check
        encoded = json.dumps(diag)
        self.assertIsInstance(encoded, str)

        # Funnel monotonicity & non-negativity invariant
        self.assertGreaterEqual(diag["signals_total"], 0)
        self.assertLessEqual(diag["signals_total"], diag["pullback_line_body_passed"])
        self.assertLessEqual(diag["pullback_line_body_passed"], diag["pullback_level_touches"])

        self.assertEqual(diag["pullback_level_touches"], 5)
        self.assertEqual(diag["pullback_line_body_passed"], 2)
        self.assertEqual(diag["signals_total"], 1)
        self.assertEqual(diag["signals_pinbar"], 1)
        self.assertEqual(diag["signals_long"], 1)

        # Near-miss counts
        nm = diag["near_miss_counts"]
        self.assertEqual(nm["body_crossed_level"], 1)
        self.assertEqual(nm["no_ema_touch"], 1)
        self.assertEqual(nm["body_crossed_ema"], 1)
        self.assertEqual(nm["no_pa_pattern"], 1)
        self.assertEqual(len(diag["near_misses"]), 4)
        self.assertEqual(diag["near_misses_truncated"], 0)

        # Conversion rates
        cr = diag["conversion_rates"]
        self.assertAlmostEqual(cr["touch_to_line_body"], 2 / 5)
        self.assertAlmostEqual(cr["line_body_to_signal"], 1 / 2)
        self.assertAlmostEqual(cr["breakout_to_signal"], 1 / 1)

        # bars_since_breakout_stats
        bsb = diag["bars_since_breakout_stats"]
        self.assertEqual(bsb["count"], 1)
        self.assertEqual(bsb["min"], 5)
        self.assertEqual(bsb["median"], 5.0)
        self.assertEqual(bsb["max"], 5)
        self.assertEqual(bsb["histogram"]["1_5"], 1)
        self.assertEqual(sum(bsb["histogram"].values()), bsb["count"])

    def test_trade_metadata_backtest_result_diagnostics_and_backward_compat(self) -> None:
        df, _ = _build_realistic_uptrend_pullback_df()
        strat = EmaPivotPullback()
        engine = BacktestEngine(_make_base_config(df, warmup_bars=10))
        result = engine.run(strat, df)

        self.assertEqual(len(result.trades), 1)
        trade = result.trades[0]

        required_meta_keys = {
            "direction",
            "pattern",
            "broken_level",
            "breakout_timestamp",
            "signal_timestamp",
            "bars_since_breakout",
            "ema_matched",
            "ema_20",
            "ema_50",
            "atr_14",
            "candle_range",
            "body_ratio",
            "dominant_wick_ratio",
            "risk_dist",
            "rr_ratio",
            "sl_mode",
            "engulfing_touch_scope",
        }
        self.assertTrue(required_meta_keys.issubset(set(trade.metadata.keys())))
        self.assertEqual(trade.metadata["direction"], "LONG")
        self.assertEqual(trade.metadata["rr_ratio"], 3.5)

        trade_dict = trade.to_dict()
        self.assertIn("metadata", trade_dict)
        self.assertEqual(trade_dict["metadata"]["pattern"], trade.metadata["pattern"])

        res_dict = result.to_dict()
        self.assertIn("strategy_diagnostics", res_dict)
        self.assertEqual(res_dict["strategy_diagnostics"]["signals_total"], 1)
        # Ensure full result payload is JSON-serializable
        json.dumps(res_dict)

        # Backward compatibility when metadata / strategy_diagnostics are empty
        plain_trade = TradeRecord(
            trade_id=1,
            symbol="TESTUSD",
            direction="long",
            entry_time=datetime(2024, 1, 2, tzinfo=timezone.utc),
            entry_price=100.0,
            entry_size=1.0,
        )
        self.assertNotIn("metadata", plain_trade.to_dict())

        plain_result = BacktestResult(
            strategy_name="Dummy",
            symbol="TESTUSD",
            timeframe="1d",
            start_date=datetime(2024, 1, 1, tzinfo=timezone.utc),
            end_date=datetime(2024, 1, 10, tzinfo=timezone.utc),
            initial_capital=10_000.0,
            final_capital=10_000.0,
        )
        self.assertNotIn("strategy_diagnostics", plain_result.to_dict())

    def test_cli_single_payload_conditionally_includes_strategy_diagnostics(self) -> None:
        cfg = RuntimeConfig()
        cfg.strategy = "ema_pivot_pullback"
        cfg.symbol = "TESTUSD"
        cfg.timeframe = "1d"
        cfg.report.name = "strategy_run_standard"

        base_res = BacktestResult(
            strategy_name="EmaPivotPullback",
            symbol="TESTUSD",
            timeframe="1d",
            start_date=datetime(2024, 1, 1, tzinfo=timezone.utc),
            end_date=datetime(2024, 1, 10, tzinfo=timezone.utc),
            initial_capital=10_000.0,
            final_capital=10_000.0,
            strategy_diagnostics={},
        )
        resp_empty = SimpleNamespace(result=base_res, metrics={})
        payload_empty = _single_payload(cfg, resp_empty)
        self.assertNotIn("strategy_diagnostics", payload_empty)

        res_with_diag = BacktestResult(
            strategy_name="EmaPivotPullback",
            symbol="TESTUSD",
            timeframe="1d",
            start_date=datetime(2024, 1, 1, tzinfo=timezone.utc),
            end_date=datetime(2024, 1, 10, tzinfo=timezone.utc),
            initial_capital=10_000.0,
            final_capital=10_000.0,
            strategy_diagnostics={"total_bars": 50, "signals_total": 2},
        )
        resp_diag = SimpleNamespace(result=res_with_diag, metrics={})
        payload_diag = _single_payload(cfg, resp_diag)
        self.assertIn("strategy_diagnostics", payload_diag)
        self.assertEqual(payload_diag["strategy_diagnostics"]["signals_total"], 2)


if __name__ == "__main__":
    unittest.main()
