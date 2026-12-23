"""Join the walk-forward windows into one portfolio of equally sized slots."""

from dataclasses import dataclass

import numpy as np
import pandas as pd

from pairs_backtester.config import StrategyConfig
from pairs_backtester.engine import trade_pair
from pairs_backtester.selection import Selection, select_pairs
from pairs_backtester.windows import Window

TRADE_COLUMNS = ["window", "y", "x", "side", "entry_date", "exit_date", "pnl"]


@dataclass
class BacktestResult:
    """Daily net returns, one row per trade (pnl per unit of slot capital) and the selections."""

    returns: pd.Series
    trades: pd.DataFrame
    selections: list[Selection]


def combine_slots(pnls: list[np.ndarray], n_days: int, max_pairs: int) -> np.ndarray:
    """Daily returns of one window; slot capital is fixed at its start and empty slots earn 0."""
    if len(pnls) > max_pairs:
        raise ValueError(f"{len(pnls)} pairs do not fit in {max_pairs} slots")
    daily_pnl = sum(pnls, np.zeros(n_days)) / max_pairs
    equity = np.concatenate([[1.0], 1 + daily_pnl.cumsum()])
    return equity[1:] / equity[:-1] - 1


def select_all(
    prices: pd.DataFrame,
    sectors: dict[str, list[str]],
    windows: list[Window],
    cfg: StrategyConfig,
) -> list[Selection]:
    """Choose the pairs of each window from its own formation prices."""
    return [
        select_pairs(prices.iloc[w.form_start : w.trade_start], sectors, cfg) for w in windows
    ]


def run_backtest(
    prices: pd.DataFrame,
    windows: list[Window],
    selections: list[Selection],
    cfg: StrategyConfig,
) -> BacktestResult:
    """Trade every window; each one starts with the capital left by the previous one."""
    returns, rows = [], []
    for number, (window, selection) in enumerate(zip(windows, selections, strict=True)):
        days = prices.iloc[window.trade_start : window.trade_end]
        pnls = []
        for fit in selection.pairs:
            result = trade_pair(days[fit.y].to_numpy(), days[fit.x].to_numpy(), fit, cfg)
            pnls.append(result.pnl)
            rows += [
                (number, fit.y, fit.x, t.side, days.index[t.entry], days.index[t.exit], t.pnl)
                for t in result.trades
            ]
        returns.append(pd.Series(combine_slots(pnls, len(days), cfg.max_pairs), days.index))
    return BacktestResult(
        returns=pd.concat(returns),
        trades=pd.DataFrame(rows, columns=TRADE_COLUMNS),
        selections=selections,
    )
