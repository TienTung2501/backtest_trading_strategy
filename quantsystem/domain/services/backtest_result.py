"""Backtest result container (domain service output)."""

from dataclasses import dataclass, field
from datetime import datetime
import json
from pathlib import Path
from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd

from quantsystem.domain.entities import TradeRecord
from quantsystem.domain.services.performance_metrics import infer_periods_per_year


@dataclass
class BacktestResult:
    """Complete backtest result with statistics."""

    strategy_name: str
    symbol: str
    timeframe: str
    start_date: datetime
    end_date: datetime
    initial_capital: float
    final_capital: float

    trades: List[TradeRecord] = field(default_factory=list)
    equity_curve: Optional[pd.Series] = None
    drawdown_curve: Optional[pd.Series] = None
    strategy_diagnostics: Dict[str, Any] = field(default_factory=dict)

    @property
    def total_return(self) -> float:
        return (self.final_capital - self.initial_capital) / self.initial_capital

    @property
    def total_trades(self) -> int:
        return len(self.trades)

    @property
    def winning_trades(self) -> int:
        return sum(1 for t in self.trades if t.is_winner)

    @property
    def win_rate(self) -> float:
        if not self.trades:
            return 0.0
        return self.winning_trades / len(self.trades)

    @property
    def profit_factor(self) -> float:
        gp = sum(t.pnl for t in self.trades if t.pnl > 0)
        gl = abs(sum(t.pnl for t in self.trades if t.pnl < 0))
        if gl == 0:
            return float("inf") if gp > 0 else 0.0
        return gp / gl

    @property
    def max_drawdown(self) -> float:
        if self.drawdown_curve is None or len(self.drawdown_curve) == 0:
            return 0.0
        return float(self.drawdown_curve.min())

    @property
    def sharpe_ratio(self) -> float:
        if self.equity_curve is None or len(self.equity_curve) < 2:
            return 0.0
        returns = self.equity_curve.pct_change().dropna()
        if returns.std() == 0:
            return 0.0
        periods = infer_periods_per_year(self.timeframe, self.equity_curve)
        return float(returns.mean() / returns.std() * np.sqrt(periods))

    @property
    def expectancy(self) -> float:
        if not self.trades:
            return 0.0
        return sum(t.pnl for t in self.trades) / len(self.trades)

    def summary(self) -> Dict[str, Any]:
        return {
            "strategy": self.strategy_name,
            "symbol": self.symbol,
            "timeframe": self.timeframe,
            "total_return": f"{self.total_return * 100:+.2f}%",
            "final_capital": f"${self.final_capital:,.2f}",
            "total_trades": self.total_trades,
            "win_rate": f"{self.win_rate * 100:.1f}%",
            "profit_factor": f"{self.profit_factor:.2f}",
            "max_drawdown": f"{abs(self.max_drawdown) * 100:.2f}%",
            "sharpe_ratio": f"{self.sharpe_ratio:.2f}",
        }

    def trades_dataframe(self) -> pd.DataFrame:
        if not self.trades:
            return pd.DataFrame()
        return pd.DataFrame([trade.to_dict() for trade in self.trades])

    def to_dict(self) -> Dict[str, Any]:
        payload: Dict[str, Any] = {
            "strategy_name": self.strategy_name,
            "symbol": self.symbol,
            "timeframe": self.timeframe,
            "start_date": self.start_date.isoformat(),
            "end_date": self.end_date.isoformat(),
            "initial_capital": self.initial_capital,
            "final_capital": self.final_capital,
            "summary": self.summary(),
            "trades": [trade.to_dict() for trade in self.trades],
        }
        if self.strategy_diagnostics:
            payload["strategy_diagnostics"] = dict(self.strategy_diagnostics)
        return payload

    def save_json(self, file_path: str) -> None:
        path = Path(file_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("w", encoding="utf-8") as f:
            json.dump(self.to_dict(), f, indent=2)

    def save_trades_csv(self, file_path: str) -> None:
        path = Path(file_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        self.trades_dataframe().to_csv(path, index=False)
