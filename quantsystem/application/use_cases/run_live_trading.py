"""Application use case: execute one live-trading decision cycle."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, Optional, Protocol

from quantsystem.application.ports import ExecutionIntent, ExecutionPort, MarketDataPort
from quantsystem.domain.entities import Signal, SignalType


class StrategyFactoryPort(Protocol):
    def create(self, name: str, params: Dict[str, Any] | None = None) -> Any:
        ...


@dataclass
class LiveTradingRunRequest:
    strategy_name: str
    symbol: str
    timeframe: str

    initial_capital: float = 100_000.0
    risk_per_trade: float = 0.01
    max_position_size: float = 0.2
    max_leverage: float = 1.0
    warmup_bars: int = 200
    lookback_bars: int = 800

    strategy_params: Dict[str, Any] = field(default_factory=dict)


@dataclass
class LiveTradingRunResponse:
    request: LiveTradingRunRequest
    status: str
    as_of: datetime
    bars_loaded: int
    signal: Optional[Dict[str, Any]] = None
    execution_receipt: Optional[Dict[str, Any]] = None
    latest_bar: Optional[Dict[str, Any]] = None


class RunLiveTradingUseCase:
    """Generate latest signal and route one execution intent to live adapter."""

    def __init__(
        self,
        market_data: MarketDataPort,
        strategy_factory: StrategyFactoryPort,
        execution_adapter: ExecutionPort,
    ):
        self._market_data = market_data
        self._strategy_factory = strategy_factory
        self._execution = execution_adapter

    def execute(self, request: LiveTradingRunRequest) -> LiveTradingRunResponse:
        bars = max(int(request.lookback_bars), int(request.warmup_bars) + 5)
        data = self._market_data.get_candles(
            symbol=request.symbol,
            timeframe=request.timeframe,
            limit=bars,
        )
        if data.empty:
            raise ValueError(f"No candles available for {request.symbol} {request.timeframe}")

        data = data.copy()
        data.attrs["symbol"] = request.symbol

        strategy = self._strategy_factory.create(request.strategy_name, request.strategy_params)
        if hasattr(strategy, "calculate_indicators"):
            indicators = strategy.calculate_indicators(data)
            for name, series in indicators.items():
                data[name] = series

        if len(data) <= request.warmup_bars:
            raise ValueError(
                f"Need more data for live cycle warmup: warmup={request.warmup_bars}, bars={len(data)}"
            )

        idx = len(data) - 1
        ts = data.index[idx]
        bar = data.iloc[idx]

        raw_signal = None
        if hasattr(strategy, "generate_signals"):
            raw_signal = strategy.generate_signals(data, idx)
        elif hasattr(strategy, "generate_signal"):
            raw_signal = strategy.generate_signal(data.iloc[: idx + 1], bar)

        latest_bar = {
            "timestamp": ts.isoformat() if hasattr(ts, "isoformat") else str(ts),
            "open": float(bar["open"]),
            "high": float(bar["high"]),
            "low": float(bar["low"]),
            "close": float(bar["close"]),
            "volume": float(bar["volume"]) if "volume" in bar else 0.0,
        }

        if raw_signal is None:
            return LiveTradingRunResponse(
                request=request,
                status="no_signal",
                as_of=_ensure_utc(ts),
                bars_loaded=len(data),
                latest_bar=latest_bar,
            )

        signal = _normalize_signal(raw_signal, request.symbol, _ensure_utc(ts), float(bar["close"]))
        if signal.signal_type in (SignalType.UPDATE_STOP, SignalType.HOLD):
            return LiveTradingRunResponse(
                request=request,
                status="no_execution",
                as_of=_ensure_utc(ts),
                bars_loaded=len(data),
                signal=_signal_to_dict(signal),
                latest_bar=latest_bar,
            )

        intent = _signal_to_intent(signal, request)
        receipt = self._execution.execute(intent)

        return LiveTradingRunResponse(
            request=request,
            status="executed",
            as_of=_ensure_utc(ts),
            bars_loaded=len(data),
            signal=_signal_to_dict(signal),
            execution_receipt={
                "execution_id": receipt.execution_id,
                "status": receipt.status,
                "submitted_at": receipt.submitted_at.isoformat(),
                "filled_price": receipt.filled_price,
                "filled_quantity": receipt.filled_quantity,
                "commission": receipt.commission,
                "message": receipt.message,
                "metadata": receipt.metadata,
            },
            latest_bar=latest_bar,
        )


def _signal_to_intent(signal: Signal, request: LiveTradingRunRequest) -> ExecutionIntent:
    signal_type = signal.signal_type
    if signal_type == SignalType.LONG:
        side = "buy"
    elif signal_type == SignalType.SHORT:
        side = "sell"
    elif signal_type.is_exit:
        side = "close"
    else:
        side = "hold"

    quantity = _position_size(request, signal)
    if side in ("close", "hold"):
        quantity = 0.0

    return ExecutionIntent(
        symbol=signal.symbol,
        side=side,
        quantity=quantity,
        reference_price=signal.price,
        stop_loss=signal.stop_loss,
        take_profit=signal.take_profit,
        timestamp=signal.timestamp,
        metadata={
            "strategy_name": signal.strategy_name,
            "reason": signal.reason,
            "signal_type": signal.signal_type.name,
        },
    )


def _position_size(request: LiveTradingRunRequest, signal: Signal) -> float:
    if signal.position_size is not None and signal.position_size > 0:
        return float(signal.position_size)

    if signal.price <= 0:
        return 0.0

    if signal.stop_loss is not None:
        stop_dist = abs(signal.price - signal.stop_loss)
        if stop_dist > 0:
            risk_amount = request.initial_capital * request.risk_per_trade
            size = risk_amount / stop_dist
        else:
            size = (request.initial_capital * request.max_position_size) / signal.price
    else:
        size = (request.initial_capital * request.max_position_size) / signal.price

    max_size = (request.initial_capital * request.max_leverage) / signal.price
    return max(0.0, min(size, max_size))


def _normalize_signal(raw_signal: Any, symbol: str, timestamp: datetime, price: float) -> Signal:
    if isinstance(raw_signal, Signal):
        raw_signal.signal_type = SignalType.from_raw(raw_signal.signal_type)
        if not raw_signal.symbol:
            raw_signal.symbol = symbol
        if raw_signal.timestamp is None:
            raw_signal.timestamp = timestamp
        if raw_signal.price is None:
            raw_signal.price = price
        return raw_signal

    signal_type = SignalType.from_raw(getattr(raw_signal, "signal_type"))
    metadata = getattr(raw_signal, "metadata", {})
    return Signal(
        signal_type=signal_type,
        symbol=getattr(raw_signal, "symbol", symbol),
        timestamp=getattr(raw_signal, "timestamp", timestamp),
        price=float(getattr(raw_signal, "price", price)),
        stop_loss=getattr(raw_signal, "stop_loss", None),
        take_profit=getattr(raw_signal, "take_profit", None),
        risk_pct=getattr(raw_signal, "risk_pct", None),
        position_size=getattr(raw_signal, "position_size", None),
        leverage=getattr(raw_signal, "leverage", None),
        confidence=getattr(raw_signal, "confidence", 1.0),
        strength=getattr(raw_signal, "strength", 1.0),
        strategy_name=getattr(raw_signal, "strategy_name", ""),
        reason=getattr(raw_signal, "reason", ""),
        metadata=metadata if isinstance(metadata, dict) else {},
    )


def _signal_to_dict(signal: Signal) -> Dict[str, Any]:
    return {
        "signal_type": signal.signal_type.name,
        "symbol": signal.symbol,
        "timestamp": signal.timestamp.isoformat(),
        "price": signal.price,
        "stop_loss": signal.stop_loss,
        "take_profit": signal.take_profit,
        "strategy_name": signal.strategy_name,
        "reason": signal.reason,
        "metadata": signal.metadata,
    }


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)
