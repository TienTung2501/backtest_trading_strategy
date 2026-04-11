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

    Ý tưởng:
    - Giao dịch thận trọng và nhanh dựa trên độ lệch chuẩn (Mean Reversion / Pullback).
    - Trend lớn (MA 200) hướng lên.
    - Chỉ mua khi có pullback sâu (RSI < 30) trong xu hướng tăng.
    - Cắt lỗ dựa vào % cố định (trailing stop) hoặc ATR (phiên bản này dùng % cố định).
    - Thoát khi RSI hồi phục > 70 (vùng quá mua).
    """
    def __init__(self, params=None):
        super().__init__(params)
        self.regime_period = self.params.get('regime_period', 200)
        self.rsi_period = self.params.get('rsi_period', 14)
        self.rsi_buy = self.params.get('rsi_buy', 30)
        self.rsi_sell = self.params.get('rsi_sell', 70)
        # 1.5% stop loss (rất hợp cho intraday)
        self.stop_loss_pct = self.params.get('stop_loss_pct', 0.015) 

    def calculate_indicators(self, data: pd.DataFrame) -> dict:
        close = data['close']
        high = data['high']
        low = data['low']

        indicators = {}
        # Lọc trend (shift 1 để tránh nhìn trộm tương lai)
        indicators['regime_ma'] = close.rolling(self.regime_period).mean().shift(1)
        # Tính RSI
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

        # SIGNAL 1: Pullback mua (giá nằm trên MA200 nhưng bị nén vì RSI < 30 do oversold cục bộ)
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

        # SIGNAL 2: Thoát ra khi nhịp nén đã bật lên cạn kiệt (RSI > 70)
        if prev_rsi > self.rsi_sell:
            return Signal(
                signal_type=SignalType.CLOSE,
                symbol=data.attrs.get('symbol', 'ASSET'),
                timestamp=data.index[idx],
                price=close,
                reason="Mean Reversion Take Profit"
            )

        # Trailing/cập nhật stop
        return None


