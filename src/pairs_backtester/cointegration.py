"""Cointegration statistics for one pair of log-price series."""

from dataclasses import dataclass

import numpy as np
import pandas as pd
from statsmodels.tsa.stattools import coint


@dataclass(frozen=True)
class PairFit:
    """Formation-window fit of log(y) = alpha + beta * log(x) + spread."""

    y: str
    x: str
    alpha: float
    beta: float
    mean: float
    std: float
    half_life: float
    p_value: float


def fit_spread(log_y: np.ndarray, log_x: np.ndarray) -> tuple[float, float, np.ndarray]:
    """Least-squares alpha, beta and residual spread."""
    x_dev = log_x - log_x.mean()
    beta = float(x_dev @ (log_y - log_y.mean()) / (x_dev @ x_dev))
    alpha = float(log_y.mean() - beta * log_x.mean())
    return alpha, beta, log_y - alpha - beta * log_x


def half_life(spread: np.ndarray) -> float:
    """Days for a deviation to halve; infinite if the spread does not decay smoothly."""
    previous = spread[:-1]
    if np.ptp(previous) == 0:
        return np.inf
    _, slope, _ = fit_spread(np.diff(spread), previous)
    if not -1 < slope < 0:
        return np.inf
    return float(-np.log(2) / np.log1p(slope))


def evaluate_pair(log_a: pd.Series, log_b: pd.Series) -> PairFit:
    """Engle-Granger in both directions, keeping the lower p-value (ties: original order)."""

    def p_value(y: pd.Series, x: pd.Series) -> float:
        return float(coint(y.to_numpy(), x.to_numpy(), maxlag=10, autolag="aic")[1])

    p_ab, p_ba = p_value(log_a, log_b), p_value(log_b, log_a)
    y, x = (log_b, log_a) if p_ba < p_ab else (log_a, log_b)
    alpha, beta, spread = fit_spread(y.to_numpy(), x.to_numpy())
    return PairFit(
        y=str(y.name),
        x=str(x.name),
        alpha=alpha,
        beta=beta,
        mean=float(spread.mean()),
        std=float(spread.std(ddof=0)),
        half_life=half_life(spread),
        # Two tests were run, so the lower p-value is doubled (Bonferroni).
        p_value=min(1.0, 2 * min(p_ab, p_ba)),
    )


def benjamini_hochberg(p: np.ndarray, q: float) -> np.ndarray:
    """Which hypotheses survive a false discovery rate of q, in the original order."""
    order = np.argsort(p)
    passes = p[order] <= q * np.arange(1, len(p) + 1) / len(p)
    survives = np.zeros(len(p), dtype=bool)
    if passes.any():
        survives[order[: np.flatnonzero(passes)[-1] + 1]] = True
    return survives
