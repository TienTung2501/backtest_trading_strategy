from typing import Dict, Any, Optional
import numpy as np
import pandas as pd
from ...base import BaseStrategy, Signal, SignalType

class IntradayPullbackV1(BaseStrategy):
    """
    Intraday Pullback Strategy (V1)
    Logic:
    - Trend Filter: Close > SMA(200)
    - Reversion Trigger: RSI(14) < [rsi_buy]
    - Risk Management:
      + Stop Loss = Entry Price - (atr_multiplier_sl * ATR)
      + Take Profit = Entry Price + (atr_multiplier_tp * ATR)
    """

    def __init__(self,
                 ma_period: int = 200,
                 rsi_period: int = 14,
                 rsi_buy: int = 30,
                 atr_period: int = 14,
                 atr_sl_mult: float = 2.0,
                 atr_tp_mult: float = 4.0):
        super().__init__()
        self.ma_period = ma_period
        self.rsi_period = rsi_period
        self.rsi_buy = rsi_buy
        self.atr_period = atr_period
        self.atr_sl_mult = atr_sl_mult
        self.atr_tp_mult = atr_tp_mult
        
        self.in_position = False
        self.entry_price = 0.0
        self.current_sl = 0.0
        self.current_tp = 0.0

    def _calculate_sma(self, data: pd.DataFrame, period: int) -> pd.Series:
        return data['close'].rolling(window=period).mean()

    def _calculate_rsi(self, data: pd.DataFrame, period: int) -> pd.Series:
        delta = data['close'].diff()
        gain = (delta.where(delta > 0, 0)).rolling(window=period).mean()
        loss = (-delta.where(delta < 0, 0)).rolling(window=period).mean()
        rs = gain / loss
        return 100 - (100 / (1 + rs))

    def _calculate_atr(self, data: pd.DataFrame, period: int) -> pd.Series:
        high_low = data['high'] - data['low']
        high_close = np.abs(data['high'] - data['close'].shift())
        low_close = np.abs(data['low'] - data['close'].shift())

        ranges = pd.concat([high_low, high_close, low_close], axis=1)
        true_range = np.max(ranges, axis=1)
        return true_range.rolling(window=period).mean()

    def calculate_indicators(self, data: pd.DataFrame) -> pd.DataFrame:
        data = data.copy()
        data['ma_200'] = self._calculate_sma(data, self.ma_period)
        data['rsi_14'] = self._calculate_rsi(data, self.rsi_period)
        data['atr_14'] = self._calculate_atr(data, self.atr_period)
        return data

    def generate_signals(self, data: pd.DataFrame, idx: int) -> Optional[Signal]:
        
        if idx < max(self.ma_period, self.rsi_period, self.atr_period):
            return None

        current_close = data['close'].iloc[idx]
        current_ma = data['ma_200'].iloc[idx]
        prev_rsi = data['rsi_14'].iloc[idx-1]
        current_atr = data['atr_14'].iloc[idx]

        symbol = data.attrs.get('symbol', 'UNKNOWN')

        if self.in_position:
            if current_close <= self.current_sl:
                self.in_position = False
                return Signal(
                    symbol=symbol,
                    timestamp=data.index[idx],
                    signal_type=SignalType.CLOSE,
                    price=self.current_sl,
                    reason="STOP_LOSS"
                )
            elif current_close >= self.current_tp:
                self.in_position = False
                return Signal(
                    symbol=symbol,
                    timestamp=data.index[idx],
                    signal_type=SignalType.CLOSE,
                    price=self.current_tp,
                    reason="TAKE_PROFIT"
                )
            return None

        # Entry logic
        if current_close > current_ma and prev_rsi < self.rsi_buy:
            self.entry_price = current_close
            self.current_sl = self.entry_price - (self.atr_sl_mult * current_atr)
            self.current_tp = self.entry_price + (self.atr_tp_mult * current_atr)
            
            self.in_position = True
            
            return Signal(
                symbol=symbol,
                timestamp=data.index[idx],
                signal_type=SignalType.LONG,
                price=self.entry_price,
                reason="RSI_PULLBACK_ATR",
                stop_loss=self.current_sl,
                take_profit=self.current_tp
            )

        return None


