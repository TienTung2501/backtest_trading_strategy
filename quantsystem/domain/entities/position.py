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

    # Accounting & advanced management (optional, backward-compatible defaults)
    initial_quantity: float = 0.0
    initial_risk_dollars: float = 0.0
    entry_commission: float = 0.0
    realized_partial_pnl: float = 0.0
    realized_partial_commission: float = 0.0
    partial_tp_price: Optional[float] = None
    partial_tp_fraction: float = 0.0
    partial_tp_done: bool = False
    move_sl_to_be_on_partial: bool = False
    trailing_atr_mult: Optional[float] = None
    trailing_atr_column: str = "atr_14"

    metadata: Dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if self.initial_quantity <= 0.0:
            self.initial_quantity = self.quantity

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
            initial_quantity=self.initial_quantity,
            initial_risk_dollars=self.initial_risk_dollars,
            entry_commission=self.entry_commission,
            realized_partial_pnl=self.realized_partial_pnl,
            realized_partial_commission=self.realized_partial_commission,
            partial_tp_price=self.partial_tp_price,
            partial_tp_fraction=self.partial_tp_fraction,
            partial_tp_done=self.partial_tp_done,
            move_sl_to_be_on_partial=self.move_sl_to_be_on_partial,
            trailing_atr_mult=self.trailing_atr_mult,
            trailing_atr_column=self.trailing_atr_column,
            metadata=self.metadata,
        )
