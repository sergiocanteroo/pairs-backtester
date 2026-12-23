"""Turn a z-score series into the position wanted at each close."""

import numpy as np

from pairs_backtester.config import StrategyConfig


def target_positions(z: np.ndarray, cfg: StrategyConfig) -> np.ndarray:
    """+1 long spread, -1 short, 0 out, using only z up to each day.

    Positions are never flipped directly, and a stop ends trading for the whole window.
    """
    target = np.zeros(len(z), dtype=int)
    position = 0
    for t, value in enumerate(z):
        if abs(value) >= cfg.stop_z:
            break
        if position == 0:
            if abs(value) >= cfg.entry_z:
                position = -1 if value > 0 else 1
        elif position * value >= -cfg.exit_z:
            position = 0
        target[t] = position
    return target
