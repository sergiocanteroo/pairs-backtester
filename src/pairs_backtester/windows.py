"""Walk-forward windows: a formation period to choose pairs, then a period to trade them."""

from dataclasses import dataclass

import pandas as pd

from pairs_backtester.config import StrategyConfig


@dataclass(frozen=True)
class Window:
    """Index positions; formation is [form_start, trade_start), trading [trade_start, trade_end)."""

    form_start: int
    trade_start: int
    trade_end: int


def make_windows(
    index: pd.DatetimeIndex, period: tuple[str, str], cfg: StrategyConfig
) -> list[Window]:
    """Consecutive trading windows covering `period` (both dates inclusive)."""
    start = int(index.searchsorted(pd.Timestamp(period[0]), side="left"))
    end = int(index.searchsorted(pd.Timestamp(period[1]), side="right"))
    if start < cfg.formation_days:
        raise ValueError(
            f"{period[0]} has {start} earlier days; formation needs {cfg.formation_days}"
        )
    windows = [
        Window(trade - cfg.formation_days, trade, min(trade + cfg.trading_days, end))
        for trade in range(start, end, cfg.trading_days)
    ]
    return [w for w in windows if w.trade_end - w.trade_start >= cfg.min_trading_days]
