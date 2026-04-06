"""Base strategy interface for all trading strategies."""

from abc import ABC, abstractmethod
from typing import Dict, Optional, Any
import pandas as pd

from quantsystem.domain.entities import Signal


class BaseStrategy(ABC):
    """
    Abstract base class for trading strategies.

    Subclasses must implement:
        - calculate_indicators(data) -> dict of Series
        - generate_signals(data, idx) -> Signal or None

    Usage:
        class MyStrategy(BaseStrategy):
            default_params = {"period": 20}

            def calculate_indicators(self, data):
                return {"sma": data["close"].rolling(self.params["period"]).mean()}

            def generate_signals(self, data, idx):
                if data["close"].iloc[idx] > data["sma"].iloc[idx]:
                    return Signal(...)
                return None
    """

    default_params: Dict[str, Any] = {}

    def __init__(self, params: Optional[Dict[str, Any]] = None):
        self.params = {**self.default_params, **(params or {})}
        self._init_strategy()

    def _init_strategy(self):
        """Override to initialize strategy-specific state."""
        pass

    @abstractmethod
    def calculate_indicators(self, data: pd.DataFrame) -> Dict[str, pd.Series]:
        """Pre-compute indicators on the full dataset."""
        ...

    @abstractmethod
    def generate_signals(self, data: pd.DataFrame, idx: int) -> Optional[Signal]:
        """Generate a signal for bar at index `idx`."""
        ...

    @property
    def name(self) -> str:
        return self.__class__.__name__


