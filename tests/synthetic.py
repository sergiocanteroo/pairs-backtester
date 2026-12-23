"""Synthetic price series with known properties."""

import numpy as np


def make_pair(n, beta, phi, seed):
    """Prices (y, x) whose log spread is an AR(1) with coefficient phi; phi=1 never reverts."""
    rng = np.random.default_rng(seed)
    log_x = 4 + np.cumsum(rng.normal(0, 0.012, n))
    shocks = rng.normal(0, 0.01, n)
    spread = np.zeros(n)
    for t in range(1, n):
        spread[t] = phi * spread[t - 1] + shocks[t]
    return np.exp(0.5 + beta * log_x + spread), np.exp(log_x)
