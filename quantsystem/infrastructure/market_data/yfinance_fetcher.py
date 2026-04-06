"""Market data fetcher using Yahoo Finance."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pandas as pd


class YFinanceFetcher:
    """Fetch OHLCV candles from Yahoo Finance."""

    INTERVAL_MAP = {
        "1m": "1m",
        "5m": "5m",
        "15m": "15m",
        "30m": "30m",
        "1h": "60m",
        "1d": "1d",
        "1w": "1wk",
    }

    def fetch(
        self,
        symbol: str,
        timeframe: str,
        start: datetime,
        end: datetime,
        auto_adjust: bool = False,
    ) -> pd.DataFrame:
        try:
            import yfinance as yf
        except Exception as exc:
            raise RuntimeError(
                "yfinance is required for fetch mode. Install with `pip install yfinance`."
            ) from exc

        interval = self.INTERVAL_MAP.get(timeframe)
        if interval is None:
            raise ValueError(
                f"Unsupported timeframe '{timeframe}' for yfinance fetch. "
                f"Supported: {sorted(self.INTERVAL_MAP.keys())}"
            )

        start_dt = _ensure_naive(start)
        end_dt = _ensure_naive(end + timedelta(days=1))

        data = yf.download(
            tickers=symbol,
            start=start_dt,
            end=end_dt,
            interval=interval,
            auto_adjust=bool(auto_adjust),
            progress=False,
            threads=False,
        )

        if data is None or len(data) == 0:
            return pd.DataFrame(columns=["open", "high", "low", "close", "volume"])

        if isinstance(data.columns, pd.MultiIndex):
            data.columns = data.columns.get_level_values(0)

        rename_map = {
            "Open": "open",
            "High": "high",
            "Low": "low",
            "Close": "close",
            "Volume": "volume",
        }
        data = data.rename(columns=rename_map)

        required = ["open", "high", "low", "close", "volume"]
        for col in required:
            if col not in data.columns:
                data[col] = 0.0

        out = data[required].dropna(subset=["open", "high", "low", "close"])
        if out.index.tz is None:
            out.index = out.index.tz_localize("UTC")
        else:
            out.index = out.index.tz_convert("UTC")

        return out


def _ensure_naive(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt
    return dt.astimezone(timezone.utc).replace(tzinfo=None)
