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
