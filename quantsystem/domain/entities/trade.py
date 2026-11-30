"""Trade record model - domain source of truth."""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Dict, Optional


@dataclass
class TradeRecord:
    """Completed trade with full details."""

    trade_id: int
    symbol: str
    direction: str

    entry_time: datetime
    entry_price: float
    entry_size: float

    position_id: Optional[str] = None
    execution_mode: Optional[str] = None

    entry_signal_time: Optional[datetime] = None
    entry_signal_price: Optional[float] = None
    entry_reference_price: Optional[float] = None

    exit_time: Optional[datetime] = None
    exit_price: Optional[float] = None
    exit_reason: Optional[str] = None
    exit_signal_time: Optional[datetime] = None
    exit_signal_price: Optional[float] = None
    exit_reference_price: Optional[float] = None

    initial_stop_loss: Optional[float] = None
    initial_take_profit: Optional[float] = None
    final_stop_loss: Optional[float] = None

    pnl: float = 0.0
    pnl_percent: float = 0.0
    r_multiple: float = 0.0
    initial_risk_dollars: Optional[float] = None

    mae: float = 0.0
    mfe: float = 0.0

    commission: float = 0.0
    bars_held: int = 0
    metadata: Dict[str, Any] = field(default_factory=dict)

    @property
    def is_closed(self) -> bool:
        return self.exit_time is not None

    @property
    def is_winner(self) -> bool:
        return self.pnl > 0

    def to_dict(self) -> Dict[str, Any]:
        payload: Dict[str, Any] = {
            "trade_id": self.trade_id,
            "symbol": self.symbol,
            "direction": self.direction,
            "position_id": self.position_id,
            "execution_mode": self.execution_mode,
            "entry_signal_time": self.entry_signal_time.isoformat() if self.entry_signal_time else None,
            "entry_signal_price": self.entry_signal_price,
            "entry_reference_price": self.entry_reference_price,
            "entry_time": self.entry_time.isoformat() if self.entry_time else None,
            "entry_price": self.entry_price,
            "entry_size": self.entry_size,
            "exit_time": self.exit_time.isoformat() if self.exit_time else None,
            "exit_price": self.exit_price,
            "exit_reason": self.exit_reason,
            "exit_signal_time": self.exit_signal_time.isoformat() if self.exit_signal_time else None,
            "exit_signal_price": self.exit_signal_price,
            "exit_reference_price": self.exit_reference_price,
            "pnl": self.pnl,
            "pnl_percent": self.pnl_percent,
            "r_multiple": self.r_multiple,
            "initial_risk_dollars": self.initial_risk_dollars,
            "commission": self.commission,
            "bars_held": self.bars_held,
        }
        if self.metadata:
            payload["metadata"] = dict(self.metadata)
        return payload
