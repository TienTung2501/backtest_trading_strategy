"""Base contracts for strategy-like reporting."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Dict, Optional

from quantsystem.domain.services import BacktestResult


@dataclass
class ReportContext:
    """Shared data passed into every report."""

    mode: str
    result: BacktestResult
    metrics: Dict[str, Any]
    run_metadata: Dict[str, Any] = field(default_factory=dict)
    extras: Dict[str, Any] = field(default_factory=dict)


class BaseReport(ABC):
    """Base class for a complete report output."""

    report_name: str = "base_report"
    default_params: Dict[str, Any] = {}

    def __init__(self, params: Optional[Dict[str, Any]] = None):
        self.params: Dict[str, Any] = {**self.default_params, **(params or {})}
        self._init_report()

    def _init_report(self) -> None:
        """Override to initialize report state."""
        return None

    @abstractmethod
    def generate(self, context: ReportContext) -> Dict[str, Any]:
        """Build a complete report output from a shared context."""
        raise NotImplementedError
