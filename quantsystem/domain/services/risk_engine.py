"""Three-layer Risk Engine (Position Sizer + Drawdown Throttling + Daily Circuit Breaker)."""

from __future__ import annotations

import logging
import math
from datetime import date, datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

from quantsystem.config.settings import RiskEngineConfig, RiskMode

logger = logging.getLogger(__name__)


class ThreeLayerRiskEngine:
    """Strategy-agnostic 3-layer risk engine maintaining equity and trade R_net state.

    Layer 1: Position Sizer (`fixed` vs `quarter_kelly` with cold start and rolling window).
    Layer 2: Drawdown Throttling (tier 1 at 5% DD halves risk; tier 2 at 10% DD latches at floor
             until a new Peak_Equity is reached).
    Layer 3: UTC Daily Circuit Breaker (blocks new entries when daily loss >= 2.5%, while still
             allowing open positions to close via SL/TP).
    """

    def __init__(self, config: RiskEngineConfig, initial_capital: float) -> None:
        if initial_capital <= 0:
            raise ValueError("initial_capital must be positive")

        self.config = config
        self.initial_capital: float = float(initial_capital)
        self.reset(initial_capital=self.initial_capital)

    def reset(self, initial_capital: Optional[float] = None) -> None:
        """Reset all stateful trackers for a fresh run."""
        capital = float(self.initial_capital if initial_capital is None else initial_capital)
        if capital <= 0:
            raise ValueError("initial_capital must be positive")

        self.initial_capital = capital
        self.peak_equity: float = capital
        self.day_start_equity: float = capital
        self.current_utc_date: Optional[date] = None

        self.dd_tier2_locked: bool = False
        self.daily_circuit_breaker_triggered: bool = False
        self.r_net_history: List[float] = []

    def on_new_bar(self, ts: datetime | date, current_equity: float) -> None:
        """Update UTC day tracking, peak equity, drawdown latch, and daily circuit breaker."""
        equity = float(current_equity)
        utc_day = _to_utc_date(ts)

        if self.current_utc_date != utc_day:
            self.current_utc_date = utc_day
            self.day_start_equity = max(0.0, equity)
            self.daily_circuit_breaker_triggered = False

        self._update_equity_state(equity)

    def on_equity_update(self, current_equity: float) -> None:
        """Refresh peak equity, drawdown latch, and daily circuit breaker within the same UTC day."""
        self._update_equity_state(float(current_equity))

    def on_trade_closed(self, r_net: float, current_equity: float) -> None:
        """Record a completed trade's net R-multiple and refresh equity risk state."""
        if math.isfinite(r_net):
            self.r_net_history.append(float(r_net))
        self._update_equity_state(float(current_equity))

    def current_drawdown(self, current_equity: float) -> float:
        """Compute non-negative peak-to-current drawdown ratio."""
        if self.peak_equity <= 0.0:
            return 0.0
        dd = (self.peak_equity - float(current_equity)) / self.peak_equity
        return max(0.0, dd)

    def daily_loss_ratio(self, current_equity: float) -> float:
        """Compute non-negative daily loss ratio relative to UTC Day_Start_Equity."""
        if self.day_start_equity <= 0.0:
            return 0.0
        loss = (self.day_start_equity - float(current_equity)) / self.day_start_equity
        return max(0.0, loss)

    def can_open_position(self, current_equity: float) -> Tuple[bool, Optional[str]]:
        """Layer 3 check: return whether a new position may be opened."""
        equity = float(current_equity)
        self._update_equity_state(equity)

        if equity <= 0.0:
            return False, "non_positive_equity"

        if self.daily_circuit_breaker_triggered:
            return False, "daily_circuit_breaker"

        return True, None

    def compute_layer1_risk_pct(self) -> float:
        """Layer 1: Fixed fractional or Rolling Quarter Kelly clamped to [min, max]."""
        cfg = self.config
        if cfg.mode == RiskMode.FIXED:
            raw_risk = cfg.base_risk_pct
        else:
            raw_risk = self._compute_quarter_kelly_raw()

        return self._clamp_risk(raw_risk)

    def compute_risk_pct(self, current_equity: float) -> float:
        """Compute final risk fraction after Layer 1 sizing and Layer 2 DD throttling."""
        equity = float(current_equity)
        self._update_equity_state(equity)

        cfg = self.config
        layer1_risk = self.compute_layer1_risk_pct()
        dd = self.current_drawdown(equity)

        if self.dd_tier2_locked or dd >= cfg.dd_throttle_tier2:
            return cfg.min_risk_pct

        if dd >= cfg.dd_throttle_tier1:
            return max(cfg.min_risk_pct, layer1_risk * 0.5)

        return layer1_risk

    def snapshot(self, current_equity: float) -> Dict[str, Any]:
        """Return diagnostic snapshot of current risk engine state."""
        equity = float(current_equity)
        return {
            "mode": self.config.mode.value,
            "peak_equity": self.peak_equity,
            "day_start_equity": self.day_start_equity,
            "current_utc_date": self.current_utc_date.isoformat() if self.current_utc_date else None,
            "current_drawdown": self.current_drawdown(equity),
            "daily_loss_ratio": self.daily_loss_ratio(equity),
            "dd_tier2_locked": self.dd_tier2_locked,
            "daily_circuit_breaker_triggered": self.daily_circuit_breaker_triggered,
            "closed_trades_recorded": len(self.r_net_history),
            "layer1_risk_pct": self.compute_layer1_risk_pct(),
            "effective_risk_pct": self.compute_risk_pct(equity),
        }

    def _compute_quarter_kelly_raw(self) -> float:
        cfg = self.config
        if len(self.r_net_history) < cfg.cold_start_trades:
            return cfg.cold_start_risk_pct

        window = self.r_net_history[-cfg.kelly_window :]
        if not window:
            return cfg.min_risk_pct

        wins = [r for r in window if r > 0.0]
        losses = [r for r in window if r < 0.0]
        if not wins or not losses:
            return cfg.min_risk_pct

        p = len(wins) / len(window)
        mean_win = sum(wins) / len(wins)
        mean_loss_abs = abs(sum(losses) / len(losses))
        if mean_loss_abs <= 0.0:
            return cfg.min_risk_pct

        b = mean_win / mean_loss_abs
        if b <= 0.0:
            return cfg.min_risk_pct

        f_star = p - (1.0 - p) / b
        if not math.isfinite(f_star) or f_star <= 0.0:
            return cfg.min_risk_pct

        return f_star * cfg.kelly_fraction

    def _clamp_risk(self, risk_pct: float) -> float:
        cfg = self.config
        if not math.isfinite(risk_pct):
            return cfg.min_risk_pct
        return min(cfg.max_risk_pct, max(cfg.min_risk_pct, float(risk_pct)))

    def _update_equity_state(self, current_equity: float) -> None:
        if current_equity > self.peak_equity:
            self.peak_equity = current_equity
            self.dd_tier2_locked = False
        else:
            if self.current_drawdown(current_equity) >= self.config.dd_throttle_tier2:
                self.dd_tier2_locked = True

        if self.daily_loss_ratio(current_equity) >= self.config.daily_loss_limit_pct:
            self.daily_circuit_breaker_triggered = True


def _to_utc_date(ts: datetime | date) -> date:
    if isinstance(ts, date) and not isinstance(ts, datetime):
        return ts
    if hasattr(ts, "to_pydatetime"):
        ts = ts.to_pydatetime()
    if ts.tzinfo is None:
        return ts.date()
    return ts.astimezone(timezone.utc).date()


__all__ = ["RiskMode", "RiskEngineConfig", "ThreeLayerRiskEngine"]
