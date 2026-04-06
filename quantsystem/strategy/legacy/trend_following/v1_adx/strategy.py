import pandas as pd
import numpy as np
from datetime import datetime

from ...base import BaseStrategy, Signal, SignalType

class UpdateStopType:
    name = 'UPDATE_STOP'
    value = 'update_stop'

def calculate_adx(high, low, close, period=14):
    """Calculate ADX (Average Directional Index) manually matching pandas-ta accurately."""
    alpha = 1 / period
    
    tr1 = high - low
    tr2 = (high - close.shift()).abs()
    tr3 = (low - close.shift()).abs()
    tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
    atr = tr.ewm(alpha=alpha, adjust=False).mean()
    
    up = high - high.shift()
    down = low.shift() - low
    
    pos_dm = pd.Series(np.where((up > down) & (up > 0), up, 0.0), index=close.index)
    neg_dm = pd.Series(np.where((down > up) & (down > 0), down, 0.0), index=close.index)
    
    pos_di = 100 * (pos_dm.ewm(alpha=alpha, adjust=False).mean() / atr)
    neg_di = 100 * (neg_dm.ewm(alpha=alpha, adjust=False).mean() / atr)
    
    dx = 100 * (pos_di - neg_di).abs() / (pos_di + neg_di).replace(0, 1e-10) # avoid division by strict zero
    adx = dx.ewm(alpha=alpha, adjust=False).mean()
    return adx

class V1ADXTrendFollowing(BaseStrategy):
    """
    V1 Trend Following vá»›i bá»™ lá»c ADX:
    - Entry: Breakout of N-day high 
    - Condition: Close > M200 (Regime) AND ADX > 25
    - Exit/Stop: Trailing stop at N-day low
    
    Há»— trá»£ 2 cháº¿ Ä‘á»™:
    - mode = '1d_adx' (tÃ­nh ADX theo ngÃ y)
    - mode = '3d_adx' (tÃ­nh ADX gá»™p 3 ngÃ y)
    """
    def __init__(self, params=None):
        super().__init__(params)
        self.channel_period = self.params.get('channel_period', 20)
        self.regime_period = self.params.get('regime_period', 200)
        self.adx_threshold = self.params.get('adx_threshold', 25)
        self.mode = self.params.get('mode', '1d_adx') # '1d_adx' or '3d_adx'

    def calculate_indicators(self, data: pd.DataFrame) -> dict:
        high = data['high']
        low = data['low']
        close = data['close']

        indicators = {}
        indicators['channel_high'] = high.rolling(self.channel_period).max().shift(1)
        indicators['channel_low'] = low.rolling(self.channel_period).min().shift(1)
        indicators['regime_ma'] = close.rolling(self.regime_period).mean().shift(1)
        
        if self.mode == '1d_adx':
            adx = calculate_adx(high, low, close, 14)
            indicators['adx'] = adx.shift(1) # shift 1 to avoid lookahead on entry
        elif self.mode == '3d_adx':
            df_agg = pd.DataFrame(index=data.index)
            df_agg['high'] = high.rolling(3).max()
            df_agg['low'] = low.rolling(3).min()
            df_agg['close'] = close
            
            df_3d = df_agg.iloc[2::3].copy()
            if len(df_3d) > 0:
                adx_3d = calculate_adx(df_3d['high'], df_3d['low'], df_3d['close'], 14)
                df_agg['adx'] = adx_3d
                # Forward fill the ADX value
                df_agg['adx'] = df_agg['adx'].ffill()
                indicators['adx'] = df_agg['adx'].shift(1)
            else:
                indicators['adx'] = pd.Series(0, index=data.index)
        
        return indicators

    def generate_signals(self, data: pd.DataFrame, idx: int) -> Signal:
        if idx < self.regime_period:
            return None
            
        current_bar = data.iloc[idx]
        close = current_bar['close']
        high = current_bar['high']
        low = current_bar['low']
        
        prev_channel_high = current_bar['channel_high']
        prev_channel_low = current_bar['channel_low']
        prev_regime_ma = current_bar['regime_ma']
        prev_adx = current_bar['adx']
        
        if pd.isna(prev_channel_high) or pd.isna(prev_regime_ma) or pd.isna(prev_adx):
            return None

        # Condition Check
        is_uptrend = current_bar['open'] > prev_regime_ma
        is_adx_high = prev_adx > self.adx_threshold

        # Entry logic
        if high > prev_channel_high and is_uptrend and is_adx_high:
            return Signal(
                signal_type=SignalType.LONG,
                symbol=data.attrs.get('symbol', 'ASSET'),
                timestamp=data.index[idx],
                price=close,
                stop_loss=prev_channel_low,
                take_profit=None,
                reason=f"ADX Breakout ({self.mode})"
            )

        if low < prev_channel_low:
            return Signal(
                signal_type=SignalType.CLOSE,
                symbol=data.attrs.get('symbol', 'ASSET'),
                timestamp=data.index[idx],
                price=close,
                reason="Stop Out"
            )

        # Update Trail Stop
        return Signal(
            signal_type=UpdateStopType(),
            symbol=data.attrs.get('symbol', 'ASSET'),
            timestamp=data.index[idx],
            price=close,
            stop_loss=prev_channel_low,
            reason="Trail Stop"
        )


