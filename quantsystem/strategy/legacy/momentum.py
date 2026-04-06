"""
Momentum Strategies
===================

Professional momentum-based implementations for systematic trading.

Based on proven methodologies:
- Relative Momentum: Cross-sectional comparison
- Absolute Momentum: Time-series momentum (Antonacci)
- Dual Momentum: Combines both approaches

Key Concepts:
- Momentum persistence: Winners tend to keep winning
- Volatility scaling: Adjust position size by volatility
- Drawdown control: Exit when momentum reverses

Example:
    >>> from quantsystem.strategy.legacy.momentum import AbsoluteMomentum
    >>> strategy = AbsoluteMomentum(params={'lookback': 252})
    >>> signals = strategy.generate_signals(data)
"""

import pandas as pd
import numpy as np
from typing import Dict, Optional, List, Any
from .base import BaseStrategy, Signal, SignalType


class AbsoluteMomentum(BaseStrategy):
    """
    Absolute Momentum (Time-Series Momentum) Strategy.
    
    Enters long positions when an asset shows positive momentum
    relative to its own history. Based on the research by
    Moskowitz, Ooi, and Pedersen (2012).
    
    Key Features:
    - Volatility-scaled position sizing
    - Optional acceleration filter
    - Trailing stop for profit protection
    
    Attributes:
        default_params: Default strategy parameters
        
    Example:
        >>> strategy = AbsoluteMomentum()
        >>> if strategy.params['vol_scale']:
        ...     print("Using volatility scaling")
    """
    
    default_params: Dict[str, Any] = {
        # Momentum lookback
        'lookback': 252,            # 12-month momentum
        'short_lookback': 21,       # 1-month for recent momentum
        
        # Entry threshold
        'min_return': 0.0,          # Minimum past return to enter
        'acceleration': True,       # Require positive acceleration
        
        # Volatility scaling
        'vol_scale': True,
        'target_vol': 0.15,         # 15% annual vol target
        'vol_lookback': 20,
        
        # Risk
        'risk_per_trade': 0.01,
        'max_position_pct': 0.25,
        'stop_loss_pct': 0.10,
        
        'use_stops': True,
        'use_trailing_stop': True,
        'trailing_stop_pct': 0.10
    }
    
    def calculate_indicators(self, data: pd.DataFrame) -> Dict[str, pd.Series]:
        """Calculate momentum indicators"""
        close = data['close']
        
        # Returns
        daily_returns = close.pct_change()
        
        # Momentum (past return)
        momentum = close / close.shift(self.params['lookback']) - 1
        short_momentum = close / close.shift(self.params['short_lookback']) - 1
        
        # Momentum acceleration
        mom_change = momentum - momentum.shift(21)
        
        # Volatility
        volatility = daily_returns.rolling(self.params['vol_lookback']).std() * np.sqrt(252)
        
        # Volatility-scaled position size
        vol_scalar = self.params['target_vol'] / (volatility + 0.001)
        vol_scalar = vol_scalar.clip(upper=2.0)  # Max 2x
        
        # Moving averages for trend confirmation
        sma50 = close.rolling(50).mean()
        sma200 = close.rolling(200).mean()
        
        return {
            'momentum': momentum,
            'short_momentum': short_momentum,
            'mom_change': mom_change,
            'volatility': volatility,
            'vol_scalar': vol_scalar,
            'sma50': sma50,
            'sma200': sma200,
            'daily_returns': daily_returns
        }
    
    def generate_signals(self, data: pd.DataFrame, idx: int) -> Optional[Signal]:
        """Generate absolute momentum signals"""
        if idx < self.params['lookback'] + 20:
            return None
        
        close = data['close'].iloc[idx]
        momentum = data['momentum'].iloc[idx]
        short_momentum = data['short_momentum'].iloc[idx]
        mom_change = data['mom_change'].iloc[idx]
        volatility = data['volatility'].iloc[idx]
        
        if pd.isna(momentum):
            return None
        
        # Positive momentum
        has_momentum = momentum > self.params['min_return']
        
        # Recent momentum also positive
        recent_positive = short_momentum > 0
        
        # Acceleration (momentum increasing)
        if self.params['acceleration']:
            is_accelerating = mom_change > 0
        else:
            is_accelerating = True
        
        if has_momentum and recent_positive and is_accelerating:
            stop_loss = close * (1 - self.params['stop_loss_pct'])
            
            # Confidence based on momentum strength
            confidence = min(0.5 + momentum * 2, 1.0)
            
            return Signal(
                signal_type=SignalType.LONG,
                symbol=data.attrs.get('symbol', 'ASSET'),
                timestamp=data.index[idx],
                price=close,
                stop_loss=stop_loss,
                confidence=confidence,
                reason=f"Absolute Momentum ({momentum*100:.1f}% over {self.params['lookback']}d)"
            )
        
        return None
    
    def should_close_position(self, data, idx, position):
        """Close on momentum loss"""
        should_close, reason = super().should_close_position(data, idx, position)
        if should_close:
            return should_close, reason
        
        momentum = data['momentum'].iloc[idx]
        
        # Exit when momentum turns negative
        if position.direction == 'long':
            if momentum < 0:
                return True, "Momentum Turned Negative"
        
        return False, ""


class RelativeStrengthMomentum(BaseStrategy):
    """
    Relative Strength Momentum
    
    Compare momentum across assets, go long strongest.
    Works with single asset by comparing to itself.
    """
    
    default_params = {
        # RS calculation
        'rs_period': 126,           # 6-month RS
        'ranking_period': 21,       # Recalc ranking monthly
        
        # Multi-timeframe
        'short_period': 21,
        'medium_period': 63,
        'long_period': 126,
        
        # Weighting
        'short_weight': 0.4,
        'medium_weight': 0.35,
        'long_weight': 0.25,
        
        # Entry threshold (percentile)
        'top_percentile': 0.3,      # Enter if in top 30%
        
        # Risk
        'risk_per_trade': 0.01,
        'max_position_pct': 0.20,
        'stop_loss_pct': 0.08,
        
        'use_stops': True,
        'use_trailing_stop': True,
        'trailing_stop_pct': 0.10
    }
    
    def calculate_indicators(self, data: pd.DataFrame) -> Dict[str, pd.Series]:
        """Calculate relative strength indicators"""
        close = data['close']
        
        # Multi-timeframe returns
        ret_short = close / close.shift(self.params['short_period']) - 1
        ret_medium = close / close.shift(self.params['medium_period']) - 1
        ret_long = close / close.shift(self.params['long_period']) - 1
        
        # Composite momentum score
        composite = (
            ret_short * self.params['short_weight'] +
            ret_medium * self.params['medium_weight'] +
            ret_long * self.params['long_weight']
        )
        
        # Rolling percentile rank (against itself for single asset)
        rs_rank = composite.rolling(252).apply(
            lambda x: (x.iloc[-1] > x).mean() if len(x) > 0 else 0.5
        )
        
        # Rate of change of momentum
        mom_roc = composite.diff(21)
        
        return {
            'ret_short': ret_short,
            'ret_medium': ret_medium,
            'ret_long': ret_long,
            'composite_momentum': composite,
            'rs_rank': rs_rank,
            'mom_roc': mom_roc
        }
    
    def generate_signals(self, data: pd.DataFrame, idx: int) -> Optional[Signal]:
        """Generate relative strength signals"""
        if idx < self.params['long_period'] + 252:
            return None
        
        close = data['close'].iloc[idx]
        composite = data['composite_momentum'].iloc[idx]
        rs_rank = data['rs_rank'].iloc[idx]
        mom_roc = data['mom_roc'].iloc[idx]
        
        if pd.isna(rs_rank):
            return None
        
        # Strong relative strength
        is_strong = rs_rank >= (1 - self.params['top_percentile'])
        
        # Momentum increasing
        is_improving = mom_roc > 0
        
        if is_strong and is_improving:
            stop_loss = close * (1 - self.params['stop_loss_pct'])
            
            return Signal(
                signal_type=SignalType.LONG,
                symbol=data.attrs.get('symbol', 'ASSET'),
                timestamp=data.index[idx],
                price=close,
                stop_loss=stop_loss,
                confidence=rs_rank,
                reason=f"RS Momentum (Rank: {rs_rank*100:.0f}%)"
            )
        
        return None
    
    def should_close_position(self, data, idx, position):
        """Close when RS weakens"""
        should_close, reason = super().should_close_position(data, idx, position)
        if should_close:
            return should_close, reason
        
        rs_rank = data['rs_rank'].iloc[idx]
        
        # Exit when no longer in top half
        if position.direction == 'long':
            if rs_rank < 0.5:
                return True, f"RS Weakened ({rs_rank*100:.0f}%)"
        
        return False, ""


class DualTimeframeMomentum(BaseStrategy):
    """
    Dual Timeframe Momentum Strategy
    
    Combines slow momentum for direction with fast momentum for timing.
    """
    
    default_params = {
        # Slow momentum (trend)
        'slow_period': 200,
        'trend_ma': 200,
        
        # Fast momentum (timing)
        'fast_period': 20,
        'signal_ma': 10,
        
        # Entry conditions
        'require_both': True,       # Both slow and fast positive
        
        # Risk
        'risk_per_trade': 0.01,
        'max_position_pct': 0.20,
        'stop_loss_pct': 0.06,
        'trailing_activation': 0.05,
        
        'use_stops': True,
        'use_trailing_stop': True,
        'trailing_stop_pct': 0.08
    }
    
    def calculate_indicators(self, data: pd.DataFrame) -> Dict[str, pd.Series]:
        """Calculate dual timeframe indicators"""
        close = data['close']
        
        # Slow trend
        sma_slow = close.rolling(self.params['trend_ma']).mean()
        slow_mom = close / close.shift(self.params['slow_period']) - 1
        
        # Fast timing
        fast_mom = close / close.shift(self.params['fast_period']) - 1
        fast_ma = fast_mom.rolling(self.params['signal_ma']).mean()
        
        # Trend strength
        trend_strength = (close - sma_slow) / sma_slow
        
        # Fast-slow divergence
        divergence = fast_mom - slow_mom.rolling(20).mean()
        
        return {
            'sma_slow': sma_slow,
            'slow_mom': slow_mom,
            'fast_mom': fast_mom,
            'fast_ma': fast_ma,
            'trend_strength': trend_strength,
            'divergence': divergence
        }
    
    def generate_signals(self, data: pd.DataFrame, idx: int) -> Optional[Signal]:
        """Generate dual timeframe signals"""
        if idx < self.params['slow_period'] + 20:
            return None
        
        close = data['close'].iloc[idx]
        sma_slow = data['sma_slow'].iloc[idx]
        slow_mom = data['slow_mom'].iloc[idx]
        fast_mom = data['fast_mom'].iloc[idx]
        fast_ma = data['fast_ma'].iloc[idx]
        
        if pd.isna(slow_mom) or pd.isna(fast_mom):
            return None
        
        # Slow trend filter
        in_uptrend = close > sma_slow and slow_mom > 0
        
        # Fast momentum signal
        fast_bullish = fast_mom > fast_ma and fast_mom > 0
        
        if self.params['require_both']:
            signal_long = in_uptrend and fast_bullish
        else:
            signal_long = in_uptrend or fast_bullish
        
        if signal_long:
            stop_loss = close * (1 - self.params['stop_loss_pct'])
            
            confidence = 0.5
            if in_uptrend:
                confidence += 0.25
            if fast_bullish:
                confidence += 0.25
            
            return Signal(
                signal_type=SignalType.LONG,
                symbol=data.attrs.get('symbol', 'ASSET'),
                timestamp=data.index[idx],
                price=close,
                stop_loss=stop_loss,
                confidence=confidence,
                reason=f"Dual TF Momentum (Slow: {slow_mom*100:.1f}%, Fast: {fast_mom*100:.1f}%)"
            )
        
        return None
    
    def should_close_position(self, data, idx, position):
        """Close on trend reversal"""
        should_close, reason = super().should_close_position(data, idx, position)
        if should_close:
            return should_close, reason
        
        close = data['close'].iloc[idx]
        sma_slow = data['sma_slow'].iloc[idx]
        slow_mom = data['slow_mom'].iloc[idx]
        
        # Exit when price falls below slow MA
        if position.direction == 'long':
            if close < sma_slow and slow_mom < 0:
                return True, "Trend Reversed"
        
        return False, ""


class CrossSectionalMomentum(BaseStrategy):
    """
    Cross-Sectional Momentum (for multi-asset)
    
    Ranks assets by momentum, goes long top performers.
    Designed for portfolio context.
    """
    
    default_params = {
        # Momentum calculation
        'momentum_period': 252,     # 12-month momentum
        'skip_recent': 21,          # Skip recent month (reversal)
        
        # Selection
        'top_n': 3,                 # Number of assets to hold
        'rebalance_period': 21,     # Monthly rebalance
        
        # Risk
        'risk_per_trade': 0.01,
        'max_position_pct': 0.20,
        'stop_loss_pct': 0.12,
        
        'use_stops': True,
        'use_trailing_stop': True,
        'trailing_stop_pct': 0.12
    }
    
    def calculate_indicators(self, data: pd.DataFrame) -> Dict[str, pd.Series]:
        """Calculate cross-sectional momentum indicators"""
        close = data['close']
        
        # 12-1 momentum (skip recent month)
        end_shift = self.params['skip_recent']
        start_shift = self.params['momentum_period']
        
        mom_12_1 = close.shift(end_shift) / close.shift(start_shift) - 1
        
        # Volatility adjusted momentum
        volatility = close.pct_change().rolling(63).std() * np.sqrt(252)
        vol_adj_mom = mom_12_1 / (volatility + 0.001)
        
        # Momentum persistence
        mom_3m = close.shift(end_shift) / close.shift(63) - 1
        mom_6m = close.shift(end_shift) / close.shift(126) - 1
        
        # Average momentum across periods
        avg_mom = (mom_3m + mom_6m + mom_12_1) / 3
        
        return {
            'mom_12_1': mom_12_1,
            'vol_adj_mom': vol_adj_mom,
            'mom_3m': mom_3m,
            'mom_6m': mom_6m,
            'avg_mom': avg_mom,
            'volatility': volatility
        }
    
    def generate_signals(self, data: pd.DataFrame, idx: int) -> Optional[Signal]:
        """Generate cross-sectional momentum signals"""
        if idx < self.params['momentum_period'] + 30:
            return None
        
        close = data['close'].iloc[idx]
        mom_12_1 = data['mom_12_1'].iloc[idx]
        vol_adj_mom = data['vol_adj_mom'].iloc[idx]
        avg_mom = data['avg_mom'].iloc[idx]
        
        if pd.isna(mom_12_1):
            return None
        
        # For single asset, use absolute threshold
        # In portfolio context, would rank against other assets
        
        # Positive momentum across timeframes
        is_strong = mom_12_1 > 0 and avg_mom > 0
        
        # Volatility adjusted momentum is good
        is_efficient = vol_adj_mom > 0.5
        
        if is_strong and is_efficient:
            stop_loss = close * (1 - self.params['stop_loss_pct'])
            
            return Signal(
                signal_type=SignalType.LONG,
                symbol=data.attrs.get('symbol', 'ASSET'),
                timestamp=data.index[idx],
                price=close,
                stop_loss=stop_loss,
                confidence=min(vol_adj_mom / 2, 1.0),
                reason=f"Cross-Sectional Momentum ({mom_12_1*100:.1f}%)"
            )
        
        return None


