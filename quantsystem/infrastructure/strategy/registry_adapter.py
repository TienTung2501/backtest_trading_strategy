"""Infrastructure adapter for strategy creation."""

from typing import Any, Dict, List

from quantsystem.strategy import StrategyRegistry


class StrategyRegistryAdapter:
    """Adapter exposing strategy registry through an infrastructure boundary."""

    def create(self, name: str, params: Dict[str, Any] | None = None) -> Any:
        return StrategyRegistry.create(name, params)

    def names(self) -> List[str]:
        return StrategyRegistry.names()
