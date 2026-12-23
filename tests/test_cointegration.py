import numpy as np
import pandas as pd
import pytest
from synthetic import make_pair

from pairs_backtester import cointegration
from pairs_backtester.cointegration import (
    benjamini_hochberg,
    evaluate_pair,
    fit_spread,
    half_life,
)


def log_pair(beta=1.5, phi=0.9, seed=0):
    y, x = make_pair(504, beta, phi, seed)
    return pd.Series(np.log(y), name="Y"), pd.Series(np.log(x), name="X")


def fake_coint(monkeypatch, p_values):
    """Return the given p-values, one per call, in place of the statsmodels test."""
    remaining = iter(p_values)
    monkeypatch.setattr(cointegration, "coint", lambda *a, **k: (0.0, next(remaining), None))


def test_fit_recovers_beta():
    log_x = np.linspace(1, 2, 50)
    alpha, beta, spread = fit_spread(0.3 + 1.7 * log_x, log_x)
    assert (alpha, beta) == pytest.approx((0.3, 1.7))
    assert np.abs(spread).max() < 1e-10


def test_half_life():
    spread = np.zeros(20_000)
    rng = np.random.default_rng(0)
    for t in range(1, len(spread)):
        spread[t] = 0.9 * spread[t - 1] + rng.normal()
    assert half_life(spread) == pytest.approx(6.58, rel=0.10)
    assert half_life(np.arange(100.0) ** 2) == np.inf
    assert half_life(np.zeros(100)) == np.inf


def test_half_life_is_infinite_when_spread_overshoots():
    assert half_life(np.array([1.0, -1.0] * 50)) == np.inf


def test_power_and_false_positives():
    def rejections(beta, phi, offset):
        hits = 0
        for seed in range(100):
            y, x = make_pair(504, beta, phi, offset + seed)
            fit = evaluate_pair(pd.Series(np.log(y), name="Y"), pd.Series(np.log(x), name="X"))
            hits += fit.p_value < 0.05
        return hits

    assert rejections(1.0, 0.90, 0) >= 90
    assert rejections(0.0, 1.0, 1000) <= 12


def test_keeps_direction_with_lower_p_and_doubles_it(monkeypatch):
    log_y, log_x = log_pair()
    fake_coint(monkeypatch, [0.04, 0.01])
    fit = evaluate_pair(log_y, log_x)
    assert (fit.y, fit.x, fit.p_value) == ("X", "Y", pytest.approx(0.02))
    assert fit.beta == pytest.approx(fit_spread(log_x.to_numpy(), log_y.to_numpy())[1])


def test_tie_keeps_original_order_and_p_is_capped(monkeypatch):
    fake_coint(monkeypatch, [0.8, 0.8])
    fit = evaluate_pair(*log_pair())
    assert (fit.y, fit.x, fit.p_value) == ("Y", "X", 1.0)


def test_pair_statistics_describe_the_spread():
    log_y, log_x = log_pair()
    fit = evaluate_pair(log_y, log_x)
    first, second = (log_y, log_x) if fit.y == "Y" else (log_x, log_y)
    spread = first - fit.alpha - fit.beta * second
    assert fit.mean == pytest.approx(spread.mean(), abs=1e-10)
    assert fit.std == pytest.approx(spread.std(ddof=0), rel=1e-6)
    assert fit.half_life == pytest.approx(half_life(spread.to_numpy()), rel=1e-6)


def test_benjamini_hochberg():
    assert benjamini_hochberg(np.array([.01, .04, .03, .5]), .10).tolist() == [
        True, True, True, False]
    assert not benjamini_hochberg(np.array([.2, .3]), .10).any()


def test_benjamini_hochberg_is_step_up_and_accepts_no_pairs():
    # 0.06 misses its own threshold (0.05) but 0.07 passes the last one (0.10).
    assert benjamini_hochberg(np.array([.07, .06]), .10).all()
    assert benjamini_hochberg(np.array([]), .10).tolist() == []
