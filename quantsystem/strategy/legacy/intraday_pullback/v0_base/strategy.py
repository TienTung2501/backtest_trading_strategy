import pandas as pd
import numpy as np
from datetime import datetime

from ...base import BaseStrategy, Signal, SignalType

class UpdateStopType:
    name = 'UPDATE_STOP'
    value = 'update_stop'

def calculate_rsi(series: pd.Series, period: int = 14) -> pd.Series:
    delta = series.diff()
    gain = (delta.where(delta > 0, 0)).rolling(window=period).mean()
    loss = (-delta.where(delta < 0, 0)).rolling(window=period).mean()
    rs = gain / loss.replace(0, 1e-10)
    return 100 - (100 / (1 + rs))

class IntradayPullbackV0(BaseStrategy):
    """
    Intraday Pullback Strategy (v0_base) cho khung 1H/4H
    
    Ã tÆ°á»Ÿng:
    - Giao dá»‹ch tháº­n trá»ng vÃ  nhanh dá»±a trÃªn Ä‘á»™ lá»‡ch chuáº©n (Mean Reversion / Pullback).
    - Trend lá»›n (MA 200) hÆ°á»›ng lÃªn.
    - Chá»‰ nháº­p Pullback sÃ¢u (RSI < 30) trong lÃ²ng trend tÄƒng Ä‘á»ƒ mua.
    - Cáº¯t lá»— dá»±a vÃ o % cá»‘ Ä‘á»‹nh (Trailing Stop) hoáº·c ATR (hiá»‡n táº¡i test cá»‘ Ä‘á»‹nh).
    - ThoÃ¡t ra khi RSI há»“i phá»¥c > 70 (Overbought).
    """
    def __init__(self, params=None):
        super().__init__(params)
        self.regime_period = self.params.get('regime_period', 200)
        self.rsi_period = self.params.get('rsi_period', 14)
        self.rsi_buy = self.params.get('rsi_buy', 30)
        self.rsi_sell = self.params.get('rsi_sell', 70)
        # 1.5% stop loss (ráº¥t há»£p cho intraday)
        self.stop_loss_pct = self.params.get('stop_loss_pct', 0.015) 

    def calculate_indicators(self, data: pd.DataFrame) -> dict:
        close = data['close']
        high = data['high']
        low = data['low']

        indicators = {}
        # Lá»c trend (shift 1 Ä‘á»ƒ trÃ¡nh nhÃ¬n trá»™m tÆ°Æ¡ng lai)
        indicators['regime_ma'] = close.rolling(self.regime_period).mean().shift(1)
        # TÃ­nh RSI
        rsi_raw = calculate_rsi(close, self.rsi_period)
        indicators['rsi'] = rsi_raw.shift(1)
        
        return indicators

    def generate_signals(self, data: pd.DataFrame, idx: int) -> Signal:
        if idx < self.regime_period:
            return None
            
        current_bar = data.iloc[idx]
        close = current_bar['close']
        
        prev_ma = current_bar['regime_ma']
        prev_rsi = current_bar['rsi']
        
        if pd.isna(prev_ma) or pd.isna(prev_rsi):
            return None

        # SIGNAL 1: Pullback mua (giÃ¡ náº±m trÃªn MA200 nhÆ°ng bá»‹ nÃ©n vÃ¬ RSI < 30 do oversold cá»¥c bá»™)
        if current_bar['open'] > prev_ma and prev_rsi < self.rsi_buy:
            stop_loss_price = close * (1 - self.stop_loss_pct)
            return Signal(
                signal_type=SignalType.LONG,
                symbol=data.attrs.get('symbol', 'ASSET'),
                timestamp=data.index[idx],
                price=close,
                stop_loss=stop_loss_price,
                take_profit=None,
                reason=f"1H/4H Oversold (RSI: {prev_rsi:.1f} < 30)"
            )

        # SIGNAL 2: ThoÃ¡t ra khi nhá»‹p nÃ©n Ä‘Ã£ báº­t lÃªn cáº¡n kiá»‡t (RSI > 70)
        if prev_rsi > self.rsi_sell:
            return Signal(
                signal_type=SignalType.CLOSE,
                symbol=data.attrs.get('symbol', 'ASSET'),
                timestamp=data.index[idx],
                price=close,
                reason="Mean Reversion Take Profit"
            )

        # Trailing/cáº­p nháº­t stop
        return None


