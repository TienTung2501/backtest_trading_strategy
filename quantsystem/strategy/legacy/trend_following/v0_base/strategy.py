"""
V0 BASE TREND FOLLOWING STRATEGY (FINAL)
=========================================

Đây là phiên bản lõi nguyên thủy và từng mang lại hiệu quả rất tốt cho quỹ,
được kiểm chứng định lượng là ổn định hơn các phiên bản gắn thêm màng lọc phức tạp.

Triết lý cốt lõi:
- Mở vị thế (Entry): giá breakout đỉnh 20 ngày.
- Bộ lọc xu hướng (Regime): chỉ mua khi giá đang nằm trên MA 200 ngày.
- Cắt lỗ/chốt lời (Exit/Stop): cắt toàn bộ vị thế khi giá thủng đáy 20 ngày gần nhất (trailing stop theo kênh).
"""

import pandas as pd
import numpy as np
from datetime import datetime

from ...base import BaseStrategy, Signal, SignalType

class UpdateStopType:
    name = 'UPDATE_STOP'
    value = 'update_stop'

class V0BaseTrendFollowing(BaseStrategy):
    """
    Final Core Trend Following Strategy

    Tham số mặc định (Default Params):
    - channel_period: 20 (đỉnh vỡ/đáy thủng 20 ngày - Donchian Channel)
    - regime_period: 200 (SMA 200 lọc xu hướng dài hạn)
    """
    def __init__(self, params=None):
        super().__init__(params)
        self.channel_period = self.params.get('channel_period', 20)
        self.regime_period = self.params.get('regime_period', 200)

    def calculate_indicators(self, data: pd.DataFrame) -> dict:
        """
        Tính toán indicators cho Base Trend Following.
        - channel_high: đỉnh của N chu kỳ trước (shift 1 để chống lookahead)
        - channel_low: đáy của N chu kỳ trước (shift 1)
        - regime_ma: đường trung bình động M200 (shift 1)
        """
        high = data['high']
        low = data['low']
        close = data['close']

        indicators = {}
        indicators['channel_high'] = high.rolling(self.channel_period).max().shift(1)
        indicators['channel_low'] = low.rolling(self.channel_period).min().shift(1)
        indicators['regime_ma'] = close.rolling(self.regime_period).mean().shift(1)
        
        return indicators

    def generate_signals(self, data: pd.DataFrame, idx: int) -> Signal:
        """
        Đánh giá và cấp tín hiệu giao dịch dựa trên logic toán học.
        """
        if idx < self.regime_period:
            return None
            
        current_bar = data.iloc[idx]
        close = current_bar['close']
        high = current_bar['high']
        low = current_bar['low']
        
        prev_channel_high = current_bar['channel_high']
        prev_channel_low = current_bar['channel_low']
        prev_regime_ma = current_bar['regime_ma']
        
        # Bỏ qua nếu dữ liệu thiếu
        if pd.isna(prev_channel_high) or pd.isna(prev_regime_ma):
            return None

        # SIGNAL 1: Đột phá điểm mua (Entry)
        if high > prev_channel_high and current_bar['open'] > prev_regime_ma:
            return Signal(
                signal_type=SignalType.LONG,
                symbol=data.attrs.get('symbol', 'ASSET'),
                timestamp=data.index[idx],
                price=close,
                stop_loss=prev_channel_low,
                take_profit=None,
                reason="Base Breakout (20H + M200)"
            )

        # SIGNAL 2: Cắt lỗ toàn bộ (Stop Out)
        if low < prev_channel_low:
            return Signal(
                signal_type=SignalType.CLOSE,
                symbol=data.attrs.get('symbol', 'ASSET'),
                timestamp=data.index[idx],
                price=close,
                reason="Stop Out / Trailing Stop Hit (20L)"
            )

        # SIGNAL 3: Cập nhật trailing stop (kéo điểm cắt lỗ lên cao dần)
        return Signal(
            signal_type=UpdateStopType(),
            symbol=data.attrs.get('symbol', 'ASSET'),
            timestamp=data.index[idx],
            price=close,
            stop_loss=prev_channel_low,
            reason="Trail Stop Update"
        )


