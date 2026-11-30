"""Domain backtesting engine service."""

from __future__ import annotations

import logging
import math
import uuid
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Optional, Tuple

import pandas as pd

from quantsystem.config import BacktestConfig
from quantsystem.domain.entities import Position, PositionSide, Signal, SignalType, TradeRecord
from quantsystem.domain.services.backtest_result import BacktestResult
from quantsystem.domain.services.risk_engine import ThreeLayerRiskEngine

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
        self._strategy = strategy
        data = self._prepare_data(data)

        warmup = self.config.warmup_bars
        if warmup >= len(data):
            raise ValueError(f"Need {warmup} warmup bars, only have {len(data)}")

        if hasattr(strategy, "calculate_indicators"):
            indicators = strategy.calculate_indicators(data)
            for name, series in indicators.items():
                data[name] = series

        start_idx = warmup
        if self.config.trade_start_date is not None:
            trade_start = _align_timestamp(self.config.trade_start_date, data.index.tz)
            pos_idx = int(data.index.searchsorted(trade_start, side="left"))
            start_idx = max(warmup, pos_idx)
            if start_idx >= len(data):
                raise ValueError(
                    f"trade_start_date {trade_start.isoformat()} leaves no bars to trade"
                )

        total = len(data)
        opens = data["open"].to_numpy(dtype=float)
        highs = data["high"].to_numpy(dtype=float)
        lows = data["low"].to_numpy(dtype=float)
        closes = data["close"].to_numpy(dtype=float)
        timestamps = data.index
        utc_dates = timestamps.date if timestamps.tz is None else timestamps.tz_convert("UTC").date
        atr_arrays: Dict[str, Any] = {
            col: data[col].to_numpy(dtype=float)
            for col in ("atr_14", "atr")
            if col in data.columns
        }
        has_generate_signals = hasattr(strategy, "generate_signals")
        has_generate_signal = (not has_generate_signals) and hasattr(strategy, "generate_signal")

        for i in range(start_idx, total):
            if progress_callback and i % 1000 == 0:
                progress_callback(i, total)

            open_ = float(opens[i])
            high = float(highs[i])
            low = float(lows[i])
            close = float(closes[i])
            ts = timestamps[i]
            bar_range_pct = max(0.0, (high - low) / close) if close > 0.0 else 0.0

            if self._risk_engine is not None:
                self._risk_engine.on_new_bar(utc_dates[i], self._current_equity(open_))
            else:
                self._check_daily_reset(ts)
                if self._halted:
                    if self.positions:
                        reference_price = self._reference_price_ohlc(open_, high, low, close)
                        self._close_all_positions(
                            reference_price=reference_price,
                            ts=ts,
                            reason=self._halt_reason or "risk_halt",
                            signal_ts=ts,
                            signal_price=close,
                            bar_range_pct=bar_range_pct,
                        )
                    self._pending_signal = None
                    self._record_equity_close(ts, close)
                    continue

            # Execute signal from previous bar at current bar open/vwap.
            if self._uses_next_bar_execution() and self._pending_signal is not None:
                pending_signal, signal_ts, signal_price = self._pending_signal
                reference_price = self._reference_price_ohlc(open_, high, low, close)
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
                self._update_positions_ohlc(open_, high, low, close, ts, bar_range_pct)

            # End-of-bar monotonic trailing stop update (effective starting bar i + 1).
            if self.positions:
                self._update_trailing_stops_ohlc(high, low, i, atr_arrays, data)

            if self._halted:
                self._record_equity_close(ts, close)
                continue

            raw_signal = None
            if has_generate_signals:
                raw_signal = strategy.generate_signals(data, i)
            elif has_generate_signal:
                raw_signal = strategy.generate_signal(data.iloc[: i + 1], data.iloc[i])

            if raw_signal is not None:
                signal = self._normalize_signal(raw_signal, ts)
                signal_price = close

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

            self._record_equity_close(ts, close)
            if self._risk_engine is not None:
                self._risk_engine.on_equity_update(self.equity)

        if self._pending_signal is not None:
            self._dropped_pending_signals += 1
            self._pending_signal = None

        if self.positions:
            last_close = float(closes[-1])
            last_high = float(highs[-1])
            last_low = float(lows[-1])
            last_ts = timestamps[-1]
            last_range = max(0.0, (last_high - last_low) / last_close) if last_close > 0.0 else 0.0
            self._close_all_positions(
                reference_price=last_close,
                ts=last_ts,
                reason="end_of_backtest",
                signal_ts=last_ts,
                signal_price=last_close,
                bar_range_pct=last_range,
            )
            self._sync_terminal_equity_record(last_close)

        return self._build_result(strategy, data, start_idx=start_idx)

    def _reset(self) -> None:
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
        self._gap_rejected_signals: int = 0
        self._risk_rejected_signals: int = 0
        self._strategy: Any = None

        if self.config.risk_engine_config is not None:
            self._risk_engine: Optional[ThreeLayerRiskEngine] = ThreeLayerRiskEngine(
                config=self.config.risk_engine_config,
                initial_capital=self.config.initial_capital,
            )
        else:
            self._risk_engine = None

    def _prepare_data(self, data: pd.DataFrame) -> pd.DataFrame:
        data = data.copy()
        if not isinstance(data.index, pd.DatetimeIndex):
            data.index = pd.to_datetime(data.index)

        if data.index.tz is None and self.config.start_date.tzinfo is not None:
            data.index = data.index.tz_localize("UTC")
        elif data.index.tz is not None:
            data.index = data.index.tz_convert("UTC")

        data = data.sort_index()
        required = ["open", "high", "low", "close", "volume"]
        missing = [c for c in required if c not in data.columns]
        if missing:
            raise ValueError(f"Missing columns: {missing}")

        start_dt = _align_timestamp(self.config.start_date, data.index.tz)
        end_dt = _align_timestamp(self.config.end_date, data.index.tz)
        return data[(data.index >= start_dt) & (data.index <= end_dt)]

    def _check_daily_reset(self, ts: datetime) -> None:
        d = ts.date()
        if self._current_date != d:
            self._current_date = d
            self._daily_pnl = 0.0
            self._halted = False
            self._halt_reason = None

    def _uses_next_bar_execution(self) -> bool:
        return self.config.execution_mode in {"next_bar_open", "next_bar_vwap"}

    def _reference_price_ohlc(self, open_: float, high: float, low: float, close: float) -> float:
        if self.config.execution_mode == "next_bar_open":
            return open_
        if self.config.execution_mode == "next_bar_vwap":
            return (high + low + close) / 3.0
        return close

    def _reference_price_for_mode(self, bar: pd.Series) -> float:
        return self._reference_price_ohlc(
            float(bar["open"]), float(bar["high"]), float(bar["low"]), float(bar["close"])
        )

    def _current_equity(self, mark_price: float) -> float:
        unrealized = 0.0
        for pos in self.positions:
            if pos.is_long:
                unrealized += (mark_price - pos.entry_price) * pos.quantity
            else:
                unrealized += (pos.entry_price - mark_price) * pos.quantity
        return self.capital + unrealized

    def _update_positions(self, bar: pd.Series, ts: datetime, bar_range_pct: float) -> None:
        self._update_positions_ohlc(
            float(bar["open"]),
            float(bar["high"]),
            float(bar["low"]),
            float(bar["close"]),
            ts,
            bar_range_pct,
        )

    def _update_positions_ohlc(
        self,
        open_: float,
        high: float,
        low: float,
        close: float,
        ts: datetime,
        bar_range_pct: float,
    ) -> None:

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

            # Conservative intrabar invariant: ALWAYS evaluate Stop-Loss before Take-Profit.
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

            # Optional Partial Take-Profit + move SL to breakeven (effective next bar).
            if (
                pos.partial_tp_price is not None
                and not pos.partial_tp_done
                and 0.0 < pos.partial_tp_fraction < 1.0
            ):
                partial_tp = float(pos.partial_tp_price)
                partial_ref: Optional[float] = None
                if pos.is_long:
                    if open_ >= partial_tp:
                        partial_ref = open_
                    elif high >= partial_tp:
                        partial_ref = partial_tp
                else:
                    if open_ <= partial_tp:
                        partial_ref = open_
                    elif low <= partial_tp:
                        partial_ref = partial_tp

                if partial_ref is not None:
                    self._execute_partial_close(pos, partial_ref, bar_range_pct)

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

    def _execute_partial_close(self, pos: Position, reference_price: float, bar_range_pct: float) -> None:
        partial_qty = pos.quantity * pos.partial_tp_fraction
        if partial_qty <= 0.0 or partial_qty >= pos.quantity:
            return

        exit_price = self._slip(
            reference_price,
            is_buy=(pos.side == PositionSide.SHORT),
            bar_range_pct=bar_range_pct,
        )
        if pos.is_long:
            gross_pnl = (exit_price - pos.entry_price) * partial_qty
        else:
            gross_pnl = (pos.entry_price - exit_price) * partial_qty

        commission = self._commission(exit_price * partial_qty)
        net_pnl = gross_pnl - commission

        self.capital += net_pnl
        pos.realized_partial_pnl += net_pnl
        pos.realized_partial_commission += commission
        pos.quantity -= partial_qty
        pos.partial_tp_done = True

        if pos.move_sl_to_be_on_partial:
            if pos.is_long:
                if pos.current_stop_loss is None or pos.entry_price > pos.current_stop_loss:
                    pos.current_stop_loss = pos.entry_price
            else:
                if pos.current_stop_loss is None or pos.entry_price < pos.current_stop_loss:
                    pos.current_stop_loss = pos.entry_price

    def _update_trailing_stops_ohlc(
        self,
        high: float,
        low: float,
        bar_idx: int,
        atr_arrays: Dict[str, Any],
        data: pd.DataFrame,
    ) -> None:
        for pos in self.positions:
            if pos.trailing_atr_mult is None or pos.trailing_atr_mult <= 0.0:
                continue

            col = pos.trailing_atr_column
            arr = atr_arrays.get(col)
            if arr is None and col in data.columns:
                arr = data[col].to_numpy(dtype=float)
                atr_arrays[col] = arr
            if arr is None:
                arr = atr_arrays.get("atr")
            if arr is None:
                continue

            atr_val = float(arr[bar_idx])
            if not math.isfinite(atr_val) or atr_val <= 0.0:
                continue

            if pos.is_long:
                candidate = high - pos.trailing_atr_mult * atr_val
                if pos.current_stop_loss is None or candidate > pos.current_stop_loss:
                    pos.current_stop_loss = candidate
            else:
                candidate = low + pos.trailing_atr_mult * atr_val
                if pos.current_stop_loss is None or candidate < pos.current_stop_loss:
                    pos.current_stop_loss = candidate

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
    ) -> None:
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
            self._notify_signal_rejected(signal, "max_positions")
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
    ) -> None:
        # Layer 3 Risk Engine gate (Daily Circuit Breaker) — blocks new entries only.
        if self._risk_engine is not None:
            current_eq = self._current_equity(reference_price)
            allowed, reject_reason = self._risk_engine.can_open_position(current_eq)
            if not allowed:
                self._risk_rejected_signals += 1
                self._notify_signal_rejected(signal, reject_reason or "risk_blocked")
                return

        entry = self._slip(reference_price, is_buy=is_long, bar_range_pct=bar_range_pct)
        if entry <= 0:
            self._notify_signal_rejected(signal, "invalid_entry_price")
            return

        # Gap Protection: cancel signal if open or entry price already breached planned SL.
        if self.config.enable_gap_protection and signal.stop_loss is not None:
            sl_val = float(signal.stop_loss)
            if is_long and (reference_price <= sl_val or entry <= sl_val):
                self._gap_rejected_signals += 1
                self._notify_signal_rejected(signal, "gap_protection")
                return
            if (not is_long) and (reference_price >= sl_val or entry >= sl_val):
                self._gap_rejected_signals += 1
                self._notify_signal_rejected(signal, "gap_protection")
                return

        if self._risk_engine is not None:
            current_eq = self._current_equity(reference_price)
            risk_pct = self._risk_engine.compute_risk_pct(current_eq)
            if signal.stop_loss is not None:
                stop_dist = abs(entry - float(signal.stop_loss))
                if stop_dist > 0:
                    risk_amt = max(0.0, current_eq) * max(0.0, risk_pct)
                    size = risk_amt / stop_dist
                else:
                    size = (max(0.0, current_eq) * self.config.max_position_size) / entry
            else:
                size = (max(0.0, current_eq) * self.config.max_position_size) / entry

            notional_limit = max(0.0, current_eq) * self.config.max_leverage
        else:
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
            self._notify_signal_rejected(signal, "zero_size")
            return

        commission = self._commission(entry * size)
        self.capital -= commission

        initial_risk_dollars = 0.0
        if signal.stop_loss is not None:
            initial_risk_dollars = abs(entry - float(signal.stop_loss)) * size

        meta = signal.metadata if isinstance(signal.metadata, dict) else {}
        partial_tp_fraction = float(meta.get("partial_tp_fraction", 0.0) or 0.0)
        partial_tp_price: Optional[float] = None
        if meta.get("partial_tp_price") is not None:
            partial_tp_price = float(meta["partial_tp_price"])
        elif meta.get("partial_tp_r") is not None and signal.stop_loss is not None:
            partial_r = float(meta["partial_tp_r"])
            stop_dist = abs(entry - float(signal.stop_loss))
            if partial_r > 0 and stop_dist > 0:
                partial_tp_price = entry + partial_r * stop_dist if is_long else entry - partial_r * stop_dist

        move_sl_to_be = bool(meta.get("move_sl_to_be_on_partial", False))
        trailing_atr_mult = (
            float(meta["trailing_atr_mult"])
            if meta.get("trailing_atr_mult") is not None
            else None
        )
        trailing_atr_column = str(meta.get("atr_column", "atr_14"))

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
            initial_quantity=size,
            initial_risk_dollars=initial_risk_dollars,
            entry_commission=commission,
            partial_tp_price=partial_tp_price,
            partial_tp_fraction=partial_tp_fraction,
            move_sl_to_be_on_partial=move_sl_to_be,
            trailing_atr_mult=trailing_atr_mult,
            trailing_atr_column=trailing_atr_column,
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
            initial_risk_dollars=initial_risk_dollars if initial_risk_dollars > 0 else None,
            commission=commission,
            position_id=position_id,
            entry_signal_time=signal_ts,
            entry_signal_price=signal_price,
            entry_reference_price=reference_price,
            execution_mode=self.config.execution_mode,
            metadata=dict(meta),
        )
        self.trades.append(trade)
        self._open_trades[position_id] = trade
        self._notify_position_opened(signal, position, ts)

    def _close_position(
        self,
        position: Position,
        reference_price: float,
        ts: datetime,
        reason: str,
        signal_ts: Optional[datetime],
        signal_price: Optional[float],
        bar_range_pct: float,
    ) -> None:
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

        exit_commission = self._commission(exit_price * position.quantity)
        leg_net_pnl = gross_pnl - exit_commission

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
            self.capital += leg_net_pnl
            return

        use_net_accounting = self.config.use_net_r_multiple or (self._risk_engine is not None)
        if use_net_accounting:
            total_net_pnl = position.realized_partial_pnl + leg_net_pnl - position.entry_commission
            denom_risk = position.initial_risk_dollars
            if denom_risk <= 0.0 and position.initial_stop_loss is not None:
                denom_risk = abs(position.entry_price - position.initial_stop_loss) * position.initial_quantity
            r_multiple = (total_net_pnl / denom_risk) if denom_risk > 0.0 else 0.0
            reported_pnl = total_net_pnl
            init_notional = position.entry_price * position.initial_quantity
            pnl_percent = (total_net_pnl / init_notional) if init_notional > 0.0 else 0.0
            total_commission = position.entry_commission + position.realized_partial_commission + exit_commission
        else:
            reported_pnl = position.realized_partial_pnl + leg_net_pnl
            r_multiple = 0.0
            if position.initial_stop_loss is not None:
                init_risk = abs(position.entry_price - position.initial_stop_loss)
                if init_risk > 0:
                    r_multiple = gross_pnl / (init_risk * position.quantity)
            init_notional = position.entry_price * position.initial_quantity
            pnl_percent = (reported_pnl / init_notional) if init_notional > 0.0 else 0.0
            total_commission = trade.commission + position.realized_partial_commission + exit_commission

        trade.exit_time = ts
        trade.exit_price = exit_price
        trade.exit_reason = reason
        trade.final_stop_loss = position.current_stop_loss
        trade.pnl = reported_pnl
        trade.pnl_percent = pnl_percent
        trade.r_multiple = r_multiple
        trade.mae = position.max_adverse_excursion
        trade.mfe = position.max_favorable_excursion
        trade.commission = total_commission
        trade.bars_held = position.metadata.get("bars_held", 0)
        trade.exit_signal_time = signal_ts
        trade.exit_signal_price = signal_price
        trade.exit_reference_price = reference_price

        self.capital += leg_net_pnl
        self.positions.remove(position)

        if self._risk_engine is not None:
            self._risk_engine.on_trade_closed(
                r_net=trade.r_multiple,
                current_equity=self._current_equity(exit_price),
            )
        else:
            self._daily_pnl += leg_net_pnl

            if self._daily_pnl < -self.config.daily_loss_limit * self.config.initial_capital:
                self._halted = True
                self._halt_reason = "halt_daily_loss_limit"

            if self.capital < self.config.initial_capital * (1 - self.config.max_drawdown):
                self._halted = True
                self._halt_reason = "halt_max_drawdown"

    def _close_all_positions(
        self,
        reference_price: float,
        ts: datetime,
        reason: str,
        signal_ts: Optional[datetime],
        signal_price: Optional[float],
        bar_range_pct: float,
    ) -> None:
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

    def _notify_signal_rejected(self, signal: Signal, reason: str) -> None:
        if self._strategy is not None and hasattr(self._strategy, "on_signal_rejected"):
            self._strategy.on_signal_rejected(signal=signal, reason=reason)

    def _notify_position_opened(self, signal: Signal, position: Position, ts: datetime) -> None:
        if self._strategy is not None and hasattr(self._strategy, "on_position_opened"):
            self._strategy.on_position_opened(signal=signal, position=position, ts=ts)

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
        half_spread = max(0.0, self.config.spread_rate) * 0.5
        total_rate = slip_rate + half_spread
        return price * (1.0 + total_rate) if is_buy else price * (1.0 - total_rate)

    def _record_equity(self, ts: datetime, bar: pd.Series) -> None:
        self._record_equity_close(ts, float(bar["close"]))

    def _record_equity_close(self, ts: datetime, close: float) -> None:
        eq = self._current_equity(close)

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

    def _sync_terminal_equity_record(self, mark_price: float) -> None:
        """Synchronize the final equity ledger entry after end-of-backtest liquidation."""
        eq = self._current_equity(mark_price)
        self.equity = eq

        if not self.equity_history:
            self._hwm = max(self._hwm, eq)
            return

        prior_hwm = (
            float(self.equity_history[-2]["high_water_mark"])
            if len(self.equity_history) >= 2
            else float(self.config.initial_capital)
        )
        self._hwm = max(prior_hwm, eq)
        dd = (eq - self._hwm) / self._hwm if self._hwm > 0.0 else 0.0

        last_entry = self.equity_history[-1]
        last_entry["equity"] = eq
        last_entry["capital"] = self.capital
        last_entry["drawdown"] = dd
        last_entry["high_water_mark"] = self._hwm
        last_entry["open_positions"] = len(self.positions)

    def _build_result(self, strategy: Any, data: pd.DataFrame, start_idx: int = 0) -> BacktestResult:
        eq_df = pd.DataFrame(self.equity_history)
        equity_curve = drawdown_curve = None
        if not eq_df.empty:
            eq_df.set_index("time", inplace=True)
            equity_curve = eq_df["equity"]
            drawdown_curve = eq_df["drawdown"]

        strategy_diagnostics: Dict[str, Any] = {}
        get_diagnostics = getattr(strategy, "get_diagnostics", None)
        if callable(get_diagnostics):
            raw_diagnostics = get_diagnostics()
            if isinstance(raw_diagnostics, dict):
                strategy_diagnostics = dict(raw_diagnostics)

        start = data.index[start_idx] if self.config.trade_start_date is not None else data.index[0]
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
            strategy_diagnostics=strategy_diagnostics,
        )


def _bar_range_pct(bar: pd.Series) -> float:
    close = float(bar.get("close", 0.0))
    if close <= 0:
        return 0.0
    high = float(bar.get("high", close))
    low = float(bar.get("low", close))
    return max(0.0, (high - low) / close)


def _align_timestamp(dt: datetime, target_tz: Any) -> pd.Timestamp:
    ts = pd.Timestamp(dt)
    if target_tz is None:
        if ts.tzinfo is not None:
            return ts.tz_convert("UTC").tz_localize(None)
        return ts
    if ts.tzinfo is None:
        return ts.tz_localize(timezone.utc).tz_convert(target_tz)
    return ts.tz_convert(target_tz)
