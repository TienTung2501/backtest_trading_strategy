from .base import BaseReport, ReportContext
from .registry import ReportRegistry, ReportSpec


def run_report(name: str, context: ReportContext, params: dict | None = None) -> dict:
    return ReportRegistry.run(name=name, context=context, params=params)

__all__ = [
    "BaseReport",
    "ReportContext",
    "ReportRegistry",
    "ReportSpec",
    "run_report",
]
