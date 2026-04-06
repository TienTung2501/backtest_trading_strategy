import unittest
from datetime import datetime, timezone

import pandas as pd

from quantsystem.config import BacktestConfig
from quantsystem.domain.entities import Signal, SignalType, Timeframe
from quantsystem.domain.services import BacktestEngine


class _SignalStrategy:
    def __init__(self, signal_plan):
        self.signal_plan = signal_plan

    def calculate_indicators(self, data: pd.DataFrame):
        return {}

    def generate_signals(self, data: pd.DataFrame, idx: int):
        signal_type = self.signal_plan.get(idx)
        if signal_type is None:
            return None
        return Signal(
            signal_type=signal_type,
            symbol="TEST",
            timestamp=data.index[idx],
            price=float(data["close"].iloc[idx]),
        )


def _sample_data() -> pd.DataFrame:
    index = pd.date_range("2024-01-01", periods=8, freq="D", tz="UTC")
    close = [100, 101, 102, 103, 104, 105, 106, 107]
    frame = pd.DataFrame(
        {
            "open": [c - 0.2 for c in close],
            "high": [c + 0.8 for c in close],
            "low": [c - 0.8 for c in close],
            "close": close,
            "volume": [1_000] * len(close),
        },
        index=index,
    )
    return frame


def _base_config(execution_mode: str, max_positions: int = 1) -> BacktestConfig:
    return BacktestConfig(
        symbol="TEST",
        timeframe=Timeframe.D1,
        start_date=datetime(2024, 1, 1, tzinfo=timezone.utc),
        end_date=datetime(2024, 1, 8, tzinfo=timezone.utc),
        initial_capital=10_000,
        risk_per_trade=0.01,
        max_position_size=0.5,
        max_positions=max_positions,
        max_leverage=2.0,
        commission_rate=0.0,
        min_commission=0.0,
        slippage_rate=0.0,
        slippage_model="fixed",
        slippage_volatility_multiplier=0.0,
        slippage_max_rate=0.01,
        execution_mode=execution_mode,
        max_drawdown=0.9,
        daily_loss_limit=0.9,
        warmup_bars=1,
    )


class BacktestEngineExecutionTests(unittest.TestCase):
    def test_next_bar_open_delays_fill(self):
        strategy = _SignalStrategy({2: SignalType.LONG})
        data = _sample_data()

        engine = BacktestEngine(_base_config(execution_mode="next_bar_open"))
        result = engine.run(strategy, data)

        self.assertEqual(len(result.trades), 1)
        trade = result.trades[0]

        expected_signal_time = data.index[2]
        expected_entry_time = data.index[3]

        self.assertEqual(trade.entry_signal_time, expected_signal_time)
        self.assertEqual(trade.entry_time, expected_entry_time)
        self.assertEqual(trade.execution_mode, "next_bar_open")

    def test_on_close_fills_same_bar(self):
        strategy = _SignalStrategy({2: SignalType.LONG})
        data = _sample_data()

        engine = BacktestEngine(_base_config(execution_mode="on_close"))
        result = engine.run(strategy, data)

        self.assertEqual(len(result.trades), 1)
        trade = result.trades[0]
        self.assertEqual(trade.entry_time, data.index[2])
        self.assertEqual(trade.entry_signal_time, data.index[2])

    def test_max_positions_is_enforced(self):
        strategy = _SignalStrategy(
            {
                2: SignalType.LONG,
                3: SignalType.LONG,
                4: SignalType.LONG,
            }
        )
        data = _sample_data()

        engine = BacktestEngine(_base_config(execution_mode="next_bar_open", max_positions=2))
        result = engine.run(strategy, data)

        # Two entries are allowed, third one is blocked by max_positions.
        self.assertEqual(len(result.trades), 2)


if __name__ == "__main__":
    unittest.main()
