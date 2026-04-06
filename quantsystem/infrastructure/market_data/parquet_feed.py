"""Parquet-backed market data adapter (infrastructure)."""

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, Optional
import logging

import pandas as pd

from quantsystem.application.ports import MarketDataPort

logger = logging.getLogger(__name__)

RESAMPLE_RULE_MAP = {
    "5m": "5min",
    "15m": "15min",
    "30m": "30min",
    "1h": "1h",
    "4h": "4h",
    "1d": "1D",
    "1w": "1W",
    "1M": "1MS",
}


class ParquetStore:
    """Year-partitioned Parquet storage for OHLCV candles."""

    def __init__(self, storage_dir: str = "storage/candles", compression: str = "zstd"):
        self.storage_dir = Path(storage_dir)
        self.compression = compression
        self._metadata_path = self.storage_dir / "metadata.json"
        self.storage_dir.mkdir(parents=True, exist_ok=True)

    def query(self, symbol: str, timeframe: str, start: datetime, end: datetime) -> pd.DataFrame:
        symbol_dir = self.storage_dir / symbol / timeframe
        if not symbol_dir.exists():
            return pd.DataFrame()

        dfs = []
        for year in range(start.year, end.year + 1):
            path = symbol_dir / f"{year}.parquet"
            if path.exists():
                try:
                    dfs.append(pd.read_parquet(path))
                except Exception as exc:
                    logger.error("Error reading %s: %s", path, exc)

        if not dfs:
            return pd.DataFrame()

        combined = pd.concat(dfs).sort_index()
        if combined.index.tz is None:
            combined.index = combined.index.tz_localize("UTC")

        start_utc = start.replace(tzinfo=timezone.utc) if start.tzinfo is None else start
        end_utc = end.replace(tzinfo=timezone.utc) if end.tzinfo is None else end

        return combined[(combined.index >= start_utc) & (combined.index <= end_utc)]

    def store(self, symbol: str, timeframe: str, data: pd.DataFrame, overwrite: bool = False) -> int:
        if data is None or len(data) == 0:
            return 0
        if not isinstance(data.index, pd.DatetimeIndex):
            raise ValueError("DataFrame must have DatetimeIndex")

        symbol_dir = self.storage_dir / symbol / timeframe
        symbol_dir.mkdir(parents=True, exist_ok=True)

        data = data.copy()
        data["_year"] = data.index.year
        total = 0

        for year in data["_year"].unique():
            year_data = data[data["_year"] == year].drop(columns=["_year"])
            path = symbol_dir / f"{year}.parquet"

            if path.exists() and not overwrite:
                existing = pd.read_parquet(path)
                combined = pd.concat([existing, year_data])
                combined = combined[~combined.index.duplicated(keep="last")].sort_index()
                year_data = combined

            year_data.to_parquet(path, compression=self.compression, index=True)
            total += len(year_data)

        self.refresh_metadata()
        return total

    def refresh_metadata(self) -> Dict[str, Any]:
        """Rebuild metadata.json files from parquet storage state."""
        symbols: Dict[str, Any] = {}

        if not self.storage_dir.exists():
            return {"symbols": [], "timeframes": {}}

        for symbol_dir in sorted(self.storage_dir.iterdir()):
            if not symbol_dir.is_dir():
                continue
            symbol = symbol_dir.name
            tf_map: Dict[str, Any] = {}

            for tf_dir in sorted(symbol_dir.iterdir()):
                if not tf_dir.is_dir():
                    continue
                timeframe = tf_dir.name
                files = sorted(tf_dir.glob("*.parquet"))
                if not files:
                    continue

                first_date = None
                last_date = None
                bar_count = 0

                for file_path in files:
                    try:
                        df = pd.read_parquet(file_path)
                    except Exception as exc:
                        logger.warning("Could not read parquet %s: %s", file_path, exc)
                        continue

                    if len(df) == 0:
                        continue

                    idx = df.index
                    if not isinstance(idx, pd.DatetimeIndex):
                        idx = pd.to_datetime(idx)
                    if idx.tz is None:
                        idx = idx.tz_localize("UTC")

                    file_first = idx.min()
                    file_last = idx.max()
                    if first_date is None or file_first < first_date:
                        first_date = file_first
                    if last_date is None or file_last > last_date:
                        last_date = file_last
                    bar_count += len(df)

                if first_date is None or last_date is None:
                    continue

                now = datetime.now(timezone.utc).isoformat()
                tf_map[timeframe] = {
                    "first_date": first_date.isoformat(),
                    "last_date": last_date.isoformat(),
                    "bar_count": int(bar_count),
                    "updated_at": now,
                }

            if tf_map:
                now = datetime.now(timezone.utc).isoformat()
                symbol_meta = {
                    "symbol": symbol,
                    "timeframes": tf_map,
                    "updated_at": now,
                }
                symbols[symbol] = symbol_meta

                symbol_meta_path = symbol_dir / "metadata.json"
                with symbol_meta_path.open("w", encoding="utf-8") as f:
                    json.dump(symbol_meta, f, indent=2)

        global_meta = {
            "symbols": sorted(symbols.keys()),
            "timeframes": {
                symbol: sorted(meta["timeframes"].keys()) for symbol, meta in symbols.items()
            },
            "updated_at": datetime.now(timezone.utc).isoformat(),
        }

        with self._metadata_path.open("w", encoding="utf-8") as f:
            json.dump(global_meta, f, indent=2)

        return global_meta

    def get_status(self, symbol: str | None = None) -> Dict[str, Any]:
        """Return metadata status for one symbol or all symbols."""
        if symbol:
            symbol_meta_path = self.storage_dir / symbol / "metadata.json"
            if not symbol_meta_path.exists():
                self.refresh_metadata()
            if symbol_meta_path.exists():
                with symbol_meta_path.open("r", encoding="utf-8") as f:
                    return json.load(f)
            return {"symbol": symbol, "timeframes": {}, "updated_at": None}

        if not self._metadata_path.exists():
            self.refresh_metadata()
        if self._metadata_path.exists():
            with self._metadata_path.open("r", encoding="utf-8") as f:
                return json.load(f)
        return {"symbols": [], "timeframes": {}, "updated_at": None}

    def audit_duplicates(self) -> Dict[str, Any]:
        """Audit duplicate timestamps across all symbol/timeframe datasets."""
        groups = []

        for symbol, timeframe, files in self._iter_parquet_groups():
            total_rows = 0
            within_file_duplicates = 0
            indices: list[pd.DatetimeIndex] = []

            for file_path in files:
                df = pd.read_parquet(file_path)
                idx = _ensure_datetime_index(df.index)
                total_rows += len(idx)
                within_file_duplicates += int(idx.duplicated().sum())
                indices.append(idx)

            merged_idx = indices[0]
            for idx in indices[1:]:
                merged_idx = merged_idx.append(idx)

            cross_file_duplicates = int(merged_idx.duplicated().sum())
            unique_rows = int(len(merged_idx.unique()))

            groups.append(
                {
                    "symbol": symbol,
                    "timeframe": timeframe,
                    "rows_total": int(total_rows),
                    "rows_unique": unique_rows,
                    "duplicate_within_file": int(within_file_duplicates),
                    "duplicate_cross_file": int(cross_file_duplicates),
                }
            )

        duplicate_groups = [
            g
            for g in groups
            if g["duplicate_within_file"] > 0 or g["duplicate_cross_file"] > 0
        ]

        return {
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "group_count": len(groups),
            "duplicate_group_count": len(duplicate_groups),
            "groups": groups,
            "duplicate_groups": duplicate_groups,
        }

    def clean_duplicates(self) -> Dict[str, Any]:
        """Deduplicate all datasets and rewrite year partitions when needed."""
        audit = self.audit_duplicates()
        if not audit["duplicate_groups"]:
            return {
                "cleaned": False,
                "message": "No duplicate timestamps detected",
                "duplicate_group_count": 0,
                "updated_at": datetime.now(timezone.utc).isoformat(),
            }

        repaired = []
        for group in audit["duplicate_groups"]:
            symbol = group["symbol"]
            timeframe = group["timeframe"]
            tf_dir = self.storage_dir / symbol / timeframe
            files = sorted(tf_dir.glob("*.parquet"))
            if not files:
                continue

            parts = []
            for file_path in files:
                df = pd.read_parquet(file_path)
                if len(df) == 0:
                    continue
                idx = _ensure_datetime_index(df.index)
                df = df.copy()
                df.index = idx
                parts.append(df)

            if not parts:
                continue

            combined = pd.concat(parts).sort_index()
            before_rows = int(len(combined))
            combined = combined[~combined.index.duplicated(keep="last")]
            after_rows = int(len(combined))

            for file_path in files:
                file_path.unlink(missing_ok=True)

            combined = combined.copy()
            combined["_year"] = combined.index.year
            for year in sorted(combined["_year"].unique()):
                year_df = combined[combined["_year"] == year].drop(columns=["_year"])
                out_path = tf_dir / f"{int(year)}.parquet"
                year_df.to_parquet(out_path, compression=self.compression, index=True)

            repaired.append(
                {
                    "symbol": symbol,
                    "timeframe": timeframe,
                    "rows_before": before_rows,
                    "rows_after": after_rows,
                    "removed_rows": before_rows - after_rows,
                }
            )

        self.refresh_metadata()
        return {
            "cleaned": True,
            "duplicate_group_count": len(audit["duplicate_groups"]),
            "repaired_groups": repaired,
            "updated_at": datetime.now(timezone.utc).isoformat(),
        }

    def prune_redundant_derived_from_1m(self) -> Dict[str, Any]:
        """Remove higher-timeframe bars overlapped by available 1m history."""
        root_file_cleanup: list[Dict[str, Any]] = []
        pruned_groups: list[Dict[str, Any]] = []

        for symbol_dir in sorted(self.storage_dir.iterdir()):
            if not symbol_dir.is_dir():
                continue

            symbol = symbol_dir.name

            # Remove stale parquet files directly under symbol root.
            root_parquet = sorted(symbol_dir.glob("*.parquet"))
            if root_parquet:
                for file_path in root_parquet:
                    file_path.unlink(missing_ok=True)
                root_file_cleanup.append(
                    {
                        "symbol": symbol,
                        "removed_root_parquet_files": len(root_parquet),
                    }
                )

            base_dir = symbol_dir / "1m"
            if not base_dir.exists():
                continue

            base_files = sorted(base_dir.glob("*.parquet"))
            if not base_files:
                continue

            base_first, base_last = _parquet_range(base_files)
            if base_first is None or base_last is None:
                continue

            for tf_dir in sorted(symbol_dir.iterdir()):
                if not tf_dir.is_dir():
                    continue

                timeframe = tf_dir.name
                if timeframe == "1m":
                    continue
                if timeframe not in RESAMPLE_RULE_MAP:
                    continue

                files = sorted(tf_dir.glob("*.parquet"))
                if not files:
                    continue

                removed_rows = 0
                touched_files = 0
                removed_files = 0

                for file_path in files:
                    df = pd.read_parquet(file_path)
                    if len(df) == 0:
                        file_path.unlink(missing_ok=True)
                        removed_files += 1
                        continue

                    idx = _ensure_datetime_index(df.index)
                    df = df.copy()
                    df.index = idx

                    keep_mask = (df.index < base_first) | (df.index > base_last)
                    filtered = df.loc[keep_mask]

                    removed = int(len(df) - len(filtered))
                    if removed <= 0:
                        continue

                    removed_rows += removed
                    touched_files += 1

                    if len(filtered) == 0:
                        file_path.unlink(missing_ok=True)
                        removed_files += 1
                    else:
                        filtered.to_parquet(file_path, compression=self.compression, index=True)

                if removed_rows > 0:
                    if not any(tf_dir.glob("*.parquet")):
                        try:
                            tf_dir.rmdir()
                        except OSError:
                            pass

                    pruned_groups.append(
                        {
                            "symbol": symbol,
                            "timeframe": timeframe,
                            "base_timeframe": "1m",
                            "base_first": base_first.isoformat(),
                            "base_last": base_last.isoformat(),
                            "removed_rows": removed_rows,
                            "touched_files": touched_files,
                            "removed_files": removed_files,
                        }
                    )

        changed = bool(root_file_cleanup or pruned_groups)
        if changed:
            self.refresh_metadata()

        return {
            "changed": changed,
            "root_file_cleanup": root_file_cleanup,
            "pruned_groups": pruned_groups,
            "updated_at": datetime.now(timezone.utc).isoformat(),
        }

    def _iter_parquet_groups(self) -> Iterable[tuple[str, str, list[Path]]]:
        for symbol_dir in sorted(self.storage_dir.iterdir()):
            if not symbol_dir.is_dir():
                continue
            symbol = symbol_dir.name
            for tf_dir in sorted(symbol_dir.iterdir()):
                if not tf_dir.is_dir():
                    continue
                files = sorted(tf_dir.glob("*.parquet"))
                if not files:
                    continue
                yield symbol, tf_dir.name, files


class HistoricalDataFeed(MarketDataPort):
    """MarketDataPort adapter backed by local Parquet files."""

    def __init__(self, storage_dir: str = "storage/candles"):
        self.store = ParquetStore(storage_dir)

    def get_candles(
        self,
        symbol: str,
        timeframe: str,
        start: Optional[datetime] = None,
        end: Optional[datetime] = None,
        limit: Optional[int] = None,
    ) -> pd.DataFrame:
        start_at = start or datetime(2000, 1, 1, tzinfo=timezone.utc)
        end_at = end or datetime(2100, 1, 1, tzinfo=timezone.utc)
        data = self.store.query(symbol, timeframe, start_at, end_at)

        if timeframe != "1m" and _needs_resample_fill(data, start_at, end_at):
            base_1m = self.store.query(symbol, "1m", start_at, end_at)
            if not base_1m.empty:
                resampled = _resample_ohlcv(base_1m, timeframe)
                if not resampled.empty:
                    data = _merge_ohlcv(data, resampled)

        if limit and len(data) > limit:
            data = data.iloc[-limit:]
        return data

    def get_latest(self, symbol: str, timeframe: str) -> Optional[pd.Series]:
        end = datetime.now(timezone.utc)
        start = datetime(end.year - 1, 1, 1, tzinfo=timezone.utc)
        data = self.store.query(symbol, timeframe, start, end)
        if data.empty:
            return None
        return data.iloc[-1]


def _needs_resample_fill(data: pd.DataFrame, start: datetime, end: datetime) -> bool:
    if data is None or len(data) == 0:
        return True

    idx = data.index
    if not isinstance(idx, pd.DatetimeIndex):
        idx = pd.to_datetime(idx)
    if idx.tz is None:
        idx = idx.tz_localize("UTC")

    return idx.min() > start or idx.max() < end


def _merge_ohlcv(base: pd.DataFrame, incoming: pd.DataFrame) -> pd.DataFrame:
    if base is None or len(base) == 0:
        return incoming.sort_index()
    combined = pd.concat([base, incoming]).sort_index()
    combined = combined[~combined.index.duplicated(keep="last")]
    return combined


def _resample_ohlcv(df: pd.DataFrame, timeframe: str) -> pd.DataFrame:
    rule = RESAMPLE_RULE_MAP.get(timeframe)
    if rule is None:
        return pd.DataFrame()

    required = ["open", "high", "low", "close"]
    if any(col not in df.columns for col in required):
        return pd.DataFrame()

    agg = {"open": "first", "high": "max", "low": "min", "close": "last"}
    if "volume" in df.columns:
        agg["volume"] = "sum"

    out = df.sort_index().resample(rule, closed="right", label="right").agg(agg)
    return out.dropna(subset=["open", "high", "low", "close"])


def _ensure_datetime_index(index: pd.Index) -> pd.DatetimeIndex:
    if not isinstance(index, pd.DatetimeIndex):
        index = pd.to_datetime(index)
    if index.tz is None:
        index = index.tz_localize("UTC")
    return index


def _parquet_range(files: list[Path]) -> tuple[datetime | None, datetime | None]:
    first: datetime | None = None
    last: datetime | None = None

    for file_path in files:
        df = pd.read_parquet(file_path)
        if len(df) == 0:
            continue
        idx = _ensure_datetime_index(df.index)
        file_first = idx.min().to_pydatetime()
        file_last = idx.max().to_pydatetime()

        if first is None or file_first < first:
            first = file_first
        if last is None or file_last > last:
            last = file_last

    return first, last
