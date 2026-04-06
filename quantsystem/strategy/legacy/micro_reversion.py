"""
5-Minute Strategy Research on BTC.

Iteration History (all on 5m BTC, 0.075% comm + 0.02% slip):
    V1: MR RSI+BB, TP=BB mid, SL=1.5 ATR â†’ 247 trades, PF 0.26, -48.85%
    V2: Confirmed reversion, static TP â†’ 509 trades, PF 0.02, -76.64%
    V3: MR + wider SL(3ATR) + time exit â†’ 596 trades, PF 0.51, -56.85%
    V4: BB squeeze breakout â†’ 808 trades, PF 0.26, -79%
    V5: MR entry + trailing exit â†’ 580 trades, PF 0.42, -63.74%
    V6: EMA cross trend follow â†’ 869 trades, PF 0.51, -74.76%
    V7: Long-only bull regime + EMA trailing â†’ PHANTOM PROFITS (engine bug)
    V7b: V7 fixed (no SL above entry) â†’ 1027 trades, PF 0.53, -77%
    V8: TP at EMA(100) + min_rr=0.5 â†’ 844 trades, PF 0.80, -60%
    V8a: TP at EMA(100) + min_rr=1.0 â†’ 534 trades, PF 0.84, -41%

    Insights:
    - Mean reversion entries ARE good (TP at EMA hits 98-100%)
    - SL is the MAIN destroyer: 50% of trades hit SL before reaching TP
    - On 5m, intra-bar spikes trigger SL converting winnersâ†’losers
    - Need to ELIMINATE the SL exit as a regular exit mechanism
    - Use time-based exit: hold N bars, let mean reversion work

    V9 â€” TIME-BASED EXIT WITH DISASTER STOP ONLY
    Core insight: price reverts from oversold within 20-40 bars.
    Don't let a tight SL cut winners. Use time as the exit, not price.
    1. LONG ONLY in bull regime (EMA100 > EMA500)
    2. Buy deep dips: RSI(8)<25, close<BB lower, close>open
    3. Disaster SL: 5*ATR (very wide, rarely hit)
    4. TP: EMA(100) at entry time (reversion target)
    5. Time exit: close after 30 bars if TP not hit
    6. Position sized to disaster SL (small positions â†’ low cost)
"""

import pandas as pd
import numpy as np
from typing import Dict, Optional, Any

from .base import BaseStrategy, Signal, SignalType


class MicroReversion(BaseStrategy):
    """
    V9 â€” Time-Based Exit with Disaster Stop.
    Buy deep dips in bull regime, exit after N bars or at EMA target.
    """

    default_params: Dict[str, Any] = {
        # Trend / Regime
        "fast_trend": 100,           # TP target reference
        "slow_trend": 500,           # Regime filter

        # Bollinger Bands (entry)
        "bb_period": 20,
        "bb_std": 2.0,

        # RSI (entry)
        "rsi_period": 8,
        "rsi_oversold": 30,

        # Risk
        "atr_period": 20,
        "atr_stop_mult": 3.0,        # Standard SL
        "risk_per_trade": 0.005,
        "min_rr_ratio": 1.0,         # Min TP/SL ratio

        # Position management
        "max_hold_bars": 200,         # Hold up to ~16 hours
        "cooldown_bars": 6,
    }

    def _init_strategy(self):
        self._last_signal_bar = -999
        self._in_position = False
        self._entry_bar = 0
        self._entry_price = 0.0
        self._current_sl = 0.0
        self._current_tp = 0.0

    def calculate_indicators(self, data: pd.DataFrame) -> Dict[str, pd.Series]:
        close = data["close"]
        high = data["high"]
        low = data["low"]

        # Trend EMAs
        fast_trend = close.ewm(span=self.params["fast_trend"], adjust=False).mean()
        slow_trend = close.ewm(span=self.params["slow_trend"], adjust=False).mean()

        # Bollinger Bands
        bb_mid = close.rolling(self.params["bb_period"]).mean()
        bb_std_val = close.rolling(self.params["bb_period"]).std()
        bb_lower = bb_mid - self.params["bb_std"] * bb_std_val

        # RSI
        rsi = self._compute_rsi(close, self.params["rsi_period"])

        # ATR
        tr1 = high - low
        tr2 = (high - close.shift(1)).abs()
        tr3 = (low - close.shift(1)).abs()
        tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
        atr = tr.rolling(self.params["atr_period"]).mean()

        # EMA slope: normalized rate of change over 10 bars
        ema_slope = (fast_trend - fast_trend.shift(10)) / (atr * 10).replace(0, np.nan)

        # Volume ratio: current vs average (for volume filter)
        if "volume" in data.columns:
            vol = data["volume"]
            vol_ma = vol.rolling(50).mean()
            vol_ratio = vol / vol_ma.replace(0, np.nan)
        else:
            vol_ratio = pd.Series(1.0, index=data.index)

        return {
            "fast_trend": fast_trend,
            "slow_trend": slow_trend,
            "bb_lower": bb_lower,
            "bb_mid": bb_mid,
            "rsi": rsi,
            "atr": atr,
            "ema_slope": ema_slope,
            "vol_ratio": vol_ratio,
        }

    def _compute_rsi(self, close: pd.Series, period: int) -> pd.Series:
        delta = close.diff()
        gain = delta.where(delta > 0, 0.0)
        loss = (-delta).where(delta < 0, 0.0)
        avg_gain = gain.ewm(alpha=1/period, min_periods=period, adjust=False).mean()
        avg_loss = loss.ewm(alpha=1/period, min_periods=period, adjust=False).mean()
        rs = avg_gain / avg_loss.replace(0, np.nan)
        return 100 - (100 / (1 + rs))

    def generate_signals(self, data: pd.DataFrame, idx: int) -> Optional[Signal]:
        warmup = self.params["slow_trend"] + 20
        if idx < warmup:
            return None

        close = data["close"].iloc[idx]
        open_ = data["open"].iloc[idx]
        atr = data["atr"].iloc[idx]
        fast_trend = data["fast_trend"].iloc[idx]
        slow_trend = data["slow_trend"].iloc[idx]
        bb_lower = data["bb_lower"].iloc[idx]
        bb_mid = data["bb_mid"].iloc[idx]
        rsi = data["rsi"].iloc[idx]
        ema_slope = data["ema_slope"].iloc[idx]
        vol_ratio = data["vol_ratio"].iloc[idx]

        if pd.isna(atr) or pd.isna(rsi) or atr <= 0:
            return None

        symbol = data.attrs.get("symbol", "ASSET")
        ts = data.index[idx]

        # â”€â”€ POSITION MANAGEMENT â”€â”€
        if self._in_position:
            bars_held = idx - self._entry_bar

            # Sync: check if engine closed us (SL or TP hit)
            prev_low = data["low"].iloc[idx - 1]
            prev_high = data["high"].iloc[idx - 1]
            if prev_low <= self._current_sl or prev_high >= self._current_tp:
                self._in_position = False
                return None

            # Time exit: mean reversion should happen within N bars
            if bars_held >= self.params["max_hold_bars"]:
                self._in_position = False
                return Signal(
                    signal_type=SignalType.CLOSE,
                    symbol=symbol, timestamp=ts, price=close,
                    reason="time_exit",
                )

            return None

        # â”€â”€ COOLDOWN â”€â”€
        if idx - self._last_signal_bar < self.params["cooldown_bars"]:
            return None

        # â”€â”€ BULL REGIME CHECK â”€â”€
        if fast_trend <= slow_trend:
            return None  # Not in bull regime

        # â”€â”€ LONG ENTRY (dip-buy in bull regime) â”€â”€
        if (close > fast_trend * 0.97
                and rsi < self.params["rsi_oversold"]
                and close < bb_lower
                and close > open_
                and (pd.isna(vol_ratio) or vol_ratio < 1.5)):

            stop_loss = close - atr * self.params["atr_stop_mult"]
            take_profit = fast_trend  # TP at EMA(100) â€” mean reversion target

            # R:R filter
            sl_dist = close - stop_loss
            tp_dist = take_profit - close
            if sl_dist <= 0 or tp_dist / sl_dist < self.params["min_rr_ratio"]:
                return None

            self._in_position = True
            self._entry_bar = idx
            self._entry_price = close
            self._current_sl = stop_loss
            self._current_tp = take_profit
            self._last_signal_bar = idx

            return Signal(
                signal_type=SignalType.LONG,
                symbol=symbol, timestamp=ts, price=close,
                stop_loss=stop_loss,
                take_profit=take_profit,
                risk_pct=self.params["risk_per_trade"],
                reason="bull_dip_buy",
            )

        return None


