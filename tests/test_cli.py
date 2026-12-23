import json

import numpy as np
import pytest
from synthetic import make_market

from pairs_backtester import cli, config, data
from pairs_backtester.config import StrategyConfig, config_hash
from pairs_backtester.data import file_hash


@pytest.fixture
def project(tmp_path, monkeypatch):
    """A small synthetic universe: 840 days before the holdout and 200 inside it."""
    prices, sectors = make_market(n=1140, pairs=3)
    prices["SPY"] = np.exp(np.cumsum(np.random.default_rng(9).normal(0, 0.01, len(prices))))
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(data, "UNIVERSE", list(prices.columns))
    monkeypatch.setattr(cli, "SECTORS", sectors)
    days = [str(d.date()) for d in prices.index]
    monkeypatch.setattr(cli, "DEV_PERIOD", (days[760], days[939]))
    monkeypatch.setattr(cli, "HOLDOUT_PERIOD", (days[940], days[1139]))
    (tmp_path / "data").mkdir()
    prices.to_parquet(tmp_path / "data" / "prices.parquet")
    return tmp_path, prices


def read(root, name):
    return json.loads((root / "results" / name).read_text())


def test_holdout_needs_confirmation(project, capsys):
    root, _ = project
    assert cli.main(["holdout"]) != 0
    assert "--confirm" in capsys.readouterr().err
    assert not (root / "results").exists()


def test_dev_writes_everything_the_report_needs(project):
    root, prices = project
    assert cli.main(["dev"]) == 0
    out = read(root, "dev.json")

    assert out["config_hash"] == config_hash(StrategyConfig())
    assert out["data_hash"] == file_hash(root / "data" / "prices.parquet")
    assert out["seed"] == 20261223
    assert {"python", "numpy", "pandas", "statsmodels"} <= set(out["versions"])
    assert out["daily"]["dates"] == [str(d.date()) for d in prices.index[760:940]]
    assert len(out["daily"]["returns"]) == 180
    assert len(out["placebo"]["sharpes"]) == 1000
    assert out["bootstrap"]["samples"] == 2000 and out["bootstrap"]["mean_block"] == 21
    assert len(out["windows"]) == 2
    assert out["windows"][0]["trade_start"] == out["daily"]["dates"][0]
    assert sum(len(w["pairs"]) for w in out["windows"]) > 0
    assert len(out["trades"]) == out["metrics"]["trades"] > 0
    assert "verdict" not in out

    assert [c["cost_bps"] for c in out["costs"]] == [0, 5, 10, 20]
    annual = [c["annual_return"] for c in out["costs"]]
    assert annual == sorted(annual, reverse=True) and annual[0] > annual[-1]
    assert out["costs"][1]["sharpe"] == out["metrics"]["sharpe"]

    grid = {(s["entry_z"], s["formation_days"]): s["sharpe"] for s in out["sensitivity"]}
    assert set(grid) == {(z, f) for z in (1.5, 2.0, 2.5) for f in (252, 504, 756)}
    assert grid[2.0, 504] == out["metrics"]["sharpe"]
    assert not (root / "results" / "holdout_lock.json").exists()


def test_dev_is_reproducible_and_blind_to_the_holdout(project):
    root, prices = project
    cli.main(["dev"])
    first = (root / "results" / "dev.json").read_bytes()
    cli.main(["dev"])
    assert (root / "results" / "dev.json").read_bytes() == first

    prices.iloc[940:] *= 3
    prices.to_parquet(root / "data" / "prices.parquet")
    cli.main(["dev"])
    changed, original = read(root, "dev.json"), json.loads(first)
    assert changed.pop("data_hash") != original.pop("data_hash")
    assert changed == original


def test_holdout_runs_once_per_configuration_and_data(project, capsys):
    root, prices = project
    assert cli.main(["holdout", "--confirm"]) == 0
    out = read(root, "holdout.json")
    assert out["verdict"] in {"a favor", "en contra", "no concluyente"}
    assert "sensitivity" not in out
    assert len(out["costs"]) == 4 and len(out["placebo"]["sharpes"]) == 1000
    assert out["daily"]["dates"][0] == str(prices.index[940].date())
    lock = read(root, "holdout_lock.json")
    assert lock == {"config_hash": out["config_hash"], "data_hash": out["data_hash"]}

    saved = (root / "results" / "holdout.json").read_bytes()
    prices.iloc[-1] *= 1.01
    prices.to_parquet(root / "data" / "prices.parquet")
    assert cli.main(["holdout", "--confirm"]) == 1
    assert "holdout" in capsys.readouterr().err
    assert (root / "results" / "holdout.json").read_bytes() == saved


@pytest.mark.parametrize("name", ["SEED", "MEAN_BLOCK"])
def test_holdout_cannot_be_repeated_with_other_validation_settings(project, monkeypatch, name):
    root, _ = project
    assert cli.main(["holdout", "--confirm"]) == 0
    saved = (root / "results" / "holdout.json").read_bytes()
    for module in (config, cli):
        monkeypatch.setattr(module, name, 5, raising=False)
    assert cli.main(["holdout", "--confirm"]) == 1
    assert (root / "results" / "holdout.json").read_bytes() == saved


def test_holdout_is_locked_before_anything_is_computed(project, monkeypatch):
    root, _ = project

    def crash(*args, **kwargs):
        raise RuntimeError("stopped")

    monkeypatch.setattr(cli, "select_all", crash)
    with pytest.raises(RuntimeError, match="stopped"):
        cli.main(["holdout", "--confirm"])
    assert (root / "results" / "holdout_lock.json").exists()


def test_missing_prices_are_a_clear_error(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    assert cli.main(["dev"]) == 1
    assert "pairs fetch" in capsys.readouterr().err


def test_report_needs_both_results(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    assert cli.main(["report"]) == 1
    assert "dev.json" in capsys.readouterr().err
    assert not (tmp_path / "reports").exists()


def test_report_command_uses_the_saved_results(project, capsys):
    root, _ = project
    cli.main(["dev"])
    cli.main(["holdout", "--confirm"])
    assert cli.main(["report"]) == 0
    assert (root / "reports" / "index.html").exists()

    dev = read(root, "dev.json") | {"config_hash": "other"}
    (root / "results" / "dev.json").write_text(json.dumps(dev))
    assert cli.main(["report"]) == 1
    assert "pairs dev" in capsys.readouterr().err
