import numpy as np
import pytest

from pairs_backtester.config import StrategyConfig
from pairs_backtester.signals import target_positions


@pytest.mark.parametrize("z,expected", [
    ([0, 2.1, 1, .4, -2.5, -4.2, -2.5], [0, -1, -1, 0, 1, 0, 0]),
    ([0, 4.5, 2.5], [0, 0, 0]),
    ([0, -2.1, 2.5, 2.5], [0, 1, 0, -1]),
])
def test_rules(z, expected):
    assert target_positions(np.array(z), StrategyConfig()).tolist() == expected


@pytest.mark.parametrize("z,expected", [
    ([2, .51, .5], [-1, -1, 0]),
    ([-2, -.51, -.5], [1, 1, 0]),
    ([1.99, -1.99], [0, 0]),
    ([-2, -3.99, -4, -2], [1, 1, 0, 0]),
])
def test_thresholds_are_inclusive(z, expected):
    assert target_positions(np.array(z), StrategyConfig()).tolist() == expected


def test_stop_while_flat_blocks_the_rest_of_the_window():
    z = np.array([0, -4.5, 0, 2.5, -2.5])
    assert target_positions(z, StrategyConfig()).tolist() == [0, 0, 0, 0, 0]
