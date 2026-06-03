"""Microstructure-inspired 5m strategy using OHLCV proxies."""

from __future__ import annotations

import math
from typing import Any, Dict, Optional

import numpy as np
import pandas as pd

from quantsystem.domain.entities import Signal, SignalType
from quantsystem.strategy.base import BaseStrategy


class Microstructure5m(BaseStrategy):
    """5m strategy approximating VPIN/CVD/OBI/SMC with OHLCV data."""

    default_params: Dict[str, Any] = {
        "allow_long": True,
        "allow_short": True,
        "risk_per_trade": 0.01,
        "cooldown_bars": 8,
        "setup_timeout_bars": 30,
        "max_hold_bars": 120,
        "swing_lookback": 50,
        "sweep_atr_mult": 0.2,
        "atr_period": 14,
        "min_atr_pct": 0.0005,
        "max_atr_pct": 0.08,
        "use_trend_filter": True,
        "trend_ema_period": 200,
        "trend_slope_bars": 20,
        "trend_slope_min": 0.0,
        "bvc_sigma_window": 50,
        "vpin_bucket_bars": 12,
        "vpin_window": 30,
        "vpin_z_window": 200,
        "vpin_z_threshold": 0.5,
        "imbalance_z_window": 50,
        "footprint_z_threshold": 1.5,
        "trigger_imbalance_z": 0.5,
        "body_ratio_threshold": 0.15,
        "cvd_lookback": 60,
        "cvd_divergence_threshold": 0.0,
        "cvd_slope_window": 20,
        "cvd_slope_threshold": 0.0,
        "obi_vol_window": 50,
        "obi_threshold": 0.2,
        "stop_atr_mult": 0.5,
        "rr_ratio": 2.0,
        "tp_use_swing": True,
        "trail_atr_mult": 1.5,
        "trail_activate_r": 1.0,
        "trail_floor_at_entry": True,
        "exit_on_cvd_divergence": True,
    }

    def _init_strategy(self) -> None:
        self._reset_setup()
        self._in_position = False
        self._position_side = ""
        self._entry_idx = -1
        self._entry_price = 0.0
        self._initial_risk = 0.0
        self._current_stop = 0.0
        self._current_tp = 0.0
        self._trail_active = False
        self._highest_since_entry = 0.0
        self._lowest_since_entry = 0.0
        self._last_signal_bar = -999

    def _reset_setup(self) -> None:
        self._state = "idle"
        self._sweep_dir = 0
        self._sweep_idx = -1
        self._sweep_price = 0.0
        self._swing_high_at_sweep = 0.0
        self._swing_low_at_sweep = 0.0

    @staticmethod
    def _norm_cdf(z: pd.Series) -> pd.Series:
        return 0.5 * (1.0 + (z / math.sqrt(2)).apply(math.erf))

    @staticmethod
    def _atr(high: pd.Series, low: pd.Series, close: pd.Series, period: int) -> pd.Series:
        tr1 = high - low
        tr2 = (high - close.shift(1)).abs()
        tr3 = (low - close.shift(1)).abs()
        tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
        return tr.rolling(period).mean()

    def calculate_indicators(self, data: pd.DataFrame) -> Dict[str, pd.Series]:
        close = data["close"]
        open_ = data["open"]
        high = data["high"]
        low = data["low"]
        volume = data["volume"].fillna(0.0)

        atr = self._atr(high, low, close, self.params["atr_period"])
        atr_pct = atr / close.replace(0, np.nan)

        ema_trend = close.ewm(span=self.params["trend_ema_period"], adjust=False).mean()
        trend_slope = (ema_trend - ema_trend.shift(self.params["trend_slope_bars"]))
        trend_slope = trend_slope / (atr * max(1, self.params["trend_slope_bars"])).replace(0, np.nan)

        price_change = close.diff()
        sigma = price_change.rolling(self.params["bvc_sigma_window"]).std()
        sigma_safe = sigma.replace(0, np.nan)
        z = price_change / sigma_safe
        buy_ratio = self._norm_cdf(z).clip(0.0, 1.0).fillna(0.5)

        buy_vol = volume * buy_ratio
        sell_vol = volume - buy_vol
        delta_vol = buy_vol - sell_vol
        cvd = delta_vol.cumsum()
        cvd_slope = (cvd - cvd.shift(self.params["cvd_slope_window"])) / max(
            1, self.params["cvd_slope_window"]
        )

        imbalance = delta_vol / volume.replace(0, np.nan)
        imb_mean = imbalance.rolling(self.params["imbalance_z_window"]).mean().shift(1)
        imb_std = imbalance.rolling(self.params["imbalance_z_window"]).std().shift(1)
        imbalance_z = (imbalance - imb_mean) / imb_std.replace(0, np.nan)

        bucket_bars = max(1, int(self.params["vpin_bucket_bars"]))
        bucket_id = pd.Series(np.arange(len(data)) // bucket_bars, index=data.index)
        bucket_frame = pd.DataFrame({"bucket": bucket_id, "buy": buy_vol, "sell": sell_vol})
        bucket_sum = bucket_frame.groupby("bucket")[["buy", "sell"]].sum()
        bucket_total = (bucket_sum["buy"] + bucket_sum["sell"]).replace(0, np.nan)
        bucket_imbalance = (bucket_sum["buy"] - bucket_sum["sell"]).abs() / bucket_total
        bucket_vpin = bucket_imbalance.rolling(self.params["vpin_window"]).mean()
        vpin = bucket_id.map(bucket_vpin)

        vpin_mean = vpin.rolling(self.params["vpin_z_window"]).mean()
        vpin_std = vpin.rolling(self.params["vpin_z_window"]).std()
        vpin_z = (vpin - vpin_mean) / vpin_std.replace(0, np.nan)

        swing_low = low.rolling(self.params["swing_lookback"]).min().shift(1)
        swing_high = high.rolling(self.params["swing_lookback"]).max().shift(1)

        price_low_min = low.rolling(self.params["cvd_lookback"]).min().shift(1)
        price_high_max = high.rolling(self.params["cvd_lookback"]).max().shift(1)
        cvd_min = cvd.rolling(self.params["cvd_lookback"]).min().shift(1)
        cvd_max = cvd.rolling(self.params["cvd_lookback"]).max().shift(1)

        bar_range = (high - low).replace(0, np.nan)
        body_ratio = ((close - open_) / bar_range).fillna(0.0)
        vol_ma = volume.rolling(self.params["obi_vol_window"]).mean()
        obi = body_ratio * (volume / vol_ma.replace(0, np.nan))

        return {
            "atr": atr,
            "atr_pct": atr_pct,
            "ema_trend": ema_trend,
            "trend_slope": trend_slope,
            "delta_vol": delta_vol,
            "cvd": cvd,
            "cvd_slope": cvd_slope,
            "imbalance_z": imbalance_z,
            "vpin": vpin,
            "vpin_z": vpin_z,
            "swing_low": swing_low,
            "swing_high": swing_high,
            "price_low_min": price_low_min,
            "price_high_max": price_high_max,
            "cvd_min": cvd_min,
            "cvd_max": cvd_max,
            "body_ratio": body_ratio,
            "obi_proxy": obi,
        }

    def _warmup_bars(self) -> int:
        return max(
            int(self.params["swing_lookback"]),
            int(self.params["cvd_lookback"]),
            int(self.params["atr_period"]),
            int(self.params["trend_ema_period"]),
            int(self.params["trend_slope_bars"]),
            int(self.params["bvc_sigma_window"]),
            int(self.params["imbalance_z_window"]),
            int(self.params["vpin_bucket_bars"]) * int(self.params["vpin_window"]),
            int(self.params["vpin_z_window"]),
            int(self.params["cvd_slope_window"]),
        ) + 5

    def _sync_position_state(self, data: pd.DataFrame, idx: int) -> None:
        if not self._in_position or idx <= 0:
            return

        prev_low = data["low"].iloc[idx - 1]
        prev_high = data["high"].iloc[idx - 1]

        if self._position_side == "long":
            if self._current_stop and prev_low <= self._current_stop:
                self._in_position = False
                return
            if self._current_tp and prev_high >= self._current_tp:
                self._in_position = False
                return
        else:
            if self._current_stop and prev_high >= self._current_stop:
                self._in_position = False
                return
            if self._current_tp and prev_low <= self._current_tp:
                self._in_position = False
                return

    def generate_signals(self, data: pd.DataFrame, idx: int) -> Optional[Signal]:
        warmup = self._warmup_bars()
        if idx < warmup:
            return None

        close = data["close"].iloc[idx]
        open_ = data["open"].iloc[idx]
        high = data["high"].iloc[idx]
        low = data["low"].iloc[idx]
        atr = data["atr"].iloc[idx]
        atr_pct = data["atr_pct"].iloc[idx]
        ema_trend = data["ema_trend"].iloc[idx]
        trend_slope = data["trend_slope"].iloc[idx]
        vpin_z = data["vpin_z"].iloc[idx]
        swing_low = data["swing_low"].iloc[idx]
        swing_high = data["swing_high"].iloc[idx]
        cvd = data["cvd"].iloc[idx]
        cvd_slope = data["cvd_slope"].iloc[idx]
        cvd_min = data["cvd_min"].iloc[idx]
        cvd_max = data["cvd_max"].iloc[idx]
        price_low_min = data["price_low_min"].iloc[idx]
        price_high_max = data["price_high_max"].iloc[idx]
        imbalance_z = data["imbalance_z"].iloc[idx]
        body_ratio = data["body_ratio"].iloc[idx]
        obi = data["obi_proxy"].iloc[idx]

        if pd.isna(atr) or atr <= 0:
            return None

        symbol = data.attrs.get("symbol", "ASSET")
        ts = data.index[idx]

        self._sync_position_state(data, idx)

        if self._in_position:
            bars_held = idx - self._entry_idx
            self._highest_since_entry = max(self._highest_since_entry, high)
            self._lowest_since_entry = min(self._lowest_since_entry, low)
            if bars_held >= self.params["max_hold_bars"]:
                self._in_position = False
                self._last_signal_bar = idx
                return Signal(
                    signal_type=SignalType.CLOSE,
                    symbol=symbol,
                    timestamp=ts,
                    price=close,
                    reason="time_exit",
                )

            if self.params["exit_on_cvd_divergence"]:
                if self._position_side == "long":
                    if close >= price_high_max and cvd < cvd_max:
                        self._in_position = False
                        self._last_signal_bar = idx
                        return Signal(
                            signal_type=SignalType.CLOSE,
                            symbol=symbol,
                            timestamp=ts,
                            price=close,
                            reason="cvd_divergence_exit",
                        )
                else:
                    if close <= price_low_min and cvd > cvd_min:
                        self._in_position = False
                        self._last_signal_bar = idx
                        return Signal(
                            signal_type=SignalType.CLOSE,
                            symbol=symbol,
                            timestamp=ts,
                            price=close,
                            reason="cvd_divergence_exit",
                        )

            trail_mult = self.params.get("trail_atr_mult", 0.0)
            if trail_mult and trail_mult > 0 and self._initial_risk > 0:
                if self._position_side == "long":
                    profit_r = (close - self._entry_price) / self._initial_risk
                else:
                    profit_r = (self._entry_price - close) / self._initial_risk

                if profit_r >= self.params["trail_activate_r"]:
                    self._trail_active = True

                if self._trail_active:
                    if self._position_side == "long":
                        new_stop = self._highest_since_entry - atr * trail_mult
                        if self.params["trail_floor_at_entry"]:
                            new_stop = max(new_stop, self._entry_price)
                        if new_stop > self._current_stop:
                            self._current_stop = new_stop
                            return Signal(
                                signal_type=SignalType.UPDATE_STOP,
                                symbol=symbol,
                                timestamp=ts,
                                price=close,
                                stop_loss=new_stop,
                                reason="trail_stop_update",
                            )
                    else:
                        new_stop = self._lowest_since_entry + atr * trail_mult
                        if self.params["trail_floor_at_entry"]:
                            new_stop = min(new_stop, self._entry_price)
                        if new_stop < self._current_stop:
                            self._current_stop = new_stop
                            return Signal(
                                signal_type=SignalType.UPDATE_STOP,
                                symbol=symbol,
                                timestamp=ts,
                                price=close,
                                stop_loss=new_stop,
                                reason="trail_stop_update",
                            )

            return None

        if idx - self._last_signal_bar < self.params["cooldown_bars"]:
            return None

        if pd.isna(vpin_z) or vpin_z < self.params["vpin_z_threshold"]:
            self._reset_setup()
            return None

        if atr_pct < self.params["min_atr_pct"] or atr_pct > self.params["max_atr_pct"]:
            self._reset_setup()
            return None

        if self.params.get("use_trend_filter", True):
            if pd.isna(ema_trend) or pd.isna(trend_slope):
                self._reset_setup()
                return None
            slope_min = self.params["trend_slope_min"]
            long_ok = (
                self.params["allow_long"]
                and close > ema_trend
                and trend_slope >= slope_min
            )
            short_ok = (
                self.params["allow_short"]
                and close < ema_trend
                and trend_slope <= -slope_min
            )
            if not (long_ok or short_ok):
                self._reset_setup()
                return None

        if self._state == "idle":
            sweep_buffer = atr * self.params["sweep_atr_mult"]
            if self.params["allow_long"] and not pd.isna(swing_low):
                if low <= swing_low - sweep_buffer:
                    self._state = "swept"
                    self._sweep_dir = 1
                    self._sweep_idx = idx
                    self._sweep_price = low
                    self._swing_high_at_sweep = float(swing_high) if not pd.isna(swing_high) else 0.0
                    self._swing_low_at_sweep = float(swing_low) if not pd.isna(swing_low) else 0.0
                    return None

            if self.params["allow_short"] and not pd.isna(swing_high):
                if high >= swing_high + sweep_buffer:
                    self._state = "swept"
                    self._sweep_dir = -1
                    self._sweep_idx = idx
                    self._sweep_price = high
                    self._swing_high_at_sweep = float(swing_high) if not pd.isna(swing_high) else 0.0
                    self._swing_low_at_sweep = float(swing_low) if not pd.isna(swing_low) else 0.0
                    return None

            return None

        if self._state == "swept":
            if idx - self._sweep_idx > self.params["setup_timeout_bars"]:
                self._reset_setup()
                return None

            if self._sweep_dir == 1:
                self._sweep_price = min(self._sweep_price, low)
                cvd_ok = cvd >= (cvd_min + self.params["cvd_divergence_threshold"])
                imb_ok = imbalance_z >= self.params["footprint_z_threshold"]
                if cvd_ok and imb_ok:
                    self._state = "absorbed"
                return None

            if self._sweep_dir == -1:
                self._sweep_price = max(self._sweep_price, high)
                cvd_ok = cvd <= (cvd_max - self.params["cvd_divergence_threshold"])
                imb_ok = imbalance_z <= -self.params["footprint_z_threshold"]
                if cvd_ok and imb_ok:
                    self._state = "absorbed"
                return None

            return None

        if self._state == "absorbed":
            if idx - self._sweep_idx > self.params["setup_timeout_bars"]:
                self._reset_setup()
                return None

            if self._sweep_dir == 1:
                swing_level = self._swing_high_at_sweep
                trigger_imbalance = self.params["trigger_imbalance_z"]
                body_thresh = self.params["body_ratio_threshold"]
                cvd_slope_thresh = self.params["cvd_slope_threshold"]

                if (
                    swing_level
                    and close > swing_level
                    and obi >= self.params["obi_threshold"]
                    and imbalance_z >= trigger_imbalance
                    and body_ratio >= body_thresh
                    and cvd_slope >= cvd_slope_thresh
                ):
                    stop_loss = self._sweep_price - atr * self.params["stop_atr_mult"]
                    risk_dist = close - stop_loss
                    if risk_dist <= 0:
                        self._reset_setup()
                        return None

                    take_profit = close + risk_dist * self.params["rr_ratio"]
                    if self.params["tp_use_swing"] and swing_level > close:
                        take_profit = max(take_profit, swing_level)

                    self._in_position = True
                    self._position_side = "long"
                    self._entry_idx = idx
                    self._entry_price = close
                    self._initial_risk = risk_dist
                    self._current_stop = stop_loss
                    self._current_tp = take_profit
                    self._trail_active = False
                    self._highest_since_entry = high
                    self._lowest_since_entry = low
                    self._last_signal_bar = idx
                    self._reset_setup()

                    return Signal(
                        signal_type=SignalType.LONG,
                        symbol=symbol,
                        timestamp=ts,
                        price=close,
                        stop_loss=stop_loss,
                        take_profit=take_profit,
                        risk_pct=self.params["risk_per_trade"],
                        reason="microstructure_long",
                    )

                return None

            if self._sweep_dir == -1:
                swing_level = self._swing_low_at_sweep
                trigger_imbalance = self.params["trigger_imbalance_z"]
                body_thresh = self.params["body_ratio_threshold"]
                cvd_slope_thresh = self.params["cvd_slope_threshold"]

                if (
                    swing_level
                    and close < swing_level
                    and obi <= -self.params["obi_threshold"]
                    and imbalance_z <= -trigger_imbalance
                    and body_ratio <= -body_thresh
                    and cvd_slope <= -cvd_slope_thresh
                ):
                    stop_loss = self._sweep_price + atr * self.params["stop_atr_mult"]
                    risk_dist = stop_loss - close
                    if risk_dist <= 0:
                        self._reset_setup()
                        return None

                    take_profit = close - risk_dist * self.params["rr_ratio"]
                    if self.params["tp_use_swing"] and swing_level < close and swing_level > 0:
                        take_profit = min(take_profit, swing_level)

                    self._in_position = True
                    self._position_side = "short"
                    self._entry_idx = idx
                    self._entry_price = close
                    self._initial_risk = risk_dist
                    self._current_stop = stop_loss
                    self._current_tp = take_profit
                    self._trail_active = False
                    self._highest_since_entry = high
                    self._lowest_since_entry = low
                    self._last_signal_bar = idx
                    self._reset_setup()

                    return Signal(
                        signal_type=SignalType.SHORT,
                        symbol=symbol,
                        timestamp=ts,
                        price=close,
                        stop_loss=stop_loss,
                        take_profit=take_profit,
                        risk_pct=self.params["risk_per_trade"],
                        reason="microstructure_short",
                    )

            return None

        return None
