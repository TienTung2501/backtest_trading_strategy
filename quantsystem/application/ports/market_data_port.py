"""Application port for market data access."""

from abc import ABC, abstractmethod
from datetime import datetime
from typing import Optional

import pandas as pd


class MarketDataPort(ABC):
    """Port interface to retrieve OHLCV data for use cases."""

    @abstractmethod
    def get_candles(
        self,
        symbol: str,
        timeframe: str,
        start: Optional[datetime] = None,
        end: Optional[datetime] = None,
        limit: Optional[int] = None,
    ) -> pd.DataFrame:
        ...

    @abstractmethod
    def get_latest(self, symbol: str, timeframe: str) -> Optional[pd.Series]:
        ...
