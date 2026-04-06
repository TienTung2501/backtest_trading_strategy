"""Registry and factory for strategy-like reports."""

from __future__ import annotations

from dataclasses import dataclass
import importlib.util
from pathlib import Path
from typing import Any, Dict, Iterable, List, Type

from quantsystem.reporting.base import BaseReport, ReportContext


@dataclass(frozen=True)
class ReportSpec:
    """Metadata for a registered report."""

    name: str
    report_class: Type[BaseReport]
    source: str


def _normalize_name(name: str) -> str:
    return name.strip().lower().replace("-", "_").replace(" ", "_")


class ReportRegistry:
    """Central registry for all available reports."""

    _reports: Dict[str, ReportSpec] = {}
    _bootstrapped: bool = False
    _loaded_plugin_files: set[str] = set()

    @classmethod
    def register(
        cls,
        name: str,
        report_class: Type[BaseReport],
        aliases: Iterable[str] | None = None,
        source: str = "builtin",
    ) -> None:
        canonical = _normalize_name(name)
        spec = ReportSpec(name=canonical, report_class=report_class, source=source)

        if canonical in cls._reports:
            raise ValueError(f"Report '{canonical}' is already registered")

        cls._reports[canonical] = spec

        if aliases:
            for alias in aliases:
                normalized_alias = _normalize_name(alias)
                if normalized_alias in cls._reports:
                    raise ValueError(f"Report alias '{normalized_alias}' is already registered")
                cls._reports[normalized_alias] = spec

    @classmethod
    def bootstrap_defaults(cls) -> None:
        if cls._bootstrapped:
            return

        from quantsystem.reporting.reports import (
            PortfolioInstitutionalStandardReport,
            StrategyRunStandardReport,
        )

        cls.register(
            "strategy_run_standard",
            StrategyRunStandardReport,
            aliases=["standard_report", "strategy_report", "comprehensive_trading"],
            source="builtin",
        )

        cls.register(
            "portfolio_institutional_standard",
            PortfolioInstitutionalStandardReport,
            aliases=["portfolio_standard", "portfolio_report"],
            source="builtin",
        )

        cls._bootstrapped = True

    @classmethod
    def create(cls, name: str, params: Dict[str, Any] | None = None) -> BaseReport:
        report_class = cls.get_report_class(name)
        return report_class(params=params)

    @classmethod
    def get_report_class(cls, name: str) -> Type[BaseReport]:
        cls.bootstrap_defaults()
        key = _normalize_name(name)
        spec = cls._reports.get(key)
        if spec is None:
            available = ", ".join(cls.names())
            raise ValueError(f"Unknown report '{name}'. Available reports: {available}")
        return spec.report_class

    @classmethod
    def run(
        cls,
        name: str,
        context: ReportContext,
        params: Dict[str, Any] | None = None,
    ) -> Dict[str, Any]:
        report = cls.create(name, params=params)
        output = report.generate(context)
        if not isinstance(output, dict):
            raise ValueError(f"Report '{name}' returned {type(output)}. Expected dict output.")
        return output

    @classmethod
    def names(cls) -> List[str]:
        cls.bootstrap_defaults()
        return sorted(cls._reports.keys())

    @classmethod
    def list_specs(cls) -> List[ReportSpec]:
        cls.bootstrap_defaults()

        unique: Dict[Type[BaseReport], ReportSpec] = {}
        for name in cls.names():
            spec = cls._reports[name]
            unique.setdefault(spec.report_class, spec)
        return sorted(unique.values(), key=lambda s: s.name)

    @classmethod
    def load_plugin_dirs(cls, plugin_dirs: Iterable[str], fail_on_error: bool = True) -> Dict[str, Any]:
        """Load external report plugins from directories.

        Every Python file in plugin directories is imported. Plugin files are expected
        to call ReportRegistry.register(...) at import time.
        """
        cls.bootstrap_defaults()

        loaded_files: List[str] = []
        skipped_files: List[str] = []
        errors: List[Dict[str, str]] = []

        for raw_dir in plugin_dirs:
            path = Path(str(raw_dir)).expanduser()
            if not path.is_absolute():
                path = Path.cwd() / path

            if not path.exists() or not path.is_dir():
                continue

            for py_file in sorted(path.rglob("*.py")):
                key = str(py_file.resolve())
                if key in cls._loaded_plugin_files:
                    skipped_files.append(key)
                    continue

                module_name = f"quantsystem_reporting_plugin_{abs(hash(key))}"
                try:
                    spec = importlib.util.spec_from_file_location(module_name, py_file)
                    if spec is None or spec.loader is None:
                        raise RuntimeError(f"Could not build import spec for plugin: {py_file}")
                    module = importlib.util.module_from_spec(spec)
                    spec.loader.exec_module(module)
                    cls._loaded_plugin_files.add(key)
                    loaded_files.append(key)
                except Exception as exc:
                    error_payload = {"file": key, "error": str(exc)}
                    errors.append(error_payload)
                    if fail_on_error:
                        raise RuntimeError(
                            f"Failed to load report plugin '{key}': {exc}"
                        ) from exc

        return {
            "loaded_files": loaded_files,
            "skipped_files": skipped_files,
            "errors": errors,
        }
