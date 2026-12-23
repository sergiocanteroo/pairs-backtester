import pytest

from pairs_backtester import config
from pairs_backtester.config import SECTORS, StrategyConfig, config_hash


def test_universe():
    names = [t for s in SECTORS.values() for t in s]
    assert len(names) == len(set(names)) == 60
    assert all(len(s) == 10 for s in SECTORS.values())


def test_hash_changes_with_config():
    assert config_hash(StrategyConfig()) != config_hash(StrategyConfig(entry_z=2.5))


def test_hash_covers_sectors(monkeypatch):
    before = config_hash(StrategyConfig())
    monkeypatch.setitem(SECTORS, "energy", ["XOM"])
    assert config_hash(StrategyConfig()) != before


@pytest.mark.parametrize(
    "name", ["SEED", "BOOTSTRAP_SAMPLES", "MEAN_BLOCK", "PLACEBO_PORTFOLIOS", "COST_SCENARIOS"]
)
def test_hash_covers_validation_settings(monkeypatch, name):
    before = config_hash(StrategyConfig())
    monkeypatch.setattr(config, name, 7, raising=False)
    assert config_hash(StrategyConfig()) != before


def test_hash_covers_sector_order(monkeypatch):
    """The placebo draws pairs by position, so reordering the sectors changes its portfolios."""
    before = config_hash(StrategyConfig())
    monkeypatch.setattr(config, "SECTORS", dict(reversed(SECTORS.items())))
    assert config_hash(StrategyConfig()) != before
