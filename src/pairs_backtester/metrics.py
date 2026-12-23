"""Performance figures from daily returns."""

import numpy as np
import pandas as pd

from pairs_backtester.portfolio import BacktestResult

DAYS_PER_YEAR = 252


def sharpe(returns: np.ndarray) -> float | None:
    """Annualised Sharpe ratio over a 0% rate; None if returns never vary."""
    if len(returns) < 2 or np.ptp(returns) == 0:
        return None
    return float(returns.mean() / returns.std(ddof=1) * np.sqrt(DAYS_PER_YEAR))


def max_drawdown(returns: np.ndarray) -> float:
    """Largest fall from a peak, as a negative number; the starting capital is a peak too."""
    equity = np.concatenate([[1.0], np.cumprod(1 + returns)])
    return float((equity / np.maximum.accumulate(equity) - 1).min())


def summarize(result: BacktestResult, benchmark: pd.Series) -> dict:
    """Key figures; `benchmark` holds prices, including the day before the first return."""
    returns = result.returns.to_numpy()
    market = benchmark.pct_change(fill_method=None).loc[result.returns.index].to_numpy()
    trades = result.trades
    win_rate = mean_holding_days = None
    if len(trades):
        sessions = result.returns.index
        held = sessions.get_indexer(trades["exit_date"]) - sessions.get_indexer(
            trades["entry_date"]
        )
        win_rate = float((trades["pnl"] > 0).mean())
        mean_holding_days = float(held.mean())
    return {
        "annual_return": float(np.prod(1 + returns) ** (DAYS_PER_YEAR / len(returns)) - 1),
        "annual_vol": float(returns.std(ddof=1) * np.sqrt(DAYS_PER_YEAR)),
        "sharpe": sharpe(returns),
        "max_drawdown": max_drawdown(returns),
        "trades": len(trades),
        "win_rate": win_rate,
        "mean_holding_days": mean_holding_days,
        "market_beta": float(np.cov(returns, market)[0, 1] / market.var(ddof=1)),
    }
