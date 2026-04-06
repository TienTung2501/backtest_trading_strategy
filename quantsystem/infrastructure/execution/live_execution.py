"""Live execution adapter(s) with safe dry-run default."""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from pathlib import Path

from quantsystem.application.ports import ExecutionIntent, ExecutionPort, ExecutionReceipt


class DryRunLiveExecutionAdapter(ExecutionPort):
    """Live-mode adapter that records execution intents without placing real orders."""

    def __init__(self, order_log_path: str = "results/live_orders.jsonl"):
        self.order_log_path = Path(order_log_path)
        self.order_log_path.parent.mkdir(parents=True, exist_ok=True)

    def execute(self, intent: ExecutionIntent) -> ExecutionReceipt:
        submitted_at = intent.timestamp or datetime.now(timezone.utc)
        execution_id = str(uuid.uuid4())

        payload = {
            "execution_id": execution_id,
            "submitted_at": submitted_at.isoformat(),
            "status": "simulated",
            "symbol": intent.symbol,
            "side": intent.side,
            "quantity": float(intent.quantity),
            "order_type": intent.order_type,
            "reference_price": intent.reference_price,
            "stop_loss": intent.stop_loss,
            "take_profit": intent.take_profit,
            "metadata": intent.metadata,
        }

        with self.order_log_path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(payload) + "\n")

        return ExecutionReceipt(
            execution_id=execution_id,
            status="simulated",
            submitted_at=submitted_at,
            filled_price=None,
            filled_quantity=float(intent.quantity),
            commission=0.0,
            message="dry_run_live_execution",
            metadata={"adapter": "live_dry_run", "order_log_path": str(self.order_log_path)},
        )
