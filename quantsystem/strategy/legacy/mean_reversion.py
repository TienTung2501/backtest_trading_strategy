"""
Mean Reversion Strategies
=========================

Professional mean reversion implementations for systematic trading.

Based on proven methodologies:
- Bollinger Bands: Statistical deviation from mean
- RSI Extremes: Overbought/oversold conditions
- Z-Score: Standard deviation from moving average

Key Concepts:
- Prices tend to revert to average over time
- Works best in range-bound, non-trending markets
- ADX filter helps avoid trending conditions

Example:
    >>> from quantsystem.strategy.legacy.mean_reversion import BollingerMeanReversion
    >>> strategy = BollingerMeanReversion(params={'bb_std': 2.0})
    >>> signals = strategy.generate_signals(data)
"""

import pandas as pd
import numpy as np
from typing import Dict, Optional, Any
from .base import BaseStrategy, Signal, SignalType


class BollingerMeanReversion(BaseStrategy):
    """
    Bollinger Bands Mean Reversion Strategy.
    
    Enters positions when price touches or exceeds Bollinger Bands,
    exits on mean reversion back toward the middle band.
    
    Key Features:
    - Configurable band width (standard deviations)
    - ADX filter for trend avoidance
    - Optional reversal candle confirmation
    - Flexible exit at mean or opposite band
    
    Best for: Range-bound markets, pairs trading, ETFs
    
    Attributes:
        default_params: Default strategy parameters
        
    Example:
        >>> strategy = BollingerMeanReversion()
        >>> if strategy.params['adx_filter']:
        ...     print("ADX filter enabled")
    """
    
    default_params: Dict[str, Any] = {
        # Bollinger Bands
        'bb_period': 20,
        'bb_std': 2.0,
        
        # Entry conditions
        'entry_threshold': 1.0,     # Enter at 1.0 std
        'require_reversal': True,   # Wait for candle reversal
        
        # Exit
        'exit_at_mean': True,
        'exit_at_opposite_band': False,
        'max_bars_in_trade': 20,
        
        # Filters
        'adx_filter': True,
        'max_adx': 25,              # Only trade when ADX < 25 (range)
        
        # Risk
        'risk_per_trade': 0.01,
        'max_position_pct': 0.15,
        'stop_loss_pct': 0.04,
        
        'use_stops': True,
        'use_trailing_stop': False
    }
    
    def calculate_indicators(self, data: pd.DataFrame) -> Dict[str, pd.Series]:
        """Calculate Bollinger Band indicators"""
        close = data['close']
        high = data['high']
        low = data['low']
        
        # Bollinger Bands
        bb_middle = close.rolling(self.params['bb_period']).mean()
        bb_std = close.rolling(self.params['bb_period']).std()
        bb_upper = bb_middle + bb_std * self.params['bb_std']
        bb_lower = bb_middle - bb_std * self.params['bb_std']
        
        # %B indicator
        bb_pct = (close - bb_lower) / (bb_upper - bb_lower)
        
        # Bandwidth (volatility)
        bandwidth = (bb_upper - bb_lower) / bb_middle
        
        # ADX for trend filter
        tr1 = high - low
        tr2 = abs(high - close.shift())
        tr3 = abs(low - close.shift())
        tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
        
        dm_plus = high.diff()
        dm_minus = -low.diff()
        dm_plus = dm_plus.where((dm_plus > dm_minus) & (dm_plus > 0), 0)
        dm_minus = dm_minus.where((dm_minus > dm_plus) & (dm_minus > 0), 0)
        
        tr_smooth = tr.rolling(14).sum()
        di_plus = 100 * dm_plus.rolling(14).sum() / tr_smooth
        di_minus = 100 * dm_minus.rolling(14).sum() / tr_smooth
        
        dx = abs(di_plus - di_minus) / (di_plus + di_minus + 0.001) * 100
        adx = dx.rolling(14).mean()
        
        return {
            'bb_upper': bb_upper,
            'bb_middle': bb_middle,
            'bb_lower': bb_lower,
            'bb_pct': bb_pct,
            'bandwidth': bandwidth,
            'adx': adx
        }
    
    def generate_signals(self, data: pd.DataFrame, idx: int) -> Optional[Signal]:
        """Generate mean reversion signals"""
        if idx < self.params['bb_period'] + 20:
            return None
        
        close = data['close'].iloc[idx]
        open_price = data['open'].iloc[idx]
        prev_close = data['close'].iloc[idx-1]
        
        bb_upper = data['bb_upper'].iloc[idx]
        bb_lower = data['bb_lower'].iloc[idx]
        bb_middle = data['bb_middle'].iloc[idx]
        adx = data['adx'].iloc[idx]
        
        if pd.isna(bb_upper) or pd.isna(bb_lower):
            return None
        
        # ADX filter (only trade in range-bound markets)
        if self.params['adx_filter']:
            if adx > self.params['max_adx']:
                return None  # Trending, don't mean revert
        
        # Oversold condition (price below lower band)
        is_oversold = close < bb_lower
        
        # Reversal confirmation
        if self.params['require_reversal']:
            bullish_reversal = close > open_price and prev_close < data['bb_lower'].iloc[idx-1]
        else:
            bullish_reversal = True
        
        if is_oversold and bullish_reversal:
            stop_loss = close * (1 - self.params['stop_loss_pct'])
            take_profit = bb_middle  # Target is mean
            
            return Signal(
                signal_type=SignalType.LONG,
                symbol=data.attrs.get('symbol', 'ASSET'),
                timestamp=data.index[idx],
                price=close,
                stop_loss=stop_loss,
                take_profit=take_profit,
                reason=f"BB Mean Reversion (Below lower band)"
            )
        
        return None
    
    def should_close_position(self, data, idx, position):
        """Close on mean reversion"""
        # First check standard stops
        should_close, reason = super().should_close_position(data, idx, position)
        if should_close:
            return should_close, reason
        
        # Exit at mean
        if self.params['exit_at_mean']:
            bb_middle = data['bb_middle'].iloc[idx]
            if position.direction == 'long':
                if data['high'].iloc[idx] >= bb_middle:
                    return True, "Mean Reversion Target"
        
        return False, ""


class RSIMeanReversion(BaseStrategy):
    """
    RSI Mean Reversion Strategy
    
    Enter on RSI extremes, exit on normalization.
    Enhanced with divergence detection.
    """
    
    default_params = {
        # RSI
        'rsi_period': 14,
        'oversold': 30,
        'overbought': 70,
        'extreme_oversold': 20,
        'extreme_overbought': 80,
        
        # Confirmation
        'require_2_bars': True,     # RSI must be oversold for 2 bars
        'use_divergence': True,
        
        # Exit
        'exit_rsi': 50,             # Exit when RSI returns to 50
        
        # Risk
        'risk_per_trade': 0.01,
        'max_position_pct': 0.15,
        'stop_loss_pct': 0.05,
        
        'use_stops': True,
        'use_trailing_stop': False
    }
    
    def calculate_indicators(self, data: pd.DataFrame) -> Dict[str, pd.Series]:
        """Calculate RSI and related indicators"""
        close = data['close']
        
        # RSI
        delta = close.diff()
        gain = delta.where(delta > 0, 0)
        loss = -delta.where(delta < 0, 0)
        
        avg_gain = gain.rolling(self.params['rsi_period']).mean()
        avg_loss = loss.rolling(self.params['rsi_period']).mean()
        
        rs = avg_gain / (avg_loss + 0.001)
        rsi = 100 - (100 / (1 + rs))
        
        # RSI divergence
        rsi_5_low = rsi.rolling(5).min()
        price_5_low = close.rolling(5).min()
        
        # Bullish divergence: price lower low, RSI higher low
        bullish_div = (close == price_5_low) & (rsi > rsi_5_low.shift(5))
        
        # Stochastic RSI
        rsi_min = rsi.rolling(14).min()
        rsi_max = rsi.rolling(14).max()
        stoch_rsi = (rsi - rsi_min) / (rsi_max - rsi_min + 0.001)
        
        return {
            'rsi': rsi,
            'bullish_div': bullish_div,
            'stoch_rsi': stoch_rsi
        }
    
    def generate_signals(self, data: pd.DataFrame, idx: int) -> Optional[Signal]:
        """Generate RSI mean reversion signals"""
        if idx < self.params['rsi_period'] + 20:
            return None
        
        close = data['close'].iloc[idx]
        rsi = data['rsi'].iloc[idx]
        rsi_prev = data['rsi'].iloc[idx-1]
        bullish_div = data['bullish_div'].iloc[idx]
        
        if pd.isna(rsi):
            return None
        
        # Oversold conditions
        is_oversold = rsi < self.params['oversold']
        is_extreme_oversold = rsi < self.params['extreme_oversold']
        
        # 2-bar confirmation
        if self.params['require_2_bars']:
            was_oversold = rsi_prev < self.params['oversold']
        else:
            was_oversold = True
        
        # Divergence bonus
        has_divergence = bullish_div if self.params['use_divergence'] else False
        
        # Entry logic
        if is_extreme_oversold:
            # Extreme oversold - enter immediately
            pass
        elif is_oversold and was_oversold:
            # Normal oversold with confirmation
            pass
        elif is_oversold and has_divergence:
            # Divergence entry
            pass
        else:
            return None
        
        stop_loss = close * (1 - self.params['stop_loss_pct'])
        
        confidence = 0.5
        if is_extreme_oversold:
            confidence = 0.8
        if has_divergence:
            confidence += 0.2
        
        return Signal(
            signal_type=SignalType.LONG,
            symbol=data.attrs.get('symbol', 'ASSET'),
            timestamp=data.index[idx],
            price=close,
            stop_loss=stop_loss,
            confidence=min(confidence, 1.0),
            reason=f"RSI Oversold ({rsi:.1f})" + (" + Divergence" if has_divergence else "")
        )
    
    def should_close_position(self, data, idx, position):
        """Close when RSI normalizes"""
        should_close, reason = super().should_close_position(data, idx, position)
        if should_close:
            return should_close, reason
        
        rsi = data['rsi'].iloc[idx]
        
        if position.direction == 'long':
            if rsi >= self.params['exit_rsi']:
                return True, f"RSI Normalized ({rsi:.1f})"
        
        return False, ""


class StatisticalArbitrage(BaseStrategy):
    """
    Statistical Arbitrage / Z-Score Strategy
    
    Enter when price deviates significantly from mean.
    Based on statistical z-score.
    """
    
    default_params = {
        # Z-Score
        'lookback': 50,
        'entry_z': 2.0,             # Enter at 2 std
        'exit_z': 0.5,              # Exit at 0.5 std
        'max_z': 4.0,               # Don't enter beyond 4 std
        
        # Half-life (mean reversion speed)
        'min_half_life': 5,
        'max_half_life': 50,
        
        # Risk
        'risk_per_trade': 0.01,
        'max_position_pct': 0.15,
        'stop_z': 3.5,              # Stop at 3.5 std
        
        'use_stops': True,
        'use_trailing_stop': False
    }
    
    def calculate_indicators(self, data: pd.DataFrame) -> Dict[str, pd.Series]:
        """Calculate statistical indicators"""
        close = data['close']
        
        # Moving statistics
        mean = close.rolling(self.params['lookback']).mean()
        std = close.rolling(self.params['lookback']).std()
        
        # Z-Score
        z_score = (close - mean) / std
        
        # Half-life estimation (simplified)
        log_close = np.log(close)
        log_mean = np.log(mean)
        spread = log_close - log_mean
        
        # Approximate half-life using autocorrelation
        def half_life(series, window=50):
            lagged = series.shift(1)
            delta = series.diff()
            
            # Simple OLS estimate
            result = pd.Series(index=series.index, dtype=float)
            for i in range(window, len(series)):
                y = delta.iloc[i-window:i]
                x = lagged.iloc[i-window:i]
                
                if x.std() > 0:
                    beta = (x * y).sum() / (x * x).sum()
                    if beta < 0:
                        hl = -np.log(2) / beta
                        result.iloc[i] = min(max(hl, 1), 100)
                    else:
                        result.iloc[i] = 100  # Non mean-reverting
                else:
                    result.iloc[i] = 50
            
            return result
        
        hl = half_life(spread)
        
        return {
            'z_score': z_score,
            'mean': mean,
            'std': std,
            'half_life': hl
        }
    
    def generate_signals(self, data: pd.DataFrame, idx: int) -> Optional[Signal]:
        """Generate statistical arbitrage signals"""
        if idx < self.params['lookback'] + 20:
            return None
        
        close = data['close'].iloc[idx]
        z_score = data['z_score'].iloc[idx]
        half_life = data['half_life'].iloc[idx]
        std = data['std'].iloc[idx]
        
        if pd.isna(z_score):
            return None
        
        # Half-life filter
        if half_life < self.params['min_half_life'] or half_life > self.params['max_half_life']:
            return None  # Mean reversion speed not optimal
        
        # Don't enter extreme deviations (might not revert)
        if abs(z_score) > self.params['max_z']:
            return None
        
        # Oversold (z-score very negative)
        if z_score < -self.params['entry_z']:
            stop_z = -self.params['stop_z']
            stop_loss = close - (stop_z - z_score) * std
            
            return Signal(
                signal_type=SignalType.LONG,
                symbol=data.attrs.get('symbol', 'ASSET'),
                timestamp=data.index[idx],
                price=close,
                stop_loss=stop_loss,
                confidence=min(abs(z_score) / 3, 1.0),
                reason=f"Z-Score Entry ({z_score:.2f} std)"
            )
        
        return None
    
    def should_close_position(self, data, idx, position):
        """Close when z-score normalizes"""
        should_close, reason = super().should_close_position(data, idx, position)
        if should_close:
            return should_close, reason
        
        z_score = data['z_score'].iloc[idx]
        
        if position.direction == 'long':
            if z_score >= -self.params['exit_z']:
                return True, f"Z-Score Normalized ({z_score:.2f})"
        
        return False, ""


