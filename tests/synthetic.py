"""Synthetic price series with known properties."""

import numpy as np
import pandas as pd


def make_pair(n, beta, phi, seed):
    """Prices (y, x) whose log spread is an AR(1) with coefficient phi; phi=1 never reverts."""
    rng = np.random.default_rng(seed)
    log_x = 4 + np.cumsum(rng.normal(0, 0.012, n))
    shocks = rng.normal(0, 0.01, n)
    spread = np.zeros(n)
    for t in range(1, n):
        spread[t] = phi * spread[t - 1] + shocks[t]
    return np.exp(0.5 + beta * log_x + spread), np.exp(log_x)


def make_market(n=882, pairs=4):
    """Daily prices of `pairs` cointegrated pairs in one sector, and that sector map."""
    columns = {}
    for seed in range(pairs):
        columns[f"Y{seed}"], columns[f"X{seed}"] = make_pair(n, 1, 0.9, seed)
    prices = pd.DataFrame(columns, index=pd.bdate_range("2010-01-01", periods=n))
    return prices, {"one": list(prices.columns)}
