"""Position model - domain source of truth."""

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, Dict, Optional


class PositionSide(Enum):
    LONG = "long"
    SHORT = "short"


@dataclass
class Position:
    """Tracks an open trading position."""

    position_id: str
    symbol: str
    side: PositionSide
    entry_price: float
    entry_time: datetime
    quantity: float

    current_price: float = 0.0
    highest_price: float = 0.0
    lowest_price: float = float("inf")

    initial_stop_loss: Optional[float] = None
    current_stop_loss: Optional[float] = None
    initial_take_profit: Optional[float] = None
    current_take_profit: Optional[float] = None

    max_favorable_excursion: float = 0.0
    max_adverse_excursion: float = 0.0

    metadata: Dict[str, Any] = field(default_factory=dict)

    @property
    def is_long(self) -> bool:
        return self.side == PositionSide.LONG

    @property
    def unrealized_pnl(self) -> float:
        if self.is_long:
            return (self.current_price - self.entry_price) * self.quantity
        return (self.entry_price - self.current_price) * self.quantity

    def update_stop_loss(self, new_stop: float) -> "Position":
        """Return new Position with updated stop loss (immutable style)."""
        return Position(
            position_id=self.position_id,
            symbol=self.symbol,
            side=self.side,
            entry_price=self.entry_price,
            entry_time=self.entry_time,
            quantity=self.quantity,
            current_price=self.current_price,
            highest_price=self.highest_price,
            lowest_price=self.lowest_price,
            initial_stop_loss=self.initial_stop_loss,
            current_stop_loss=new_stop,
            initial_take_profit=self.initial_take_profit,
            current_take_profit=self.current_take_profit,
            max_favorable_excursion=self.max_favorable_excursion,
            max_adverse_excursion=self.max_adverse_excursion,
            metadata=self.metadata,
        )
