"""Strategy registry and factory for config-driven execution."""

from dataclasses import dataclass
from typing import Any, Dict, Iterable, List, Type


@dataclass(frozen=True)
class StrategySpec:
    """Metadata for a registered strategy."""

    name: str
    strategy_class: Type[Any]
    source: str


def _normalize_name(name: str) -> str:
    return name.strip().lower().replace("-", "_").replace(" ", "_")


class StrategyRegistry:
    """Central registry for all available strategies."""

    _strategies: Dict[str, StrategySpec] = {}
    _bootstrapped: bool = False

    @classmethod
    def register(
        cls,
        name: str,
        strategy_class: Type[Any],
        aliases: Iterable[str] | None = None,
        source: str = "custom",
    ) -> None:
        canonical = _normalize_name(name)
        spec = StrategySpec(name=canonical, strategy_class=strategy_class, source=source)

        if canonical in cls._strategies:
            raise ValueError(f"Strategy '{canonical}' is already registered")

        cls._strategies[canonical] = spec

        if aliases:
            for alias in aliases:
                normalized_alias = _normalize_name(alias)
                if normalized_alias in cls._strategies:
                    raise ValueError(f"Strategy alias '{normalized_alias}' is already registered")
                cls._strategies[normalized_alias] = spec

    @classmethod
    def bootstrap_defaults(cls) -> None:
        if cls._bootstrapped:
            return

        from quantsystem.strategy.builtin.trend_rider import TrendRider
        from quantsystem.strategy.builtin.microstructure_5m import Microstructure5m
        from quantsystem.strategy.builtin.breakout_retest import BreakoutRetest
        from quantsystem.strategy.builtin.session_liquidity_sweep import SessionLiquiditySweep
        from quantsystem.strategy.builtin.volatility_compression_breakout import VolatilityCompressionBreakout
        from quantsystem.strategy.builtin.time_series_momentum import TimeSeriesMomentum
        from quantsystem.strategy.builtin.ema_pivot_pullback import EmaPivotPullback
        from quantsystem.strategy.legacy.manual_alpha_trend import ManualAlphaTrend, ManualAlphaTrendV2
        from quantsystem.strategy.legacy.mean_reversion import (
            BollingerMeanReversion,
            RSIMeanReversion,
            StatisticalArbitrage,
        )
        from quantsystem.strategy.legacy.micro_reversion import MicroReversion
        from quantsystem.strategy.legacy.momentum import (
            AbsoluteMomentum,
            CrossSectionalMomentum,
            DualTimeframeMomentum,
            RelativeStrengthMomentum,
        )
        from quantsystem.strategy.legacy.quad_ema_crossover import EMA4CrossoverStrategy, QuadEMACrossover
        from quantsystem.strategy.legacy.intraday_pullback import (
            IntradayPullbackV0,
            IntradayPullbackV1,
            IntradayPullbackV2,
        )
        from quantsystem.strategy.legacy.trend_following import V0BaseTrendFollowing, V1ADXTrendFollowing

        cls.register("trend_rider", TrendRider, aliases=["trendrider"], source="builtin")
        cls.register(
            "microstructure_5m",
            Microstructure5m,
            aliases=["microstructure5m", "ms_5m"],
            source="builtin",
        )
        cls.register(
            "breakout_retest",
            BreakoutRetest,
            aliases=["breakout_retest_sr", "breakout_retest_v1"],
            source="builtin",
        )
        cls.register(
            "session_liquidity_sweep",
            SessionLiquiditySweep,
            aliases=["strategy_a", "liquidity_sweep"],
            source="builtin",
        )
        cls.register(
            "volatility_compression_breakout",
            VolatilityCompressionBreakout,
            aliases=["strategy_b", "vol_compression_breakout"],
            source="builtin",
        )
        cls.register(
            "time_series_momentum",
            TimeSeriesMomentum,
            aliases=["strategy_c", "ts_momentum"],
            source="builtin",
        )
        cls.register(
            "ema_pivot_pullback",
            EmaPivotPullback,
            aliases=["pivot_pullback", "ema_pullback"],
            source="builtin",
        )

        cls.register("manual_alpha_trend", ManualAlphaTrend, source="legacy")
        cls.register("manual_alpha_trend_v2", ManualAlphaTrendV2, source="legacy")

        cls.register(
            "bollinger_mean_reversion",
            BollingerMeanReversion,
            aliases=["mean_reversion"],
            source="legacy",
        )
        cls.register("rsi_mean_reversion", RSIMeanReversion, source="legacy")
        cls.register("statistical_arbitrage", StatisticalArbitrage, source="legacy")

        cls.register("micro_reversion", MicroReversion, source="legacy")

        cls.register("absolute_momentum", AbsoluteMomentum, aliases=["momentum"], source="legacy")
        cls.register("relative_strength_momentum", RelativeStrengthMomentum, source="legacy")
        cls.register("dual_timeframe_momentum", DualTimeframeMomentum, source="legacy")
        cls.register("cross_sectional_momentum", CrossSectionalMomentum, source="legacy")

        cls.register(
            "quad_ema_crossover",
            QuadEMACrossover,
            aliases=["ema4_crossover"],
            source="legacy",
        )
        cls.register("ema4_crossover_strategy", EMA4CrossoverStrategy, source="legacy")

        cls.register("intraday_pullback_v0", IntradayPullbackV0, source="legacy")
        cls.register("intraday_pullback_v1", IntradayPullbackV1, source="legacy")
        cls.register("intraday_pullback_v2", IntradayPullbackV2, source="legacy")

        cls.register("trend_following_v0", V0BaseTrendFollowing, source="legacy")
        cls.register(
            "trend_following_v1_adx",
            V1ADXTrendFollowing,
            aliases=["trend_following"],
            source="legacy",
        )

        cls._bootstrapped = True

    @classmethod
    def get_strategy_class(cls, name: str) -> Type[Any]:
        cls.bootstrap_defaults()
        key = _normalize_name(name)
        spec = cls._strategies.get(key)
        if spec is None:
            available = ", ".join(cls.names())
            raise ValueError(f"Unknown strategy '{name}'. Available strategies: {available}")
        return spec.strategy_class

    @classmethod
    def create(cls, name: str, params: Dict[str, Any] | None = None) -> Any:
        strategy_class = cls.get_strategy_class(name)
        try:
            return strategy_class(params=params)
        except TypeError:
            return strategy_class(params or {})

    @classmethod
    def names(cls) -> List[str]:
        cls.bootstrap_defaults()
        return sorted(cls._strategies.keys())

    @classmethod
    def list_specs(cls) -> List[StrategySpec]:
        cls.bootstrap_defaults()
        # remove alias duplicates while preserving deterministic order
        unique: Dict[Type[Any], StrategySpec] = {}
        for name in cls.names():
            spec = cls._strategies[name]
            unique.setdefault(spec.strategy_class, spec)
        return sorted(unique.values(), key=lambda s: s.name)
