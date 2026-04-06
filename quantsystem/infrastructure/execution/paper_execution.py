"""Paper execution adapter with deterministic fill simulation."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from quantsystem.application.ports import ExecutionIntent, ExecutionPort, ExecutionReceipt


class PaperExecutionAdapter(ExecutionPort):
    """Simulates immediate fills using configured slippage and commission."""

    def __init__(
        self,
        commission_rate: float = 0.001,
        slippage_rate: float = 0.0005,
        min_commission: float = 0.0,
    ):
        self.commission_rate = max(0.0, float(commission_rate))
        self.slippage_rate = max(0.0, float(slippage_rate))
        self.min_commission = max(0.0, float(min_commission))

    def execute(self, intent: ExecutionIntent) -> ExecutionReceipt:
        submitted_at = intent.timestamp or datetime.now(timezone.utc)
        side = (intent.side or "").lower()
        ref_price = float(intent.reference_price or 0.0)

        if side in ("buy", "long"):
            fill_price = ref_price * (1.0 + self.slippage_rate) if ref_price > 0 else None
        elif side in ("sell", "short"):
            fill_price = ref_price * (1.0 - self.slippage_rate) if ref_price > 0 else None
        else:
            fill_price = ref_price if ref_price > 0 else None

        filled_quantity = max(0.0, float(intent.quantity or 0.0))
        commission = 0.0
        if fill_price is not None and filled_quantity > 0:
            commission = max(
                self.min_commission,
                fill_price * filled_quantity * self.commission_rate,
            )

        return ExecutionReceipt(
            execution_id=str(uuid.uuid4()),
            status="filled",
            submitted_at=submitted_at,
            filled_price=fill_price,
            filled_quantity=filled_quantity,
            commission=commission,
            message="paper_fill",
            metadata={
                "adapter": "paper",
                "side": side,
                "order_type": intent.order_type,
            },
        )
