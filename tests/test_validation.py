import numpy as np
import pandas as pd
import pytest
from synthetic import make_market, make_pair

from pairs_backtester.cointegration import PairFit, fit_spread
from pairs_backtester.config import StrategyConfig
from pairs_backtester.metrics import sharpe
from pairs_backtester.portfolio import run_backtest, select_all
from pairs_backtester.selection import Selection
from pairs_backtester.validation import (
    HoldoutLocked,
    bootstrap_sharpe,
    claim_holdout,
    draw_pairs,
    placebo_p_value,
    placebo_sharpes,
    stationary_indices,
    verdict,
)
from pairs_backtester.windows import make_windows

CFG = StrategyConfig()


def whole_period(prices):
    return (str(prices.index[504].date()), str(prices.index[-1].date()))


def test_placebo_p_never_zero():
    assert placebo_p_value(5.0, np.zeros(999)) == pytest.approx(0.001)


def test_placebo_p_counts_ties_against_the_strategy():
    assert placebo_p_value(1.0, np.array([0.0, 1.0, 2.0])) == pytest.approx(3 / 4)


@pytest.mark.parametrize(
    "ci,p,expected",
    [
        ((0.1, 1), 0.01, "a favor"),
        ((0.1, 1), 0.20, "no concluyente"),
        ((0.1, 1), 0.05, "no concluyente"),
        ((0.1, 1), None, "no concluyente"),
        ((-1, -0.1), 0.9, "en contra"),
        ((-1, 1), 0.01, "no concluyente"),
        ((0, 1), 0.01, "no concluyente"),
        ((-1, 0), 0.9, "no concluyente"),
        (None, None, "no concluyente"),
    ],
)
def test_verdict(ci, p, expected):
    assert verdict(ci, p) == expected


def test_holdout_lock(tmp_path):
    path = tmp_path / "lock.json"
    claim_holdout(path, "a", "d")
    claim_holdout(path, "a", "d")
    with pytest.raises(HoldoutLocked):
        claim_holdout(path, "b", "d")
    with pytest.raises(HoldoutLocked):
        claim_holdout(path, "a", "other")
    claim_holdout(path, "a", "d")  # a refused claim must not replace the original


def test_bootstrap_reproducible_and_ordered():
    r = np.random.default_rng(0).normal(0.0005, 0.01, 1000)
    low, high = bootstrap_sharpe(r, 2000, 21, 1)
    assert low < sharpe(r) < high
    assert (low, high) == bootstrap_sharpe(r, 2000, 21, 1)
    assert (low, high) != bootstrap_sharpe(r, 2000, 21, 2)
    assert bootstrap_sharpe(np.zeros(100), 100, 21, 1) is None


def test_bootstrap_width_matches_theory_for_independent_returns():
    r = np.random.default_rng(3).normal(0.0005, 0.01, 2000)
    low, high = bootstrap_sharpe(r, 2000, 21, 1)
    assert high - low == pytest.approx(2 * 1.96 * np.sqrt(252 / 2000), rel=0.15)


def test_stationary_blocks_are_circular_with_the_requested_mean_length():
    n = 50
    draws = [stationary_indices(n, 21, np.random.default_rng(s)) for s in range(2000)]
    steps = np.concatenate([(np.diff(d) % n) == 1 for d in draws])
    # A new block follows on by chance once in n, so breaks are slightly rarer than 1/21.
    assert 1 - steps.mean() == pytest.approx((1 / 21) * (1 - 1 / n), rel=0.05)
    counts = np.bincount(np.concatenate(draws), minlength=n)
    assert counts.min() > 0.9 * counts.mean() and counts.max() < 1.1 * counts.mean()


def make_fits(names):
    return [PairFit(y, x, 0.0, 1.0, 0.0, 1.0, np.nan, np.nan) for y, x in names]


def test_drawn_pairs_respect_the_ticker_limit():
    fits = make_fits([(a, b) for a in "ABCDE" for b in "ABCDE" if a < b])
    rng = np.random.default_rng(0)
    seen = set()
    for _ in range(200):
        drawn = draw_pairs(fits, 4, CFG, rng)
        tickers = [t for i in drawn for t in (fits[i].y, fits[i].x)]
        assert len(set(drawn)) == 4
        assert max(tickers.count(t) for t in tickers) <= 2
        seen.update(drawn)
    assert seen == set(range(10))


def test_impossible_draw_is_a_clear_error():
    fits = make_fits([("A", "B"), ("A", "C"), ("A", "D")])
    with pytest.raises(ValueError, match="3 placebo pairs"):
        draw_pairs(fits, 3, CFG, np.random.default_rng(0))


@pytest.fixture(scope="module")
def market():
    prices, sectors = make_market()
    windows = make_windows(prices.index, whole_period(prices), CFG)
    return prices, sectors, windows


def test_placebo_is_reproducible(market):
    prices, sectors, windows = market
    selections = [Selection([None] * k, 28, 0, 0) for k in (2, 3, 1)]
    args = (prices, sectors, windows, selections, CFG)
    first = placebo_sharpes(*args, 50, 1)
    assert len(first) == 50 and np.isfinite(first).all()
    assert first.tolist() == placebo_sharpes(*args, 50, 1).tolist()
    assert first.tolist() != placebo_sharpes(*args, 50, 2).tolist()


def test_placebo_trades_by_the_same_rules_as_the_strategy():
    """With a single possible pair, the placebo must equal the engine on that pair."""
    prices, sectors = make_market(pairs=1)
    windows = make_windows(prices.index, whole_period(prices), CFG)
    selections = []
    for w in windows:
        logs = np.log(prices.iloc[w.form_start : w.trade_start])
        alpha, beta, spread = fit_spread(logs["X0"].to_numpy(), logs["Y0"].to_numpy())
        fit = PairFit("X0", "Y0", alpha, beta, spread.mean(), spread.std(), np.nan, np.nan)
        selections.append(Selection([fit], 1, 0, 0))
    expected = sharpe(run_backtest(prices, windows, selections, CFG).returns.to_numpy())
    assert expected != 0
    placebo = placebo_sharpes(prices, sectors, windows, selections, CFG, 3, 1)
    assert placebo == pytest.approx([expected] * 3)


def test_placebo_only_uses_pairs_inside_the_beta_limits():
    y, x = make_pair(882, 5, 0.9, 0)  # log y moves five times as much as log x
    index = pd.bdate_range("2010-01-01", periods=882)
    prices = pd.DataFrame({"A": y, "B": x}, index=index)
    windows = make_windows(index, whole_period(prices), CFG)
    selections = [Selection([None], 1, 0, 0)] * len(windows)
    with pytest.raises(ValueError, match="placebo pairs"):
        placebo_sharpes(prices, {"one": ["A", "B"]}, windows, selections, CFG, 1, 1)


def test_placebo_without_pairs_stays_in_cash(market):
    prices, sectors, windows = market
    selections = [Selection([], 28, 0, 0)] * len(windows)
    assert placebo_sharpes(prices, sectors, windows, selections, CFG, 3, 1).tolist() == [0, 0, 0]


def test_placebo_uses_only_formation_prices_to_fit(market):
    prices, sectors, windows = market
    selections = select_all(prices, sectors, windows[:1], CFG)
    changed = prices.copy()
    changed.iloc[windows[0].trade_end :] *= 1.5
    args = (sectors, windows[:1], selections, CFG, 20, 1)
    assert placebo_sharpes(prices, *args).tolist() == placebo_sharpes(changed, *args).tolist()
