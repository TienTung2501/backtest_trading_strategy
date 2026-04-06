"""Candle and Timeframe models - domain source of truth."""

from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from typing import Optional


class Timeframe(Enum):
    """Supported timeframes."""

    M1 = "1m"
    M5 = "5m"
    M15 = "15m"
    M30 = "30m"
    H1 = "1h"
    H4 = "4h"
    D1 = "1d"
    W1 = "1w"
    MN = "1M"

    @classmethod
    def from_string(cls, s: str) -> "Timeframe":
        for tf in cls:
            if tf.value == s:
                return tf
        raise ValueError(f"Unknown timeframe: {s}")

    def to_minutes(self) -> int:
        mapping = {
            "1m": 1,
            "5m": 5,
            "15m": 15,
            "30m": 30,
            "1h": 60,
            "4h": 240,
            "1d": 1440,
            "1w": 10080,
            "1M": 43200,
        }
        return mapping[self.value]

    def to_pandas_rule(self) -> str:
        mapping = {
            "1m": "1min",
            "5m": "5min",
            "15m": "15min",
            "30m": "30min",
            "1h": "1h",
            "4h": "4h",
            "1d": "1D",
            "1w": "1W",
            "1M": "1MS",
        }
        return mapping[self.value]

    def can_resample_from(self, source: "Timeframe") -> bool:
        return self.to_minutes() >= source.to_minutes()


@dataclass(frozen=True)
class Candle:
    """Single OHLCV candle."""

    timestamp: datetime
    open: float
    high: float
    low: float
    close: float
    volume: float
    symbol: str = ""
    timeframe: Optional[Timeframe] = None
