"""Domain backtesting engine service."""

import logging
import uuid
from datetime import datetime
from typing import Any, Callable, Dict, List, Optional

import pandas as pd

from quantsystem.config import BacktestConfig
from quantsystem.domain.entities import Position, PositionSide, Signal, SignalType, TradeRecord
from quantsystem.domain.services.backtest_result import BacktestResult

logger = logging.getLogger(__name__)


class BacktestEngine:
    """Bar-by-bar backtesting engine with realistic cost simulation."""

    def __init__(self, config: BacktestConfig):
        self.config = config
        self._reset()

    def run(
        self,
        strategy: Any,
        data: pd.DataFrame,
        progress_callback: Optional[Callable[[int, int], None]] = None,
    ) -> BacktestResult:
        """Run backtest and return result."""
        self._reset()
        data = self._prepare_data(data)

        warmup = self.config.warmup_bars
        if warmup >= len(data):
            raise ValueError(f"Need {warmup} warmup bars, only have {len(data)}")

        if hasattr(strategy, "calculate_indicators"):
            indicators = strategy.calculate_indicators(data)
            for name, series in indicators.items():
                data[name] = series

        total = len(data)
        for i in range(warmup, total):
            if progress_callback and i % 1000 == 0:
                progress_callback(i, total)

            bar = data.iloc[i]
            ts = data.index[i]

            self._check_daily_reset(ts)
            if self._halted:
                if self.position is not None:
                    self._close_position(bar["close"], ts, self._halt_reason or "risk_halt")
                self._record_equity(ts, bar)
                continue

            if self.position is not None:
                self._update_position(bar, ts)
                if self.position is None:
                    self._record_equity(ts, bar)
                    continue

            raw_signal = None
            if hasattr(strategy, "generate_signals"):
                raw_signal = strategy.generate_signals(data, i)
            elif hasattr(strategy, "generate_signal"):
                raw_signal = strategy.generate_signal(data.iloc[: i + 1], bar)

            if raw_signal is not None:
                signal = self._normalize_signal(raw_signal, ts)
                self._process_signal(signal, bar, ts)

            self._record_equity(ts, bar)

        if self.position is not None:
            last_bar = data.iloc[-1]
            self._close_position(last_bar["close"], data.index[-1], "end_of_backtest")

        return self._build_result(strategy, data)

    def _reset(self):
        self.capital: float = self.config.initial_capital
        self.equity: float = self.config.initial_capital
        self.position: Optional[Position] = None
        self.trades: List[TradeRecord] = []
        self._trade_counter: int = 0
        self.equity_history: List[Dict[str, Any]] = []
        self._hwm: float = self.config.initial_capital
        self._daily_pnl: float = 0.0
        self._current_date = None
        self._halted: bool = False
        self._halt_reason: Optional[str] = None

    def _prepare_data(self, data: pd.DataFrame) -> pd.DataFrame:
        if not isinstance(data.index, pd.DatetimeIndex):
            data.index = pd.to_datetime(data.index)
        data = data.sort_index()
        required = ["open", "high", "low", "close", "volume"]
        missing = [c for c in required if c not in data.columns]
        if missing:
            raise ValueError(f"Missing columns: {missing}")
        return data[(data.index >= self.config.start_date) & (data.index <= self.config.end_date)]

    def _check_daily_reset(self, ts: datetime):
        d = ts.date()
        if self._current_date != d:
            self._current_date = d
            self._daily_pnl = 0.0
            self._halted = False
            self._halt_reason = None

    def _update_position(self, bar: pd.Series, ts: datetime):
        pos = self.position
        if pos is None:
            return

        high, low, close = bar["high"], bar["low"], bar["close"]
        pos.current_price = close
        pos.highest_price = max(pos.highest_price, high)
        pos.lowest_price = min(pos.lowest_price, low)
        pos.metadata.setdefault("bars_held", 0)
        pos.metadata["bars_held"] += 1

        if pos.is_long:
            mfe = max(0.0, high - pos.entry_price)
            mae = min(0.0, low - pos.entry_price)
        else:
            mfe = max(0.0, pos.entry_price - low)
            mae = min(0.0, pos.entry_price - high)

        pos.max_favorable_excursion = max(pos.max_favorable_excursion, mfe)
        pos.max_adverse_excursion = min(pos.max_adverse_excursion, mae)

        if pos.current_stop_loss is not None:
            if pos.is_long and low <= pos.current_stop_loss:
                self._close_position(pos.current_stop_loss, ts, "stop_loss")
                return
            if not pos.is_long and high >= pos.current_stop_loss:
                self._close_position(pos.current_stop_loss, ts, "stop_loss")
                return

        if pos.current_take_profit is not None:
            if pos.is_long and high >= pos.current_take_profit:
                self._close_position(pos.current_take_profit, ts, "take_profit")
                return
            if not pos.is_long and low <= pos.current_take_profit:
                self._close_position(pos.current_take_profit, ts, "take_profit")
                return

    def _normalize_signal(self, raw_signal: Any, default_ts: datetime) -> Signal:
        if isinstance(raw_signal, Signal):
            raw_signal.signal_type = SignalType.from_raw(raw_signal.signal_type)
            return raw_signal

        if not hasattr(raw_signal, "signal_type"):
            raise TypeError(f"Invalid signal object from strategy: {type(raw_signal)}")

        signal_type = SignalType.from_raw(getattr(raw_signal, "signal_type"))
        metadata = getattr(raw_signal, "metadata", {})

        price = getattr(raw_signal, "price", None)
        if price is None:
            raise TypeError("Signal must include a price")

        return Signal(
            signal_type=signal_type,
            symbol=getattr(raw_signal, "symbol", self.config.symbol),
            timestamp=getattr(raw_signal, "timestamp", default_ts),
            price=float(price),
            stop_loss=getattr(raw_signal, "stop_loss", None),
            take_profit=getattr(raw_signal, "take_profit", None),
            risk_pct=getattr(raw_signal, "risk_pct", None),
            position_size=getattr(raw_signal, "position_size", None),
            leverage=getattr(raw_signal, "leverage", None),
            confidence=getattr(raw_signal, "confidence", 1.0),
            strength=getattr(raw_signal, "strength", 1.0),
            strategy_name=getattr(raw_signal, "strategy_name", ""),
            reason=getattr(raw_signal, "reason", ""),
            metadata=metadata if isinstance(metadata, dict) else {},
        )

    def _process_signal(self, signal: Signal, bar: pd.Series, ts: datetime):
        sig_type = signal.signal_type
        is_exit = sig_type.is_exit
        is_long = sig_type == SignalType.LONG
        is_short = sig_type == SignalType.SHORT

        if is_exit:
            if self.position is not None:
                ep = self._slip(bar["close"], is_buy=(self.position.side == PositionSide.SHORT))
                self._close_position(ep, ts, "signal")

        elif is_long or is_short:
            if self.position is not None:
                opposite = (is_long and self.position.side == PositionSide.SHORT) or (
                    is_short and self.position.side == PositionSide.LONG
                )
                if opposite:
                    ep = self._slip(bar["close"], is_buy=(self.position.side == PositionSide.SHORT))
                    self._close_position(ep, ts, "signal")
                else:
                    return
            if self.position is not None:
                return
            self._open_position(signal, bar, ts, is_long)

        else:
            if sig_type == SignalType.UPDATE_STOP and self.position is not None and signal.stop_loss is not None:
                self.position = self.position.update_stop_loss(signal.stop_loss)

    def _open_position(self, signal: Signal, bar: pd.Series, ts: datetime, is_long: bool):
        entry = self._slip(bar["close"], is_buy=is_long)

        if signal.stop_loss is not None:
            risk_amt = self.capital * self.config.risk_per_trade
            stop_dist = abs(entry - signal.stop_loss)
            size = risk_amt / stop_dist if stop_dist > 0 else (self.capital * self.config.max_position_size) / entry
        else:
            size = (self.capital * self.config.max_position_size) / entry

        max_size = (self.capital * self.config.max_leverage) / entry
        size = min(size, max_size)

        commission = entry * size * self.config.commission_rate
        self.capital -= commission

        self.position = Position(
            position_id=str(uuid.uuid4()),
            symbol=self.config.symbol,
            side=PositionSide.LONG if is_long else PositionSide.SHORT,
            entry_price=entry,
            entry_time=ts,
            quantity=size,
            current_price=entry,
            highest_price=entry,
            lowest_price=entry,
            initial_stop_loss=signal.stop_loss,
            current_stop_loss=signal.stop_loss,
            initial_take_profit=signal.take_profit,
            current_take_profit=signal.take_profit,
        )

        self._trade_counter += 1
        self.trades.append(
            TradeRecord(
                trade_id=self._trade_counter,
                symbol=self.config.symbol,
                direction="long" if is_long else "short",
                entry_time=ts,
                entry_price=entry,
                entry_size=size,
                initial_stop_loss=signal.stop_loss,
                initial_take_profit=signal.take_profit,
                commission=commission,
            )
        )

    def _close_position(self, exit_price: float, ts: datetime, reason: str):
        pos = self.position
        if pos is None:
            return

        exit_price = self._slip(exit_price, is_buy=(pos.side == PositionSide.SHORT))

        if pos.is_long:
            gross_pnl = (exit_price - pos.entry_price) * pos.quantity
        else:
            gross_pnl = (pos.entry_price - exit_price) * pos.quantity

        commission = exit_price * pos.quantity * self.config.commission_rate
        net_pnl = gross_pnl - commission

        r_multiple = 0.0
        if pos.initial_stop_loss is not None:
            init_risk = abs(pos.entry_price - pos.initial_stop_loss)
            if init_risk > 0:
                r_multiple = gross_pnl / (init_risk * pos.quantity)

        trade = self.trades[-1]
        trade.exit_time = ts
        trade.exit_price = exit_price
        trade.exit_reason = reason
        trade.final_stop_loss = pos.current_stop_loss
        trade.pnl = net_pnl
        trade.pnl_percent = net_pnl / (pos.entry_price * pos.quantity)
        trade.r_multiple = r_multiple
        trade.mae = pos.max_adverse_excursion
        trade.mfe = pos.max_favorable_excursion
        trade.commission += commission
        trade.bars_held = pos.metadata.get("bars_held", 0)

        self.capital += gross_pnl - commission
        self._daily_pnl += net_pnl

        if self._daily_pnl < -self.config.daily_loss_limit * self.config.initial_capital:
            self._halted = True
            self._halt_reason = "halt_daily_loss_limit"

        if self.capital < self.config.initial_capital * (1 - self.config.max_drawdown):
            self._halted = True
            self._halt_reason = "halt_max_drawdown"

        self.position = None

    def _slip(self, price: float, is_buy: bool) -> float:
        return price * (1 + self.config.slippage_rate) if is_buy else price * (1 - self.config.slippage_rate)

    def _record_equity(self, ts: datetime, bar: pd.Series):
        if self.position is not None:
            if self.position.is_long:
                unr = (bar["close"] - self.position.entry_price) * self.position.quantity
            else:
                unr = (self.position.entry_price - bar["close"]) * self.position.quantity
            eq = self.capital + unr
        else:
            eq = self.capital

        self.equity = eq
        self._hwm = max(self._hwm, eq)
        dd = (eq - self._hwm) / self._hwm

        self.equity_history.append(
            {
                "time": ts,
                "equity": eq,
                "capital": self.capital,
                "drawdown": dd,
                "high_water_mark": self._hwm,
            }
        )

    def _build_result(self, strategy, data: pd.DataFrame) -> BacktestResult:
        eq_df = pd.DataFrame(self.equity_history)
        equity_curve = drawdown_curve = None
        if not eq_df.empty:
            eq_df.set_index("time", inplace=True)
            equity_curve = eq_df["equity"]
            drawdown_curve = eq_df["drawdown"]

        start = data.index[0]
        end = data.index[-1]
        return BacktestResult(
            strategy_name=strategy.__class__.__name__,
            symbol=self.config.symbol,
            timeframe=self.config.timeframe.value,
            start_date=start.to_pydatetime() if hasattr(start, "to_pydatetime") else start,
            end_date=end.to_pydatetime() if hasattr(end, "to_pydatetime") else end,
            initial_capital=self.config.initial_capital,
            final_capital=self.capital,
            trades=self.trades,
            equity_curve=equity_curve,
            drawdown_curve=drawdown_curve,
        )
