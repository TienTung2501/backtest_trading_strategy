"""
V0 BASE TREND FOLLOWING STRATEGY (FINAL)
=========================================

ÄÃ¢y lÃ  phiÃªn báº£n lÃµi nguyÃªn thá»§y vÃ  mang láº¡i hiá»‡u quáº£ cao nháº¥t cá»§a quá»¹,
Ä‘Ã£ Ä‘Æ°á»£c chá»©ng minh Ä‘á»‹nh lÆ°á»£ng lÃ  tá»‘t hÆ¡n má»i phiÃªn báº£n gáº¯n mÃ ng lá»c phá»©c táº¡p.

Triáº¿t lÃ½ cá»‘t lÃµi:
- Má»Ÿ Vá»‹ Tháº¿ (Entry): GiÃ¡ Breakout Ä‘á»‰nh 20 ngÃ y.
- Bá»™ lá»c Xu HÆ°á»›ng (Regime): Chá»‰ mua khi giÃ¡ Ä‘ang náº±m trÃªn Ä‘Æ°á»ng MA 200 ngÃ y.
- Cáº¯t Lá»—/ Chá»‘t Lá»i (Exit/Stop): Cáº¯t toÃ n bá»™ vá»‹ tháº¿ ngay khi giÃ¡ thá»§ng Ä‘Ã¡y 20 ngÃ y gáº§n nháº¥t. (BÆ¡m rá»§i ro Ä‘uÃ´i dÃ i - Fat Tail).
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
    
    Tham sá»‘ máº·c Ä‘á»‹nh (Default Params):
    - channel_period: 20 (Äá»‰nh vá»¡/ÄÃ¡y thá»§ng 20 ngÃ y - Donchian Channel)
    - regime_period: 200 (SMA 200 lá»c xu hÆ°á»›ng dÃ i háº¡n)
    """
    def __init__(self, params=None):
        super().__init__(params)
        self.channel_period = self.params.get('channel_period', 20)
        self.regime_period = self.params.get('regime_period', 200)

    def calculate_indicators(self, data: pd.DataFrame) -> dict:
        """
        TÃ­nh toÃ¡n Indicators cho Base Trend Following.
        - channel_high: Äá»‰nh cá»§a N chu kÃ¬ trÆ°á»›c (shift 1 Ä‘á»ƒ chá»‘ng lookahead)
        - channel_low: ÄÃ¡y cá»§a N chu kÃ¬ trÆ°á»›c (shift 1)
        - regime_ma: ÄÆ°á»ng trung bÃ¬nh Ä‘á»™ng M200 (shift 1)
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
        ÄÃ¡nh giÃ¡ vÃ  cáº¥p tÃ­n hiá»‡u trading dá»±a trÃªn logic toÃ¡n há»c.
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
        
        # Bá» qua náº¿u dá»¯ liá»‡u thiáº¿u
        if pd.isna(prev_channel_high) or pd.isna(prev_regime_ma):
            return None

        # SIGNAL 1: Äá»™t phÃ¡ Äiá»ƒm Mua (Entry)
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

        # SIGNAL 2: Cáº¯t Lá»— ToÃ n Bá»™ (Stop Out)
        if low < prev_channel_low:
            return Signal(
                signal_type=SignalType.CLOSE,
                symbol=data.attrs.get('symbol', 'ASSET'),
                timestamp=data.index[idx],
                price=close,
                reason="Stop Out / Trailing Stop Hit (20L)"
            )

        # SIGNAL 3: Cáº­p nháº­t Trailing Stop (KÃ©o Ä‘iá»ƒm cáº¯t lá»— lÃªn cao dáº§n)
        return Signal(
            signal_type=UpdateStopType(),
            symbol=data.attrs.get('symbol', 'ASSET'),
            timestamp=data.index[idx],
            price=close,
            stop_loss=prev_channel_low,
            reason="Trail Stop Update"
        )


