"""Daily accounting of one pair, per unit of capital in its slot."""

from dataclasses import dataclass

import numpy as np

from pairs_backtester.cointegration import PairFit
from pairs_backtester.config import StrategyConfig
from pairs_backtester.signals import target_positions


@dataclass(frozen=True)
class Trade:
    """Entry and exit are days relative to the window; pnl is net of costs."""

    entry: int
    exit: int
    side: int
    pnl: float


@dataclass
class PairResult:
    pnl: np.ndarray
    trades: list[Trade]


def simulate_pair(
    py: np.ndarray, px: np.ndarray, beta: float, target: np.ndarray, cfg: StrategyConfig
) -> PairResult:
    """Execute each target at the next close and force the pair flat on the last day."""
    held = np.zeros(len(target), dtype=int)  # position after each close
    held[1:-1] = target[:-2]
    cost_rate = cfg.cost_bps / 10_000
    weight_y, weight_x = 1 / (1 + beta), beta / (1 + beta)

    pnl = np.zeros(len(target))
    trades: list[Trade] = []
    entry, units_y, units_x, daily_borrow, trade_pnl = 0, 0.0, 0.0, 0.0, 0.0
    for t in range(1, len(target)):
        side = held[t - 1]
        # First, the result of the position carried from the previous close.
        if side != 0:
            gain = units_y * (py[t] - py[t - 1]) + units_x * (px[t] - px[t - 1]) - daily_borrow
            if held[t] != side:
                gain -= cost_rate * (abs(units_y) * py[t] + abs(units_x) * px[t])
            pnl[t] += gain
            trade_pnl += gain
            if held[t] != side:
                trades.append(Trade(entry, t, int(side), float(trade_pnl)))
        # Then, any new position opened at this close.
        if held[t] != 0 and held[t] != side:
            entry = t
            units_y = held[t] * weight_y / py[t]
            units_x = -held[t] * weight_x / px[t]
            daily_borrow = cfg.borrow_annual / 252 * (weight_x if held[t] > 0 else weight_y)
            trade_pnl = -cost_rate * (weight_y + weight_x)
            pnl[t] += trade_pnl
    return PairResult(pnl, trades)


def trade_pair(py: np.ndarray, px: np.ndarray, fit: PairFit, cfg: StrategyConfig) -> PairResult:
    """Trade one window using the parameters frozen in formation."""
    if fit.std == 0:
        return PairResult(np.zeros(len(py)), [])
    spread = np.log(py) - fit.alpha - fit.beta * np.log(px)
    target = target_positions((spread - fit.mean) / fit.std, cfg)
    return simulate_pair(py, px, fit.beta, target, cfg)
