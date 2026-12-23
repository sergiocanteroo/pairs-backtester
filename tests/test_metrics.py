import json

import numpy as np
import pandas as pd
import pytest

from pairs_backtester.metrics import max_drawdown, sharpe, summarize
from pairs_backtester.portfolio import TRADE_COLUMNS, BacktestResult

INDEX = pd.bdate_range("2020-01-01", periods=5)
BENCHMARK = pd.Series([100, 101, 99.99, 101.9898, 101.9898], index=INDEX)  # 1%, -1%, 2%, 0%


def result(returns, trades=()):
    return BacktestResult(
        pd.Series(returns, index=INDEX[1:], dtype=float),
        pd.DataFrame(list(trades), columns=TRADE_COLUMNS), [])


def test_metrics():
    assert sharpe(np.zeros(100)) is None
    r = np.array([.01, -.01, .02, 0.0])
    assert sharpe(r) == pytest.approx(r.mean() / r.std(ddof=1) * np.sqrt(252))


def test_max_drawdown_includes_starting_capital():
    assert max_drawdown(np.array([-.10, .05])) == pytest.approx(-.10)


def test_max_drawdown_is_measured_from_the_latest_peak():
    assert max_drawdown(np.array([.10, -.20, .10, .50])) == pytest.approx(-.20)
    assert max_drawdown(np.array([.10, .05])) == 0


def test_summary_of_known_returns():
    trades = [(0, "Y", "X", 1, INDEX[1], INDEX[2], .02), (0, "Y", "X", -1, INDEX[1], INDEX[4], 0.0)]
    r = np.array([.005, -.005, .01, 0])
    summary = summarize(result(r, trades), BENCHMARK)
    assert summary == {
        "annual_return": pytest.approx(np.prod(1 + r) ** (252 / 4) - 1),
        "annual_vol": pytest.approx(r.std(ddof=1) * np.sqrt(252)),
        "sharpe": pytest.approx(sharpe(r)),
        "max_drawdown": pytest.approx(-.005),
        "trades": 2,
        "win_rate": .5,
        "mean_holding_days": 2.0,  # one trade of 1 session and one of 3
        "market_beta": pytest.approx(.5),
    }
    json.dumps(summary)


def test_portfolio_that_never_trades():
    assert summarize(result([0, 0, 0, 0]), BENCHMARK) == {
        "annual_return": 0, "annual_vol": 0, "sharpe": None, "max_drawdown": 0,
        "trades": 0, "win_rate": None, "mean_holding_days": None, "market_beta": 0}
