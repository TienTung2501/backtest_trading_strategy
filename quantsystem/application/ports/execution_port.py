"""Application port for execution routing (paper/live)."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Dict, Optional


@dataclass
class ExecutionIntent:
    """Instruction to execute an order action on a broker/execution venue."""

    symbol: str
    side: str
    quantity: float
    order_type: str = "market"
    reference_price: Optional[float] = None
    stop_loss: Optional[float] = None
    take_profit: Optional[float] = None
    timestamp: Optional[datetime] = None
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class ExecutionReceipt:
    """Execution outcome returned by a broker/execution adapter."""

    execution_id: str
    status: str
    submitted_at: datetime
    filled_price: Optional[float] = None
    filled_quantity: Optional[float] = None
    commission: float = 0.0
    message: str = ""
    metadata: Dict[str, Any] = field(default_factory=dict)


class ExecutionPort(ABC):
    """Execution interface used by paper/live use cases."""

    @abstractmethod
    def execute(self, intent: ExecutionIntent) -> ExecutionReceipt:
        ...
