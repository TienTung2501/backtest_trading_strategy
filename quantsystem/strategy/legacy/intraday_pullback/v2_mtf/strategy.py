from typing import Dict, Any, Optional
import numpy as np
import pandas as pd
from ...base import BaseStrategy, Signal, SignalType

class IntradayPullbackV2(BaseStrategy):
    """
    Intraday Pullback Multi-Timeframe Strategy (V2)
    Logic:
    - Base Trend Filter: Close > SMA(200) [Khung hiá»‡n táº¡i]
    - HTF Trend Filter: Close > SMA(800) [Äáº¡i diá»‡n cho MA 200 khung 4H/Daily] => Giáº£m rá»§i ro báº¯t nháº§m dao rÆ¡i.
    - Reversion Trigger: RSI(14) < [rsi_buy]
    - Risk Management:
      + Initial Stop Loss = Entry Price - (atr_multiplier_sl * ATR)
      + Take Profit = Entry Price + (atr_multiplier_tp * ATR)
      + [NEW] Trailing Stop: Dá»i SL lÃªn Ä‘iá»ƒm hÃ²a vá»‘n (Entry) khi giÃ¡ cháº¡y Ä‘Æ°á»£c 1 ATR.
    """

    def __init__(self,
                 ma_period: int = 200,
                 htf_multiplier: int = 4, # Há»‡ sá»‘ khung thá»i gian lá»›n (vÃ­ dá»¥ 1H -> 4H = 4)
                 rsi_period: int = 14,
                 rsi_buy: int = 30,
                 atr_period: int = 14,
                 atr_sl_mult: float = 2.0,
                 atr_tp_mult: float = 4.0):
        super().__init__()
        self.ma_period = ma_period
        self.htf_ma_period = ma_period * htf_multiplier
        self.rsi_period = rsi_period
        self.rsi_buy = rsi_buy
        self.atr_period = atr_period
        self.atr_sl_mult = atr_sl_mult
        self.atr_tp_mult = atr_tp_mult
        
        self.in_position = False
        self.entry_price = 0.0
        self.current_sl = 0.0
        self.current_tp = 0.0
        self.breakeven_triggered = False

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
        data['ma_base'] = self._calculate_sma(data, self.ma_period)
        data['ma_htf'] = self._calculate_sma(data, self.htf_ma_period)
        data['rsi_14'] = self._calculate_rsi(data, self.rsi_period)
        data['atr_14'] = self._calculate_atr(data, self.atr_period)
        return data

    def generate_signals(self, data: pd.DataFrame, idx: int) -> Optional[Signal]:
        if idx < max(self.htf_ma_period, self.rsi_period, self.atr_period):
            return None

        current_close = data['close'].iloc[idx]
        current_ma = data['ma_base'].iloc[idx]
        current_htf = data['ma_htf'].iloc[idx]
        prev_rsi = data['rsi_14'].iloc[idx-1]
        current_atr = data['atr_14'].iloc[idx]

        symbol = data.attrs.get('symbol', 'UNKNOWN')

        if self.in_position:
            # Trailing Stop: Náº¿u giÃ¡ cÃ³ lá»i tÆ°Æ¡ng Ä‘Æ°Æ¡ng 1.5 ATR, kÃ©o Stop Loss vá» Äiá»ƒm vÃ o lá»‡nh (Breakeven)
            if not self.breakeven_triggered and current_close >= self.entry_price + (1.5 * current_atr):
                self.current_sl = self.entry_price
                self.breakeven_triggered = True

            if current_close <= self.current_sl:
                self.in_position = False
                return Signal(
                    symbol=symbol,
                    timestamp=data.index[idx],
                    signal_type=SignalType.CLOSE,
                    price=self.current_sl,
                    reason="STOP_LOSS_OR_TRAIL"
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

        # Entry logic: Pháº£i cÃ³ xu hÆ°á»›ng lá»›n Ä‘á»“ng thuáº­n (Khung hiá»‡n táº¡i > MA200 VÃ€ Khung HTF > MA800)
        if current_close > current_ma and current_close > current_htf and prev_rsi < self.rsi_buy:
            self.entry_price = current_close
            self.current_sl = self.entry_price - (self.atr_sl_mult * current_atr)
            self.current_tp = self.entry_price + (self.atr_tp_mult * current_atr)
            
            self.in_position = True
            self.breakeven_triggered = False
            
            return Signal(
                symbol=symbol,
                timestamp=data.index[idx],
                signal_type=SignalType.LONG,
                price=self.entry_price,
                reason="RSI_PULLBACK_MTF",
                stop_loss=self.current_sl,
                take_profit=self.current_tp
            )

        return None


