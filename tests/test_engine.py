import numpy as np
import pytest
from synthetic import make_pair

from pairs_backtester.cointegration import PairFit, fit_spread
from pairs_backtester.config import StrategyConfig
from pairs_backtester.engine import simulate_pair, trade_pair

X = np.full(5, 100.0)
TARGET = np.array([1, 1, 1, 0, 0])


def run(py, bps=0.0, borrow=0.0):
    cfg = StrategyConfig(cost_bps=bps, borrow_annual=borrow)
    return simulate_pair(np.array(py, float), X, 1.0, TARGET, cfg)


def test_hand_calculated_trade():
    result = run([100, 100, 100, 110, 110], bps=10)
    assert result.pnl.sum() == pytest.approx(0.04795)
    assert [(t.entry, t.exit, t.side) for t in result.trades] == [(1, 4, 1)]
    assert result.trades[0].pnl == pytest.approx(0.04795)


def test_hand_calculated_short_with_unequal_legs():
    # Short 1/3 of y (-10%) and long 2/3 of x (+10%): gross profit 0.10.
    py = np.array([100, 100, 100, 90, 90.0])
    px = np.array([50, 50, 50, 55, 55.0])
    cfg = StrategyConfig(cost_bps=10, borrow_annual=0.0252)
    result = simulate_pair(py, px, 2.0, -TARGET, cfg)
    entry_cost, exit_cost = 0.001, 0.001 * (0.9 / 3 + 1.1 * 2 / 3)
    borrow = 3 * 0.0001 / 3  # three days on the short y leg only
    assert result.pnl == pytest.approx(
        [0, -entry_cost, -borrow / 3, 0.10 - borrow / 3, -borrow / 3 - exit_cost])
    assert result.trades[0].side == -1


def test_signal_day_jump_is_not_captured():
    assert run([100, 110, 110, 110, 110]).pnl.sum() == 0


def test_borrow_charged_for_three_days():
    assert run([100] * 5, borrow=0.0252).pnl.sum() == pytest.approx(-0.00015)


def test_open_position_closed_on_last_day():
    result = simulate_pair(X, X, 1.0, np.ones(5, int), StrategyConfig())
    assert result.trades[0].exit == 4


def test_signal_too_late_to_execute_before_the_last_day_is_ignored():
    result = simulate_pair(X, X, 1.0, np.array([0, 0, 0, 1, 1]), StrategyConfig())
    assert result.trades == []
    assert result.pnl.tolist() == [0] * 5


def test_each_trade_keeps_its_own_profit():
    rng = np.random.default_rng(3)
    py, px = np.exp(rng.normal(0, .02, (2, 9)).cumsum(1))
    target = np.array([1, 1, 0, -1, -1, 0, 0, 0, 0])
    result = simulate_pair(py, px, 1.5, target, StrategyConfig())
    assert [(t.entry, t.exit, t.side) for t in result.trades] == [(1, 3, 1), (4, 6, -1)]
    assert [t.pnl for t in result.trades] == pytest.approx(
        [result.pnl[1:4].sum(), result.pnl[4:7].sum()])


def test_trade_pair_uses_frozen_formation_values():
    # spread = log(y) - 1 - 2*log(x); z = (spread - 0.5) / 0.1
    z = np.array([0, 2.5, 1, 0, 0, 0])
    px = np.full(6, 3.0)
    py = np.exp(1 + 2 * np.log(px) + 0.5 + 0.1 * z)
    result = trade_pair(py, px, PairFit("Y", "X", 1.0, 2.0, 0.5, 0.1, 10, .01), StrategyConfig())
    assert [(t.entry, t.exit, t.side) for t in result.trades] == [(2, 4, -1)]


@pytest.mark.filterwarnings("error")  # z must not be computed at all: it would divide by zero
def test_zero_deviation_never_trades():
    fit = PairFit("Y", "X", 0.0, 1.0, 0.0, 0.0, 10, .01)
    result = trade_pair(X * 2, X, fit, StrategyConfig())
    assert result.trades == []
    assert result.pnl.tolist() == [0] * 5


def synthetic_profits(beta, phi, cost_bps):
    cfg = StrategyConfig(cost_bps=cost_bps, borrow_annual=0.005)
    profits = []
    for seed in range(200):
        y, x = make_pair(630, beta, phi, seed)
        alpha, fitted, spread = fit_spread(np.log(y[:504]), np.log(x[:504]))
        if fitted <= 0:
            continue
        fit = PairFit("Y", "X", alpha, fitted, spread.mean(), spread.std(), 10, .01)
        profits.append(trade_pair(y[504:], x[504:], fit, cfg).pnl.sum())
    return np.array(profits)


def test_engine_profits_from_planted_cointegration():
    assert synthetic_profits(beta=1, phi=0.95, cost_bps=5).mean() > 0.015


def test_engine_finds_nothing_in_unrelated_series():
    profits = synthetic_profits(beta=0, phi=1, cost_bps=0)
    t_stat = profits.mean() / (profits.std(ddof=1) / np.sqrt(len(profits)))
    assert abs(t_stat) < 2
