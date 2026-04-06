"""Domain backtesting engine service."""

import logging
import uuid
from datetime import datetime
from typing import Any, Callable, Dict, List, Optional, Tuple

import pandas as pd

from quantsystem.config import BacktestConfig
from quantsystem.domain.entities import Position, PositionSide, Signal, SignalType, TradeRecord
from quantsystem.domain.services.backtest_result import BacktestResult

logger = logging.getLogger(__name__)


class BacktestEngine:
    """Bar-by-bar backtesting engine with configurable execution and realistic costs."""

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
            bar_range_pct = _bar_range_pct(bar)

            self._check_daily_reset(ts)
            if self._halted:
                if self.positions:
                    reference_price = self._reference_price_for_mode(bar)
                    self._close_all_positions(
                        reference_price=reference_price,
                        ts=ts,
                        reason=self._halt_reason or "risk_halt",
                        signal_ts=ts,
                        signal_price=float(bar["close"]),
                        bar_range_pct=bar_range_pct,
                    )
                self._pending_signal = None
                self._record_equity(ts, bar)
                continue

            # Execute signal from previous bar at current bar open/vwap.
            if self._uses_next_bar_execution() and self._pending_signal is not None:
                pending_signal, signal_ts, signal_price = self._pending_signal
                reference_price = self._reference_price_for_mode(bar)
                self._process_signal(
                    signal=pending_signal,
                    reference_price=reference_price,
                    execution_ts=ts,
                    signal_ts=signal_ts,
                    signal_price=signal_price,
                    bar_range_pct=bar_range_pct,
                )
                self._pending_signal = None

            if self.positions:
                self._update_positions(bar, ts, bar_range_pct)

            if self._halted:
                self._record_equity(ts, bar)
                continue

            raw_signal = None
            if hasattr(strategy, "generate_signals"):
                raw_signal = strategy.generate_signals(data, i)
            elif hasattr(strategy, "generate_signal"):
                raw_signal = strategy.generate_signal(data.iloc[: i + 1], bar)

            if raw_signal is not None:
                signal = self._normalize_signal(raw_signal, ts)
                signal_price = float(bar["close"])

                if self._uses_next_bar_execution():
                    self._pending_signal = (signal, ts, signal_price)
                else:
                    self._process_signal(
                        signal=signal,
                        reference_price=signal_price,
                        execution_ts=ts,
                        signal_ts=ts,
                        signal_price=signal_price,
                        bar_range_pct=bar_range_pct,
                    )

            self._record_equity(ts, bar)

        if self._pending_signal is not None:
            self._dropped_pending_signals += 1
            self._pending_signal = None

        if self.positions:
            last_bar = data.iloc[-1]
            last_ts = data.index[-1]
            self._close_all_positions(
                reference_price=float(last_bar["close"]),
                ts=last_ts,
                reason="end_of_backtest",
                signal_ts=last_ts,
                signal_price=float(last_bar["close"]),
                bar_range_pct=_bar_range_pct(last_bar),
            )

        return self._build_result(strategy, data)

    def _reset(self):
        self.capital: float = self.config.initial_capital
        self.equity: float = self.config.initial_capital

        self.positions: List[Position] = []
        self._open_trades: Dict[str, TradeRecord] = {}

        self.trades: List[TradeRecord] = []
        self._trade_counter: int = 0
        self.equity_history: List[Dict[str, Any]] = []

        self._hwm: float = self.config.initial_capital
        self._daily_pnl: float = 0.0
        self._current_date = None

        self._halted: bool = False
        self._halt_reason: Optional[str] = None

        self._pending_signal: Optional[Tuple[Signal, datetime, float]] = None
        self._dropped_pending_signals: int = 0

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

    def _uses_next_bar_execution(self) -> bool:
        return self.config.execution_mode in {"next_bar_open", "next_bar_vwap"}

    def _reference_price_for_mode(self, bar: pd.Series) -> float:
        if self.config.execution_mode == "next_bar_open":
            return float(bar["open"])
        if self.config.execution_mode == "next_bar_vwap":
            return float((bar["high"] + bar["low"] + bar["close"]) / 3.0)
        return float(bar["close"])

    def _update_positions(self, bar: pd.Series, ts: datetime, bar_range_pct: float):
        high = float(bar["high"])
        low = float(bar["low"])
        close = float(bar["close"])
        open_ = float(bar["open"])

        for pos in list(self.positions):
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
                stop = float(pos.current_stop_loss)
                if pos.is_long:
                    if open_ <= stop:
                        self._close_position(
                            pos,
                            reference_price=open_,
                            ts=ts,
                            reason="stop_loss_gap",
                            signal_ts=ts,
                            signal_price=stop,
                            bar_range_pct=bar_range_pct,
                        )
                        continue
                    if low <= stop:
                        self._close_position(
                            pos,
                            reference_price=stop,
                            ts=ts,
                            reason="stop_loss",
                            signal_ts=ts,
                            signal_price=stop,
                            bar_range_pct=bar_range_pct,
                        )
                        continue
                else:
                    if open_ >= stop:
                        self._close_position(
                            pos,
                            reference_price=open_,
                            ts=ts,
                            reason="stop_loss_gap",
                            signal_ts=ts,
                            signal_price=stop,
                            bar_range_pct=bar_range_pct,
                        )
                        continue
                    if high >= stop:
                        self._close_position(
                            pos,
                            reference_price=stop,
                            ts=ts,
                            reason="stop_loss",
                            signal_ts=ts,
                            signal_price=stop,
                            bar_range_pct=bar_range_pct,
                        )
                        continue

            if pos.current_take_profit is not None:
                take = float(pos.current_take_profit)
                if pos.is_long:
                    if open_ >= take:
                        self._close_position(
                            pos,
                            reference_price=open_,
                            ts=ts,
                            reason="take_profit_gap",
                            signal_ts=ts,
                            signal_price=take,
                            bar_range_pct=bar_range_pct,
                        )
                        continue
                    if high >= take:
                        self._close_position(
                            pos,
                            reference_price=take,
                            ts=ts,
                            reason="take_profit",
                            signal_ts=ts,
                            signal_price=take,
                            bar_range_pct=bar_range_pct,
                        )
                        continue
                else:
                    if open_ <= take:
                        self._close_position(
                            pos,
                            reference_price=open_,
                            ts=ts,
                            reason="take_profit_gap",
                            signal_ts=ts,
                            signal_price=take,
                            bar_range_pct=bar_range_pct,
                        )
                        continue
                    if low <= take:
                        self._close_position(
                            pos,
                            reference_price=take,
                            ts=ts,
                            reason="take_profit",
                            signal_ts=ts,
                            signal_price=take,
                            bar_range_pct=bar_range_pct,
                        )
                        continue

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

    def _process_signal(
        self,
        signal: Signal,
        reference_price: float,
        execution_ts: datetime,
        signal_ts: datetime,
        signal_price: float,
        bar_range_pct: float,
    ):
        sig_type = signal.signal_type
        is_exit = sig_type.is_exit
        is_long = sig_type == SignalType.LONG
        is_short = sig_type == SignalType.SHORT

        if is_exit:
            self._close_all_positions(
                reference_price=reference_price,
                ts=execution_ts,
                reason="signal",
                signal_ts=signal_ts,
                signal_price=signal_price,
                bar_range_pct=bar_range_pct,
            )
            return

        if sig_type == SignalType.UPDATE_STOP and signal.stop_loss is not None:
            for pos in list(self.positions):
                pos.current_stop_loss = float(signal.stop_loss)
            return

        if not (is_long or is_short):
            return

        desired_side = PositionSide.LONG if is_long else PositionSide.SHORT

        # Close opposite positions before potentially opening a new one.
        for pos in [p for p in list(self.positions) if p.side != desired_side]:
            self._close_position(
                pos,
                reference_price=reference_price,
                ts=execution_ts,
                reason="signal",
                signal_ts=signal_ts,
                signal_price=signal_price,
                bar_range_pct=bar_range_pct,
            )

        if len(self.positions) >= self.config.max_positions:
            return

        self._open_position(
            signal=signal,
            reference_price=reference_price,
            ts=execution_ts,
            is_long=is_long,
            signal_ts=signal_ts,
            signal_price=signal_price,
            bar_range_pct=bar_range_pct,
        )

    def _open_position(
        self,
        signal: Signal,
        reference_price: float,
        ts: datetime,
        is_long: bool,
        signal_ts: datetime,
        signal_price: float,
        bar_range_pct: float,
    ):
        entry = self._slip(reference_price, is_buy=is_long, bar_range_pct=bar_range_pct)
        if entry <= 0:
            return

        explicit_size = float(signal.position_size) if signal.position_size else 0.0
        if explicit_size > 0:
            size = explicit_size
        elif signal.stop_loss is not None:
            risk_pct = float(signal.risk_pct) if signal.risk_pct is not None else self.config.risk_per_trade
            risk_amt = self.capital * max(0.0, risk_pct)
            stop_dist = abs(entry - float(signal.stop_loss))
            if stop_dist > 0:
                size = risk_amt / stop_dist
            else:
                size = (self.capital * self.config.max_position_size) / entry
        else:
            size = (self.capital * self.config.max_position_size) / entry

        notional_limit = self.capital * self.config.max_leverage
        open_notional = sum(p.entry_price * p.quantity for p in self.positions)
        available_notional = max(0.0, notional_limit - open_notional)
        max_size = available_notional / entry if entry > 0 else 0.0
        size = min(size, max_size)

        if size <= 0:
            return

        commission = self._commission(entry * size)
        self.capital -= commission

        position_id = str(uuid.uuid4())
        position = Position(
            position_id=position_id,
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
        self.positions.append(position)

        self._trade_counter += 1
        trade = TradeRecord(
            trade_id=self._trade_counter,
            symbol=self.config.symbol,
            direction="long" if is_long else "short",
            entry_time=ts,
            entry_price=entry,
            entry_size=size,
            initial_stop_loss=signal.stop_loss,
            initial_take_profit=signal.take_profit,
            commission=commission,
            position_id=position_id,
            entry_signal_time=signal_ts,
            entry_signal_price=signal_price,
            entry_reference_price=reference_price,
            execution_mode=self.config.execution_mode,
        )
        self.trades.append(trade)
        self._open_trades[position_id] = trade

    def _close_position(
        self,
        position: Position,
        reference_price: float,
        ts: datetime,
        reason: str,
        signal_ts: Optional[datetime],
        signal_price: Optional[float],
        bar_range_pct: float,
    ):
        if position not in self.positions:
            return

        exit_price = self._slip(
            reference_price,
            is_buy=(position.side == PositionSide.SHORT),
            bar_range_pct=bar_range_pct,
        )

        if position.is_long:
            gross_pnl = (exit_price - position.entry_price) * position.quantity
        else:
            gross_pnl = (position.entry_price - exit_price) * position.quantity

        commission = self._commission(exit_price * position.quantity)
        net_pnl = gross_pnl - commission

        trade = self._open_trades.pop(position.position_id, None)
        if trade is None:
            trade = next(
                (
                    t
                    for t in reversed(self.trades)
                    if (not t.is_closed) and t.symbol == position.symbol and t.direction == position.side.value
                ),
                None,
            )
        if trade is None:
            self.positions.remove(position)
            self.capital += gross_pnl - commission
            return

        r_multiple = 0.0
        if position.initial_stop_loss is not None:
            init_risk = abs(position.entry_price - position.initial_stop_loss)
            if init_risk > 0:
                r_multiple = gross_pnl / (init_risk * position.quantity)

        trade.exit_time = ts
        trade.exit_price = exit_price
        trade.exit_reason = reason
        trade.final_stop_loss = position.current_stop_loss
        trade.pnl = net_pnl
        trade.pnl_percent = net_pnl / (position.entry_price * position.quantity)
        trade.r_multiple = r_multiple
        trade.mae = position.max_adverse_excursion
        trade.mfe = position.max_favorable_excursion
        trade.commission += commission
        trade.bars_held = position.metadata.get("bars_held", 0)
        trade.exit_signal_time = signal_ts
        trade.exit_signal_price = signal_price
        trade.exit_reference_price = reference_price

        self.capital += gross_pnl - commission
        self._daily_pnl += net_pnl

        if self._daily_pnl < -self.config.daily_loss_limit * self.config.initial_capital:
            self._halted = True
            self._halt_reason = "halt_daily_loss_limit"

        if self.capital < self.config.initial_capital * (1 - self.config.max_drawdown):
            self._halted = True
            self._halt_reason = "halt_max_drawdown"

        self.positions.remove(position)

    def _close_all_positions(
        self,
        reference_price: float,
        ts: datetime,
        reason: str,
        signal_ts: Optional[datetime],
        signal_price: Optional[float],
        bar_range_pct: float,
    ):
        for pos in list(self.positions):
            self._close_position(
                position=pos,
                reference_price=reference_price,
                ts=ts,
                reason=reason,
                signal_ts=signal_ts,
                signal_price=signal_price,
                bar_range_pct=bar_range_pct,
            )

    def _commission(self, notional: float) -> float:
        if notional <= 0:
            return 0.0
        variable = notional * self.config.commission_rate
        return max(variable, self.config.min_commission)

    def _effective_slippage_rate(self, bar_range_pct: float) -> float:
        base = max(0.0, self.config.slippage_rate)
        if self.config.slippage_model == "fixed":
            return min(base, self.config.slippage_max_rate)

        scaled = base * (1.0 + self.config.slippage_volatility_multiplier * max(0.0, bar_range_pct))
        return min(max(0.0, scaled), self.config.slippage_max_rate)

    def _slip(self, price: float, is_buy: bool, bar_range_pct: float) -> float:
        slip_rate = self._effective_slippage_rate(bar_range_pct)
        return price * (1.0 + slip_rate) if is_buy else price * (1.0 - slip_rate)

    def _record_equity(self, ts: datetime, bar: pd.Series):
        close = float(bar["close"])
        unrealized = 0.0
        for pos in self.positions:
            if pos.is_long:
                unrealized += (close - pos.entry_price) * pos.quantity
            else:
                unrealized += (pos.entry_price - close) * pos.quantity

        eq = self.capital + unrealized

        self.equity = eq
        self._hwm = max(self._hwm, eq)
        dd = (eq - self._hwm) / self._hwm if self._hwm > 0 else 0.0

        self.equity_history.append(
            {
                "time": ts,
                "equity": eq,
                "capital": self.capital,
                "drawdown": dd,
                "high_water_mark": self._hwm,
                "open_positions": len(self.positions),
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


def _bar_range_pct(bar: pd.Series) -> float:
    close = float(bar.get("close", 0.0))
    if close <= 0:
        return 0.0
    high = float(bar.get("high", close))
    low = float(bar.get("low", close))
    return max(0.0, (high - low) / close)
