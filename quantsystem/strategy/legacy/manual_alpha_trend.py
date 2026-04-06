import pandas as pd
from typing import Dict, Optional, Any

from .base import BaseStrategy, Signal, SignalType


class ManualAlphaTrend(BaseStrategy):
    """
    Simple manual-friendly trend strategy for crypto.

    Core logic:
    1) Trade with major trend (EMA200)
    2) Enter on fresh breakout (Donchian 20)
    3) Exit on trend weakness (Donchian 10 breakdown / below EMA200)
    4) Hard risk via ATR stop + fixed R:R take-profit
    """

    default_params: Dict[str, Any] = {
        "ema_trend": 200,
        "donchian_entry": 20,
        "atr_period": 14,
        "atr_stop_mult": 2.0,
        "rr_target": 2.0,
        "min_atr_pct": 0.004,
        "max_atr_pct": 0.06,
        "risk_per_trade": 0.004,
        "allow_long": True,
        "allow_short": True,
        "debug_signals": True,
    }

    def calculate_indicators(self, data: pd.DataFrame) -> Dict[str, pd.Series]:
        close = data["close"]
        high = data["high"]
        low = data["low"]

        ema_trend = close.ewm(span=self.params["ema_trend"], adjust=False).mean()

        entry_high = high.rolling(self.params["donchian_entry"]).max()
        entry_low = low.rolling(self.params["donchian_entry"]).min()

        tr1 = high - low
        tr2 = (high - close.shift(1)).abs()
        tr3 = (low - close.shift(1)).abs()
        tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
        atr = tr.rolling(self.params["atr_period"]).mean()
        atr_pct = atr / close

        return {
            "ema_trend": ema_trend,
            "entry_high": entry_high,
            "entry_low": entry_low,
            "atr": atr,
            "atr_pct": atr_pct,
        }

    def generate_signals(self, data: pd.DataFrame, idx: int) -> Optional[Signal]:
        warmup = max(self.params["ema_trend"], self.params["donchian_entry"], self.params["atr_period"]) + 5
        if idx < warmup:
            return None

        close = data["close"].iloc[idx]
        high = data["high"].iloc[idx]
        low = data["low"].iloc[idx]
        ema_trend = data["ema_trend"].iloc[idx]
        prev_entry_high = data["entry_high"].iloc[idx - 1]
        prev_entry_low = data["entry_low"].iloc[idx - 1]
        atr = data["atr"].iloc[idx]
        atr_pct = data["atr_pct"].iloc[idx]

        if pd.isna(ema_trend) or pd.isna(prev_entry_high) or pd.isna(prev_entry_low) or pd.isna(atr):
            return None

        # Volatility regime filter
        if atr_pct < self.params["min_atr_pct"] or atr_pct > self.params["max_atr_pct"]:
            return None

        symbol = data.attrs.get("symbol", "ASSET")
        ts = data.index[idx]

        # Long breakout
        if self.params["allow_long"] and close > ema_trend and high > prev_entry_high:
            stop_loss = close - atr * self.params["atr_stop_mult"]
            risk_dist = max(close - stop_loss, close * 0.002)
            take_profit = close + risk_dist * self.params["rr_target"]

            return Signal(
                signal_type=SignalType.LONG,
                symbol=symbol,
                timestamp=ts,
                price=close,
                stop_loss=stop_loss,
                take_profit=take_profit,
                risk_pct=self.params["risk_per_trade"],
                reason="Trend breakout",
            )

        # Short breakdown
        if self.params["allow_short"] and close < ema_trend and low < prev_entry_low:
            stop_loss = close + atr * self.params["atr_stop_mult"]
            risk_dist = max(stop_loss - close, close * 0.002)
            take_profit = close - risk_dist * self.params["rr_target"]

            return Signal(
                signal_type=SignalType.SHORT,
                symbol=symbol,
                timestamp=ts,
                price=close,
                stop_loss=stop_loss,
                take_profit=take_profit,
                risk_pct=self.params["risk_per_trade"],
                reason="Trend breakdown",
            )

        return None


class ManualAlphaTrendV2(BaseStrategy):
    """
    ManualAlphaTrendV2: trend-following breakout strategy (manual-friendly).

    Core logic:
    1) Trend filter via EMA200
    2) Entry on Donchian breakout (20), using previous-bar channel values
    3) Exit on Donchian 10 opposite break (previous-bar values)
    4) ATR-based stop loss, optional fixed take-profit
    5) Volatility filter via ATR(14)/close
    """

    default_params: Dict[str, Any] = {
        "ema_trend": 200,
        "donchian_entry": 20,
        "donchian_exit": 10,
        "atr_period": 14,
        "atr_stop_mult": 2.0,
        "rr_target": 2.0,
        "use_fixed_take_profit": False,
        "min_atr_pct": 0.004,
        "max_atr_pct": 0.06,
        "risk_per_trade": 0.004,
        "allow_long": True,
        "allow_short": True,
    }

    def calculate_indicators(self, data: pd.DataFrame) -> Dict[str, pd.Series]:
        close = data["close"]
        high = data["high"]
        low = data["low"]

        ema_trend = close.ewm(span=self.params["ema_trend"], adjust=False).mean()

        entry_high = high.rolling(self.params["donchian_entry"]).max()
        entry_low = low.rolling(self.params["donchian_entry"]).min()

        exit_high = high.rolling(self.params["donchian_exit"]).max()
        exit_low = low.rolling(self.params["donchian_exit"]).min()

        tr1 = high - low
        tr2 = (high - close.shift(1)).abs()
        tr3 = (low - close.shift(1)).abs()
        tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
        atr = tr.rolling(self.params["atr_period"]).mean()
        atr_pct = atr / close

        return {
            "ema_trend": ema_trend,
            "entry_high": entry_high,
            "entry_low": entry_low,
            "exit_high": exit_high,
            "exit_low": exit_low,
            "atr": atr,
            "atr_pct": atr_pct,
        }

    def _debug_print(
        self,
        ts,
        symbol: str,
        signal_type: SignalType,
        entry_price: float,
        stop_loss: Optional[float],
        atr: float,
        atr_pct: float,
        ema_value: float,
        breakout_level: float,
    ) -> None:
        if not self.params.get("debug_signals", True):
            return
        date_str = str(ts.date()) if hasattr(ts, "date") else str(ts)
        sl_text = f"{stop_loss:.6f}" if stop_loss is not None else "NA"
        print(
            f"[{date_str}] {symbol} {signal_type.name} | "
            f"Entry: {entry_price:.6f} | "
            f"SL: {sl_text} | "
            f"ATR: {atr:.6f} | "
            f"ATR%: {atr_pct:.6f} | "
            f"EMA200: {ema_value:.6f} | "
            f"Breakout: {breakout_level:.6f}"
        )

    def generate_signals(self, data: pd.DataFrame, idx: int) -> Optional[Signal]:
        warmup = (
            max(
                self.params["ema_trend"],
                self.params["donchian_entry"],
                self.params["donchian_exit"],
                self.params["atr_period"],
            )
            + 5
        )
        if idx < warmup:
            return None

        close = data["close"].iloc[idx]
        high = data["high"].iloc[idx]
        low = data["low"].iloc[idx]
        ema_trend = data["ema_trend"].iloc[idx]

        prev_entry_high = data["entry_high"].iloc[idx - 1]
        prev_entry_low = data["entry_low"].iloc[idx - 1]
        prev_exit_high = data["exit_high"].iloc[idx - 1]
        prev_exit_low = data["exit_low"].iloc[idx - 1]

        atr = data["atr"].iloc[idx]
        atr_pct = data["atr_pct"].iloc[idx]

        if (
            pd.isna(ema_trend)
            or pd.isna(prev_entry_high)
            or pd.isna(prev_entry_low)
            or pd.isna(prev_exit_high)
            or pd.isna(prev_exit_low)
            or pd.isna(atr)
            or pd.isna(atr_pct)
        ):
            return None

        if atr_pct < self.params["min_atr_pct"] or atr_pct > self.params["max_atr_pct"]:
            return None

        symbol = data.attrs.get("symbol", "ASSET")
        ts = data.index[idx]

        if self.params["allow_long"] and close > ema_trend and high > prev_entry_high:
            stop_loss = close - atr * self.params["atr_stop_mult"]
            risk_dist = max(close - stop_loss, close * 0.002)
            take_profit = (
                close + risk_dist * self.params["rr_target"]
                if self.params["use_fixed_take_profit"]
                else None
            )

            self._debug_print(
                ts=ts,
                symbol=symbol,
                signal_type=SignalType.LONG,
                entry_price=close,
                stop_loss=stop_loss,
                atr=atr,
                atr_pct=atr_pct,
                ema_value=ema_trend,
                breakout_level=prev_entry_high,
            )

            return Signal(
                signal_type=SignalType.LONG,
                symbol=symbol,
                timestamp=ts,
                price=close,
                stop_loss=stop_loss,
                take_profit=take_profit,
                risk_pct=self.params["risk_per_trade"],
                reason="Long entry: Donchian20 breakout",
            )

        if self.params["allow_short"] and close < ema_trend and low < prev_entry_low:
            stop_loss = close + atr * self.params["atr_stop_mult"]
            risk_dist = max(stop_loss - close, close * 0.002)
            take_profit = (
                close - risk_dist * self.params["rr_target"]
                if self.params["use_fixed_take_profit"]
                else None
            )

            self._debug_print(
                ts=ts,
                symbol=symbol,
                signal_type=SignalType.SHORT,
                entry_price=close,
                stop_loss=stop_loss,
                atr=atr,
                atr_pct=atr_pct,
                ema_value=ema_trend,
                breakout_level=prev_entry_low,
            )

            return Signal(
                signal_type=SignalType.SHORT,
                symbol=symbol,
                timestamp=ts,
                price=close,
                stop_loss=stop_loss,
                take_profit=take_profit,
                risk_pct=self.params["risk_per_trade"],
                reason="Short entry: Donchian20 breakdown",
            )

        if self.params["allow_long"] and low < prev_exit_low:
            self._debug_print(
                ts=ts,
                symbol=symbol,
                signal_type=SignalType.CLOSE,
                entry_price=close,
                stop_loss=None,
                atr=atr,
                atr_pct=atr_pct,
                ema_value=ema_trend,
                breakout_level=prev_exit_low,
            )
            return Signal(
                signal_type=SignalType.CLOSE,
                symbol=symbol,
                timestamp=ts,
                price=close,
                reason="Long exit: Donchian10 breakdown",
            )

        if self.params["allow_short"] and high > prev_exit_high:
            self._debug_print(
                ts=ts,
                symbol=symbol,
                signal_type=SignalType.CLOSE,
                entry_price=close,
                stop_loss=None,
                atr=atr,
                atr_pct=atr_pct,
                ema_value=ema_trend,
                breakout_level=prev_exit_high,
            )
            return Signal(
                signal_type=SignalType.CLOSE,
                symbol=symbol,
                timestamp=ts,
                price=close,
                reason="Short exit: Donchian10 breakout",
            )

        return None


