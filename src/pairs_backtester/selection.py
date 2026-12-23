"""Choose the pairs to trade using only the formation window."""

from collections import Counter
from dataclasses import dataclass
from itertools import combinations

import numpy as np
import pandas as pd

from pairs_backtester.cointegration import PairFit, benjamini_hochberg, evaluate_pair
from pairs_backtester.config import StrategyConfig


@dataclass
class Selection:
    """Chosen pairs plus counts over every pair tested, before the other filters."""

    pairs: list[PairFit]
    tested: int
    below_p: int
    fdr_survivors: int


def choose_pairs(fits: list[PairFit], cfg: StrategyConfig) -> list[PairFit]:
    """Filter, rank by p-value (ties: by name) and cap the number of pairs per ticker."""
    valid = [
        f
        for f in fits
        if f.p_value < cfg.p_max
        and cfg.beta_min <= f.beta <= cfg.beta_max
        and cfg.half_life_min <= f.half_life <= cfg.half_life_max
    ]
    chosen: list[PairFit] = []
    uses: Counter[str] = Counter()
    for f in sorted(valid, key=lambda f: (f.p_value, f.y, f.x)):
        if len(chosen) == cfg.max_pairs:
            break
        if max(uses[f.y], uses[f.x]) < cfg.max_pairs_per_ticker:
            chosen.append(f)
            uses.update((f.y, f.x))
    return chosen


def select_pairs(
    formation: pd.DataFrame, sectors: dict[str, list[str]], cfg: StrategyConfig
) -> Selection:
    """Test every same-sector pair with complete prices in the formation window."""
    logs = np.log(formation.dropna(axis="columns"))
    fits = [
        evaluate_pair(logs[a], logs[b])
        for tickers in sectors.values()
        for a, b in combinations([t for t in tickers if t in logs.columns], 2)
    ]
    p_values = np.array([f.p_value for f in fits])
    return Selection(
        pairs=choose_pairs(fits, cfg),
        tested=len(fits),
        below_p=int((p_values < cfg.p_max).sum()),
        fdr_survivors=int(benjamini_hochberg(p_values, cfg.fdr_q).sum()),
    )
