import numpy as np
import pandas as pd
import pytest
from synthetic import make_market

from pairs_backtester.config import StrategyConfig
from pairs_backtester.engine import trade_pair
from pairs_backtester.portfolio import combine_slots, run_backtest, select_all
from pairs_backtester.selection import Selection
from pairs_backtester.windows import make_windows

CFG = StrategyConfig()


@pytest.fixture(scope="module")
def market():
    prices, sectors = make_market()
    period = (str(prices.index[504].date()), str(prices.index[-1].date()))
    return prices, sectors, make_windows(prices.index, period, CFG)


@pytest.fixture(scope="module")
def base(market):
    prices, sectors, windows = market
    return run_backtest(prices, windows, select_all(prices, sectors, windows, CFG), CFG)


def test_empty_slots_stay_in_cash():
    out = combine_slots([np.array([0, .10, 0])], 3, 10)
    assert out == pytest.approx([0, .01, 0])
    assert combine_slots([], 3, 10).tolist() == [0, 0, 0]


def test_daily_returns_compound_to_window_profit():
    out = combine_slots([np.array([0, .10, .10])], 3, 1)
    assert np.prod(1 + out) == pytest.approx(1.20)


def test_more_pairs_than_slots_is_an_error():
    with pytest.raises(ValueError, match="slots"):
        combine_slots([np.zeros(3)] * 2, 3, 1)


def test_future_prices_cannot_change_the_past(market, base):
    prices, sectors, windows = market
    noise = np.random.default_rng(7).lognormal(0, .2, (len(prices) - 701, prices.shape[1]))
    changed = prices.copy()
    changed.iloc[701:] *= noise
    other = run_backtest(changed, windows, select_all(changed, sectors, windows, CFG), CFG)

    known = 700 - 504 + 1
    assert len(windows) == 3
    assert other.returns.iloc[:known].tolist() == base.returns.iloc[:known].tolist()
    assert other.selections[:2] == base.selections[:2]
    # The test would be empty if nothing was traded before, or nothing changed after.
    assert (base.returns.iloc[126:known] != 0).any()
    assert other.returns.iloc[known:].tolist() != base.returns.iloc[known:].tolist()


def test_each_window_starts_from_the_previous_capital(market, base):
    prices, _, windows = market
    growth = 1.0
    for w, selection in zip(windows, base.selections, strict=True):
        days = prices.iloc[w.trade_start:w.trade_end]
        profit = sum(trade_pair(days[f.y].to_numpy(), days[f.x].to_numpy(), f, CFG).pnl.sum()
                     for f in selection.pairs)
        growth *= 1 + profit / 10
    assert np.prod(1 + base.returns) == pytest.approx(growth)
    pd.testing.assert_index_equal(base.returns.index, prices.index[504:882])


def test_trade_table_matches_the_engine(market, base):
    prices, _, windows = market
    w, fit = windows[1], base.selections[1].pairs[0]
    days = prices.iloc[w.trade_start:w.trade_end]
    expected = trade_pair(days[fit.y].to_numpy(), days[fit.x].to_numpy(), fit, CFG).trades
    table = base.trades.query("window == 1 and y == @fit.y and x == @fit.x")
    assert len(expected) > 0
    assert list(table[["side", "entry_date", "exit_date", "pnl"]].itertuples(
        index=False, name=None)) == [
        (t.side, days.index[t.entry], days.index[t.exit], t.pnl) for t in expected]


def test_window_without_pairs_earns_nothing_and_the_run_continues(market, base):
    prices, _, windows = market
    selections = [base.selections[0], Selection([], 28, 0, 0), base.selections[2]]
    result = run_backtest(prices, windows, selections, CFG)
    assert (result.returns.iloc[126:252] == 0).all()
    assert (result.returns.iloc[252:] != 0).any()
    # Window 0 has a pair, but its z never reaches the entry threshold.
    assert set(base.trades["window"]) == {1, 2}
    assert set(result.trades["window"]) == {2}


def test_no_pairs_at_all_keeps_the_trade_columns(market):
    prices, _, windows = market
    result = run_backtest(prices, windows, [Selection([], 28, 0, 0)] * 3, CFG)
    assert result.trades.empty
    assert list(result.trades.columns) == [
        "window", "y", "x", "side", "entry_date", "exit_date", "pnl"]
