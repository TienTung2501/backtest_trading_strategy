"""EMA Pivot Pullback strategy with structure-based lifecycle and diagnostics."""

from __future__ import annotations

from datetime import datetime, timezone
import math
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd

from quantsystem.domain.entities import Signal, SignalType
from quantsystem.strategy.base import BaseStrategy
from quantsystem.strategy.builtin._ema_pivot_pullback_helpers import (
    LineBodyCheckResult,
    compute_causal_pivot_high,
    compute_causal_pivot_low,
    compute_ema,
    compute_sl_tp,
    compute_wilder_atr,
    detect_engulfing,
    detect_pinbar,
    evaluate_line_body_constraint,
)

_VALID_INVALIDATION_MODES = frozenset(
    {"ema50_and_level", "strict_level", "trend_only", "level_only", "ema20_ema50_cross"}
)
_VALID_ENGULFING_SCOPES = frozenset({"signal_bar", "pattern_pair"})
_VALID_SL_MODES = frozenset({"candle_extreme", "full_candle_range"})


def _format_utc_iso(ts: Any) -> str:
    """Format a timestamp/datetime to an ISO-8601 UTC string."""
    if isinstance(ts, pd.Timestamp):
        if ts.tzinfo is None:
            return ts.tz_localize("UTC").isoformat()
        return ts.tz_convert("UTC").isoformat()
    if isinstance(ts, datetime):
        if ts.tzinfo is None:
            return ts.replace(tzinfo=timezone.utc).isoformat()
        return ts.astimezone(timezone.utc).isoformat()
    return str(ts)


def _compute_causal_trend_state(ema_fast: pd.Series, ema_trend: pd.Series) -> pd.Series:
    """Compute Pine-compatible trend state (+1/-1/0) strictly causally."""
    n = len(ema_fast)
    out = np.zeros(n, dtype=int)
    if n < 2:
        return pd.Series(out, index=ema_fast.index, dtype=int)

    fast_arr = ema_fast.to_numpy(dtype=float, copy=False)
    trend_arr = ema_trend.to_numpy(dtype=float, copy=False)

    state = 0
    for i in range(1, n):
        f_prev = fast_arr[i - 1]
        t_prev = trend_arr[i - 1]
        f_curr = fast_arr[i]
        t_curr = trend_arr[i]
        if (
            math.isfinite(f_prev)
            and math.isfinite(t_prev)
            and math.isfinite(f_curr)
            and math.isfinite(t_curr)
        ):
            if f_curr > t_curr and f_prev <= t_prev:
                state = 1
            elif f_curr < t_curr and f_prev >= t_prev:
                state = -1
        out[i] = state
    return pd.Series(out, index=ema_fast.index, dtype=int)


def _summarize_bars_since_breakout(samples: List[int]) -> Dict[str, Any]:
    """Compute JSON-serializable summary statistics and buckets for pullback duration."""
    if not samples:
        return {
            "count": 0,
            "min": None,
            "p25": None,
            "median": None,
            "mean": None,
            "p75": None,
            "p90": None,
            "max": None,
            "histogram": {
                "1_5": 0,
                "6_10": 0,
                "11_20": 0,
                "21_50": 0,
                "51_plus": 0,
            },
        }

    arr = np.asarray(samples, dtype=float)
    histogram = {
        "1_5": int(np.sum((arr >= 1) & (arr <= 5))),
        "6_10": int(np.sum((arr >= 6) & (arr <= 10))),
        "11_20": int(np.sum((arr >= 11) & (arr <= 20))),
        "21_50": int(np.sum((arr >= 21) & (arr <= 50))),
        "51_plus": int(np.sum(arr >= 51)),
    }
    return {
        "count": int(len(samples)),
        "min": int(np.min(arr)),
        "p25": float(np.percentile(arr, 25)),
        "median": float(np.percentile(arr, 50)),
        "mean": float(np.mean(arr)),
        "p75": float(np.percentile(arr, 75)),
        "p90": float(np.percentile(arr, 90)),
        "max": int(np.max(arr)),
        "histogram": histogram,
    }


class EmaPivotPullback(BaseStrategy):
    """EMA Pivot Pullback strategy (Pine Script EMA 10/89 + Pivot 5/5 + Pullback PA).

    Implements a 4-state structure-based lifecycle (``IDLE``, ``ARMED``,
    ``WAITING_PULLBACK``, ``CONSUMED``) with independent ``candidate_level`` and
    ``broken_level`` tracking, rollover on higher/lower structure breakouts,
    strict Line-Body constraints on broken level + EMA 20/50, Pinbar/Engulfing
    price action confirmation, fixed 3.5R SL/TP, and full Signal Funnel &
    Near-Miss audit diagnostics.
    """

    default_params: Dict[str, Any] = {
        "ema_fast": 10,
        "ema_trend": 89,
        "ema_pb_1": 20,
        "ema_pb_2": 50,
        "ema_long_term": 200,
        "atr_period": 14,
        "pivot_left": 5,
        "pivot_right": 5,
        "pivot_strict_both_sides": False,
        "use_wick_break": False,
        "allow_long": True,
        "allow_short": True,
        "invalidation_mode": "ema50_and_level",
        "max_pullback_bars": None,
        "touch_tolerance_atr": 0.0,
        "enable_pinbar": True,
        "enable_engulfing": True,
        "engulfing_touch_scope": "signal_bar",
        "pinbar_min_wick_ratio": 0.60,
        "pinbar_max_body_ratio": 0.30,
        "pinbar_max_opp_wick_ratio": 0.20,
        "pinbar_wick_to_body_min": 2.0,
        "pinbar_require_directional_close": False,
        "engulfing_require_opposite_prev": True,
        "engulfing_min_body_ratio": 0.50,
        "sl_mode": "candle_extreme",
        "sl_buffer_atr": 0.0,
        "rr_ratio": 3.5,
        "min_risk_atr": 0.0,
        "exit_on_trend_flip": False,
        "record_near_misses": False,
        "max_near_miss_records": 500,
        "restore_quota_on_reject": False,
    }

    def __init__(self, params: Optional[Dict[str, Any]] = None) -> None:
        normalized = dict(params or {})
        if "enable_long" in normalized and "allow_long" not in normalized:
            normalized["allow_long"] = bool(normalized["enable_long"])
        if "enable_short" in normalized and "allow_short" not in normalized:
            normalized["allow_short"] = bool(normalized["enable_short"])
        super().__init__(normalized)

    def _init_strategy(self) -> None:
        self._validate_params()
        self._invalidation_mode = str(self.params["invalidation_mode"]).strip().lower()
        self._engulfing_touch_scope = str(self.params["engulfing_touch_scope"]).strip().lower()
        self._sl_mode = str(self.params["sl_mode"]).strip().lower()
        self._max_pullback_bars: Optional[int] = (
            int(self.params["max_pullback_bars"])
            if self.params["max_pullback_bars"] is not None
            else None
        )
        self._max_near_miss_records: int = int(self.params["max_near_miss_records"])

        self._last_indicators: Optional[Dict[str, pd.Series]] = None
        self._last_indicators_df: Optional[pd.DataFrame] = None
        self._clear_array_cache()
        self._reset_runtime_state()

    def _validate_params(self) -> None:
        for key in ("ema_fast", "ema_trend", "ema_pb_1", "ema_pb_2", "ema_long_term", "atr_period"):
            if int(self.params[key]) < 1:
                raise ValueError(f"Parameter '{key}' must be >= 1, got {self.params[key]}")

        p_left = int(self.params["pivot_left"])
        p_right = int(self.params["pivot_right"])
        if p_left < 0 or p_right < 0 or (p_left == 0 and p_right == 0):
            raise ValueError(f"Invalid pivot window: pivot_left={p_left}, pivot_right={p_right}")

        inv_mode = str(self.params["invalidation_mode"]).strip().lower()
        if inv_mode not in _VALID_INVALIDATION_MODES:
            raise ValueError(
                f"Unsupported invalidation_mode '{inv_mode}'. "
                f"Expected one of {sorted(_VALID_INVALIDATION_MODES)}"
            )

        eng_scope = str(self.params["engulfing_touch_scope"]).strip().lower()
        if eng_scope not in _VALID_ENGULFING_SCOPES:
            raise ValueError(
                f"Unsupported engulfing_touch_scope '{eng_scope}'. "
                f"Expected one of {sorted(_VALID_ENGULFING_SCOPES)}"
            )

        sl_mode = str(self.params["sl_mode"]).strip().lower()
        if sl_mode not in _VALID_SL_MODES:
            raise ValueError(
                f"Unsupported sl_mode '{sl_mode}'. Expected one of {sorted(_VALID_SL_MODES)}"
            )

        max_pb = self.params["max_pullback_bars"]
        if max_pb is not None and int(max_pb) < 1:
            raise ValueError(f"max_pullback_bars must be >= 1 or None, got {max_pb}")

        if float(self.params["rr_ratio"]) <= 0.0:
            raise ValueError(f"rr_ratio must be > 0, got {self.params['rr_ratio']}")
        if float(self.params["touch_tolerance_atr"]) < 0.0:
            raise ValueError(f"touch_tolerance_atr must be >= 0, got {self.params['touch_tolerance_atr']}")
        if float(self.params["sl_buffer_atr"]) < 0.0:
            raise ValueError(f"sl_buffer_atr must be >= 0, got {self.params['sl_buffer_atr']}")
        if float(self.params["min_risk_atr"]) < 0.0:
            raise ValueError(f"min_risk_atr must be >= 0, got {self.params['min_risk_atr']}")
        if int(self.params["max_near_miss_records"]) < 0:
            raise ValueError(
                f"max_near_miss_records must be >= 0, got {self.params['max_near_miss_records']}"
            )

    def _clear_array_cache(self) -> None:
        self._cached_df: Optional[pd.DataFrame] = None
        self._cached_len: int = -1
        self._arrays_ready: bool = False
        self._arr_open: Optional[np.ndarray] = None
        self._arr_high: Optional[np.ndarray] = None
        self._arr_low: Optional[np.ndarray] = None
        self._arr_close: Optional[np.ndarray] = None
        self._arr_ema_10: Optional[np.ndarray] = None
        self._arr_ema_20: Optional[np.ndarray] = None
        self._arr_ema_50: Optional[np.ndarray] = None
        self._arr_ema_89: Optional[np.ndarray] = None
        self._arr_atr_14: Optional[np.ndarray] = None
        self._arr_piv_high: Optional[np.ndarray] = None
        self._arr_piv_low: Optional[np.ndarray] = None

    def _reset_runtime_state(self) -> None:
        self._state: str = "IDLE"
        self._trend_state: int = 0
        self._candidate_level: Optional[float] = None
        self._candidate_broken: bool = False
        self._candidate_confirm_idx: Optional[int] = None
        self._broken_level: Optional[float] = None
        self._breakout_bar_idx: Optional[int] = None
        self._breakout_ts: Optional[Any] = None
        self._last_consumed_breakout_idx: Optional[int] = None
        self._last_processed_idx: int = -1

        self._bars_since_breakout_samples: List[int] = []
        self._near_misses: List[Dict[str, Any]] = []
        self._near_misses_truncated: int = 0
        self._diagnostics: Dict[str, Any] = {
            "total_bars": 0,
            "trend_flips": 0,
            "pivots_confirmed": 0,
            "breakouts_triggered": 0,
            "breakouts_long": 0,
            "breakouts_short": 0,
            "invalidated_trend": 0,
            "invalidated_structure": 0,
            "invalidated_timeout": 0,
            "rollovers": 0,
            "pullback_level_touches": 0,
            "pullback_line_body_passed": 0,
            "signals_pinbar": 0,
            "signals_engulfing": 0,
            "signals_both": 0,
            "signals_total": 0,
            "signals_long": 0,
            "signals_short": 0,
            "signals_rejected_risk_guardrail": 0,
            "signals_rejected_by_engine": {},
            "signals_rejected_by_engine_total": 0,
            "near_miss_counts": {
                "body_crossed_level": 0,
                "no_ema_touch": 0,
                "body_crossed_ema": 0,
                "no_pa_pattern": 0,
                "invalid_sl_tp": 0,
            },
        }

    # --- Public read-only inspection properties ---

    @property
    def state(self) -> str:
        return self._state

    @property
    def trend_state(self) -> int:
        return self._trend_state

    @property
    def candidate_level(self) -> Optional[float]:
        return self._candidate_level

    @property
    def broken_level(self) -> Optional[float]:
        return self._broken_level

    @property
    def breakout_bar_idx(self) -> Optional[int]:
        return self._breakout_bar_idx

    @property
    def diagnostics(self) -> Dict[str, Any]:
        return self.get_diagnostics()

    # --- BaseStrategy interface ---

    def _compute_indicator_dict(self, data: pd.DataFrame) -> Dict[str, pd.Series]:
        close = data["close"]
        high = data["high"]
        low = data["low"]

        ema_10 = compute_ema(close, int(self.params["ema_fast"]))
        ema_20 = compute_ema(close, int(self.params["ema_pb_1"]))
        ema_50 = compute_ema(close, int(self.params["ema_pb_2"]))
        ema_89 = compute_ema(close, int(self.params["ema_trend"]))
        ema_200 = compute_ema(close, int(self.params["ema_long_term"]))
        atr_14 = compute_wilder_atr(high, low, close, int(self.params["atr_period"]))

        p_left = int(self.params["pivot_left"])
        p_right = int(self.params["pivot_right"])
        strict_both = bool(self.params["pivot_strict_both_sides"])
        confirmed_pivot_high = compute_causal_pivot_high(
            high, left=p_left, right=p_right, strict_both_sides=strict_both
        )
        confirmed_pivot_low = compute_causal_pivot_low(
            low, left=p_left, right=p_right, strict_both_sides=strict_both
        )
        trend_state = _compute_causal_trend_state(ema_10, ema_89)

        return {
            "ema_10": ema_10,
            "ema_20": ema_20,
            "ema_50": ema_50,
            "ema_89": ema_89,
            "ema_200": ema_200,
            "atr_14": atr_14,
            "confirmed_pivot_high": confirmed_pivot_high,
            "confirmed_pivot_low": confirmed_pivot_low,
            "trend_state": trend_state,
        }

    def calculate_indicators(self, data: pd.DataFrame) -> Dict[str, pd.Series]:
        """Pre-compute strictly causal EMAs, Wilder ATR, causal pivots, and trend state."""
        self._reset_runtime_state()
        self._clear_array_cache()
        indicators = self._compute_indicator_dict(data)
        self._last_indicators = indicators
        self._last_indicators_df = data
        return indicators

    def _ensure_arrays(self, data: pd.DataFrame) -> None:
        if self._arrays_ready and self._cached_df is data and self._cached_len == len(data):
            return

        required_ind_cols = (
            "ema_10",
            "ema_20",
            "ema_50",
            "ema_89",
            "atr_14",
            "confirmed_pivot_high",
            "confirmed_pivot_low",
        )
        if all(col in data.columns for col in required_ind_cols):
            ind_source: Any = data
        elif (
            self._last_indicators is not None
            and self._last_indicators_df is data
            and len(self._last_indicators["ema_10"]) == len(data)
        ):
            ind_source = self._last_indicators
        else:
            ind_source = self._compute_indicator_dict(data)
            self._last_indicators = ind_source
            self._last_indicators_df = data

        self._arr_open = data["open"].to_numpy(dtype=float, copy=False)
        self._arr_high = data["high"].to_numpy(dtype=float, copy=False)
        self._arr_low = data["low"].to_numpy(dtype=float, copy=False)
        self._arr_close = data["close"].to_numpy(dtype=float, copy=False)
        self._arr_ema_10 = ind_source["ema_10"].to_numpy(dtype=float, copy=False)
        self._arr_ema_20 = ind_source["ema_20"].to_numpy(dtype=float, copy=False)
        self._arr_ema_50 = ind_source["ema_50"].to_numpy(dtype=float, copy=False)
        self._arr_ema_89 = ind_source["ema_89"].to_numpy(dtype=float, copy=False)
        self._arr_atr_14 = ind_source["atr_14"].to_numpy(dtype=float, copy=False)
        self._arr_piv_high = ind_source["confirmed_pivot_high"].to_numpy(dtype=float, copy=False)
        self._arr_piv_low = ind_source["confirmed_pivot_low"].to_numpy(dtype=float, copy=False)
        self._cached_df = data
        self._cached_len = len(data)
        self._arrays_ready = True

    def generate_signals(self, data: pd.DataFrame, idx: int) -> Optional[Signal]:
        """Advance state machine to bar ``idx`` and emit an entry/exit Signal if triggered."""
        if data.empty or idx < 0 or idx >= len(data):
            return None

        self._ensure_arrays(data)

        # Handle non-monotonic restarts cleanly and causally replay pre-start warmup bars.
        if idx <= self._last_processed_idx:
            self._reset_runtime_state()

        if self._last_processed_idx == -1 and idx > 0:
            for warm_idx in range(0, idx):
                self._process_bar(data, warm_idx, record_diagnostics=False)
        elif idx > self._last_processed_idx + 1:
            for skipped_idx in range(self._last_processed_idx + 1, idx):
                self._process_bar(data, skipped_idx, record_diagnostics=False)

        signal = self._process_bar(data, idx, record_diagnostics=True)
        self._last_processed_idx = idx
        return signal

    def on_signal_rejected(self, signal: Signal, reason: str) -> None:
        """Record engine-side rejection and enforce One-Shot / optional quota restoration."""
        reason_key = str(reason or "unknown").strip() or "unknown"
        rejected_map = self._diagnostics["signals_rejected_by_engine"]
        rejected_map[reason_key] = int(rejected_map.get(reason_key, 0)) + 1
        self._diagnostics["signals_rejected_by_engine_total"] += 1

        # Gap protection always preserves CONSUMED because the signal bar's SL was gapped.
        if reason_key == "gap_protection":
            return

        if bool(self.params["restore_quota_on_reject"]):
            if (
                self._state == "CONSUMED"
                and self._broken_level is not None
                and self._last_consumed_breakout_idx is not None
                and self._last_consumed_breakout_idx == self._breakout_bar_idx
            ):
                self._state = "WAITING_PULLBACK"

    def get_diagnostics(self) -> Dict[str, Any]:
        """Return a JSON-serializable snapshot of Signal Funnel, Near-Miss & pullback stats."""
        touches = int(self._diagnostics["pullback_level_touches"])
        lb_passed = int(self._diagnostics["pullback_line_body_passed"])
        breakouts = int(self._diagnostics["breakouts_triggered"])
        signals_total = int(self._diagnostics["signals_total"])

        payload: Dict[str, Any] = {
            "total_bars": int(self._diagnostics["total_bars"]),
            "trend_flips": int(self._diagnostics["trend_flips"]),
            "pivots_confirmed": int(self._diagnostics["pivots_confirmed"]),
            "breakouts_triggered": breakouts,
            "breakouts_long": int(self._diagnostics["breakouts_long"]),
            "breakouts_short": int(self._diagnostics["breakouts_short"]),
            "invalidated_trend": int(self._diagnostics["invalidated_trend"]),
            "invalidated_structure": int(self._diagnostics["invalidated_structure"]),
            "invalidated_timeout": int(self._diagnostics["invalidated_timeout"]),
            "rollovers": int(self._diagnostics["rollovers"]),
            "pullback_level_touches": touches,
            "pullback_line_body_passed": lb_passed,
            "signals_pinbar": int(self._diagnostics["signals_pinbar"]),
            "signals_engulfing": int(self._diagnostics["signals_engulfing"]),
            "signals_both": int(self._diagnostics["signals_both"]),
            "signals_total": signals_total,
            "signals_long": int(self._diagnostics["signals_long"]),
            "signals_short": int(self._diagnostics["signals_short"]),
            "signals_rejected_risk_guardrail": int(
                self._diagnostics["signals_rejected_risk_guardrail"]
            ),
            "signals_rejected_by_engine": dict(self._diagnostics["signals_rejected_by_engine"]),
            "signals_rejected_by_engine_total": int(
                self._diagnostics["signals_rejected_by_engine_total"]
            ),
            "near_miss_counts": dict(self._diagnostics["near_miss_counts"]),
            "conversion_rates": {
                "touch_to_line_body": (lb_passed / touches) if touches > 0 else 0.0,
                "line_body_to_signal": (signals_total / lb_passed) if lb_passed > 0 else 0.0,
                "breakout_to_signal": (signals_total / breakouts) if breakouts > 0 else 0.0,
            },
            "bars_since_breakout_stats": _summarize_bars_since_breakout(
                self._bars_since_breakout_samples
            ),
            "final_state": {
                "state": self._state,
                "trend_state": int(self._trend_state),
                "candidate_level": self._candidate_level,
                "broken_level": self._broken_level,
            },
        }

        if bool(self.params["record_near_misses"]):
            payload["near_misses"] = [dict(item) for item in self._near_misses]
            payload["near_misses_truncated"] = int(self._near_misses_truncated)

        return payload

    # --- Internal bar-by-bar state machine ---

    def _clear_setup_levels(self) -> None:
        self._candidate_level = None
        self._candidate_broken = False
        self._candidate_confirm_idx = None
        self._broken_level = None
        self._breakout_bar_idx = None
        self._breakout_ts = None
        self._state = "IDLE"

    def _is_structure_invalidated(self, close_t: float, ema_20_t: float, ema_50_t: float) -> bool:
        if self._broken_level is None:
            return False

        mode = self._invalidation_mode
        if mode == "trend_only":
            return False

        if mode in ("strict_level", "level_only"):
            if self._trend_state == 1:
                return close_t < self._broken_level
            if self._trend_state == -1:
                return close_t > self._broken_level
            return False

        if mode == "ema50_and_level":
            if not math.isfinite(ema_50_t):
                return False
            if self._trend_state == 1:
                return (close_t < self._broken_level) and (close_t < ema_50_t)
            if self._trend_state == -1:
                return (close_t > self._broken_level) and (close_t > ema_50_t)
            return False

        if mode == "ema20_ema50_cross":
            if not (math.isfinite(ema_20_t) and math.isfinite(ema_50_t)):
                return False
            if self._trend_state == 1:
                return ema_20_t < ema_50_t
            if self._trend_state == -1:
                return ema_20_t > ema_50_t
            return False

        return False

    def _record_near_miss(
        self,
        *,
        t: int,
        ts_t: Any,
        direction: str,
        open_t: float,
        high_t: float,
        low_t: float,
        close_t: float,
        ema_20_t: float,
        ema_50_t: float,
        ema_matched: Optional[str],
        reject_reason: str,
    ) -> None:
        counts = self._diagnostics["near_miss_counts"]
        counts[reject_reason] = int(counts.get(reject_reason, 0)) + 1

        if not bool(self.params["record_near_misses"]):
            return
        if len(self._near_misses) >= self._max_near_miss_records:
            self._near_misses_truncated += 1
            return

        self._near_misses.append(
            {
                "timestamp": _format_utc_iso(ts_t),
                "bar_index": int(t),
                "direction": direction,
                "broken_level": float(self._broken_level) if self._broken_level is not None else None,
                "bars_since_breakout": (
                    int(t - self._breakout_bar_idx) if self._breakout_bar_idx is not None else None
                ),
                "open": float(open_t),
                "high": float(high_t),
                "low": float(low_t),
                "close": float(close_t),
                "ema_20": float(ema_20_t) if math.isfinite(ema_20_t) else None,
                "ema_50": float(ema_50_t) if math.isfinite(ema_50_t) else None,
                "ema_matched": ema_matched,
                "reject_reason": reject_reason,
            }
        )

    def _resolve_symbol(self, data: pd.DataFrame, idx: int) -> str:
        attr_sym = data.attrs.get("symbol")
        if attr_sym:
            return str(attr_sym)
        if "symbol" in data.columns:
            col_val = data["symbol"].iloc[idx]
            if pd.notna(col_val):
                return str(col_val)
        param_sym = self.params.get("symbol")
        return str(param_sym) if param_sym else "ASSET"

    def _process_bar(
        self,
        data: pd.DataFrame,
        t: int,
        *,
        record_diagnostics: bool,
    ) -> Optional[Signal]:
        assert self._arr_open is not None
        assert self._arr_high is not None
        assert self._arr_low is not None
        assert self._arr_close is not None
        assert self._arr_ema_10 is not None
        assert self._arr_ema_20 is not None
        assert self._arr_ema_50 is not None
        assert self._arr_ema_89 is not None
        assert self._arr_atr_14 is not None
        assert self._arr_piv_high is not None
        assert self._arr_piv_low is not None

        if record_diagnostics:
            self._diagnostics["total_bars"] += 1

        open_t = float(self._arr_open[t])
        high_t = float(self._arr_high[t])
        low_t = float(self._arr_low[t])
        close_t = float(self._arr_close[t])
        if not all(math.isfinite(v) for v in (open_t, high_t, low_t, close_t)):
            return None

        ema_10_t = float(self._arr_ema_10[t])
        ema_20_t = float(self._arr_ema_20[t])
        ema_50_t = float(self._arr_ema_50[t])
        ema_89_t = float(self._arr_ema_89[t])
        atr_14_t = float(self._arr_atr_14[t])
        ts_t = data.index[t]

        # 1. Trend Flip check (EMA 10 vs EMA 89)
        trend_flipped_opposite = False
        if t >= 1:
            ema_10_prev = float(self._arr_ema_10[t - 1])
            ema_89_prev = float(self._arr_ema_89[t - 1])
            if all(math.isfinite(v) for v in (ema_10_prev, ema_89_prev, ema_10_t, ema_89_t)):
                crossover = (ema_10_t > ema_89_t) and (ema_10_prev <= ema_89_prev)
                crossunder = (ema_10_t < ema_89_t) and (ema_10_prev >= ema_89_prev)
                if crossover or crossunder:
                    prev_trend = self._trend_state
                    new_trend = 1 if crossover else -1
                    was_waiting = self._state == "WAITING_PULLBACK"

                    self._trend_state = new_trend
                    if record_diagnostics:
                        self._diagnostics["trend_flips"] += 1
                        if was_waiting:
                            self._diagnostics["invalidated_trend"] += 1

                    self._clear_setup_levels()
                    if prev_trend != 0 and new_trend != prev_trend:
                        trend_flipped_opposite = True

        if self._trend_state == 0:
            return None

        # 2. Pivot confirmation -> update candidate_level without overwriting broken_level
        if self._trend_state == 1:
            piv_val = float(self._arr_piv_high[t])
        else:
            piv_val = float(self._arr_piv_low[t])

        if math.isfinite(piv_val):
            self._candidate_level = piv_val
            self._candidate_broken = False
            self._candidate_confirm_idx = t
            if record_diagnostics:
                self._diagnostics["pivots_confirmed"] += 1
            if self._state in ("IDLE", "CONSUMED"):
                self._state = "ARMED"

        # 3. Breakout detection & structure rollover
        if t >= 1 and self._candidate_level is not None and not self._candidate_broken:
            use_wick = bool(self.params["use_wick_break"])
            broke = False
            if self._trend_state == 1:
                if use_wick:
                    high_prev = float(self._arr_high[t - 1])
                    broke = (
                        math.isfinite(high_prev)
                        and (high_t > self._candidate_level)
                        and (high_prev <= self._candidate_level)
                    )
                else:
                    close_prev = float(self._arr_close[t - 1])
                    broke = (
                        math.isfinite(close_prev)
                        and (close_t > self._candidate_level)
                        and (close_prev <= self._candidate_level)
                    )
            else:
                if use_wick:
                    low_prev = float(self._arr_low[t - 1])
                    broke = (
                        math.isfinite(low_prev)
                        and (low_t < self._candidate_level)
                        and (low_prev >= self._candidate_level)
                    )
                else:
                    close_prev = float(self._arr_close[t - 1])
                    broke = (
                        math.isfinite(close_prev)
                        and (close_t < self._candidate_level)
                        and (close_prev >= self._candidate_level)
                    )

            if broke:
                is_rollover = (
                    self._state == "WAITING_PULLBACK" and self._broken_level is not None
                )
                self._candidate_broken = True
                self._broken_level = self._candidate_level
                self._breakout_bar_idx = t
                self._breakout_ts = ts_t
                self._state = "WAITING_PULLBACK"

                if record_diagnostics:
                    self._diagnostics["breakouts_triggered"] += 1
                    if self._trend_state == 1:
                        self._diagnostics["breakouts_long"] += 1
                    else:
                        self._diagnostics["breakouts_short"] += 1
                    if is_rollover:
                        self._diagnostics["rollovers"] += 1

        # Optional early exit on trend flip (no entry possible on flip bar anyway)
        if trend_flipped_opposite and record_diagnostics and bool(self.params["exit_on_trend_flip"]):
            return Signal(
                signal_type=SignalType.CLOSE,
                symbol=self._resolve_symbol(data, t),
                timestamp=ts_t.to_pydatetime() if hasattr(ts_t, "to_pydatetime") else ts_t,
                price=close_t,
                strategy_name=self.name,
                reason="trend_flip_exit",
                metadata={"new_trend_state": int(self._trend_state)},
            )

        # 4. Structure-based invalidation & optional max_pullback_bars timeout
        if (
            self._state == "WAITING_PULLBACK"
            and self._broken_level is not None
            and self._breakout_bar_idx is not None
            and t > self._breakout_bar_idx
        ):
            bars_since_breakout = t - self._breakout_bar_idx
            if self._max_pullback_bars is not None and bars_since_breakout > self._max_pullback_bars:
                if record_diagnostics:
                    self._diagnostics["invalidated_timeout"] += 1
                self._clear_setup_levels()
                return None

            if self._is_structure_invalidated(close_t, ema_20_t, ema_50_t):
                if record_diagnostics:
                    self._diagnostics["invalidated_structure"] += 1
                self._clear_setup_levels()
                return None

        # Do not emit signals during causal warmup replay
        if not record_diagnostics:
            return None

        # 5. Pullback entry evaluation (strictly t > breakout_bar_idx)
        if (
            self._state != "WAITING_PULLBACK"
            or self._broken_level is None
            or self._breakout_bar_idx is None
            or t <= self._breakout_bar_idx
        ):
            return None

        if self._trend_state == 1 and not bool(self.params["allow_long"]):
            return None
        if self._trend_state == -1 and not bool(self.params["allow_short"]):
            return None

        direction = "LONG" if self._trend_state == 1 else "SHORT"
        touch_tol_atr = float(self.params["touch_tolerance_atr"])
        touch_tol = (
            touch_tol_atr * atr_14_t
            if (touch_tol_atr > 0.0 and math.isfinite(atr_14_t) and atr_14_t > 0.0)
            else 0.0
        )

        ema_20_arg: Optional[float] = ema_20_t if math.isfinite(ema_20_t) else None
        ema_50_arg: Optional[float] = ema_50_t if math.isfinite(ema_50_t) else None

        lb_signal: LineBodyCheckResult = evaluate_line_body_constraint(
            open_=open_t,
            high=high_t,
            low=low_t,
            close=close_t,
            level=self._broken_level,
            ema_20=ema_20_arg,
            ema_50=ema_50_arg,
            direction=direction,
            touch_tolerance=touch_tol,
            touch_extreme_override=None,
        )

        is_pinbar = bool(self.params["enable_pinbar"]) and detect_pinbar(
            open_=open_t,
            high=high_t,
            low=low_t,
            close=close_t,
            direction=direction,
            min_wick_ratio=float(self.params["pinbar_min_wick_ratio"]),
            max_body_ratio=float(self.params["pinbar_max_body_ratio"]),
            max_opp_wick_ratio=float(self.params["pinbar_max_opp_wick_ratio"]),
            wick_to_body_min=float(self.params["pinbar_wick_to_body_min"]),
            require_directional_close=bool(self.params["pinbar_require_directional_close"]),
        )

        is_engulfing = False
        if bool(self.params["enable_engulfing"]) and t >= 1:
            is_engulfing = detect_engulfing(
                prev_open=float(self._arr_open[t - 1]),
                prev_close=float(self._arr_close[t - 1]),
                open_=open_t,
                high=high_t,
                low=low_t,
                close=close_t,
                direction=direction,
                require_opposite_prev=bool(self.params["engulfing_require_opposite_prev"]),
                min_body_ratio=float(self.params["engulfing_min_body_ratio"]),
            )

        lb_pair: Optional[LineBodyCheckResult] = None
        if (
            self._engulfing_touch_scope == "pattern_pair"
            and is_engulfing
            and not lb_signal.passed
            and t >= 1
        ):
            if direction == "LONG":
                low_prev = float(self._arr_low[t - 1])
                pair_extreme = min(low_prev, low_t) if math.isfinite(low_prev) else low_t
            else:
                high_prev = float(self._arr_high[t - 1])
                pair_extreme = max(high_prev, high_t) if math.isfinite(high_prev) else high_t

            lb_pair = evaluate_line_body_constraint(
                open_=open_t,
                high=high_t,
                low=low_t,
                close=close_t,
                level=self._broken_level,
                ema_20=ema_20_arg,
                ema_50=ema_50_arg,
                direction=direction,
                touch_tolerance=touch_tol,
                touch_extreme_override=pair_extreme,
            )

        lb_effective = lb_pair if lb_pair is not None else lb_signal

        if not lb_effective.touched_level:
            return None

        self._diagnostics["pullback_level_touches"] += 1

        if not lb_effective.passed:
            reject_reason = lb_effective.reject_reason or "invalid_bar"
            self._record_near_miss(
                t=t,
                ts_t=ts_t,
                direction=direction,
                open_t=open_t,
                high_t=high_t,
                low_t=low_t,
                close_t=close_t,
                ema_20_t=ema_20_t,
                ema_50_t=ema_50_t,
                ema_matched=lb_effective.ema_matched,
                reject_reason=reject_reason,
            )
            return None

        self._diagnostics["pullback_line_body_passed"] += 1

        pinbar_ok = is_pinbar and lb_signal.passed
        engulfing_ok = is_engulfing and (
            lb_signal.passed or (lb_pair is not None and lb_pair.passed)
        )

        if not (pinbar_ok or engulfing_ok):
            self._record_near_miss(
                t=t,
                ts_t=ts_t,
                direction=direction,
                open_t=open_t,
                high_t=high_t,
                low_t=low_t,
                close_t=close_t,
                ema_20_t=ema_20_t,
                ema_50_t=ema_50_t,
                ema_matched=lb_effective.ema_matched,
                reject_reason="no_pa_pattern",
            )
            return None

        # 6. Compute SL / TP (fixed 3.5R) with ATR guardrails
        sl_buffer_atr = float(self.params["sl_buffer_atr"])
        min_risk_atr = float(self.params["min_risk_atr"])
        if (sl_buffer_atr > 0.0 or min_risk_atr > 0.0) and (
            not math.isfinite(atr_14_t) or atr_14_t <= 0.0
        ):
            self._diagnostics["signals_rejected_risk_guardrail"] += 1
            self._record_near_miss(
                t=t,
                ts_t=ts_t,
                direction=direction,
                open_t=open_t,
                high_t=high_t,
                low_t=low_t,
                close_t=close_t,
                ema_20_t=ema_20_t,
                ema_50_t=ema_50_t,
                ema_matched=lb_effective.ema_matched,
                reject_reason="invalid_sl_tp",
            )
            return None

        sl_buffer = sl_buffer_atr * atr_14_t if sl_buffer_atr > 0.0 else 0.0
        min_risk = min_risk_atr * atr_14_t if min_risk_atr > 0.0 else 0.0
        rr_ratio = float(self.params["rr_ratio"])

        sl_tp: Optional[Tuple[float, float, float]] = compute_sl_tp(
            high=high_t,
            low=low_t,
            close=close_t,
            direction=direction,
            sl_mode=self._sl_mode,
            sl_buffer=sl_buffer,
            rr_ratio=rr_ratio,
            min_risk=min_risk,
        )
        if sl_tp is None:
            self._diagnostics["signals_rejected_risk_guardrail"] += 1
            self._record_near_miss(
                t=t,
                ts_t=ts_t,
                direction=direction,
                open_t=open_t,
                high_t=high_t,
                low_t=low_t,
                close_t=close_t,
                ema_20_t=ema_20_t,
                ema_50_t=ema_50_t,
                ema_matched=lb_effective.ema_matched,
                reject_reason="invalid_sl_tp",
            )
            return None

        stop_loss, take_profit, risk_dist = sl_tp

        if pinbar_ok and engulfing_ok:
            pattern = "PINBAR+ENGULFING"
            self._diagnostics["signals_pinbar"] += 1
            self._diagnostics["signals_engulfing"] += 1
            self._diagnostics["signals_both"] += 1
        elif pinbar_ok:
            pattern = "PINBAR"
            self._diagnostics["signals_pinbar"] += 1
        else:
            pattern = "ENGULFING"
            self._diagnostics["signals_engulfing"] += 1

        self._diagnostics["signals_total"] += 1
        if direction == "LONG":
            self._diagnostics["signals_long"] += 1
        else:
            self._diagnostics["signals_short"] += 1

        bars_since = int(t - self._breakout_bar_idx)
        self._bars_since_breakout_samples.append(bars_since)

        candle_range = high_t - low_t
        body = abs(close_t - open_t)
        body_top = max(open_t, close_t)
        body_bottom = min(open_t, close_t)
        lower_wick = max(0.0, body_bottom - low_t)
        upper_wick = max(0.0, high_t - body_top)
        dom_wick = lower_wick if direction == "LONG" else upper_wick

        metadata: Dict[str, Any] = {
            "direction": direction,
            "pattern": pattern,
            "broken_level": float(self._broken_level),
            "breakout_timestamp": _format_utc_iso(self._breakout_ts),
            "signal_timestamp": _format_utc_iso(ts_t),
            "bars_since_breakout": bars_since,
            "ema_matched": lb_effective.ema_matched,
            "ema_20": float(ema_20_t) if math.isfinite(ema_20_t) else None,
            "ema_50": float(ema_50_t) if math.isfinite(ema_50_t) else None,
            "atr_14": float(atr_14_t) if math.isfinite(atr_14_t) else None,
            "candle_range": float(candle_range),
            "body_ratio": float(body / candle_range),
            "dominant_wick_ratio": float(dom_wick / candle_range),
            "risk_dist": float(risk_dist),
            "rr_ratio": float(rr_ratio),
            "sl_mode": self._sl_mode,
            "engulfing_touch_scope": self._engulfing_touch_scope,
        }

        # One-Shot per Breakout: consume setup immediately upon signal emission.
        self._state = "CONSUMED"
        self._last_consumed_breakout_idx = self._breakout_bar_idx

        return Signal(
            signal_type=SignalType.LONG if direction == "LONG" else SignalType.SHORT,
            symbol=self._resolve_symbol(data, t),
            timestamp=ts_t.to_pydatetime() if hasattr(ts_t, "to_pydatetime") else ts_t,
            price=close_t,
            stop_loss=stop_loss,
            take_profit=take_profit,
            strategy_name=self.name,
            reason=f"ema_pivot_pullback_{direction.lower()}_{pattern.lower()}",
            metadata=metadata,
        )


__all__ = ["EmaPivotPullback"]
