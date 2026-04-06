"""
Quad EMA Crossover Strategy
============================

A trend-following strategy based on 4 Exponential Moving Average alignment.

Strategy Logic:
    Entry:
        - LONG: When all 4 EMAs align bullishly (EMA10 > EMA20 > EMA50 > EMA200)
                and price crosses above all EMAs
        - SHORT: When all 4 EMAs align bearishly (EMA10 < EMA20 < EMA50 < EMA200)
                 and price crosses below all EMAs
    
    Exit:
        - Close when EMA alignment reverses (4 EMAs cross in opposite direction)

Risk Management:
    - Initial Stop Loss: ATR-based distance from entry
    - At 2R profit: Move SL to breakeven + 1R
    - Trailing stop activated at 3R profit

Position Sizing:
    - Risk-based: risk_per_trade / distance_to_sl = position_size

Best Suited For:
    - Trending markets (crypto, commodities, forex)
    - Daily and higher timeframes

Note:
    This strategy performs best in clearly trending markets and may
    underperform during sideways/consolidation periods.
"""

import pandas as pd
import numpy as np
from dataclasses import dataclass
from datetime import datetime
from typing import Optional, Dict, Any
from enum import Enum

from .base import BaseStrategy, Signal, SignalType


class TrendState(Enum):
    """
    Market trend state classification.
    
    Used to categorize the current EMA alignment condition.
    """
    BULLISH = "bullish"
    BEARISH = "bearish"
    CONSOLIDATING = "consolidating"


@dataclass
class EMAState:
    """
    Container for current and previous EMA values.
    
    Provides convenient properties for checking alignment and
    detecting crossovers without cluttering strategy logic.
    
    Attributes:
        ema10: Current 10-period EMA
        ema20: Current 20-period EMA
        ema50: Current 50-period EMA
        ema200: Current 200-period EMA
        prev_ema10: Previous bar's 10-period EMA
        prev_ema20: Previous bar's 20-period EMA
        prev_ema50: Previous bar's 50-period EMA
        prev_ema200: Previous bar's 200-period EMA
    """
    ema10: float
    ema20: float
    ema50: float
    ema200: float
    prev_ema10: float
    prev_ema20: float
    prev_ema50: float
    prev_ema200: float
    
    @property
    def is_bullish_aligned(self) -> bool:
        """Check if EMAs are bullish aligned: 10 > 20 > 50 > 200."""
        return (self.ema10 > self.ema20 > self.ema50 > self.ema200)
    
    @property
    def is_bearish_aligned(self) -> bool:
        """Check if EMAs are bearish aligned: 10 < 20 < 50 < 200."""
        return (self.ema10 < self.ema20 < self.ema50 < self.ema200)
    
    @property
    def trend_state(self) -> TrendState:
        """Get current trend state based on EMA alignment."""
        if self.is_bullish_aligned:
            return TrendState.BULLISH
        elif self.is_bearish_aligned:
            return TrendState.BEARISH
        else:
            return TrendState.CONSOLIDATING
    
    @property
    def was_bullish_aligned(self) -> bool:
        """Check if previous bar was bullish aligned."""
        return (self.prev_ema10 > self.prev_ema20 > self.prev_ema50 > self.prev_ema200)
    
    @property
    def was_bearish_aligned(self) -> bool:
        """Check if previous bar was bearish aligned."""
        return (self.prev_ema10 < self.prev_ema20 < self.prev_ema50 < self.prev_ema200)
    
    @property
    def bullish_crossover(self) -> bool:
        """Detect bullish crossover (alignment just formed)."""
        return self.is_bullish_aligned and not self.was_bullish_aligned
    
    @property
    def bearish_crossover(self) -> bool:
        """Detect bearish crossover (alignment just formed)."""
        return self.is_bearish_aligned and not self.was_bearish_aligned


class QuadEMACrossover(BaseStrategy):
    """
    Quad EMA Crossover Strategy.
    
    Uses 4 EMAs (10, 20, 50, 200) for trend following with dynamic SL management.
    
    Key Features:
    1. Entry on full EMA alignment
    2. Exit on alignment reversal
    3. Dynamic SL progression:
       - Initial: crossover price - buffer
       - At 2R: Move SL to breakeven + 1R
       - In profit: Trailing stop
    
    Position Sizing:
    - Risk-based: risk_per_trade / distance_to_sl = position_size
    - Leverage: calculated automatically
    """
    
    default_params = {
        # EMA Periods
        'ema_fast': 10,
        'ema_medium': 20,
        'ema_slow': 50,
        'ema_trend': 200,
        
        # ATR for volatility-based SL
        'atr_period': 14,
        'atr_sl_multiplier': 1.5,  # SL = crossover_price - ATR * multiplier
        
        # Risk Management
        'risk_per_trade': 0.01,    # 1% risk per trade
        'max_position_pct': 0.30,  # Max 30% of equity
        
        # Dynamic SL Progression
        'move_sl_at_r': 2.0,       # Move SL when profit reaches this R multiple
        'move_sl_to_r': 1.0,       # Move SL to this R (0 = breakeven, 1 = lock 1R)
        
        # Trailing Stop
        'enable_trailing': True,
        'trailing_activation_r': 3.0,  # Activate trailing at this R
        'trailing_stop_atr': 2.0,      # Trailing stop distance in ATR
        
        # Filters
        'min_atr_pct': 0.005,      # Minimum ATR % to trade (volatility filter)
        'require_volume': True,    # Require above-average volume
        'volume_sma_period': 20,
        
        # Direction
        'allow_long': True,
        'allow_short': True,
    }
    
    def __init__(self, params: Dict = None):
        super().__init__(params)
        
        # Track position state for SL management
        self._position_entry_price: Optional[float] = None
        self._position_initial_sl: Optional[float] = None
        self._position_current_sl: Optional[float] = None
        self._position_direction: Optional[str] = None
        self._position_r_value: Optional[float] = None  # 1R in price terms
        self._highest_since_entry: float = 0.0
        self._lowest_since_entry: float = float('inf')
    
    def calculate_indicators(self, data: pd.DataFrame) -> Dict[str, pd.Series]:
        """Calculate all required indicators"""
        close = data['close']
        high = data['high']
        low = data['low']
        volume = data['volume'] if 'volume' in data.columns else pd.Series(0, index=data.index)
        
        # EMAs
        ema_fast = close.ewm(span=self.params['ema_fast'], adjust=False).mean()
        ema_medium = close.ewm(span=self.params['ema_medium'], adjust=False).mean()
        ema_slow = close.ewm(span=self.params['ema_slow'], adjust=False).mean()
        ema_trend = close.ewm(span=self.params['ema_trend'], adjust=False).mean()
        
        # ATR
        tr1 = high - low
        tr2 = abs(high - close.shift())
        tr3 = abs(low - close.shift())
        tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
        atr = tr.rolling(self.params['atr_period']).mean()
        
        # ATR as percentage of price
        atr_pct = atr / close
        
        # Volume SMA
        volume_sma = volume.rolling(self.params['volume_sma_period']).mean()
        
        # Trend alignment
        bullish_aligned = (ema_fast > ema_medium) & (ema_medium > ema_slow) & (ema_slow > ema_trend)
        bearish_aligned = (ema_fast < ema_medium) & (ema_medium < ema_slow) & (ema_slow < ema_trend)
        
        return {
            'ema_fast': ema_fast,
            'ema_medium': ema_medium,
            'ema_slow': ema_slow,
            'ema_trend': ema_trend,
            'atr': atr,
            'atr_pct': atr_pct,
            'volume_sma': volume_sma,
            'bullish_aligned': bullish_aligned,
            'bearish_aligned': bearish_aligned,
        }
    
    def generate_signals(self, data: pd.DataFrame, idx: int) -> Optional[Signal]:
        """Generate trading signals based on EMA alignment"""
        # Need enough data for indicators
        warmup = max(self.params['ema_trend'], self.params['atr_period']) + 5
        if idx < warmup:
            return None
        
        # Get current values
        close = data['close'].iloc[idx]
        ema_fast = data['ema_fast'].iloc[idx]
        ema_medium = data['ema_medium'].iloc[idx]
        ema_slow = data['ema_slow'].iloc[idx]
        ema_trend = data['ema_trend'].iloc[idx]
        atr = data['atr'].iloc[idx]
        atr_pct = data['atr_pct'].iloc[idx]
        volume = data['volume'].iloc[idx] if 'volume' in data.columns else 1
        volume_sma = data['volume_sma'].iloc[idx]
        
        # Previous values
        prev_ema_fast = data['ema_fast'].iloc[idx-1]
        prev_ema_medium = data['ema_medium'].iloc[idx-1]
        prev_ema_slow = data['ema_slow'].iloc[idx-1]
        prev_ema_trend = data['ema_trend'].iloc[idx-1]
        
        # Check for NaN
        if pd.isna(ema_fast) or pd.isna(ema_trend) or pd.isna(atr):
            return None
        
        # Create EMA state
        ema_state = EMAState(
            ema10=ema_fast, ema20=ema_medium, ema50=ema_slow, ema200=ema_trend,
            prev_ema10=prev_ema_fast, prev_ema20=prev_ema_medium,
            prev_ema50=prev_ema_slow, prev_ema200=prev_ema_trend
        )
        
        # Check filters
        if atr_pct < self.params['min_atr_pct']:
            return None  # Not enough volatility
        
        if self.params['require_volume'] and volume < volume_sma:
            return None  # Below average volume
        
        timestamp = data.index[idx]
        symbol = data.attrs.get('symbol', 'ASSET')
        
        # Check for crossover signals
        if ema_state.bullish_crossover and self.params['allow_long']:
            # LONG signal - 4 EMAs just aligned bullish
            
            # Calculate SL at crossover point minus buffer
            crossover_price = (ema_fast + ema_medium) / 2  # Approximate crossover
            initial_sl = crossover_price - (atr * self.params['atr_sl_multiplier'])
            
            # Don't trade if SL is too close or too far
            sl_distance = close - initial_sl
            if sl_distance <= 0 or sl_distance > close * 0.10:  # Max 10% SL
                return None
            
            # Calculate R value and position sizing hints
            r_value = sl_distance
            risk_pct = self.params['risk_per_trade']
            
            # Suggested leverage based on risk
            # leverage = risk_pct / (sl_distance / close)
            suggested_leverage = risk_pct / (sl_distance / close)
            suggested_leverage = min(suggested_leverage, 10.0)  # Cap at 10x
            
            return Signal(
                signal_type=SignalType.LONG,
                symbol=symbol,
                timestamp=timestamp,
                price=close,
                stop_loss=initial_sl,
                take_profit=None,  # We exit on EMA reversal, not fixed TP
                risk_pct=risk_pct,
                leverage=suggested_leverage,
                confidence=self._calculate_confidence(ema_state, atr_pct),
                strategy_name="QuadEMACrossover",
                reason=f"Bullish EMA alignment (10>{ema_fast:.0f}, 20>{ema_medium:.0f}, 50>{ema_slow:.0f}, 200>{ema_trend:.0f})",
                metadata={
                    'r_value': r_value,
                    'crossover_price': crossover_price,
                    'atr': atr,
                    'ema_state': ema_state.trend_state.value,
                }
            )
        
        elif ema_state.bearish_crossover and self.params['allow_short']:
            # SHORT signal - 4 EMAs just aligned bearish
            
            crossover_price = (ema_fast + ema_medium) / 2
            initial_sl = crossover_price + (atr * self.params['atr_sl_multiplier'])
            
            sl_distance = initial_sl - close
            if sl_distance <= 0 or sl_distance > close * 0.10:
                return None
            
            r_value = sl_distance
            risk_pct = self.params['risk_per_trade']
            suggested_leverage = risk_pct / (sl_distance / close)
            suggested_leverage = min(suggested_leverage, 10.0)
            
            return Signal(
                signal_type=SignalType.SHORT,
                symbol=symbol,
                timestamp=timestamp,
                price=close,
                stop_loss=initial_sl,
                take_profit=None,
                risk_pct=risk_pct,
                leverage=suggested_leverage,
                confidence=self._calculate_confidence(ema_state, atr_pct),
                strategy_name="QuadEMACrossover",
                reason=f"Bearish EMA alignment",
                metadata={
                    'r_value': r_value,
                    'crossover_price': crossover_price,
                    'atr': atr,
                    'ema_state': ema_state.trend_state.value,
                }
            )
        
        return None
    
    def should_exit(self, data: pd.DataFrame, idx: int, position_direction: str) -> Optional[Signal]:
        """
        Check if position should be exited.
        
        Exit when EMA alignment reverses.
        """
        if idx < 2:
            return None
        
        bullish_aligned = data['bullish_aligned'].iloc[idx]
        bearish_aligned = data['bearish_aligned'].iloc[idx]
        
        close = data['close'].iloc[idx]
        timestamp = data.index[idx]
        symbol = data.attrs.get('symbol', 'ASSET')
        
        # Exit long when bearish alignment forms
        if position_direction == 'long' and bearish_aligned:
            return Signal(
                signal_type=SignalType.CLOSE_LONG,
                symbol=symbol,
                timestamp=timestamp,
                price=close,
                strategy_name="QuadEMACrossover",
                reason="Bearish EMA alignment - exit long"
            )
        
        # Exit short when bullish alignment forms
        if position_direction == 'short' and bullish_aligned:
            return Signal(
                signal_type=SignalType.CLOSE_SHORT,
                symbol=symbol,
                timestamp=timestamp,
                price=close,
                strategy_name="QuadEMACrossover",
                reason="Bullish EMA alignment - exit short"
            )
        
        return None
    
    def update_stop_loss(
        self,
        current_price: float,
        entry_price: float,
        initial_sl: float,
        current_sl: float,
        direction: str,
        atr: float,
        highest_price: float,
        lowest_price: float
    ) -> Optional[float]:
        """
        Calculate updated stop loss based on dynamic SL rules.
        
        Rules:
        1. When profit >= 2R: Move SL to lock in 1R profit
        2. When profit >= 3R and trailing enabled: Use trailing stop
        
        Returns:
            New stop loss price or None if no update
        """
        r_value = abs(entry_price - initial_sl)
        
        if direction == 'long':
            current_r_profit = (current_price - entry_price) / r_value
            
            # Rule 1: At 2R profit, move SL to breakeven + 1R
            if current_r_profit >= self.params['move_sl_at_r']:
                new_sl = entry_price + (r_value * self.params['move_sl_to_r'])
                if new_sl > current_sl:
                    return new_sl
            
            # Rule 2: Trailing stop when activated
            if self.params['enable_trailing']:
                if current_r_profit >= self.params['trailing_activation_r']:
                    trailing_sl = highest_price - (atr * self.params['trailing_stop_atr'])
                    if trailing_sl > current_sl:
                        return trailing_sl
        
        elif direction == 'short':
            current_r_profit = (entry_price - current_price) / r_value
            
            # Rule 1: At 2R profit, move SL to breakeven + 1R
            if current_r_profit >= self.params['move_sl_at_r']:
                new_sl = entry_price - (r_value * self.params['move_sl_to_r'])
                if new_sl < current_sl:
                    return new_sl
            
            # Rule 2: Trailing stop when activated
            if self.params['enable_trailing']:
                if current_r_profit >= self.params['trailing_activation_r']:
                    trailing_sl = lowest_price + (atr * self.params['trailing_stop_atr'])
                    if trailing_sl < current_sl:
                        return trailing_sl
        
        return None
    
    def _calculate_confidence(self, ema_state: EMAState, atr_pct: float) -> float:
        """Calculate signal confidence based on conditions"""
        confidence = 0.5
        
        # Higher confidence if EMAs are well separated
        if ema_state.is_bullish_aligned:
            spread = (ema_state.ema10 - ema_state.ema200) / ema_state.ema200
            if spread > 0.05:  # 5% spread
                confidence += 0.2
            if spread > 0.10:  # 10% spread
                confidence += 0.1
        elif ema_state.is_bearish_aligned:
            spread = (ema_state.ema200 - ema_state.ema10) / ema_state.ema200
            if spread > 0.05:
                confidence += 0.2
            if spread > 0.10:
                confidence += 0.1
        
        # Higher confidence with good volatility
        if 0.01 < atr_pct < 0.05:
            confidence += 0.1
        
        return min(confidence, 1.0)
    
    def calculate_stop_loss(self, data: pd.DataFrame, idx: int, direction: str) -> float:
        """Calculate initial stop loss"""
        atr = data['atr'].iloc[idx]
        close = data['close'].iloc[idx]
        ema_fast = data['ema_fast'].iloc[idx]
        ema_medium = data['ema_medium'].iloc[idx]
        
        crossover_price = (ema_fast + ema_medium) / 2
        
        if direction == 'long':
            return crossover_price - (atr * self.params['atr_sl_multiplier'])
        else:
            return crossover_price + (atr * self.params['atr_sl_multiplier'])


# Alias for convenience
EMA4CrossoverStrategy = QuadEMACrossover


if __name__ == "__main__":
    # Test the strategy
    print("QuadEMACrossover Strategy")
    print("=" * 50)
    
    strategy = QuadEMACrossover()
    print(f"Parameters: {strategy.params}")
    
    # Create sample data
    import numpy as np
    
    dates = pd.date_range('2024-01-01', periods=300, freq='1h')
    
    # Simulate trending price
    np.random.seed(42)
    trend = np.linspace(100, 150, 300)
    noise = np.random.randn(300) * 2
    close = trend + noise
    
    data = pd.DataFrame({
        'open': close - np.random.rand(300),
        'high': close + np.random.rand(300) * 2,
        'low': close - np.random.rand(300) * 2,
        'close': close,
        'volume': np.random.randint(1000, 10000, 300)
    }, index=dates)
    
    data.attrs['symbol'] = 'TEST'
    
    # Calculate indicators
    indicators = strategy.calculate_indicators(data)
    for key, value in indicators.items():
        data[key] = value
    
    print(f"\nData shape: {data.shape}")
    print(f"Indicators calculated: {list(indicators.keys())}")
    
    # Generate signals
    signals = []
    for i in range(len(data)):
        signal = strategy.generate_signals(data, i)
        if signal:
            signals.append(signal)
            print(f"\nSignal at {signal.timestamp}: {signal.signal_type.value}")
            print(f"  Price: {signal.price:.2f}")
            print(f"  SL: {signal.stop_loss:.2f}")
            print(f"  Reason: {signal.reason}")
    
    print(f"\nTotal signals: {len(signals)}")


