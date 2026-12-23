import json

import numpy as np
import pandas as pd
import pytest

from pairs_backtester import cli, data
from pairs_backtester.config import BENCHMARK, SECTORS
from pairs_backtester.data import (
    DataError,
    fetch_prices,
    file_hash,
    load_prices,
    quality_report,
    validate_prices,
)

UNIVERSE = [t for s in SECTORS.values() for t in s] + [BENCHMARK]


def days(n):
    return pd.bdate_range("2020-01-01", periods=n)


def test_missing_ticker_is_named():
    raw = pd.DataFrame({"KO": [1.0, 2.0]}, index=days(2))
    with pytest.raises(DataError, match="PEP"):
        validate_prices(raw, ["KO", "PEP"])


def test_all_nan_column_counts_as_missing():
    raw = pd.DataFrame({"KO": [1.0, 2.0], "PEP": [np.nan, np.nan]}, index=days(2))
    with pytest.raises(DataError, match="PEP"):
        validate_prices(raw, ["KO", "PEP"])


def test_empty_and_nonpositive_rejected():
    with pytest.raises(DataError):
        validate_prices(pd.DataFrame(), ["KO"])
    raw = pd.DataFrame({"KO": [1.0, 0.0]}, index=days(2))
    with pytest.raises(DataError, match="KO"):
        validate_prices(raw, ["KO"])


def test_gaps_forward_filled_never_backfilled():
    raw = pd.DataFrame({"KO": [np.nan, 10.0, np.nan, 11.0]}, index=days(4))
    out = validate_prices(raw, ["KO"])["KO"]
    assert np.isnan(out.iloc[0]) and out.iloc[2] == 10.0


def test_dates_sorted_before_filling_and_duplicates_rejected():
    raw = pd.DataFrame({"KO": [np.nan, 10.0, 12.0]}, index=days(3)[[1, 0, 2]])
    assert validate_prices(raw, ["KO"])["KO"].tolist() == [10.0, 10.0, 12.0]
    with pytest.raises(DataError, match="2020-01-01"):
        validate_prices(raw.set_axis(days(3)[[0, 0, 1]]), ["KO"])


def test_stale_ticker_is_reported():
    raw = pd.DataFrame(
        {"KO": [10.0, 11.0, np.nan, np.nan], "PEP": [1.0, 2.0, 3.0, 4.0]}, index=days(4)
    )
    assert quality_report(raw)["stale_from"] == {"KO": "2020-01-03"}


def test_report_lists_starts_gaps_and_large_moves():
    raw = pd.DataFrame(
        {"KO": [np.nan, 10.0, np.nan, 16.0], "PEP": [1.0, 1.1, 1.2, 1.3]}, index=days(4)
    )
    report = quality_report(raw)
    assert report["first_date"] == {"KO": "2020-01-02", "PEP": "2020-01-01"}
    assert report["missing_days"] == {"KO": 1}
    [move] = report["large_moves"]
    assert (move["ticker"], move["date"]) == ("KO", "2020-01-06")
    assert move["change"] == pytest.approx(0.6)


class FakeYahoo:
    """Answers like yf.download; each ticker fails as many times as `failures` says."""

    def __init__(self, failures):
        self.failures = dict(failures)
        self.requests = []

    def __call__(self, tickers, **kwargs):
        self.requests.append((list(tickers), kwargs))
        close = pd.DataFrame(index=days(3))
        for ticker in tickers:
            failed = self.failures.get(ticker, 0) > 0
            self.failures[ticker] = self.failures.get(ticker, 0) - 1
            close[ticker] = np.nan if failed else [1.0, 2.0, 3.0]
        return pd.concat({"Close": close}, axis=1)


@pytest.fixture
def yahoo(monkeypatch):
    def install(failures):
        fake = FakeYahoo(failures)
        monkeypatch.setattr(data.yf, "download", fake)
        monkeypatch.setattr(data.time, "sleep", lambda _: None)
        return fake

    return install


def test_fetch_retries_only_what_is_missing(tmp_path, yahoo):
    fake = yahoo({"KO": 2})
    path = tmp_path / "data" / "prices.parquet"
    fetch_prices(path)
    assert [sorted(r[0]) for r in fake.requests] == [sorted(UNIVERSE), ["KO"], ["KO"]]
    assert fake.requests[0][1]["end"] == "2026-12-01"
    assert fake.requests[0][1]["auto_adjust"] is True
    loaded = load_prices(path)
    assert list(loaded.columns) == UNIVERSE
    assert loaded["KO"].tolist() == [1.0, 2.0, 3.0]


def test_failed_fetch_names_tickers_and_writes_nothing(tmp_path, yahoo):
    fake = yahoo({"KO": 99, "PEP": 99})
    path = tmp_path / "prices.parquet"
    with pytest.raises(DataError, match="KO, PEP"):
        fetch_prices(path)
    assert not path.exists()
    assert len(fake.requests) == 4


def test_totally_empty_download_is_a_data_error(tmp_path, monkeypatch):
    monkeypatch.setattr(data.yf, "download", lambda *a, **k: pd.DataFrame())
    monkeypatch.setattr(data.time, "sleep", lambda _: None)
    with pytest.raises(DataError, match="XOM"):
        fetch_prices(tmp_path / "prices.parquet")


def test_fetch_command_writes_quality_file(tmp_path, monkeypatch, yahoo):
    yahoo({})
    monkeypatch.chdir(tmp_path)
    assert cli.main(["fetch"]) == 0
    saved = json.loads((tmp_path / "results" / "data_quality.json").read_text())
    assert saved["data_hash"] == file_hash(tmp_path / "data" / "prices.parquet")
    assert saved["quality"]["stale_from"] == {}
    assert saved["versions"]["yfinance"]


def test_fetch_command_fails_cleanly(tmp_path, monkeypatch, yahoo, capsys):
    yahoo({"KO": 99})
    monkeypatch.chdir(tmp_path)
    assert cli.main(["fetch"]) == 1
    assert "KO" in capsys.readouterr().err
    assert not (tmp_path / "results").exists()
