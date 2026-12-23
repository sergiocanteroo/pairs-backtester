"""Checks against self-deception: bootstrap interval, random-pair placebo, verdict and lock."""

import json
from collections import Counter
from itertools import combinations
from pathlib import Path

import numpy as np
import pandas as pd

from pairs_backtester.cointegration import PairFit, fit_spread
from pairs_backtester.config import StrategyConfig
from pairs_backtester.engine import trade_pair
from pairs_backtester.metrics import sharpe
from pairs_backtester.portfolio import combine_slots
from pairs_backtester.selection import Selection
from pairs_backtester.windows import Window

MAX_DRAWS = 100


class HoldoutLocked(RuntimeError):
    """The holdout was already opened with another configuration or other data."""


def stationary_indices(n: int, mean_block: int, rng: np.random.Generator) -> np.ndarray:
    """Circular blocks with random starts and geometric lengths, covering n days."""
    new_block = rng.random(n) < 1 / mean_block
    new_block[0] = True
    days = np.arange(n)
    block_start = np.maximum.accumulate(np.where(new_block, days, 0))
    return (rng.integers(n, size=n)[block_start] + days - block_start) % n


def bootstrap_sharpe(
    returns: np.ndarray, n: int, mean_block: int, seed: int
) -> tuple[float, float] | None:
    """95% stationary-bootstrap interval of the Sharpe ratio; None if returns never vary."""
    if sharpe(returns) is None:
        return None
    rng = np.random.default_rng(seed)
    # A resample made only of idle days is cash, whose Sharpe is taken as 0.
    samples = [
        sharpe(returns[stationary_indices(len(returns), mean_block, rng)]) or 0.0 for _ in range(n)
    ]
    low, high = np.percentile(samples, [2.5, 97.5])
    return float(low), float(high)


def _placebo_fits(
    formation: pd.DataFrame, sectors: dict[str, list[str]], cfg: StrategyConfig
) -> list[PairFit]:
    """Every same-sector pair in alphabetical direction whose beta is within the limits."""
    logs = np.log(formation.dropna(axis="columns"))
    fits = []
    for tickers in sectors.values():
        for y, x in combinations(sorted(t for t in tickers if t in logs.columns), 2):
            alpha, beta, spread = fit_spread(logs[y].to_numpy(), logs[x].to_numpy())
            if cfg.beta_min <= beta <= cfg.beta_max:
                mean, std = float(spread.mean()), float(spread.std(ddof=0))
                # Half-life and p-value are not computed: the placebo ignores cointegration.
                fits.append(PairFit(y, x, alpha, beta, mean, std, np.nan, np.nan))
    return fits


def draw_pairs(
    fits: list[PairFit], count: int, cfg: StrategyConfig, rng: np.random.Generator
) -> list[int]:
    """Positions of `count` random pairs that respect the maximum number of pairs per ticker."""
    for _ in range(MAX_DRAWS):
        drawn: list[int] = []
        uses: Counter[str] = Counter()
        for i in rng.permutation(len(fits)):
            if len(drawn) == count:
                break
            fit = fits[i]
            if max(uses[fit.y], uses[fit.x]) < cfg.max_pairs_per_ticker:
                drawn.append(int(i))
                uses.update((fit.y, fit.x))
        if len(drawn) == count:
            return drawn
    raise ValueError(
        f"Could not draw {count} placebo pairs from {len(fits)} candidates in {MAX_DRAWS} attempts"
    )


def placebo_sharpes(
    prices: pd.DataFrame,
    sectors: dict[str, list[str]],
    windows: list[Window],
    selections: list[Selection],
    cfg: StrategyConfig,
    n: int,
    seed: int,
) -> np.ndarray:
    """Sharpe of n portfolios with as many pairs per window as the real one, but random."""
    rng = np.random.default_rng(seed)
    portfolios: list[list[np.ndarray]] = [[] for _ in range(n)]
    for window, selection in zip(windows, selections, strict=True):
        fits = _placebo_fits(prices.iloc[window.form_start : window.trade_start], sectors, cfg)
        days = prices.iloc[window.trade_start : window.trade_end]
        pnls = [trade_pair(days[f.y].to_numpy(), days[f.x].to_numpy(), f, cfg).pnl for f in fits]
        for portfolio in portfolios:
            drawn = draw_pairs(fits, len(selection.pairs), cfg, rng)
            portfolio.append(combine_slots([pnls[i] for i in drawn], len(days), cfg.max_pairs))
    # A portfolio that never trades is cash, whose Sharpe is taken as 0.
    return np.array([sharpe(np.concatenate(p)) or 0.0 for p in portfolios])


def placebo_p_value(real: float, placebo: np.ndarray) -> float:
    """Share of portfolios at least as good as the real one, counting the real one itself."""
    return float((1 + (placebo >= real).sum()) / (1 + len(placebo)))


def verdict(ci: tuple[float, float] | None, placebo_p: float | None) -> str:
    """Rule fixed in the design before seeing any result."""
    if ci is not None and ci[1] < 0:
        return "en contra"
    if ci is not None and ci[0] > 0 and placebo_p is not None and placebo_p < 0.05:
        return "a favor"
    return "no concluyente"


def claim_holdout(path: Path, cfg_hash: str, data_hash: str) -> None:
    """Record what the holdout is opened with; refuse if it was opened with anything else."""
    claim = {"config_hash": cfg_hash, "data_hash": data_hash}
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        with path.open("x") as file:
            file.write(json.dumps(claim, indent=2, sort_keys=True) + "\n")
    except FileExistsError:
        if json.loads(path.read_text()) != claim:
            raise HoldoutLocked(
                f"The holdout was already opened with another configuration or data ({path})"
            ) from None
