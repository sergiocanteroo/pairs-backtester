import numpy as np
import pandas as pd
from synthetic import make_pair

from pairs_backtester import selection
from pairs_backtester.cointegration import PairFit
from pairs_backtester.config import StrategyConfig
from pairs_backtester.selection import choose_pairs, select_pairs


def fit(y, x, p=0.01, beta=1.0, hl=10.0):
    return PairFit(y, x, 0.0, beta, 0.0, 1.0, hl, p)


def names(fits):
    return [(f.y, f.x) for f in fits]


def random_prices(columns):
    rng = np.random.default_rng(1)
    steps = rng.normal(0, .01, (504, len(columns)))
    return pd.DataFrame(np.exp(steps.cumsum(0)), columns=list(columns))


def test_filters_order_and_ticker_cap():
    fits = [fit("A", "B", .03), fit("A", "C", .01), fit("A", "D", .02),
            fit("E", "F", .05), fit("G", "H", beta=4), fit("I", "J", hl=100)]
    assert names(choose_pairs(fits, StrategyConfig())) == [("A", "C"), ("A", "D")]


def test_low_beta_and_fast_half_life_rejected():
    assert choose_pairs([fit("A", "B", beta=.3), fit("C", "D", hl=4)], StrategyConfig()) == []


def test_ticker_cap_counts_both_legs():
    fits = [fit("A", "B", .01), fit("C", "A", .02), fit("D", "A", .03)]
    assert names(choose_pairs(fits, StrategyConfig())) == [("A", "B"), ("C", "A")]


def test_at_most_ten_pairs_and_ties_ordered_by_name():
    fits = [fit(f"Y{i:02}", f"X{i:02}") for i in reversed(range(12))]
    assert names(choose_pairs(fits, StrategyConfig())) == [
        (f"Y{i:02}", f"X{i:02}") for i in range(10)]


def test_only_same_sector_and_complete_history():
    prices = random_prices("ABCD")
    prices.loc[0, "D"] = np.nan
    result = select_pairs(prices, {"one": ["A", "B"], "two": ["C", "D"]}, StrategyConfig())
    assert result.tested == 1


def test_counts_are_taken_before_the_other_filters(monkeypatch):
    fits = {("A", "B"): fit("A", "B", .001, beta=9), ("A", "C"): fit("A", "C", .049),
            ("B", "C"): fit("B", "C", .5)}
    monkeypatch.setattr(selection, "evaluate_pair", lambda a, b: fits[a.name, b.name])
    result = select_pairs(random_prices("ABC"), {"one": ["A", "B", "C"]}, StrategyConfig())
    assert (result.tested, result.below_p, result.fdr_survivors) == (3, 2, 2)
    assert names(result.pairs) == [("A", "C")]


def test_finds_planted_pair_using_log_prices():
    y, x = make_pair(504, 1.0, 0.9, 0)
    prices = random_prices("AB").assign(Y=y, X=x)
    result = select_pairs(prices, {"one": ["Y", "X"], "two": ["A", "B"]}, StrategyConfig())
    assert [set(pair) for pair in names(result.pairs)] == [{"X", "Y"}]
    assert abs(result.pairs[0].beta - 1) < 0.1


def test_no_complete_tickers_gives_empty_selection():
    prices = random_prices("AB") * np.nan
    result = select_pairs(prices, {"one": ["A", "B"]}, StrategyConfig())
    assert (result.pairs, result.tested, result.below_p, result.fdr_survivors) == ([], 0, 0, 0)
