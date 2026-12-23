import pandas as pd
import pytest

from pairs_backtester.config import StrategyConfig
from pairs_backtester.windows import make_windows


def windows_for(days, first=504):
    index = pd.bdate_range("2010-01-01", periods=days)
    return make_windows(index, (str(index[first].date()), str(index[-1].date())), StrategyConfig())


def test_windows_do_not_overlap():
    assert [(w.form_start, w.trade_start, w.trade_end) for w in windows_for(1000)] == [
        (0, 504, 630), (126, 630, 756), (252, 756, 882), (378, 882, 1000)]


def test_short_tail_dropped_and_history_required():
    assert len(windows_for(640)) == 1
    with pytest.raises(ValueError, match="formation"):
        windows_for(640, first=100)


def test_tail_needs_21_days():
    assert len(windows_for(630 + 20)) == 1
    assert [(w.trade_start, w.trade_end) for w in windows_for(630 + 21)] == [(504, 630), (630, 651)]


def test_period_limits_are_inclusive_and_may_fall_on_closed_days():
    index = pd.bdate_range("2010-01-01", periods=1000)
    monday = next(i for i in range(504, 1000) if index[i].day_of_week == 0)
    friday = monday + 4
    cfg = StrategyConfig(trading_days=3, min_trading_days=1)
    saturday_before = str((index[monday] - pd.Timedelta(days=2)).date())
    for end in (index[friday], index[friday] + pd.Timedelta(days=2)):
        windows = make_windows(index, (saturday_before, str(end.date())), cfg)
        assert windows[0].trade_start == monday
        assert windows[-1].trade_end == friday + 1
